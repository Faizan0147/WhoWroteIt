from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

from .enums import language_t, status_t, verdict_t

if TYPE_CHECKING:
    from .functions import Function


class Submission(Base):
    __tablename__ = "submissions"

    submission_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    # RESTRICT: deleting an assignment must not silently delete a semester of results (SR-29)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.assignment_id", ondelete="RESTRICT"))
    filename: Mapped[str] = mapped_column(String(255))
    file_hash: Mapped[str] = mapped_column(String(64))  # SHA-256 hex, detects identical re-uploads
    source_code: Mapped[str] = mapped_column(Text)
    upload_timestamp: Mapped[datetime] = mapped_column(server_default=func.now())
    language: Mapped[str] = mapped_column(language_t, server_default=text("'Python'"))
    status: Mapped[str] = mapped_column(status_t, server_default=text("'Pending'"))
    aggregate_verdict: Mapped[str | None] = mapped_column(verdict_t)  # NULL until processed
    aggregate_confidence: Mapped[float | None]
    plagiarism_score: Mapped[float | None]
    is_escalated: Mapped[bool] = mapped_column(server_default=text("false"))

    functions: Mapped[list["Function"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan", passive_deletes=True)

    __table_args__ = (
        # SR-08: no second record for the same file by the same student for the same assignment
        UniqueConstraint("student_id", "assignment_id", "file_hash"),
        Index("ix_submissions_assignment_id_status", "assignment_id", "status"),
        CheckConstraint("char_length(file_hash) = 64", name="file_hash_sha256"),
        CheckConstraint("aggregate_confidence BETWEEN 0 AND 1", name="aggregate_confidence_range"),
        CheckConstraint("plagiarism_score BETWEEN 0 AND 100", name="plagiarism_score_range"),
        CheckConstraint("status <> 'Pending' OR aggregate_verdict IS NULL", name="no_verdict_while_pending"),
    )
