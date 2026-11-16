"""Upload and processing status (SR-06 to SR-09). Nothing here reveals analysis results."""
from datetime import datetime

from pydantic import BaseModel, Field

from .common import OrmModel, StudentState, SubmissionStatus


class SubmissionAccepted(BaseModel):
    """Returned right after the file passes validation (SR-09); analysis then runs in the background."""

    submission_id: int
    assignment_id: int
    filename: str
    upload_timestamp: datetime
    state: StudentState = "Processing"
    message: str = "File accepted. Analysis has started."


class SubmissionStatusOut(BaseModel):
    """Poll this until `state` is `Complete`. Poll at most every 2 s (rate limit: 50 requests/min)."""

    submission_id: int
    state: StudentState
    status: SubmissionStatus | None = Field(
        default=None, description="Full status, only for instructors and admins; null for students")
    message: str


class StudentSubmissionOut(OrmModel):
    """A student's own upload, as listed in GET /me/submissions."""

    submission_id: int
    assignment_id: int
    assignment_title: str
    filename: str
    upload_timestamp: datetime
    state: StudentState
