from fastapi import APIRouter, status

from app.api.deps import DbSession, Id, InstructorUser, StaffUser, requires_login
from app.schemas.common import error_responses
from app.schemas.results import FunctionDetail
from app.schemas.review import (
    AcceptRequest,
    EscalateRequest,
    OverrideRequest,
    ReviewActionOut,
)
from app.services import access
from app.services import results as results_service
from app.services import review as review_service

router = APIRouter(dependencies=requires_login)


@router.get("/functions/{function_id}", response_model=FunctionDetail, tags=["results"],
            responses=error_responses(401, 403, 404))
def function_detail(function_id: Id, user: StaffUser, db: DbSession) -> FunctionDetail:
    """Source snippet, the 12 feature values, verdict and plagiarism matches (SR-22). Owner instructor or admin.
    Top contributing features (explainability) are added by the ML owner."""
    return results_service.function_detail(db, access.function_for_view(db, user, function_id))


@router.post("/submissions/{submission_id}/accept", response_model=ReviewActionOut,
             status_code=status.HTTP_201_CREATED, tags=["review"],
             responses=error_responses(401, 403, 404, 409, 422))
def accept_verdict(submission_id: Id, body: AcceptRequest, user: InstructorUser, db: DbSession) -> ReviewActionOut:
    """Owner instructor only; admins get 403. The normal review: the instructor agrees with the system verdict,
    which the submission keeps, and it becomes `Reviewed`. The remark is optional. 409 `VERDICT_UNDECIDED` when
    the system verdict is Needs_Review (Override instead); 409 `ALREADY_ACCEPTED` when the latest review is
    already an Accept; 409 `NOT_PROCESSED` while still Pending."""
    submission = access.submission_for_review(db, user, submission_id)
    return ReviewActionOut.model_validate(review_service.accept(db, user, submission, body.remark))


@router.post("/submissions/{submission_id}/override", response_model=ReviewActionOut,
             status_code=status.HTTP_201_CREATED, tags=["review"],
             responses=error_responses(401, 403, 404, 409, 422))
def override_verdict(submission_id: Id, body: OverrideRequest, user: InstructorUser,
                     db: DbSession) -> ReviewActionOut:
    """Owner instructor only (SR-23); admins get 403. A remark is required, and `new_verdict` is Human or
    AI_Generated (to defer a decision, flag the file instead). The submission then shows
    `new_verdict` and becomes `Reviewed`; the record keeps the system's original verdict. Can be repeated
    (the latest override wins). 409 `NOT_PROCESSED` while still Pending."""
    submission = access.submission_for_review(db, user, submission_id)
    return ReviewActionOut.model_validate(review_service.override(db, user, submission, body.new_verdict, body.remark))


@router.post("/submissions/{submission_id}/escalate", response_model=ReviewActionOut,
             status_code=status.HTTP_201_CREATED, tags=["review"],
             responses=error_responses(401, 403, 404, 409, 422))
def escalate_submission(submission_id: Id, body: EscalateRequest, user: InstructorUser,
                        db: DbSession) -> ReviewActionOut:
    """Shown to users as "Flag for investigation".
    Owner instructor only (SR-24); admins get 403. A remark is required. Sets `is_escalated`; escalating
    again adds another record (e.g. a follow-up note). 409 `NOT_PROCESSED` while still Pending."""
    submission = access.submission_for_review(db, user, submission_id)
    return ReviewActionOut.model_validate(review_service.escalate(db, user, submission, body.remark))


@router.get("/submissions/{submission_id}/review-actions", response_model=list[ReviewActionOut],
            tags=["review"], responses=error_responses(401, 403, 404))
def review_actions(submission_id: Id, user: StaffUser, db: DbSession) -> list[ReviewActionOut]:
    """Audit trail of accepts, overrides and escalations, oldest first (NFR-18). Owner instructor or admin."""
    submission = access.submission_for_view(db, user, submission_id)
    return [ReviewActionOut.model_validate(a) for a in review_service.history(db, submission)]
