"""Migration 0002: similarity, review actions, system config and training data. SR-15, SR-23, SR-24,
SR-27, SR-31, NFR-18."""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DataError, IntegrityError

from app.models.system_config import CONFIG_RANGES, value_in_range_sql

MIGRATION = Path(__file__).resolve().parents[2] / "alembic" / "versions" / "0002_review_config_tables.py"


def scalar(conn: Connection, sql: str, **params):
    return conn.execute(text(sql), params).scalar_one()


def rejected(conn: Connection, sql: str, **params) -> bool:
    try:
        with conn.begin_nested():
            conn.execute(text(sql), params)
    except (IntegrityError, DataError):
        return True
    return False


@pytest.fixture
def ids(conn: Connection) -> dict:
    """Two students' submissions to one assignment, one function each, one flagged pair, one override."""
    def user(name, role):
        return scalar(conn, "INSERT INTO users (username, email, password_hash, role) VALUES (:u, :e, 'h', :r) "
                            "RETURNING user_id", u=name, e=f"{name.lower()}@neduet.edu.pk", r=role)

    inst, s1, s2 = user("inst1", "Instructor"), user("CS-051", "Student"), user("CS-056", "Student")
    a = scalar(conn, "INSERT INTO assignments (instructor_id, title) VALUES (:i, 'A1') RETURNING assignment_id",
               i=inst)
    subs, funcs = [], []
    for student, h in ((s1, "a"), (s2, "b")):
        sid = scalar(conn, "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code) "
                           "VALUES (:s, :a, 'a1.py', :h, 'def f(): pass') RETURNING submission_id",
                     s=student, a=a, h=h * 64)
        subs.append(sid)
        funcs.append(scalar(conn, "INSERT INTO functions (submission_id, function_name, start_line, end_line, "
                                  "source_snippet) VALUES (:s, 'f', 1, 3, 'def f(): pass') RETURNING function_id",
                            s=sid))
    sim = scalar(conn, "INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score, "
                       "is_flagged) VALUES (:a, :b, 82.5, true) RETURNING similarity_id", a=subs[0], b=subs[1])
    conn.execute(text("INSERT INTO similarity_matched_functions VALUES (:s, :fa, :fb, 88.0)"),
                 {"s": sim, "fa": funcs[0], "fb": funcs[1]})
    conn.execute(text("INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, "
                      "new_verdict, remark) VALUES (:s, :i, 'Override', 'Human', 'AI_Generated', 'Looks generated')"),
                 {"s": subs[0], "i": inst})
    return {"inst": inst, "subs": subs, "funcs": funcs, "sim": sim}


# ---- system_config (SR-27) -------------------------------------------------------------------

def test_sr27_seed_rows_hold_srs_defaults(conn):
    rows = dict(conn.execute(text("SELECT config_key, config_value FROM system_config")).all())
    assert rows == {k: default for k, (default, _, _) in CONFIG_RANGES.items()}


@pytest.mark.parametrize("key, value", [
    ("CONFIDENCE_THRESHOLD", "0.49"), ("CONFIDENCE_THRESHOLD", "0.96"), ("CONFIDENCE_THRESHOLD", "abc"),
    ("CONFIDENCE_THRESHOLD", "-0.7"), ("PLAGIARISM_ALERT_THRESHOLD", "49"), ("PLAGIARISM_ALERT_THRESHOLD", "101"),
    ("MAX_FILE_SIZE", "1023"), ("MAX_FILE_SIZE", "5242881"), ("MAX_FILE_SIZE", ""),
])
def test_sr27_out_of_range_values_rejected(conn, key, value):
    assert rejected(conn, "UPDATE system_config SET config_value = :v WHERE config_key = :k", v=value, k=key)


@pytest.mark.parametrize("key, value", [
    ("CONFIDENCE_THRESHOLD", "0.50"), ("CONFIDENCE_THRESHOLD", "0.95"), ("PLAGIARISM_ALERT_THRESHOLD", "50"),
    ("PLAGIARISM_ALERT_THRESHOLD", "100"), ("MAX_FILE_SIZE", "1024"), ("MAX_FILE_SIZE", "1048576"),
])
def test_sr27_boundary_values_accepted(conn, key, value):
    assert not rejected(conn, "UPDATE system_config SET config_value = :v WHERE config_key = :k", v=value, k=key)


def test_sr27_unknown_key_rejected(conn):
    assert rejected(conn, "INSERT INTO system_config (config_key, config_value) VALUES ('TYPO_KEY', '1')")


def test_model_and_migration_use_the_same_range_rule():
    spec = importlib.util.spec_from_file_location("migration_0002", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.CONFIG_VALUE_CHECK == value_in_range_sql()
    assert {r["config_key"]: r["config_value"] for r in module.SEED_CONFIG} == \
        {k: default for k, (default, _, _) in CONFIG_RANGES.items()}


# ---- similarity (SR-14, SR-15) ---------------------------------------------------------------

def test_sr15_pair_stored_smaller_id_first(conn, ids):
    a, b = ids["subs"]
    assert rejected(conn, "INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score) "
                          "VALUES (:b, :a, 10)", a=a, b=b)


def test_sr15_pair_stored_once(conn, ids):
    a, b = ids["subs"]
    assert rejected(conn, "INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score) "
                          "VALUES (:a, :b, 10)", a=a, b=b)


@pytest.mark.parametrize("sql", [
    "UPDATE similarity_results SET similarity_score = 100.1",
    "UPDATE similarity_matched_functions SET function_similarity = -1",
])
def test_sr15_scores_within_0_and_100(conn, ids, sql):
    assert rejected(conn, sql)


def test_sr31_deleting_a_function_removes_its_matches(conn, ids):
    conn.execute(text("DELETE FROM functions WHERE function_id = :f"), {"f": ids["funcs"][1]})
    assert scalar(conn, "SELECT count(*) FROM similarity_matched_functions") == 0
    assert scalar(conn, "SELECT count(*) FROM similarity_results") == 1  # the pair score is kept


def test_sr31_deleting_either_submission_removes_the_pair(conn, ids):
    conn.execute(text("DELETE FROM submissions WHERE submission_id = :s"), {"s": ids["subs"][1]})
    assert scalar(conn, "SELECT count(*) FROM similarity_results") == 0
    assert scalar(conn, "SELECT count(*) FROM similarity_matched_functions") == 0


# ---- review actions (SR-23, SR-24, NFR-18) ---------------------------------------------------

def _review(action, new_verdict, remark="ok"):
    return ("INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, new_verdict, "
            f"remark) VALUES (:s, :i, '{action}', 'Human', {new_verdict}, '{remark}')")


def test_sr23_override_requires_new_verdict(conn, ids):
    assert rejected(conn, _review("Override", "NULL"), s=ids["subs"][0], i=ids["inst"])


def test_sr24_escalate_must_not_carry_a_verdict(conn, ids):
    assert rejected(conn, _review("Escalate", "'AI_Generated'"), s=ids["subs"][0], i=ids["inst"])
    assert not rejected(conn, _review("Escalate", "NULL", "Please check"), s=ids["subs"][0], i=ids["inst"])


def test_only_accept_may_omit_the_remark(conn, ids):
    no_remark = ("INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, "
                 "new_verdict) VALUES (:s, :i, :a, 'Human', :v)")
    for action, verdict in [("Override", "Human"), ("Escalate", None)]:
        assert rejected(conn, no_remark, s=ids["subs"][0], i=ids["inst"], a=action, v=verdict)
    assert not rejected(conn, no_remark, s=ids["subs"][0], i=ids["inst"], a="Accept", v="Human")
    assert rejected(conn, no_remark, s=ids["subs"][0], i=ids["inst"], a="Accept", v=None)  # needs a verdict


def test_sr23_blank_remark_rejected(conn, ids):
    assert rejected(conn, _review("Override", "'Human'", "   "), s=ids["subs"][0], i=ids["inst"])


def test_nfr18_reviewer_with_audit_records_cannot_be_deleted(conn, ids):
    # a second instructor who owns no assignments, so only the audit record links them
    reviewer = scalar(conn, "INSERT INTO users (username, email, password_hash, role) "
                            "VALUES ('inst2', 'inst2@neduet.edu.pk', 'h', 'Instructor') RETURNING user_id")
    conn.execute(text(_review("Escalate", "NULL", "Second opinion")), {"s": ids["subs"][1], "i": reviewer})
    assert rejected(conn, "DELETE FROM users WHERE user_id = :i", i=reviewer)


def test_sr31_deleting_submission_removes_its_review_actions(conn, ids):
    conn.execute(text("DELETE FROM submissions WHERE submission_id = :s"), {"s": ids["subs"][0]})
    assert scalar(conn, "SELECT count(*) FROM review_actions") == 0


# ---- training data ---------------------------------------------------------------------------

def test_training_data_is_standalone(conn):
    fks = scalar(conn, "SELECT count(*) FROM information_schema.table_constraints "
                       "WHERE table_name = 'training_data_records' AND constraint_type = 'FOREIGN KEY'")
    assert fks == 0


def test_training_data_rejects_blank_snippet_and_unknown_split(conn):
    sql = ("INSERT INTO training_data_records (source_dataset, code_snippet, label, split) "
           "VALUES ('DROID', :c, 'Human', :s)")
    assert rejected(conn, sql, c="  ", s="Train")
    assert rejected(conn, sql, c="def f(): pass", s="Holdout")
    assert not rejected(conn, sql, c="def f(): pass", s="Domain_Shift_Test")
