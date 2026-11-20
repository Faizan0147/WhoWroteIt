"""Ownership rules (SR-04) through the real API against PostgreSQL. 403 is the wrong role and 404 is not
yours (or missing). The shared submission is still Pending, so an allowed override answers 409 NOT_PROCESSED."""
import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token

OK = 200
PENDING = 409


def _user(conn: Connection, username: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                        {"u": username, "e": f"{username}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def world(conn: Connection) -> dict:
    """Two instructors, two students, an admin; one assignment of inst1 with one submission by stu1."""
    ids = {name: _user(conn, name, role) for name, role in [
        ("inst1", "Instructor"), ("inst2", "Instructor"), ("stu1", "Student"), ("stu2", "Student"),
        ("admin", "Admin")]}
    ids["a1"] = conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, 'A1') "
                                  "RETURNING assignment_id"), {"i": ids["inst1"]}).scalar_one()
    ids["s1"] = conn.execute(text(
        "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code) "
        "VALUES (:s, :a, 'a.py', :h, 'def f(): pass') RETURNING submission_id"),
        {"s": ids["stu1"], "a": ids["a1"], "h": "a" * 64}).scalar_one()
    ids["f1"] = conn.execute(text(
        "INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet) "
        "VALUES (:s, 'f', 1, 1, 'def f(): pass') RETURNING function_id"), {"s": ids["s1"]}).scalar_one()
    return ids


@pytest.fixture
def call(client, world):
    roles = {"inst1": "Instructor", "inst2": "Instructor", "stu1": "Student", "stu2": "Student", "admin": "Admin"}

    def do(who: str, method: str, path: str, **kwargs):
        token = create_access_token(world[who], roles[who], settings.jwt_secret, 60)
        path = path.format(**world)
        return getattr(client, method)(path, headers={"Authorization": f"Bearer {token}"}, **kwargs)
    return do


OVERRIDE = {"json": {"new_verdict": "Human", "remark": "Checked in viva."}}
CASES = [
    # assignments: students may open any (to upload), instructors only their own, admins all
    ("get", "/api/v1/assignments/{a1}", {}, {"inst1": OK, "inst2": 404, "stu2": OK, "admin": OK}),
    ("patch", "/api/v1/assignments/{a1}", {"json": {"title": "New"}},
     {"inst1": OK, "inst2": 404, "admin": 403, "stu1": 403}),
    ("delete", "/api/v1/assignments/{a1}", {}, {"inst2": 404, "admin": 403, "stu1": 403}),
    ("get", "/api/v1/assignments/{a1}/submissions", {}, {"inst1": OK, "inst2": 404, "admin": OK}),
    # a submission: its student, the assignment's instructor, admins
    ("get", "/api/v1/submissions/{s1}/status", {},
     {"stu1": OK, "stu2": 404, "inst1": OK, "inst2": 404, "admin": OK}),
    ("get", "/api/v1/submissions/{s1}", {}, {"inst1": OK, "inst2": 404, "admin": OK, "stu1": 403}),
    ("get", "/api/v1/functions/{f1}", {}, {"inst1": OK, "inst2": 404, "admin": OK, "stu1": 403}),
    ("get", "/api/v1/submissions/{s1}/review-actions", {}, {"inst1": OK, "inst2": 404, "admin": OK, "stu1": 403}),
    ("post", "/api/v1/submissions/{s1}/override", OVERRIDE,
     {"inst1": PENDING, "inst2": 404, "admin": 403, "stu1": 403}),
    ("post", "/api/v1/submissions/{s1}/escalate", {"json": {"remark": "Refer to committee."}},
     {"inst1": PENDING, "inst2": 404, "admin": 403, "stu1": 403}),
]


@pytest.mark.parametrize("method, path, kwargs, expected", CASES, ids=[f"{m} {p}" for m, p, _, _ in CASES])
def test_sr04_ownership(call, method, path, kwargs, expected):
    actual = {who: call(who, method, path, **kwargs).status_code for who in expected}
    assert actual == expected


def test_sr04_not_yours_looks_exactly_like_missing(call):
    not_yours = call("inst2", "get", "/api/v1/submissions/{s1}")
    missing = call("inst2", "get", "/api/v1/submissions/999999")
    assert not_yours.status_code == missing.status_code == 404
    assert not_yours.json() == missing.json()


def test_sr04_student_cannot_upload_to_missing_assignment(call):
    r = call("stu1", "post", "/api/v1/assignments/999999/submissions",
             files={"file": ("a.py", b"def f():\n    return 1\n", "text/x-python")})
    assert r.status_code == 404


def test_sr04_role_change_applies_to_existing_token(call, conn, world):
    assert call("inst1", "patch", "/api/v1/assignments/{a1}", json={"title": "New"}).status_code == OK
    conn.execute(text("UPDATE users SET role = 'Student' WHERE user_id = :i"), {"i": world["inst1"]})
    assert call("inst1", "patch", "/api/v1/assignments/{a1}", json={"title": "New"}).status_code == 403
