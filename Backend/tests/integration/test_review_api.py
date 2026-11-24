"""Override, escalate and the audit trail against PostgreSQL (SR-23, SR-24, NFR-18)."""
import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token


def _user(conn: Connection, name: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) VALUES (:u, :e, 'x', :r) "
                             "RETURNING user_id"), {"u": name, "e": f"{name}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def world(conn: Connection) -> dict:
    ids = {n: _user(conn, n, r) for n, r in [("inst1", "Instructor"), ("inst2", "Instructor"), ("stu1", "Student"),
                                             ("admin", "Admin")]}
    ids["a1"] = conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, 'Lab 1') "
                                  "RETURNING assignment_id"), {"i": ids["inst1"]}).scalar_one()
    for name, status, verdict in [("done", "Processed", "AI_Generated"), ("pending", "Pending", None)]:
        ids[name] = conn.execute(text(
            "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code, status,"
            " aggregate_verdict) VALUES (:s, :a, 'lab.py', :h, 'x = 1', :st, :v) RETURNING submission_id"),
            {"s": ids["stu1"], "a": ids["a1"], "h": name[0] * 64, "st": status, "v": verdict}).scalar_one()
    return ids


@pytest.fixture
def api(client, world):
    roles = {"inst1": "Instructor", "inst2": "Instructor", "stu1": "Student", "admin": "Admin"}

    def call(who: str, method: str, path: str, **kwargs):
        token = create_access_token(world[who], roles[who], settings.jwt_secret, 60)
        return getattr(client, method)(path.format(**world), headers={"Authorization": f"Bearer {token}"}, **kwargs)
    return call


def _submission(conn: Connection, sid: int):
    return conn.execute(text("SELECT status, aggregate_verdict, is_escalated FROM submissions "
                             "WHERE submission_id = :s"), {"s": sid}).one()


def override(api, verdict="Human", remark="Explained every line in the viva.", who="inst1", sub="done"):
    return api(who, "post", f"/api/v1/submissions/{{{sub}}}/override", json={"new_verdict": verdict, "remark": remark})


def escalate(api, remark="Refer to the academic integrity committee.", who="inst1", sub="done"):
    return api(who, "post", f"/api/v1/submissions/{{{sub}}}/escalate", json={"remark": remark})


def test_sr23_override_records_original_and_marks_reviewed(api, conn, world):
    r = override(api, remark="  Explained every line in the viva.  ")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["action_type"] == "Override" and body["instructor_id"] == world["inst1"]
    assert body["original_verdict"] == "AI_Generated" and body["new_verdict"] == "Human"
    assert body["remark"] == "Explained every line in the viva." and body["created_at"]
    assert tuple(_submission(conn, world["done"])) == ("Reviewed", "Human", False)


def test_sr23_re_override_keeps_the_system_verdict(api, conn, world):
    override(api, "Human")
    second = override(api, "AI_Generated", "Changed my mind after the viva.").json()
    assert second["original_verdict"] == "AI_Generated"   # not the first override's "Human"
    assert _submission(conn, world["done"]).aggregate_verdict == "AI_Generated"


def test_confirming_the_system_verdict_is_allowed(api, conn, world):
    body = override(api, "AI_Generated", "Agree with the analysis.").json()
    assert body["original_verdict"] == body["new_verdict"] == "AI_Generated"
    assert _submission(conn, world["done"]).status == "Reviewed"


@pytest.mark.parametrize("body", [{"new_verdict": "Human"}, {"new_verdict": "Human", "remark": "   "},
                                  {"new_verdict": "Guilty", "remark": "x"}, {"remark": "no verdict"},
                                  {"new_verdict": "Needs_Review", "remark": "Not sure yet"}])
def test_sr23_override_needs_a_remark_and_a_valid_verdict(api, conn, world, body):
    r = api("inst1", "post", "/api/v1/submissions/{done}/override", json=body)
    assert r.status_code == 422
    assert tuple(_submission(conn, world["done"])) == ("Processed", "AI_Generated", False)


def test_sr24_escalate_sets_flag_and_keeps_verdict(api, conn, world):
    r = escalate(api)
    assert r.status_code == 201
    body = r.json()
    assert body["action_type"] == "Escalate" and body["new_verdict"] is None
    assert body["original_verdict"] == "AI_Generated"
    assert tuple(_submission(conn, world["done"])) == ("Processed", "AI_Generated", True)


def test_sr24_repeated_escalation_adds_a_record(api, world):
    escalate(api, "First referral.")
    assert escalate(api, "Follow-up: student contacted.").status_code == 201
    trail = api("inst1", "get", "/api/v1/submissions/{done}/review-actions").json()
    assert [a["remark"] for a in trail] == ["First referral.", "Follow-up: student contacted."]


def test_escalation_after_override_reports_the_system_verdict(api, world):
    override(api, "Human")
    assert escalate(api).json()["original_verdict"] == "AI_Generated"


def test_nfr18_audit_trail_oldest_first_for_owner_and_admin(api, world):
    override(api, "Human", "One.")
    escalate(api, "Two.")
    override(api, "AI_Generated", "Three.")
    for who in ("inst1", "admin"):
        trail = api(who, "get", "/api/v1/submissions/{done}/review-actions").json()
        assert [(a["action_type"], a["remark"]) for a in trail] == \
            [("Override", "One."), ("Escalate", "Two."), ("Override", "Three.")]
    assert api("inst1", "get", "/api/v1/submissions/{pending}/review-actions").json() == []


@pytest.mark.parametrize("action", [override, escalate])
def test_pending_submission_cannot_be_reviewed(api, conn, world, action):
    r = action(api, sub="pending")
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_PROCESSED"
    assert conn.execute(text("SELECT count(*) FROM review_actions")).scalar_one() == 0


@pytest.mark.parametrize("who, code", [("inst2", 404), ("admin", 403), ("stu1", 403)])
def test_only_the_owner_instructor_can_act(api, conn, who, code, world):
    assert override(api, who=who).status_code == code
    assert escalate(api, who=who).status_code == code
    assert tuple(_submission(conn, world["done"])) == ("Processed", "AI_Generated", False)


def test_override_shows_in_queue_and_detail(api, world):
    override(api, "Human")
    path = "/api/v1/assignments/{a1}/submissions"
    queue = api("inst1", "get", path, params={"status": "Reviewed", "all": "true"}).json()
    assert [i["submission_id"] for i in queue["items"]] == [world["done"]]
    # by default only the student's latest upload (here the Pending one) is listed
    assert api("inst1", "get", path, params={"status": "Reviewed"}).json()["total"] == 0
    detail = api("inst1", "get", "/api/v1/submissions/{done}").json()
    assert detail["status"] == "Reviewed" and detail["aggregate_verdict"] == "Human"


def test_student_status_unchanged_by_review(api, world):
    override(api, "Human")
    escalate(api)
    body = api("stu1", "get", "/api/v1/submissions/{done}/status").json()
    assert body["state"] == "Complete" and body["status"] is None


def accept(api, body=None, who="inst1", sub="done"):
    return api(who, "post", f"/api/v1/submissions/{{{sub}}}/accept", json=body or {})


def test_accept_keeps_the_system_verdict_and_marks_reviewed(api, conn, world):
    r = accept(api)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["action_type"] == "Accept" and body["remark"] is None
    assert body["original_verdict"] == body["new_verdict"] == "AI_Generated"
    assert tuple(_submission(conn, world["done"])) == ("Reviewed", "AI_Generated", False)


def test_accept_remark_is_optional_and_blank_means_none(api):
    assert accept(api, {"remark": "  Matches what I saw in the lab.  "}).json()["remark"] == \
        "Matches what I saw in the lab."
    override(api)
    assert accept(api, {"remark": "   "}).json()["remark"] is None


def test_accepting_twice_in_a_row_is_refused(api, conn, world):
    assert accept(api).status_code == 201
    r = accept(api)
    assert r.status_code == 409 and r.json()["error"]["code"] == "ALREADY_ACCEPTED"
    count = conn.execute(text("SELECT count(*) FROM review_actions WHERE submission_id = :s"),
                         {"s": world["done"]}).scalar_one()
    assert count == 1
    override(api)
    assert accept(api).status_code == 201  # after an override, accepting again is a real change


def test_accept_after_override_restores_the_system_verdict(api, conn, world):
    override(api, verdict="Human")
    assert accept(api).json()["new_verdict"] == "AI_Generated"
    assert _submission(conn, world["done"]).aggregate_verdict == "AI_Generated"


def test_accept_refused_when_the_system_could_not_decide(api, conn, world):
    conn.execute(text("UPDATE submissions SET status = 'Needs_Review', aggregate_verdict = 'Needs_Review' "
                      "WHERE submission_id = :s"), {"s": world["done"]})
    r = accept(api)
    assert r.status_code == 409 and r.json()["error"]["code"] == "VERDICT_UNDECIDED"
    assert _submission(conn, world["done"]).status == "Needs_Review"


@pytest.mark.parametrize("who, sub, code", [("inst2", "done", 404), ("admin", "done", 403), ("stu1", "done", 403),
                                            ("inst1", "pending", 409)])
def test_accept_rules_match_the_other_actions(api, who, sub, code):
    assert accept(api, who=who, sub=sub).status_code == code


def test_student_sees_an_accepted_review(api, world):
    accept(api)
    feedback = api("stu1", "get", "/api/v1/submissions/{done}/status").json()["instructor_feedback"]
    assert feedback["action_type"] == "Accept" and feedback["verdict"] == "AI_Generated"
    assert feedback["remark"] is None
