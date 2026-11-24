"""Assignments API against PostgreSQL (SR-25, SR-29)."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.core.security import create_access_token

FUTURE = (datetime.now(UTC) + timedelta(days=7)).isoformat()
PAST = (datetime.now(UTC) - timedelta(days=1)).isoformat()


def _user(conn: Connection, username: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                        {"u": username, "e": f"{username}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def as_user(client, conn):
    """as_user(name, role) -> a function that calls /api/v1/assignments as that user (created on first use)."""
    made: dict[str, int] = {}

    def make(name: str, role: str = "Instructor"):
        if name not in made:
            made[name] = _user(conn, name, role)
        headers = {"Authorization": "Bearer " + create_access_token(made[name], role, settings.jwt_secret, 60)}

        def call(method: str, path: str, **kwargs):
            return getattr(client, method)("/api/v1/assignments" + path, headers=headers, **kwargs)
        call.user_id = made[name]
        return call
    return make


def test_sr25_create_strips_title_and_makes_caller_owner(as_user):
    inst = as_user("inst1")
    r = inst("post", "", json={"title": "  Lab 1  ", "description": "Loops", "due_date": FUTURE})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["title"] == "Lab 1" and body["instructor_id"] == inst.user_id
    assert datetime.fromisoformat(body["due_date"]) == datetime.fromisoformat(FUTURE)


def test_sr25_create_without_due_date(as_user):
    r = as_user("inst1")("post", "", json={"title": "Lab 1"})
    assert r.status_code == 201 and r.json()["due_date"] is None and r.json()["description"] is None


@pytest.mark.parametrize("body, code", [
    ({"title": "   "}, "VALIDATION_ERROR"),
    ({"title": "x" * 151}, "VALIDATION_ERROR"),
    ({"title": "Lab", "due_date": "2026-12-01T10:00:00"}, "VALIDATION_ERROR"),  # no time zone
    ({"title": "Lab", "due_date": PAST}, "DUE_DATE_IN_PAST"),
])
def test_sr25_create_rejects_bad_input(as_user, body, code):
    r = as_user("inst1")("post", "", json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == code


def test_title_unique_per_instructor_case_insensitive(as_user):
    inst1, inst2 = as_user("inst1"), as_user("inst2")
    assert inst1("post", "", json={"title": "Lab 1"}).status_code == 201
    r = inst1("post", "", json={"title": "LAB 1"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "TITLE_TAKEN"
    assert inst2("post", "", json={"title": "Lab 1"}).status_code == 201  # another instructor may reuse it


def test_database_enforces_unique_title_too(conn, as_user):
    inst = as_user("inst1")
    inst("post", "", json={"title": "Lab 1"})
    with pytest.raises(IntegrityError), conn.begin_nested():
        conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, 'lab 1')"),
                     {"i": inst.user_id})


def test_list_is_scoped_by_role_and_sorted_open_first(as_user):
    inst1, inst2 = as_user("inst1"), as_user("inst2")
    later = (datetime.now(UTC) + timedelta(days=30)).isoformat()
    long_ago = (datetime.now(UTC) - timedelta(days=30)).isoformat()
    inst1("post", "", json={"title": "Undated"})
    inst1("post", "", json={"title": "Later", "due_date": later})
    inst1("post", "", json={"title": "Soon", "due_date": FUTURE})
    for title, due in (("Long past", long_ago), ("Just past", PAST)):
        made = inst1("post", "", json={"title": title}).json()
        inst1("patch", f"/{made['assignment_id']}", json={"due_date": due})
    inst2("post", "", json={"title": "Other"})

    # open ones by soonest due, undated after them, then past-due ones, most recently due first
    assert [a["title"] for a in inst1("get", "").json()] == ["Soon", "Later", "Undated", "Just past", "Long past"]
    assert [a["title"] for a in inst2("get", "").json()] == ["Other"]
    everything = {"Soon", "Later", "Undated", "Just past", "Long past", "Other"}
    for role in ("Student", "Admin"):
        assert {a["title"] for a in as_user(role.lower(), role)("get", "").json()} == everything


def test_assignments_name_their_owner(as_user):
    as_user("owner1")("post", "", json={"title": "Owned"})
    (row,) = as_user("admin1", "Admin")("get", "").json()
    assert row["instructor_username"] == "owner1"


def test_sr25_edit_changes_only_sent_fields(as_user):
    inst = as_user("inst1")
    a = inst("post", "", json={"title": "Lab 1", "description": "Loops", "due_date": FUTURE}).json()
    r = inst("patch", f"/{a['assignment_id']}", json={"description": "Loops and lists"})
    assert r.status_code == 200
    assert r.json()["title"] == "Lab 1" and r.json()["description"] == "Loops and lists"
    assert r.json()["due_date"] is not None


def test_edit_can_clear_description_and_set_past_due_date(as_user):
    inst = as_user("inst1")
    a = inst("post", "", json={"title": "Lab 1", "description": "Loops"}).json()
    r = inst("patch", f"/{a['assignment_id']}", json={"description": None, "due_date": PAST})
    assert r.status_code == 200 and r.json()["description"] is None and r.json()["due_date"] is not None


@pytest.mark.parametrize("body", [{"title": None}, {"title": "  "}])
def test_edit_cannot_blank_the_title(as_user, body):
    inst = as_user("inst1")
    a = inst("post", "", json={"title": "Lab 1"}).json()
    assert inst("patch", f"/{a['assignment_id']}", json=body).status_code == 422


def test_edit_title_clash_and_same_title_kept(as_user):
    inst = as_user("inst1")
    inst("post", "", json={"title": "Lab 1"})
    a2 = inst("post", "", json={"title": "Lab 2"}).json()
    r = inst("patch", f"/{a2['assignment_id']}", json={"title": "lab 1"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "TITLE_TAKEN"
    assert inst("patch", f"/{a2['assignment_id']}", json={"title": "LAB 2"}).status_code == 200  # own title


def test_delete_empty_assignment(as_user):
    inst = as_user("inst1")
    a = inst("post", "", json={"title": "Mistake"}).json()
    r = inst("delete", f"/{a['assignment_id']}")
    assert r.status_code == 204 and r.content == b""
    assert inst("get", f"/{a['assignment_id']}").status_code == 404


def test_sr29_assignment_with_submissions_cannot_be_deleted(as_user, conn):
    inst, stu = as_user("inst1"), as_user("stu1", "Student")
    a = inst("post", "", json={"title": "Lab 1"}).json()
    conn.execute(text("INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code) "
                      "VALUES (:s, :a, 'a.py', :h, 'x = 1')"),
                 {"s": stu.user_id, "a": a["assignment_id"], "h": "b" * 64})
    r = inst("delete", f"/{a['assignment_id']}")
    assert r.status_code == 409 and r.json()["error"]["code"] == "HAS_SUBMISSIONS"
    assert inst("get", f"/{a['assignment_id']}").status_code == 200


def test_missing_assignment_is_404(as_user):
    inst = as_user("inst1")
    assert inst("get", "/999999").status_code == 404
    assert inst("patch", "/999999", json={"title": "x"}).status_code == 404
    assert inst("delete", "/999999").status_code == 404
