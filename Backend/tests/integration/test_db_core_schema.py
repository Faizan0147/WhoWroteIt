"""Core schema (migration 0001): constraints, cascades and model/migration agreement. SR-08, SR-28, SR-31."""
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, inspect, text
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.database import Base
from app.models import Assignment, FeatureVector, Function, Submission, User

from .conftest import alembic_config

FEATURES = {"identifier_avg_length": 6.5, "naming_convention_ratio": 1.0, "comment_density": 0.1,
                "docstring_present": True, "avg_line_length": 32.0, "empty_line_ratio": 0.1, "ast_depth_avg": 4.2,
                "ast_depth_max": 7, "branching_factor": 1.8, "nesting_depth_max": 2, "decision_points": 3,
                "params_per_function": 2}


def scalar(conn: Connection, sql: str, **params):
    return conn.execute(text(sql), params).scalar_one()


@pytest.fixture
def ids(conn: Connection) -> dict:
    """student, instructor, admin, an assignment, an active model, one submission with one function."""
    users = {}
    for name, role in (("CS-051", "Student"), ("inst1", "Instructor"), ("admin1", "Admin")):
        users[role] = scalar(conn, "INSERT INTO users (username, email, password_hash, role) "
                                   "VALUES (:u, :e, 'hash', :r) RETURNING user_id",
                             u=name, e=f"{name.lower()}@neduet.edu.pk", r=role)
    assignment = scalar(conn, "INSERT INTO assignments (instructor_id, title) VALUES (:i, 'A1') "
                              "RETURNING assignment_id", i=users["Instructor"])
    conn.execute(text("INSERT INTO model_versions (model_version, trained_by, accuracy, is_active) "
                      "VALUES ('rf_v1.0', :a, 0.91, true)"), {"a": users["Admin"]})
    submission = scalar(conn, "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code)"
                              " VALUES (:s, :a, 'a1.py', :h, 'def f(): pass') RETURNING submission_id",
                        s=users["Student"], a=assignment, h="a" * 64)
    function = scalar(conn, "INSERT INTO functions (submission_id, function_name, start_line, end_line, "
                            "source_snippet) VALUES (:s, 'f', 1, 5, 'def f(): pass') RETURNING function_id",
                      s=submission)
    cols = ", ".join(FEATURES)
    conn.execute(text(f"INSERT INTO feature_vectors (function_id, {cols}) "
                      f"VALUES (:f, {', '.join(':' + c for c in FEATURES)})"), {"f": function, **FEATURES})
    conn.execute(text("INSERT INTO classification_verdicts (function_id, model_version, predicted_label, "
                      "confidence_score) VALUES (:f, 'rf_v1.0', 'Human', 0.83)"), {"f": function})
    return {**users, "assignment": assignment, "submission": submission, "function": function}


def rejected(conn: Connection, sql: str, **params) -> bool:
    """True if the statement violates a constraint. Runs in a savepoint so the test can continue."""
    try:
        with conn.begin_nested():
            conn.execute(text(sql), params)
    except IntegrityError:
        return True
    return False


# ---- migration -------------------------------------------------------------------------------

def test_sr28_models_match_migration(conn: Connection):
    diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"models and migration differ: {diff}"


def test_sr28_downgrade_and_upgrade_round_trip(engine, db_url):
    cfg = alembic_config(db_url)
    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    assert {"users", "submissions", "functions", "feature_vectors"} <= set(inspect(engine).get_table_names())


def test_timestamps_are_timestamptz_and_keys_are_identity(conn: Connection):
    plain = conn.execute(text("SELECT table_name, column_name FROM information_schema.columns "
                              "WHERE table_schema = 'public' AND data_type = 'timestamp without time zone'")).all()
    assert plain == []
    not_identity = conn.execute(text(
        "SELECT table_name FROM information_schema.columns WHERE table_schema = 'public' "
        "AND column_name IN ('user_id', 'assignment_id', 'submission_id', 'function_id', "
        "'feature_vector_id', 'verdict_id') AND ordinal_position = 1 AND is_identity = 'NO'")).all()
    assert not_identity == []


# ---- users -----------------------------------------------------------------------------------

def test_sr02_username_unique_case_insensitive(conn, ids):
    assert rejected(conn, "INSERT INTO users (username, email, password_hash, role) "
                          "VALUES ('cs-051', 'other@neduet.edu.pk', 'h', 'Student')")


def test_sr02_email_unique_case_insensitive(conn, ids):
    assert rejected(conn, "INSERT INTO users (username, email, password_hash, role) "
                          "VALUES ('x1', 'CS-051@NEDUET.EDU.PK', 'h', 'Student')")


def test_sr02_malformed_email_rejected(conn):
    assert rejected(conn, "INSERT INTO users (username, email, password_hash, role) "
                          "VALUES ('x2', 'not-an-email', 'h', 'Student')")


def test_unknown_role_rejected(conn):
    with pytest.raises(DataError), conn.begin_nested():
        conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                          "VALUES ('x3', 'x3@neduet.edu.pk', 'h', 'Superuser')"))


# ---- model versions --------------------------------------------------------------------------

def test_sr26_only_one_active_model(conn, ids):
    assert rejected(conn, "INSERT INTO model_versions (model_version, is_active) VALUES ('rf_v2.0', true)")
    assert not rejected(conn, "INSERT INTO model_versions (model_version, is_active) VALUES ('rf_v0.9', false)")


# ---- submissions -----------------------------------------------------------------------------

def test_sr08_identical_reupload_rejected(conn, ids):
    assert rejected(conn, "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code) "
                          "VALUES (:s, :a, 'again.py', :h, 'x')", s=ids["Student"], a=ids["assignment"], h="a" * 64)


def test_sr08_changed_file_is_a_new_submission(conn, ids):
    assert not rejected(conn, "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, "
                              "source_code) VALUES (:s, :a, 'a1.py', :h, 'y')",
                        s=ids["Student"], a=ids["assignment"], h="b" * 64)


def test_file_hash_must_be_sha256_length(conn, ids):
    assert rejected(conn, "INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code) "
                          "VALUES (:s, :a, 'b.py', 'short', 'x')", s=ids["Student"], a=ids["assignment"])


def test_no_verdict_on_pending_submission(conn, ids):
    assert rejected(conn, "UPDATE submissions SET aggregate_verdict = 'Human' WHERE submission_id = :s",
                    s=ids["submission"])
    assert not rejected(conn, "UPDATE submissions SET status = 'Processed', aggregate_verdict = 'Human' "
                              "WHERE submission_id = :s", s=ids["submission"])


@pytest.mark.parametrize("column, value", [("aggregate_confidence", 1.2), ("plagiarism_score", 100.5),
                                           ("plagiarism_score", -1)])
def test_submission_score_ranges(conn, ids, column, value):
    assert rejected(conn, f"UPDATE submissions SET {column} = :v WHERE submission_id = :s",
                    v=value, s=ids["submission"])


# ---- functions, features, verdicts -----------------------------------------------------------

def test_end_line_before_start_line_rejected(conn, ids):
    assert rejected(conn, "INSERT INTO functions (submission_id, function_name, start_line, end_line, "
                          "source_snippet) VALUES (:s, 'bad', 10, 5, 'x')", s=ids["submission"])


def test_sr16_one_verdict_per_function(conn, ids):
    assert rejected(conn, "INSERT INTO classification_verdicts (function_id, model_version, predicted_label, "
                          "confidence_score) VALUES (:f, 'rf_v1.0', 'AI_Generated', 0.7)", f=ids["function"])


def test_sr16_confidence_above_one_rejected(conn, ids):
    assert rejected(conn, "UPDATE classification_verdicts SET confidence_score = 1.5")


def test_sr18_verdict_needs_existing_model_version(conn, ids):
    assert rejected(conn, "UPDATE classification_verdicts SET model_version = 'missing'")


def test_sr12_one_feature_vector_per_function(conn, ids):
    cols = ", ".join(FEATURES)
    assert rejected(conn, f"INSERT INTO feature_vectors (function_id, {cols}) "
                          f"VALUES (:f, {', '.join(':' + c for c in FEATURES)})", f=ids["function"], **FEATURES)


def test_feature_ratio_out_of_range_rejected(conn, ids):
    assert rejected(conn, "UPDATE feature_vectors SET comment_density = 1.5")
    assert rejected(conn, "UPDATE feature_vectors SET decision_points = -1")


# ---- referential integrity (SR-31) -----------------------------------------------------------

def test_sr31_deleting_submission_removes_functions_features_and_verdicts(conn, ids):
    conn.execute(text("DELETE FROM submissions WHERE submission_id = :s"), {"s": ids["submission"]})
    for table in ("functions", "feature_vectors", "classification_verdicts"):
        assert scalar(conn, f"SELECT count(*) FROM {table}") == 0, table


@pytest.mark.parametrize("sql, key", [
    ("DELETE FROM users WHERE user_id = :k", "Instructor"),        # owns an assignment
    ("DELETE FROM users WHERE user_id = :k", "Student"),           # has a submission
    ("DELETE FROM assignments WHERE assignment_id = :k", "assignment"),  # has submissions (SR-29)
])
def test_sr31_parents_with_dependants_cannot_be_deleted(conn, ids, sql, key):
    assert rejected(conn, sql, k=ids[key])


def test_used_model_version_cannot_be_deleted(conn, ids):
    assert rejected(conn, "DELETE FROM model_versions WHERE model_version = 'rf_v1.0'")


# ---- ORM -------------------------------------------------------------------------------------

def test_orm_round_trip_and_defaults(conn: Connection):
    with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
        inst = User(username="inst9", email="inst9@neduet.edu.pk", password_hash="h", role="Instructor")
        stud = User(username="CS-099", email="cs099@neduet.edu.pk", password_hash="h", role="Student")
        s.add_all([inst, stud])
        s.flush()
        a = Assignment(instructor_id=inst.user_id, title="Lab 3")
        s.add(a)
        s.flush()
        sub = Submission(student_id=stud.user_id, assignment_id=a.assignment_id, filename="lab3.py",
                         file_hash="c" * 64, source_code="def g(): pass")
        sub.functions.append(Function(function_name="g", start_line=1, end_line=1, source_snippet="def g(): pass",
                                      features=FeatureVector(**FEATURES)))
        s.add(sub)
        s.flush()
        s.refresh(sub)
        assert sub.status == "Pending" and sub.language == "Python" and sub.is_escalated is False
        assert sub.upload_timestamp.tzinfo is not None
        assert sub.functions[0].features.ast_depth_max == 7
        assert inst.failed_login_count == 0 and inst.is_active is True
