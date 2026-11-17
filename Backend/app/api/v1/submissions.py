from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile, status

from app.api.deps import CurrentUser, DbSession, StaffUser, StudentUser, requires_login
from app.core.errors import not_implemented
from app.schemas.common import SubmissionStatus, Verdict, error_responses
from app.schemas.results import QueuePage, SubmissionDetail
from app.schemas.submissions import (
    StudentSubmissionOut,
    SubmissionAccepted,
    SubmissionStatusOut,
)
from app.services import access

router = APIRouter(tags=["submissions"], dependencies=requires_login)


@router.post("/assignments/{assignment_id}/submissions", response_model=SubmissionAccepted,
             status_code=status.HTTP_202_ACCEPTED,
             responses=error_responses(400, 401, 403, 404, 409, 413, 422))
def upload_submission(assignment_id: int, file: Annotated[UploadFile, File()], user: StudentUser,
                      db: DbSession) -> SubmissionAccepted:
    """Students only (403 `FORBIDDEN` otherwise); one `.py` file per upload (SR-06). Rejected, never analysed
    (SR-07), with codes `FILE_TOO_LARGE` (413), `NOT_PYTHON_FILE`, `EMPTY_FILE`, `NOT_UTF8`, `SYNTAX_ERROR`
    (400, message names the line). Same file again for the same assignment: 409 `DUPLICATE_SUBMISSION` (SR-08)."""
    access.assignment_for_view(db, user, assignment_id)
    not_implemented()


@router.get("/me/submissions", response_model=list[StudentSubmissionOut], responses=error_responses(401, 403))
def my_submissions(user: StudentUser) -> list[StudentSubmissionOut]:
    """Students only: their own uploads with processing state only, never verdicts."""
    not_implemented()


@router.get("/submissions/{submission_id}/status", response_model=SubmissionStatusOut,
            responses=error_responses(401, 404))
def submission_status(submission_id: int, user: CurrentUser, db: DbSession) -> SubmissionStatusOut:
    """Poll after upload (NFR-01). The owner student, the assignment's instructor, or an admin;
    404 for anyone else (SR-04)."""
    access.submission_for_view(db, user, submission_id)
    not_implemented()


@router.get("/assignments/{assignment_id}/submissions", response_model=QueuePage,
            responses=error_responses(401, 403, 404))
def submission_queue(
    assignment_id: int,
    user: StaffUser,
    db: DbSession,
    verdict: Verdict | None = None,
    status_filter: Annotated[SubmissionStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QueuePage:
    """Review queue sorted by risk (SR-20). Owner instructor or admin; 403 for students, 404 if not yours."""
    access.assignment_for_view(db, user, assignment_id)
    not_implemented()


@router.get("/submissions/{submission_id}", response_model=SubmissionDetail,
            responses=error_responses(401, 403, 404))
def submission_detail(submission_id: int, user: StaffUser, db: DbSession) -> SubmissionDetail:
    """File verdict, per-function verdicts and plagiarism matches (SR-21). Owner instructor or admin."""
    access.submission_for_view(db, user, submission_id)
    not_implemented()
