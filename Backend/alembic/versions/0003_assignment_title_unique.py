"""assignment titles unique per instructor, case-insensitive (SR-25)

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("uq_assignments_instructor_id_title_lower", "assignments",
                    ["instructor_id", sa.text("lower(title)")], unique=True)


def downgrade() -> None:
    op.drop_index("uq_assignments_instructor_id_title_lower", table_name="assignments")
