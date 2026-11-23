"""An instructor who stops being one hands their assignments to another instructor (SR-05)."""
import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token


def _user(conn: Connection, name: str, role: str, active: bool = True) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role, is_active) "
                             "VALUES (:u, :e, 'x', :r, :a) RETURNING user_id"),
                        {"u": name, "e": f"{name}@neduet.edu.pk", "r": role, "a": active}).scalar_one()


def _assignment(conn: Connection, owner: int, title: str) -> int:
    return conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, :t) RETURNING assignment_id"),
                        {"i": owner, "t": title}).scalar_one()


def _owner(conn: Connection, assignment_id: int) -> int:
    return conn.execute(text("SELECT instructor_id FROM assignments WHERE assignment_id = :a"),
                        {"a": assignment_id}).scalar_one()


@pytest.fixture
def world(conn: Connection) -> dict:
    ids = {"admin": _user(conn, "admin", "Admin"), "leaving": _user(conn, "leaving", "Instructor"),
           "taker": _user(conn, "taker", "Instructor"), "stu": _user(conn, "stu", "Student"),
           "gone": _user(conn, "gone", "Instructor", active=False), "empty": _user(conn, "empty", "Instructor")}
    ids["lab1"] = _assignment(conn, ids["leaving"], "Lab 1")
    ids["lab2"] = _assignment(conn, ids["leaving"], "Lab 2")
    return ids


@pytest.fixture
def admin(client, world):
    headers = {"Authorization": f"Bearer {create_access_token(world['admin'], 'Admin', settings.jwt_secret, 60)}"}

    def call(method: str, path: str, **kwargs):
        return getattr(client, method)(path.format(**world), headers=headers, **kwargs)
    return call


def test_role_change_refused_without_a_new_owner(admin, conn, world):
    r = admin("patch", "/api/v1/admin/users/{leaving}/role", json={"role": "Student"})
    assert r.status_code == 409
    assert r.json()["error"] == {"code": "OWNS_ASSIGNMENTS",
                                 "message": "leaving owns 2 assignments. Choose another instructor to take them over."}
    assert _owner(conn, world["lab1"]) == world["leaving"]


def test_role_change_moves_the_assignments(admin, conn, world):
    r = admin("patch", "/api/v1/admin/users/{leaving}/role", json={"role": "Student", "transfer_to": world["taker"]})
    assert r.status_code == 200 and r.json()["role"] == "Student"
    assert _owner(conn, world["lab1"]) == _owner(conn, world["lab2"]) == world["taker"]


def test_deactivate_moves_the_assignments(admin, conn, world):
    assert admin("post", "/api/v1/admin/users/{leaving}/deactivate").json()["error"]["code"] == "OWNS_ASSIGNMENTS"
    r = admin("post", "/api/v1/admin/users/{leaving}/deactivate", json={"transfer_to": world["taker"]})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert _owner(conn, world["lab1"]) == world["taker"]


@pytest.mark.parametrize("target", ["stu", "gone", "leaving", "admin"])
def test_new_owner_must_be_another_active_instructor(admin, conn, world, target):
    r = admin("patch", "/api/v1/admin/users/{leaving}/role", json={"role": "Student", "transfer_to": world[target]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_TRANSFER"
    assert _owner(conn, world["lab1"]) == world["leaving"]


def test_title_clash_with_the_new_owner_is_refused(admin, conn, world):
    _assignment(conn, world["taker"], "LAB 2")
    r = admin("patch", "/api/v1/admin/users/{leaving}/role", json={"role": "Student", "transfer_to": world["taker"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "TITLE_TAKEN"
    assert "Lab 2" in r.json()["error"]["message"]
    assert _owner(conn, world["lab1"]) == world["leaving"]


def test_instructor_without_assignments_needs_nothing(admin, world):
    assert admin("patch", "/api/v1/admin/users/{empty}/role", json={"role": "Student"}).status_code == 200
    assert admin("post", "/api/v1/admin/users/{taker}/deactivate").status_code == 200
