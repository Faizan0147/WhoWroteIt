"""Audit trail of instructor reviews: accept, override and escalate (SR-23, SR-24, NFR-18)."""
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

from .enums import action_t, verdict_t


class ReviewAction(Base):
    __tablename__ = "review_actions"

    action_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.submission_id", ondelete="CASCADE"), index=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    action_type: Mapped[str] = mapped_column(action_t)
    original_verdict: Mapped[str] = mapped_column(verdict_t)  # system verdict kept for audit
    new_verdict: Mapped[str | None] = mapped_column(verdict_t)
    remark: Mapped[str | None] = mapped_column(Text)  # optional only for Accept
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint("remark IS NULL OR btrim(remark) <> ''", name="remark_not_blank"),
        CheckConstraint("action_type = 'Accept' OR remark IS NOT NULL", name="remark_required"),
        # new_verdict is required for Override and Accept, and must be NULL for Escalate
        CheckConstraint("(action_type IN ('Override', 'Accept') AND new_verdict IS NOT NULL)"
                        " OR (action_type = 'Escalate' AND new_verdict IS NULL)",
                        name="new_verdict_matches_action"),
    )
