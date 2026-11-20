"""The whole analysis pipeline against PostgreSQL (SR-10 to SR-19), with a fake classifier so the tests do
not load the real model. Markers in the code decide the fake verdict:
    # ai      -> AI, probability 0.95 (flagged)
    # unsure  -> AI, probability 0.45 (below the 0.60 confidence threshold: Needs_Review)
    otherwise -> Human, probability 0.10 (confidence 0.90)
"""
import pytest
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from app.analysis import jobs, pipeline
from app.analysis.classifier import Prediction, to_prediction
from app.config import settings
from app.core.security import create_access_token


class FakeClassifier:
    version = "fake_v1"
    accuracy = None

    def predict(self, code: str) -> Prediction:
        if "# ai" in code:
            return to_prediction(0.95, 0.33)
        if "# unsure" in code:
            return to_prediction(0.45, 0.33)
        return to_prediction(0.10, 0.33)


HUMAN_FILE = b"def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n"
AI_FILE = b"def add(a, b):\n    return a + b\n\n\ndef helper(x):  # ai\n    return x * 2\n"
UNSURE_FILE = b"def add(a, b):\n    return a + b\n\n\ndef helper(x):  # unsure\n    return x * 2\n"
NO_FUNCTIONS = b"x = 1\nprint(x)\n"
SHARED = (b"def grade(scores):\n    total = 0\n    for s in scores:\n        if s > 50:\n            total += s\n"
          b"    return total\n")


RUN_ANALYSIS = jobs.run_analysis
SCHEDULED: list[int] = []


@pytest.fixture
def analysis(conn: Connection, client, monkeypatch: pytest.MonkeyPatch):
    """Runs the real background analysis inside the test transaction, with the fake classifier.

    The route's scheduled job is recorded and run once the request has finished. (Run inside the request,
    it would share the test's single connection with the still-open request session, whose teardown would
    roll the analysis back. In the app they use separate connections.)"""
    monkeypatch.setattr(jobs, "session_factory",
                        lambda: Session(bind=conn, join_transaction_mode="create_savepoint"))
    monkeypatch.setattr(jobs, "classifier_factory", FakeClassifier)
    SCHEDULED.clear()
    monkeypatch.setattr(jobs, "run_analysis", SCHEDULED.append)
    return conn


def _run_scheduled() -> None:
    while SCHEDULED:
        RUN_ANALYSIS(SCHEDULED.pop(0))


def _user(conn: Connection, username: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                        {"u": username, "e": f"{username}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def world(conn: Connection) -> dict:
    ids = {n: _user(conn, n, r) for n, r in [("inst1", "Instructor"), ("stu1", "Student"), ("stu2", "Student")]}
    ids["a1"] = conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, 'Lab 1') "
                                  "RETURNING assignment_id"), {"i": ids["inst1"]}).scalar_one()
    return ids


@pytest.fixture
def upload(client, world):
    def do(data: bytes, who: str = "stu1") -> int:
        token = create_access_token(world[who], "Student", settings.jwt_secret, 60)
        r = client.post(f"/api/v1/assignments/{world['a1']}/submissions",
                        headers={"Authorization": f"Bearer {token}"}, files={"file": ("lab.py", data, "text/x-python")})
        assert r.status_code == 202, r.text
        sid = r.json()["submission_id"]
        assert sid in SCHEDULED  # the route scheduled the analysis
        _run_scheduled()
        return sid
    return do


def _submission(conn: Connection, sid: int):
    return conn.execute(text("SELECT status, aggregate_verdict, aggregate_confidence, plagiarism_score "
                             "FROM submissions WHERE submission_id = :s"), {"s": sid}).one()


def test_sr11_sr12_sr16_sr18_functions_features_and_verdicts_are_stored(analysis, upload):
    sid = upload(HUMAN_FILE)
    rows = analysis.execute(text(
        "SELECT f.function_name, f.start_line, f.end_line, v.predicted_label, v.confidence_score, v.needs_review,"
        " v.model_version, fv.params_per_function FROM functions f JOIN classification_verdicts v USING (function_id)"
        " JOIN feature_vectors fv USING (function_id) WHERE f.submission_id = :s ORDER BY f.start_line"),
        {"s": sid}).all()
    assert [(r.function_name, r.start_line, r.end_line) for r in rows] == [("add", 1, 2), ("sub", 5, 6)]
    assert all(r.predicted_label == "Human" and r.confidence_score == 0.9 and not r.needs_review for r in rows)
    assert {r.model_version for r in rows} == {"fake_v1"} and rows[0].params_per_function == 2
    assert analysis.execute(text("SELECT is_active FROM model_versions WHERE model_version = 'fake_v1'")).scalar_one()


@pytest.mark.parametrize("data, status, verdict", [
    (HUMAN_FILE, "Processed", "Human"),
    (AI_FILE, "Processed", "AI_Generated"),
    (UNSURE_FILE, "Needs_Review", "Needs_Review"),
    (NO_FUNCTIONS, "Needs_Review", "Needs_Review"),   # SR-13
])
def test_sr19_file_verdict_and_status(analysis, upload, data, status, verdict):
    row = _submission(analysis, upload(data))
    assert (row.status, row.aggregate_verdict) == (status, verdict)


def test_sr13_file_without_functions_has_no_confidence(analysis, upload):
    row = _submission(analysis, upload(NO_FUNCTIONS))
    assert row.aggregate_confidence is None and row.plagiarism_score == 0


def test_sr17_admin_confidence_threshold_applies_to_next_analysis(analysis, upload):
    analysis.execute(text("UPDATE system_config SET config_value = '0.95' WHERE config_key = 'CONFIDENCE_THRESHOLD'"))
    row = _submission(analysis, upload(HUMAN_FILE))   # 0.90 is now below the threshold
    assert row.aggregate_verdict == "Needs_Review"


def test_sr14_sr15_copied_code_is_flagged_for_both_submissions(analysis, upload):
    first = upload(SHARED, "stu1")
    second = upload(SHARED.replace(b"total", b"acc").replace(b"scores", b"marks"), "stu2")  # renamed only
    pair = analysis.execute(text("SELECT submission_id_a, submission_id_b, similarity_score, is_flagged "
                                 "FROM similarity_results")).one()
    assert (pair.submission_id_a, pair.submission_id_b) == (first, second) and pair.is_flagged
    assert pair.similarity_score >= 70
    matched = analysis.execute(text("SELECT count(*) FROM similarity_matched_functions")).scalar_one()
    assert matched == 1
    assert _submission(analysis, first).plagiarism_score == _submission(analysis, second).plagiarism_score \
        == pair.similarity_score


def test_sr15_different_code_is_not_stored_but_scored(analysis, upload):
    upload(SHARED, "stu1")
    second = upload(HUMAN_FILE, "stu2")
    assert analysis.execute(text("SELECT count(*) FROM similarity_results")).scalar_one() == 0
    assert _submission(analysis, second).plagiarism_score < 70


def test_a_students_own_uploads_are_not_compared(analysis, upload):
    upload(SHARED, "stu1")
    second = upload(SHARED + b"# v2\n", "stu1")
    assert analysis.execute(text("SELECT count(*) FROM similarity_results")).scalar_one() == 0
    assert _submission(analysis, second).plagiarism_score == 0


def test_student_still_sees_only_state_after_analysis(analysis, upload, client, world):
    sid = upload(AI_FILE)
    token = create_access_token(world["stu1"], "Student", settings.jwt_secret, 60)
    body = client.get(f"/api/v1/submissions/{sid}/status", headers={"Authorization": f"Bearer {token}"}).json()
    assert body["state"] == "Complete" and body["status"] is None and "AI" not in str(body)


def test_crashed_analysis_is_left_for_review_not_pending(analysis, upload, monkeypatch):
    class Broken(FakeClassifier):
        def predict(self, code):
            raise RuntimeError("model file missing")
    monkeypatch.setattr(jobs, "classifier_factory", Broken)
    row = _submission(analysis, upload(HUMAN_FILE))
    assert (row.status, row.aggregate_verdict) == ("Needs_Review", "Needs_Review")
    assert analysis.execute(text("SELECT count(*) FROM functions")).scalar_one() == 0  # nothing half-written


def test_resume_pending_finishes_interrupted_analyses(analysis, client, world):
    token = create_access_token(world["stu1"], "Student", settings.jwt_secret, 60)
    sid = client.post(f"/api/v1/assignments/{world['a1']}/submissions", headers={"Authorization": f"Bearer {token}"},
                      files={"file": ("lab.py", HUMAN_FILE, "text/x-python")}).json()["submission_id"]
    SCHEDULED.clear()   # the server "crashed" before the scheduled analysis ran
    assert _submission(analysis, sid).status == "Pending"
    jobs.run_analysis = RUN_ANALYSIS  # restored by monkeypatch after the test
    assert jobs.resume_pending() == 1
    assert _submission(analysis, sid).status == "Processed"


def test_already_analysed_submission_is_not_analysed_twice(analysis, upload):
    sid = upload(HUMAN_FILE)
    with Session(bind=analysis, join_transaction_mode="create_savepoint") as db:
        assert pipeline.analyze(db, sid, FakeClassifier()) is False
    assert analysis.execute(text("SELECT count(*) FROM functions")).scalar_one() == 2


def test_pipeline_results_are_readable_through_the_detail_endpoint(analysis, upload, client, world):
    first = upload(SHARED, "stu1")
    second = upload(SHARED.replace(b"total", b"acc"), "stu2")
    token = create_access_token(world["inst1"], "Instructor", settings.jwt_secret, 60)
    body = client.get(f"/api/v1/submissions/{second}", headers={"Authorization": f"Bearer {token}"}).json()
    assert [f["function_name"] for f in body["functions"]] == ["grade"]
    assert body["functions"][0]["verdict"]["model_version"] == "fake_v1"
    [pair] = body["similar_submissions"]
    assert pair["other_submission_id"] == first and pair["is_flagged"]
    assert pair["matched_functions"][0]["function_id"] == body["functions"][0]["function_id"]
    queue = client.get(f"/api/v1/assignments/{world['a1']}/submissions",
                       headers={"Authorization": f"Bearer {token}"}).json()
    assert queue["total"] == 2 and all(item["plagiarism_score"] >= 70 for item in queue["items"])
