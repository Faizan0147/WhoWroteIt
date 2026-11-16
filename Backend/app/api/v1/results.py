from fastapi import APIRouter, status

from app.api.deps import requires_login
from app.core.errors import not_implemented
from app.schemas.common import error_responses
from app.schemas.results import FunctionDetail
from app.schemas.review import EscalateRequest, OverrideRequest, ReviewActionOut

router = APIRouter(dependencies=requires_login)


@router.get("/functions/{function_id}", response_model=FunctionDetail, tags=["results"],
            responses=error_responses(401, 403, 404))
def function_detail(function_id: int) -> FunctionDetail:
    """Source snippet, the 12 feature values, verdict and plagiarism matches (SR-22).
    Top contributing features (explainability) are added by the ML owner."""
    not_implemented()


@router.post("/submissions/{submission_id}/override", response_model=ReviewActionOut,
             status_code=status.HTTP_201_CREATED, tags=["review"],
             responses=error_responses(401, 403, 404, 409, 422))
def override_verdict(submission_id: int, body: OverrideRequest) -> ReviewActionOut:
    """Owner instructor only (SR-23). 409 `NOT_PROCESSED` while still Pending."""
    not_implemented()


@router.post("/submissions/{submission_id}/escalate", response_model=ReviewActionOut,
             status_code=status.HTTP_201_CREATED, tags=["review"],
             responses=error_responses(401, 403, 404, 409, 422))
def escalate_submission(submission_id: int, body: EscalateRequest) -> ReviewActionOut:
    """Owner instructor only (SR-24). Sets `is_escalated`."""
    not_implemented()


@router.get("/submissions/{submission_id}/review-actions", response_model=list[ReviewActionOut],
            tags=["review"], responses=error_responses(401, 403, 404))
def review_actions(submission_id: int) -> list[ReviewActionOut]:
    """Audit trail of overrides and escalations, oldest first (NFR-18)."""
    not_implemented()
