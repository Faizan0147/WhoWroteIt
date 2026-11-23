"""Accept review action: the instructor agrees with the system verdict; its remark is optional

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-23
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

T = "review_actions"


def upgrade() -> None:
    # A new enum value cannot be used in the transaction that adds it
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE action_t ADD VALUE IF NOT EXISTS 'Accept'")

    op.drop_constraint("ck_review_actions_remark_not_blank", T, type_="check")
    op.drop_constraint("ck_review_actions_new_verdict_matches_action", T, type_="check")
    op.alter_column(T, "remark", existing_type=sa.Text, nullable=True)
    op.create_check_constraint("ck_review_actions_remark_not_blank", T, "remark IS NULL OR btrim(remark) <> ''")
    op.create_check_constraint("ck_review_actions_remark_required", T,
                               "action_type = 'Accept' OR remark IS NOT NULL")
    op.create_check_constraint("ck_review_actions_new_verdict_matches_action", T,
                               "(action_type IN ('Override', 'Accept') AND new_verdict IS NOT NULL)"
                               " OR (action_type = 'Escalate' AND new_verdict IS NULL)")


def downgrade() -> None:
    # Fails (rather than deleting audit records) if any Accept actions exist
    op.drop_constraint("ck_review_actions_remark_required", T, type_="check")
    op.drop_constraint("ck_review_actions_remark_not_blank", T, type_="check")
    op.drop_constraint("ck_review_actions_new_verdict_matches_action", T, type_="check")
    op.execute("ALTER TYPE action_t RENAME TO action_t_old")
    op.execute("CREATE TYPE action_t AS ENUM ('Override', 'Escalate')")
    op.execute(f"ALTER TABLE {T} ALTER COLUMN action_type TYPE action_t USING action_type::text::action_t")
    op.execute("DROP TYPE action_t_old")
    op.alter_column(T, "remark", existing_type=sa.Text, nullable=False)
    op.create_check_constraint("ck_review_actions_remark_not_blank", T, "btrim(remark) <> ''")
    op.create_check_constraint("ck_review_actions_new_verdict_matches_action", T,
                               "(action_type = 'Override' AND new_verdict IS NOT NULL)"
                               " OR (action_type = 'Escalate' AND new_verdict IS NULL)")
