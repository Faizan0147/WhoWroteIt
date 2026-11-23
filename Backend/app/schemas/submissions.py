"""Upload and processing status (SR-06 to SR-09).

Students never receive model analysis (confidence, features, plagiarism, function lists).
After an instructor review (Accept or Override), they may see that human decision (verdict + remark) only.
"""
from datetime import datetime

from pydantic import BaseModel, Field

from .common import ActionType, OrmModel, StudentState, SubmissionStatus, Verdict


class SubmissionAccepted(BaseModel):
    """Returned right after the file passes validation (SR-09); analysis then runs in the background."""

    submission_id: int
    assignment_id: int
    filename: str
    upload_timestamp: datetime
    state: StudentState = "Processing"
    message: str = "File accepted. Analysis has started."


class InstructorFeedback(BaseModel):
    """Shown to the student after an instructor review. Verdict on Accept and Override; remark optional on Accept."""

    action_type: ActionType
    verdict: Verdict | None = None
    remark: str | None = None
    reviewed_at: datetime


class SubmissionStatusOut(BaseModel):
    """Poll this until `state` is `Complete`. Poll at most every 2 s (rate limit: 50 requests/min)."""

    submission_id: int
    state: StudentState
    status: SubmissionStatus | None = Field(
        default=None, description="Full status, only for instructors and admins; null for students")
    message: str
    instructor_feedback: InstructorFeedback | None = Field(
        default=None,
        description="Set when an instructor has overridden; otherwise null. Never includes model scores.")


class StudentSubmissionOut(OrmModel):
    """A student's own upload, as listed in GET /me/submissions."""

    submission_id: int
    assignment_id: int
    assignment_title: str
    filename: str
    upload_timestamp: datetime
    state: StudentState
    instructor_feedback: InstructorFeedback | None = None
