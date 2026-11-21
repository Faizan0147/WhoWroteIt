"""Review queue, submission detail and function detail against PostgreSQL (SR-13, SR-20 to SR-22).
Rows are inserted directly so each case controls its verdicts and scores exactly."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token

FEATURES = {"identifier_avg_length": 4.5, "naming_convention_ratio": 1.0, "comment_density": 0.25,
            "docstring_present": True, "avg_line_length": 22.0, "empty_line_ratio": 0.0, "ast_depth_avg": 3.0,
            "ast_depth_max": 5, "branching_factor": 1.5, "nesting_depth_max": 2, "decision_points": 3,
            "params_per_function": 2}
T0 = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)


class World:
    def __init__(self, conn: Connection):
        self.conn = conn
        self.ids: dict[str, int] = {}
        conn.execute(text("INSERT INTO model_versions (model_version, is_active) VALUES ('m1', false)"))
        for name, role in [("inst1", "Instructor"), ("inst2", "Instructor"), ("admin", "Admin")]:
            self.user(name, role)
        self.ids["a1"] = conn.execute(text("INSERT INTO assignments (instructor_id, title) VALUES (:i, 'Lab 1') "
                                           "RETURNING assignment_id"), {"i": self.ids["inst1"]}).scalar_one()

    def user(self, name: str, role: str = "Student") -> int:
        if name not in self.ids:
            self.ids[name] = self.conn.execute(text(
                "INSERT INTO users (username, email, password_hash, role) VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                {"u": name, "e": f"{name}@neduet.edu.pk", "r": role}).scalar_one()
        return self.ids[name]

    def submission(self, student: str, functions=(), *, status="Processed", verdict="Human", plagiarism=0.0,
                   minutes=0, source="def f():\n    pass\n") -> int:
        """functions: (name, label, confidence, needs_review) per function."""
        pending = status == "Pending"
        sid = self.conn.execute(text(
            "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code, upload_timestamp,"
            " status, aggregate_verdict, aggregate_confidence, plagiarism_score) VALUES (:s, :a, 'lab.py', :h, :src,"
            " :t, :st, :v, :c, :p) RETURNING submission_id"),
            {"s": self.user(student), "a": self.ids["a1"], "h": f"{len(self.ids):064d}", "src": source,
             "t": T0 + timedelta(minutes=minutes), "st": status, "v": None if pending else verdict,
             "c": None if pending else 0.8, "p": None if pending else plagiarism}).scalar_one()
        self.ids[f"sub{len(self.ids)}"] = sid
        for line, (name, label, confidence, review) in enumerate(functions, start=1):
            fid = self.conn.execute(text(
                "INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet) "
                "VALUES (:s, :n, :l, :l, :src) RETURNING function_id"),
                {"s": sid, "n": name, "l": line, "src": f"def {name}(): pass"}).scalar_one()
            self.ids[f"{name}@{sid}"] = fid
            self.conn.execute(text(
                "INSERT INTO classification_verdicts (function_id, model_version, predicted_label, confidence_score,"
                " needs_review) VALUES (:f, 'm1', :l, :c, :r)"), {"f": fid, "l": label, "c": confidence, "r": review})
            cols = ", ".join(FEATURES)
            self.conn.execute(text(f"INSERT INTO feature_vectors (function_id, {cols}) VALUES (:f, "
                                   + ", ".join(f":{k}" for k in FEATURES) + ")"), {"f": fid, **FEATURES})
        return sid

    def pair(self, sub_a: int, sub_b: int, score: float, matched: list[tuple[int, int, float]]) -> None:
        a, b = sorted((sub_a, sub_b))
        sim = self.conn.execute(text(
            "INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score, is_flagged) "
            "VALUES (:a, :b, :s, :fl) RETURNING similarity_id"), {"a": a, "b": b, "s": score, "fl": score >= 70}
        ).scalar_one()
        for fa, fb, fs in matched:
            self.conn.execute(text("INSERT INTO similarity_matched_functions VALUES (:sid, :a, :b, :s)"),
                              {"sid": sim, "a": fa, "b": fb, "s": fs})


AI = ("ai", "AI_Generated", 0.9, False)
UNSURE = ("unsure", "AI_Generated", 0.5, True)
HUMAN = ("human", "Human", 0.9, False)


@pytest.fixture
def world(conn) -> World:
    return World(conn)


@pytest.fixture
def get(client, world):
    roles = {"inst1": "Instructor", "inst2": "Instructor", "admin": "Admin"}

    def call(who: str, path: str, **params):
        role = roles.get(who, "Student")
        token = create_access_token(world.user(who, role), role, settings.jwt_secret, 60)
        return client.get(path, headers={"Authorization": f"Bearer {token}"}, params=params)
    return call


@pytest.fixture
def queue(get, world):
    def call(who: str = "inst1", **params):
        r = get(who, f"/api/v1/assignments/{world.ids['a1']}/submissions", **params)
        assert r.status_code == 200, r.text
        return r.json()
    return call


def _students(page: dict) -> list[str]:
    return [item["student_username"] for item in page["items"]]


def test_sr20_queue_sorted_by_risk_with_pending_last(world, queue):
    world.submission("pending", status="Pending")
    world.submission("one_flag_high_plag", [AI, HUMAN], verdict="AI_Generated", plagiarism=90)
    world.submission("two_flags", [AI, ("ai2", "AI_Generated", 0.8, False)], verdict="AI_Generated", plagiarism=10)
    world.submission("plag95_review", [UNSURE], verdict="Needs_Review", plagiarism=95)
    world.submission("plag95_clean_old", [HUMAN], plagiarism=95, minutes=-5)
    world.submission("plag95_clean_new", [HUMAN], plagiarism=95, minutes=5)
    page = queue()
    assert _students(page) == ["two_flags", "one_flag_high_plag", "plag95_review", "plag95_clean_old",
                               "plag95_clean_new", "pending"]
    top = page["items"][0]
    assert top["flagged_function_count"] == 2 and top["needs_review_function_count"] == 0
    assert page["items"][2]["needs_review_function_count"] == 1 and page["total"] == 6


def test_sr20_latest_upload_per_student_unless_all(world, queue):
    world.submission("stu1", [AI], verdict="AI_Generated", minutes=0)
    latest = world.submission("stu1", [HUMAN], minutes=10)
    world.submission("stu2", [HUMAN])
    page = queue()
    assert page["total"] == 2
    row = next(i for i in page["items"] if i["student_username"] == "stu1")
    assert row["submission_id"] == latest and row["upload_count"] == 2
    everything = queue(all="true")
    assert everything["total"] == 3 and _students(everything).count("stu1") == 2


def test_sr20_filter_by_verdict_and_status(world, queue):
    world.submission("ai", [AI], verdict="AI_Generated")
    world.submission("human", [HUMAN])
    world.submission("pending", status="Pending")
    assert _students(queue(verdict="AI_Generated")) == ["ai"]
    assert _students(queue(status="Pending")) == ["pending"]
    assert queue(verdict="AI_Generated", status="Pending")["total"] == 0


def test_queue_pagination_keeps_total(world, queue):
    for n in range(5):
        world.submission(f"stu{n}", [HUMAN], minutes=n)
    page = queue(limit=2, offset=2)
    assert page["total"] == 5 and _students(page) == ["stu2", "stu3"]


def test_queue_access(world, get):
    path = f"/api/v1/assignments/{world.ids['a1']}/submissions"
    assert get("admin", path).status_code == 200
    assert get("inst2", path).status_code == 404
    assert get("stu1", path).status_code == 403


def test_sr21_submission_detail(world, get):
    mine = world.submission("stu1", [HUMAN, AI, UNSURE], verdict="AI_Generated", plagiarism=88,
                            source="def human(): pass\ndef ai(): pass\ndef unsure(): pass\n")
    other = world.submission("stu2", [("copy", "Human", 0.7, False)], plagiarism=88)
    world.pair(mine, other, 88.0, [(world.ids[f"ai@{mine}"], world.ids[f"copy@{other}"], 91.5)])

    body = get("inst1", f"/api/v1/submissions/{mine}").json()
    assert body["student_username"] == "stu1" and body["aggregate_verdict"] == "AI_Generated"
    assert body["is_processing"] is False and body["scoring_note"] is None
    assert body["source_code"].startswith("def human")
    assert [(f["function_name"], f["verdict"]["flagged"]) for f in body["functions"]] == \
        [("human", False), ("ai", True), ("unsure", False)]
    assert body["functions"][2]["verdict"]["needs_review"] is True
    [pair] = body["similar_submissions"]
    assert pair["other_submission_id"] == other and pair["other_student_username"] == "stu2"
    assert pair["similarity_score"] == 88.0 and pair["is_flagged"] is True
    assert pair["matched_functions"] == [{"function_id": world.ids[f"ai@{mine}"],
                                          "other_function_id": world.ids[f"copy@{other}"],
                                          "other_function_name": "copy", "function_similarity": 91.5}]

    # the other side sees the same pair from its own point of view
    theirs = get("inst1", f"/api/v1/submissions/{other}").json()["similar_submissions"][0]
    assert theirs["other_submission_id"] == mine
    assert theirs["matched_functions"][0]["function_id"] == world.ids[f"copy@{other}"]


def test_sr13_detail_explains_a_file_without_functions(world, get):
    sid = world.submission("stu1", [], status="Needs_Review", verdict="Needs_Review", source="x = 1\n")
    body = get("inst1", f"/api/v1/submissions/{sid}").json()
    assert body["functions"] == [] and "function-level scoring was not possible" in body["scoring_note"]


def test_pending_detail_shows_processing(world, get):
    sid = world.submission("stu1", status="Pending")
    body = get("admin", f"/api/v1/submissions/{sid}").json()
    assert body["is_processing"] is True and body["aggregate_verdict"] is None and body["scoring_note"] is None


def test_sr22_function_detail_with_features_verdict_and_matches(world, get):
    mine = world.submission("stu1", [AI], verdict="AI_Generated")
    other = world.submission("stu2", [("copy", "Human", 0.7, False)])
    world.pair(mine, other, 80.0, [(world.ids[f"ai@{mine}"], world.ids[f"copy@{other}"], 80.0)])
    fid = world.ids[f"ai@{mine}"]

    body = get("inst1", f"/api/v1/functions/{fid}").json()
    assert body["function_name"] == "ai" and body["source_snippet"] == "def ai(): pass"
    assert body["features"] == FEATURES
    assert body["verdict"]["predicted_label"] == "AI_Generated" and body["verdict"]["flagged"] is True
    assert body["verdict"]["model_version"] == "m1"
    assert body["matches"] == [{"function_id": fid, "other_function_id": world.ids[f"copy@{other}"],
                                "other_function_name": "copy", "function_similarity": 80.0}]
    assert get("inst2", f"/api/v1/functions/{fid}").status_code == 404
    assert get("stu1", f"/api/v1/functions/{fid}").status_code == 403
