from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Query, UploadFile, status

from app.analysis import jobs
from app.api.deps import (
    CurrentUser,
    DbSession,
    Id,
    StaffUser,
    StudentUser,
    requires_login,
)
from app.schemas.common import SubmissionStatus, Verdict, error_responses
from app.schemas.results import QueuePage, SubmissionDetail
from app.schemas.submissions import (
    StudentSubmissionOut,
    SubmissionAccepted,
    SubmissionStatusOut,
)
from app.services import access
from app.services import results as results_service
from app.services import submissions as service

router = APIRouter(tags=["submissions"], dependencies=requires_login)


@router.post("/assignments/{assignment_id}/submissions", response_model=SubmissionAccepted,
             status_code=status.HTTP_202_ACCEPTED,
             responses=error_responses(400, 401, 403, 404, 409, 413, 422))
def upload_submission(assignment_id: Id, file: Annotated[UploadFile, File()], user: StudentUser,
                      db: DbSession, background: BackgroundTasks) -> SubmissionAccepted:
    """Students only (403 `FORBIDDEN` otherwise); one `.py` file per upload (SR-06). Rejected, never stored or
    analysed (SR-07), with codes `FILE_TOO_LARGE` (413; limit set by an admin, at most 5 MB), `NOT_PYTHON_FILE`,
    `EMPTY_FILE`, `NOT_UTF8`, `SYNTAX_ERROR` (400, message names the line). The same file again for the same
    assignment: 409 `DUPLICATE_SUBMISSION` (SR-08). Accepted immediately (SR-09); analysis runs afterwards.
    Uploads after the due date are accepted; the upload time is recorded."""
    sub = service.accept_upload(db, user, assignment_id, file.filename, file.file)
    background.add_task(jobs.run_analysis, sub.submission_id)  # starts after the 202 is sent
    return SubmissionAccepted(submission_id=sub.submission_id, assignment_id=sub.assignment_id,
                              filename=sub.filename, upload_timestamp=sub.upload_timestamp)


@router.get("/me/submissions", response_model=list[StudentSubmissionOut], responses=error_responses(401, 403))
def my_submissions(user: StudentUser, db: DbSession) -> list[StudentSubmissionOut]:
    """Students only: their own uploads, newest first. No model scores; instructor Override feedback if any."""
    return [StudentSubmissionOut(
        submission_id=sub.submission_id, assignment_id=sub.assignment_id,
        assignment_title=title, filename=sub.filename,
        upload_timestamp=sub.upload_timestamp, state=service.student_state(sub.status),
        instructor_feedback=service.instructor_feedback_for(db, sub),
    ) for sub, title in service.list_for_student(db, user)]


@router.get("/submissions/{submission_id}/status", response_model=SubmissionStatusOut,
            responses=error_responses(401, 404))
def submission_status(submission_id: Id, user: CurrentUser, db: DbSession) -> SubmissionStatusOut:
    """Poll after upload (NFR-01). The owner student, the assignment's instructor, or an admin;
    404 for anyone else (SR-04). Students see `state` and optional instructor feedback; `status` is null for them."""
    sub = access.submission_for_view(db, user, submission_id)
    state = service.student_state(sub.status)
    feedback = service.instructor_feedback_for(db, sub) if user.role == "Student" else None
    return SubmissionStatusOut(
        submission_id=sub.submission_id, state=state,
        message=service.student_status_message(sub.status, has_feedback=feedback is not None),
        status=None if user.role == "Student" else sub.status,
        instructor_feedback=feedback,
    )


@router.get("/assignments/{assignment_id}/submissions", response_model=QueuePage,
            responses=error_responses(401, 403, 404))
def submission_queue(
    assignment_id: Id,
    user: StaffUser,
    db: DbSession,
    verdict: Verdict | None = None,
    status_filter: Annotated[SubmissionStatus | None, Query(alias="status")] = None,
    include_all: Annotated[bool, Query(alias="all", description="Every upload, not only each student's latest")]
    = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QueuePage:
    """Review queue sorted by risk (SR-20): one row per student (their latest upload, with `upload_count`)
    unless `all=true`. Filter by `verdict` and `status`. Owner instructor or admin; 403 for students,
    404 if not yours."""
    access.assignment_for_view(db, user, assignment_id)
    return results_service.queue(db, assignment_id, verdict=verdict, status=status_filter,
                                 latest_only=not include_all, limit=limit, offset=offset)


@router.get("/submissions/{submission_id}", response_model=SubmissionDetail,
            responses=error_responses(401, 403, 404))
def submission_detail(submission_id: Id, user: StaffUser, db: DbSession) -> SubmissionDetail:
    """File verdict, per-function verdicts (`flagged` marks the ones to highlight), the source, and similar
    submissions with their matched functions (SR-21). `scoring_note` explains a file with no functions (SR-13).
    Owner instructor or admin."""
    return results_service.submission_detail(db, access.submission_for_view(db, user, submission_id))
