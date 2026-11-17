"""remaining tables: similarity_results, similarity_matched_functions, review_actions, system_config
(with seed rows), training_data_records (docs/design/erd.dbml)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_ENUMS = {
    "action_t": ("Override", "Escalate"),
    "dataset_t": ("Whodunit", "DROID", "Other"),
    "split_t": ("Train", "Validation", "Test", "Domain_Shift_Test"),
}

# Written out in full: a migration must not change when app code changes later
CONFIG_KEY_CHECK = "config_key IN ('CONFIDENCE_THRESHOLD', 'PLAGIARISM_ALERT_THRESHOLD', 'MAX_FILE_SIZE')"
CONFIG_VALUE_CHECK = (
    r"CASE WHEN config_value !~ '^[0-9]+(\.[0-9]+)?$' THEN false ELSE CASE config_key"
    " WHEN 'CONFIDENCE_THRESHOLD' THEN config_value::numeric BETWEEN 0.5 AND 0.95"
    " WHEN 'PLAGIARISM_ALERT_THRESHOLD' THEN config_value::numeric BETWEEN 50 AND 100"
    " WHEN 'MAX_FILE_SIZE' THEN config_value::numeric BETWEEN 1024 AND 5242880"
    " ELSE false END END"
)
SEED_CONFIG = [
    {"config_key": "CONFIDENCE_THRESHOLD", "config_value": "0.60"},
    {"config_key": "PLAGIARISM_ALERT_THRESHOLD", "config_value": "70"},
    {"config_key": "MAX_FILE_SIZE", "config_value": "5242880"},
]


def _enum(name: str, values: tuple[str, ...] | None = None) -> ENUM:
    return ENUM(*(values or NEW_ENUMS[name]), name=name, create_type=False)


def _pk(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer, sa.Identity(always=False), primary_key=True)


def _fk(column: str, target: str, ondelete: str, name: str, **kw) -> sa.Column:
    return sa.Column(column, sa.Integer, sa.ForeignKey(target, ondelete=ondelete, name=name), **kw)


VERDICT = ("Human", "AI_Generated", "Needs_Review")
LABEL = ("Human", "AI_Generated")
LANGUAGE = ("Python",)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in NEW_ENUMS.items():
        ENUM(*values, name=name).create(bind)

    op.create_table(
        "similarity_results",
        _pk("similarity_id"),
        _fk("submission_id_a", "submissions.submission_id", "CASCADE",
            "fk_similarity_results_submission_id_a_submissions", nullable=False),
        _fk("submission_id_b", "submissions.submission_id", "CASCADE",
            "fk_similarity_results_submission_id_b_submissions", nullable=False),
        sa.Column("similarity_score", sa.Float, nullable=False),
        sa.Column("is_flagged", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("submission_id_a", "submission_id_b",
                            name="uq_similarity_results_submission_id_a_submission_id_b"),
        sa.CheckConstraint("submission_id_a < submission_id_b", name="ck_similarity_results_pair_order"),
        sa.CheckConstraint("similarity_score BETWEEN 0 AND 100",
                           name="ck_similarity_results_similarity_score_range"),
    )
    op.create_index("ix_similarity_results_submission_id_b", "similarity_results", ["submission_id_b"])

    op.create_table(
        "similarity_matched_functions",
        _fk("similarity_id", "similarity_results.similarity_id", "CASCADE",
            "fk_similarity_matched_functions_similarity_id", primary_key=True),
        _fk("function_id_a", "functions.function_id", "CASCADE",
            "fk_similarity_matched_functions_function_id_a_functions", primary_key=True),
        _fk("function_id_b", "functions.function_id", "CASCADE",
            "fk_similarity_matched_functions_function_id_b_functions", primary_key=True),
        sa.Column("function_similarity", sa.Float, nullable=False),
        sa.CheckConstraint("function_similarity BETWEEN 0 AND 100",
                           name="ck_similarity_matched_functions_function_similarity_range"),
    )
    op.create_index("ix_similarity_matched_functions_function_id_a", "similarity_matched_functions",
                    ["function_id_a"])
    op.create_index("ix_similarity_matched_functions_function_id_b", "similarity_matched_functions",
                    ["function_id_b"])

    op.create_table(
        "review_actions",
        _pk("action_id"),
        _fk("submission_id", "submissions.submission_id", "CASCADE",
            "fk_review_actions_submission_id_submissions", nullable=False),
        _fk("instructor_id", "users.user_id", "RESTRICT", "fk_review_actions_instructor_id_users",
            nullable=False),
        sa.Column("action_type", _enum("action_t"), nullable=False),
        sa.Column("original_verdict", _enum("verdict_t", VERDICT), nullable=False),
        sa.Column("new_verdict", _enum("verdict_t", VERDICT)),
        sa.Column("remark", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("btrim(remark) <> ''", name="ck_review_actions_remark_not_blank"),
        sa.CheckConstraint("(action_type = 'Override' AND new_verdict IS NOT NULL)"
                           " OR (action_type = 'Escalate' AND new_verdict IS NULL)",
                           name="ck_review_actions_new_verdict_matches_action"),
    )
    op.create_index("ix_review_actions_submission_id", "review_actions", ["submission_id"])

    config = op.create_table(
        "system_config",
        sa.Column("config_key", sa.String(50), primary_key=True),
        sa.Column("config_value", sa.String(50), nullable=False),
        _fk("updated_by", "users.user_id", "RESTRICT", "fk_system_config_updated_by_users"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(CONFIG_KEY_CHECK, name="ck_system_config_known_key"),
        sa.CheckConstraint(CONFIG_VALUE_CHECK, name="ck_system_config_value_in_range"),
    )
    op.bulk_insert(config, SEED_CONFIG)

    op.create_table(
        "training_data_records",
        _pk("record_id"),
        sa.Column("source_dataset", _enum("dataset_t"), nullable=False),
        sa.Column("code_snippet", sa.Text, nullable=False),
        sa.Column("label", _enum("label_t", LABEL), nullable=False),
        sa.Column("language", _enum("language_t", LANGUAGE), nullable=False, server_default=sa.text("'Python'")),
        sa.Column("split", _enum("split_t"), nullable=False),
        sa.CheckConstraint("btrim(code_snippet) <> ''", name="ck_training_data_records_code_snippet_not_blank"),
    )


def downgrade() -> None:
    for table in ("training_data_records", "system_config", "review_actions",
                  "similarity_matched_functions", "similarity_results"):
        op.drop_table(table)
    bind = op.get_bind()
    for name in reversed(list(NEW_ENUMS)):
        ENUM(name=name).drop(bind)
