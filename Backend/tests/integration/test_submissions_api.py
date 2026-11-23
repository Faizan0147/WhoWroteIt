"""Upload, status and "my submissions" against PostgreSQL (SR-06 to SR-09, SR-27)."""
import hashlib

import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token

GOOD = b"def add(a, b):\n    return a + b\n"


def _user(conn: Connection, username: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                        {"u": username, "e": f"{username}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def world(conn: Connection) -> dict:
    ids = {n: _user(conn, n, r) for n, r in [("inst1", "Instructor"), ("stu1", "Student"), ("stu2", "Student")]}
    for title in ("Lab 1", "Lab 2"):
        ids[title] = conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, :t) "
                                       "RETURNING assignment_id"), {"i": ids["inst1"], "t": title}).scalar_one()
    return ids


@pytest.fixture
def api(client, world):
    roles = {"inst1": "Instructor", "stu1": "Student", "stu2": "Student"}

    def call(who: str, method: str, path: str, **kwargs):
        token = create_access_token(world[who], roles[who], settings.jwt_secret, 60)
        return getattr(client, method)(path, headers={"Authorization": f"Bearer {token}"}, **kwargs)

    def upload(who: str, data: bytes = GOOD, name: str = "lab1.py", assignment: str = "Lab 1"):
        return call(who, "post", f"/api/v1/assignments/{world[assignment]}/submissions",
                    files={"file": (name, data, "text/x-python")})
    call.upload = upload
    return call


def _count(conn: Connection) -> int:
    return conn.execute(text("SELECT count(*) FROM submissions")).scalar_one()


def test_sr08_sr09_accepted_upload_is_stored_as_pending(api, conn, world):
    r = api.upload("stu1", name=r"C:\Users\me\lab1.py")
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["state"] == "Processing" and body["filename"] == "lab1.py"
    assert body["assignment_id"] == world["Lab 1"] and body["upload_timestamp"]
    row = conn.execute(text("SELECT student_id, status, file_hash, source_code, aggregate_verdict "
                            "FROM submissions WHERE submission_id = :s"), {"s": body["submission_id"]}).one()
    assert row.student_id == world["stu1"] and row.status == "Pending" and row.aggregate_verdict is None
    assert row.file_hash == hashlib.sha256(GOOD).hexdigest() and row.source_code == GOOD.decode()


def test_sr08_identical_reupload_rejected(api, conn):
    assert api.upload("stu1").status_code == 202
    r = api.upload("stu1", name="renamed.py")  # same bytes under another name is still the same file
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_SUBMISSION"
    assert _count(conn) == 1


def test_sr08_what_counts_as_a_new_submission(api, conn):
    assert api.upload("stu1").status_code == 202
    assert api.upload("stu1", data=GOOD + b"# v2\n").status_code == 202      # changed file
    assert api.upload("stu1", assignment="Lab 2").status_code == 202         # other assignment
    assert api.upload("stu2").status_code == 202                             # other student
    assert _count(conn) == 4


@pytest.mark.parametrize("name, data, code", [
    ("lab1.txt", GOOD, "NOT_PYTHON_FILE"), ("lab1.py", b"", "EMPTY_FILE"),
    ("lab1.py", "x = 'é'".encode("latin-1"), "NOT_UTF8"), ("lab1.py", b"def f(:\n", "SYNTAX_ERROR"),
])
def test_sr07_rejected_file_is_never_stored(api, conn, name, data, code):
    r = api.upload("stu1", data=data, name=name)
    assert r.status_code == 400 and r.json()["error"]["code"] == code
    assert _count(conn) == 0


def test_sr27_admin_file_size_limit_applies_to_next_upload(api, conn):
    conn.execute(text("UPDATE system_config SET config_value = '1024' WHERE config_key = 'MAX_FILE_SIZE'"))
    assert api.upload("stu1", data=b"x = 1\n" + b"#" * 1100).status_code == 413
    assert api.upload("stu1", data=b"x = 1\n" + b"#" * 900).status_code == 202


def test_upload_to_missing_assignment_is_404(api, client, world):
    token = create_access_token(world["stu1"], "Student", settings.jwt_secret, 60)
    r = client.post("/api/v1/assignments/999999/submissions", headers={"Authorization": f"Bearer {token}"},
                    files={"file": ("a.py", GOOD, "text/x-python")})
    assert r.status_code == 404


def test_status_hides_the_result_from_students_only(api, conn):
    sid = api.upload("stu1").json()["submission_id"]
    student = api("stu1", "get", f"/api/v1/submissions/{sid}/status").json()
    assert student == {"submission_id": sid, "state": "Processing", "status": None,
                       "message": "Analysis is in progress.", "instructor_feedback": None}
    assert api("inst1", "get", f"/api/v1/submissions/{sid}/status").json()["status"] == "Pending"

    conn.execute(text("UPDATE submissions SET status = 'Processed', aggregate_verdict = 'AI_Generated' "
                      "WHERE submission_id = :s"), {"s": sid})
    done = api("stu1", "get", f"/api/v1/submissions/{sid}/status")
    assert done.json()["state"] == "Complete" and done.json()["status"] is None
    assert "AI" not in done.text


def test_my_submissions_lists_own_uploads_newest_first(api, world):
    first = api.upload("stu1").json()["submission_id"]
    second = api.upload("stu1", data=GOOD + b"# v2\n", assignment="Lab 2").json()["submission_id"]
    api.upload("stu2")
    rows = api("stu1", "get", "/api/v1/me/submissions").json()
    assert [r["submission_id"] for r in rows] == [second, first]
    assert rows[0]["assignment_title"] == "Lab 2" and rows[0]["state"] == "Processing"
    assert set(rows[0]) == {"submission_id", "assignment_id", "assignment_title", "filename",
                            "upload_timestamp", "state", "instructor_feedback"}
    assert rows[0]["instructor_feedback"] is None
