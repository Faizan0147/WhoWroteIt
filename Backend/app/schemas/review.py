"""Instructor review actions (SR-23, SR-24, NFR-18)."""
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .common import ActionType, Label, OrmModel, Verdict


class _WithRemark(BaseModel):
    remark: str = Field(min_length=1, max_length=2000)

    @field_validator("remark")
    @classmethod
    def remark_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Remark is required.")
        return value.strip()


class OverrideRequest(_WithRemark):
    """The original system verdict is kept in the audit record; the submission becomes Reviewed.
    An override is a decision, so it must be Human or AI_Generated; to defer, flag the file instead."""

    new_verdict: Label


class EscalateRequest(_WithRemark):
    pass


class AcceptRequest(BaseModel):
    """The remark is optional when accepting; a blank one is treated as none."""

    remark: str | None = Field(default=None, max_length=2000)

    @field_validator("remark")
    @classmethod
    def blank_is_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ReviewActionOut(OrmModel):
    action_id: int
    submission_id: int
    instructor_id: int
    action_type: ActionType
    original_verdict: Verdict
    new_verdict: Verdict | None
    remark: str | None = Field(description="Null only for an Accept without a remark")
    created_at: datetime
