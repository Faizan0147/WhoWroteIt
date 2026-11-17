"""Register, login and /me through the real API against PostgreSQL. SR-01, SR-02, SR-04."""
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database import get_db
from app.main import app
from app.rate_limit import rate_limit

STUDENT = {"username": "CS-086", "email": "cs086@cloud.neduet.edu.pk", "password": "longenough1"}


@pytest.fixture
def client(conn: Connection) -> Iterator[TestClient]:
    """API client whose database work happens inside the test's rolled-back transaction."""
    def test_db() -> Iterator[Session]:
        with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[rate_limit] = lambda: None  # the suite makes more than 50 calls a minute
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_user(conn: Connection, username: str, role: str, password: str = "longenough1",
              active: bool = True) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role, is_active) "
                             "VALUES (:u, :e, :h, :r, :a) RETURNING user_id"),
                        {"u": username, "e": f"{username.lower()}@neduet.edu.pk", "h": hash_password(password),
                         "r": role, "a": active}).scalar_one()


def login(client: TestClient, username: str, password: str = "longenough1"):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


# ---- register (SR-02) ------------------------------------------------------------------------

def test_sr02_register_creates_student_with_lowercase_email(client, conn):
    r = client.post("/api/v1/auth/register", json={**STUDENT, "email": "CS086@Cloud.NEDUET.edu.pk"})
    assert r.status_code == 201
    body = r.json()
    assert body["role"] == "Student" and body["username"] == "CS-086"
    assert body["email"] == "cs086@cloud.neduet.edu.pk"
    assert "password" not in r.text and "hash" not in r.text


def test_sr01_password_is_stored_as_argon2_hash(client, conn):
    client.post("/api/v1/auth/register", json=STUDENT)
    stored = conn.execute(text("SELECT password_hash FROM users WHERE username = 'CS-086'")).scalar_one()
    assert stored.startswith("$argon2id$") and STUDENT["password"] not in stored


def test_sr02_register_cannot_choose_a_role(client):
    r = client.post("/api/v1/auth/register", json={**STUDENT, "role": "Admin"})
    assert r.status_code == 201 and r.json()["role"] == "Student"


@pytest.mark.parametrize("change, code", [
    ({"username": "cs-086", "email": "other@neduet.edu.pk"}, "USERNAME_TAKEN"),
    ({"username": "CS-999", "email": "CS086@CLOUD.NEDUET.EDU.PK"}, "EMAIL_TAKEN"),
])
def test_sr02_duplicates_rejected_case_insensitively(client, change, code):
    assert client.post("/api/v1/auth/register", json=STUDENT).status_code == 201
    r = client.post("/api/v1/auth/register", json={**STUDENT, **change})
    assert r.status_code == 409 and r.json()["error"]["code"] == code


def test_sr02_non_institutional_email_rejected(client):
    r = client.post("/api/v1/auth/register", json={**STUDENT, "email": "cs086@gmail.com"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_EMAIL_DOMAIN"


@pytest.mark.parametrize("field, value", [("password", "seven77"), ("username", "has space"),
                                          ("username", "ab")])
def test_sr02_invalid_fields_rejected_with_reason(client, field, value):
    r = client.post("/api/v1/auth/register", json={**STUDENT, field: value})
    assert r.status_code == 422 and field in r.json()["error"]["message"]


# ---- login (SR-01) ---------------------------------------------------------------------------

def test_sr01_login_returns_token_and_user(client, conn):
    make_user(conn, "inst1", "Instructor")
    r = login(client, "INST1")  # username is case-insensitive
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 480 * 60
    assert body["user"]["role"] == "Instructor" and body["access_token"].count(".") == 2


@pytest.mark.parametrize("username, password", [("inst1", "wrongpass1"), ("nobody", "longenough1")])
def test_sr01_wrong_password_and_unknown_user_look_the_same(client, conn, username, password):
    make_user(conn, "inst1", "Instructor")
    r = login(client, username, password)
    assert r.status_code == 401
    assert r.json() == {"error": {"code": "INVALID_CREDENTIALS", "message": "Incorrect username or password."}}


def test_deactivated_account_cannot_log_in(client, conn):
    make_user(conn, "old1", "Student", active=False)
    r = login(client, "old1")
    assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_INACTIVE"
    assert login(client, "old1", "wrongpass1").status_code == 401  # state is hidden without the password


def test_register_then_login(client):
    client.post("/api/v1/auth/register", json=STUDENT)
    assert login(client, "CS-086").status_code == 200


# ---- /me and protected routes (SR-04) --------------------------------------------------------

def test_me_returns_the_token_owner(client, conn):
    make_user(conn, "admin1", "Admin")
    token = login(client, "admin1").json()["access_token"]
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["username"] == "admin1" and r.json()["role"] == "Admin"


@pytest.mark.parametrize("header", [None, "Bearer not.a.token", "Basic dXNlcjpwYXNz"])
def test_sr04_me_without_valid_token_is_401(client, header):
    r = client.get("/api/v1/auth/me", headers={"Authorization": header} if header else {})
    assert r.status_code == 401 and r.json()["error"]["code"] in {"UNAUTHENTICATED", "INVALID_TOKEN"}


def test_token_stops_working_when_account_is_deactivated(client, conn):
    uid = make_user(conn, "CS-100", "Student")
    token = login(client, "CS-100").json()["access_token"]
    conn.execute(text("UPDATE users SET is_active = false WHERE user_id = :u"), {"u": uid})
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_TOKEN"


def test_role_change_takes_effect_without_new_login(client, conn):
    uid = make_user(conn, "CS-101", "Student")
    token = login(client, "CS-101").json()["access_token"]
    conn.execute(text("UPDATE users SET role = 'Instructor' WHERE user_id = :u"), {"u": uid})
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["role"] == "Instructor"
