"""scripts/create_user.py, the way to create the first Admin (SR-05)."""
import pytest
from sqlalchemy import Connection, text
from sqlalchemy.orm import sessionmaker

from app.core.security import verify_password
from scripts import create_user as script


@pytest.fixture
def run(conn: Connection, monkeypatch: pytest.MonkeyPatch):
    """Runs the script against the test transaction."""
    monkeypatch.setattr(script, "SessionLocal",
                        sessionmaker(bind=conn, join_transaction_mode="create_savepoint"))

    def call(*args: str, password: str = "longenough1"):
        monkeypatch.setattr("sys.stdin", __import__("io").StringIO(password + "\n"))
        script.main([*args, "--password-stdin"])
    return call


def test_creates_an_admin_with_a_hashed_password(run, conn, capsys):
    run("--role", "Admin", "--username", "admin", "--email", "Admin@Example.com")
    row = conn.execute(text("SELECT role, email, password_hash FROM users WHERE username = 'admin'")).one()
    assert row.role == "Admin" and row.email == "admin@example.com"   # staff may use any domain
    assert verify_password(row.password_hash, "longenough1")
    assert "Created Admin 'admin'" in capsys.readouterr().out


def test_admin_can_log_in_afterwards(run, client):
    run("--role", "Instructor", "--username", "inst1", "--email", "inst1@neduet.edu.pk")
    r = client.post("/api/v1/auth/login", json={"username": "inst1", "password": "longenough1"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "Instructor"


@pytest.mark.parametrize("args, password, message", [
    (("--username", "admin", "--email", "a@example.com"), "short", "password"),
    (("--username", "bad name!", "--email", "a@example.com"), "longenough1", "username"),
    (("--username", "admin", "--email", "not-an-email"), "longenough1", "email"),
])
def test_rejects_invalid_input(run, args, password, message):
    with pytest.raises(SystemExit) as exc:
        run("--role", "Admin", *args, password=password)
    assert message in str(exc.value)


def test_rejects_duplicates_case_insensitively(run):
    run("--role", "Admin", "--username", "admin", "--email", "admin@example.com")
    with pytest.raises(SystemExit, match="username is already registered"):
        run("--role", "Admin", "--username", "ADMIN", "--email", "other@example.com")
    with pytest.raises(SystemExit, match="e-mail is already registered"):
        run("--role", "Admin", "--username", "admin2", "--email", "ADMIN@example.com")


def test_unknown_role_rejected(run):
    with pytest.raises(SystemExit):
        run("--role", "Superuser", "--username", "x", "--email", "x@example.com")
