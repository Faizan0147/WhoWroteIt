"""core tables: users, assignments, model_versions, submissions, functions, feature_vectors,
classification_verdicts (docs/design/erd.dbml)

Revision ID: 0001
Revises:
Create Date: 2026-11-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUMS = {
    "role_t": ("Student", "Instructor", "Admin"),
    "language_t": ("Python",),
    "status_t": ("Pending", "Processed", "Needs_Review", "Reviewed"),
    "verdict_t": ("Human", "AI_Generated", "Needs_Review"),
    "label_t": ("Human", "AI_Generated"),
}


def _enum(name: str) -> ENUM:
    return ENUM(*ENUMS[name], name=name, create_type=False)


def _pk(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer, sa.Identity(always=False), primary_key=True)


def _ts(name: str, nullable: bool = False, now: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable,
                     server_default=sa.func.now() if now else None)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        ENUM(*values, name=name).create(bind)

    op.create_table(
        "users",
        _pk("user_id"),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("email", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", _enum("role_t"), nullable=False),
        sa.Column("failed_login_count", sa.Integer, nullable=False, server_default=sa.text("0")),
        _ts("locked_until", nullable=True, now=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        _ts("created_at"),
        sa.CheckConstraint(r"email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'", name="ck_users_email_format"),
        sa.CheckConstraint("failed_login_count >= 0", name="ck_users_failed_login_count_non_negative"),
    )
    op.create_index("uq_users_username_lower", "users", [sa.text("lower(username)")], unique=True)
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)

    op.create_table(
        "assignments",
        _pk("assignment_id"),
        sa.Column("instructor_id", sa.Integer,
                  sa.ForeignKey("users.user_id", ondelete="RESTRICT",
                                name="fk_assignments_instructor_id_users"), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("description", sa.Text),
        _ts("due_date", nullable=True, now=False),
        sa.CheckConstraint("btrim(title) <> ''", name="ck_assignments_title_not_blank"),
    )
    op.create_index("ix_assignments_instructor_id", "assignments", ["instructor_id"])

    op.create_table(
        "model_versions",
        sa.Column("model_version", sa.String(30), primary_key=True),
        _ts("trained_at"),
        sa.Column("trained_by", sa.Integer,
                  sa.ForeignKey("users.user_id", ondelete="RESTRICT", name="fk_model_versions_trained_by_users")),
        sa.Column("accuracy", sa.Float),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.CheckConstraint("accuracy BETWEEN 0 AND 1", name="ck_model_versions_accuracy_range"),
    )
    op.create_index("uq_model_versions_one_active", "model_versions", ["is_active"], unique=True,
                    postgresql_where=sa.text("is_active"))

    op.create_table(
        "submissions",
        _pk("submission_id"),
        sa.Column("student_id", sa.Integer,
                  sa.ForeignKey("users.user_id", ondelete="RESTRICT", name="fk_submissions_student_id_users"),
                  nullable=False),
        sa.Column("assignment_id", sa.Integer,
                  sa.ForeignKey("assignments.assignment_id", ondelete="RESTRICT",
                                name="fk_submissions_assignment_id_assignments"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("source_code", sa.Text, nullable=False),
        _ts("upload_timestamp"),
        sa.Column("language", _enum("language_t"), nullable=False, server_default=sa.text("'Python'")),
        sa.Column("status", _enum("status_t"), nullable=False, server_default=sa.text("'Pending'")),
        sa.Column("aggregate_verdict", _enum("verdict_t")),
        sa.Column("aggregate_confidence", sa.Float),
        sa.Column("plagiarism_score", sa.Float),
        sa.Column("is_escalated", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("student_id", "assignment_id", "file_hash",
                            name="uq_submissions_student_id_assignment_id_file_hash"),
        sa.CheckConstraint("char_length(file_hash) = 64", name="ck_submissions_file_hash_sha256"),
        sa.CheckConstraint("aggregate_confidence BETWEEN 0 AND 1",
                           name="ck_submissions_aggregate_confidence_range"),
        sa.CheckConstraint("plagiarism_score BETWEEN 0 AND 100", name="ck_submissions_plagiarism_score_range"),
        sa.CheckConstraint("status <> 'Pending' OR aggregate_verdict IS NULL",
                           name="ck_submissions_no_verdict_while_pending"),
    )
    op.create_index("ix_submissions_assignment_id_status", "submissions", ["assignment_id", "status"])

    op.create_table(
        "functions",
        _pk("function_id"),
        sa.Column("submission_id", sa.Integer,
                  sa.ForeignKey("submissions.submission_id", ondelete="CASCADE",
                                name="fk_functions_submission_id_submissions"), nullable=False),
        sa.Column("function_name", sa.String(128), nullable=False),
        sa.Column("start_line", sa.Integer, nullable=False),
        sa.Column("end_line", sa.Integer, nullable=False),
        sa.Column("source_snippet", sa.Text, nullable=False),
        sa.CheckConstraint("start_line >= 1", name="ck_functions_start_line_positive"),
        sa.CheckConstraint("end_line >= start_line", name="ck_functions_line_range"),
    )
    op.create_index("ix_functions_submission_id", "functions", ["submission_id"])

    op.create_table(
        "feature_vectors",
        _pk("feature_vector_id"),
        sa.Column("function_id", sa.Integer,
                  sa.ForeignKey("functions.function_id", ondelete="CASCADE",
                                name="fk_feature_vectors_function_id_functions"), nullable=False),
        sa.Column("identifier_avg_length", sa.Float, nullable=False),
        sa.Column("naming_convention_ratio", sa.Float, nullable=False),
        sa.Column("comment_density", sa.Float, nullable=False),
        sa.Column("docstring_present", sa.Boolean, nullable=False),
        sa.Column("avg_line_length", sa.Float, nullable=False),
        sa.Column("empty_line_ratio", sa.Float, nullable=False),
        sa.Column("ast_depth_avg", sa.Float, nullable=False),
        sa.Column("ast_depth_max", sa.Integer, nullable=False),
        sa.Column("branching_factor", sa.Float, nullable=False),
        sa.Column("nesting_depth_max", sa.Integer, nullable=False),
        sa.Column("decision_points", sa.Integer, nullable=False),
        sa.Column("params_per_function", sa.Integer, nullable=False),
        sa.UniqueConstraint("function_id", name="uq_feature_vectors_function_id"),
        sa.CheckConstraint("naming_convention_ratio BETWEEN 0 AND 1",
                           name="ck_feature_vectors_naming_convention_ratio_range"),
        sa.CheckConstraint("comment_density BETWEEN 0 AND 1", name="ck_feature_vectors_comment_density_range"),
        sa.CheckConstraint("empty_line_ratio BETWEEN 0 AND 1", name="ck_feature_vectors_empty_line_ratio_range"),
        sa.CheckConstraint(
            "identifier_avg_length >= 0 AND avg_line_length >= 0 AND ast_depth_avg >= 0"
            " AND ast_depth_max >= 0 AND branching_factor >= 0 AND nesting_depth_max >= 0"
            " AND decision_points >= 0 AND params_per_function >= 0",
            name="ck_feature_vectors_non_negative"),
    )

    op.create_table(
        "classification_verdicts",
        _pk("verdict_id"),
        sa.Column("function_id", sa.Integer,
                  sa.ForeignKey("functions.function_id", ondelete="CASCADE",
                                name="fk_classification_verdicts_function_id_functions"), nullable=False),
        sa.Column("model_version", sa.String(30),
                  sa.ForeignKey("model_versions.model_version", ondelete="RESTRICT",
                                name="fk_classification_verdicts_model_version_model_versions"), nullable=False),
        sa.Column("predicted_label", _enum("label_t"), nullable=False),
        sa.Column("confidence_score", sa.Float, nullable=False),
        sa.Column("needs_review", sa.Boolean, nullable=False, server_default=sa.text("false")),
        _ts("classified_at"),
        sa.UniqueConstraint("function_id", name="uq_classification_verdicts_function_id"),
        sa.CheckConstraint("confidence_score BETWEEN 0 AND 1",
                           name="ck_classification_verdicts_confidence_score_range"),
    )


def downgrade() -> None:
    for table in ("classification_verdicts", "feature_vectors", "functions", "submissions",
                  "model_versions", "assignments", "users"):
        op.drop_table(table)
    bind = op.get_bind()
    for name in reversed(list(ENUMS)):
        ENUM(name=name).drop(bind)
