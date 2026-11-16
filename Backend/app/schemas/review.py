"""Instructor review actions (SR-23, SR-24, NFR-18)."""
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .common import ActionType, OrmModel, Verdict


class _WithRemark(BaseModel):
    remark: str = Field(min_length=1, max_length=2000)

    @field_validator("remark")
    @classmethod
    def remark_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("remark must not be blank")
        return value.strip()


class OverrideRequest(_WithRemark):
    """The original system verdict is kept in the audit record; the submission becomes Reviewed."""

    new_verdict: Verdict


class EscalateRequest(_WithRemark):
    pass


class ReviewActionOut(OrmModel):
    action_id: int
    submission_id: int
    instructor_id: int
    action_type: ActionType
    original_verdict: Verdict
    new_verdict: Verdict | None
    remark: str
    created_at: datetime
