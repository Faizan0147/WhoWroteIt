from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import DbSession, OptionalIdQuery, StaffUser, requires_login
from app.schemas.common import error_responses
from app.services import analytics as analytics_service

router = APIRouter(dependencies=requires_login)


class ReportOut(BaseModel):
    total_submissions: int
    verdict_counts: dict[str, int]
    flagged_for_review: int
    escalated_count: int
    plagiarism_flagged_count: int
    average_plagiarism_score: float | None
    is_empty: bool
    message: str


@router.get("/analytics/report", response_model=ReportOut, tags=["analytics"],
            responses=error_responses(401, 403, 404, 422))
def analytics_report(user: StaffUser, db: DbSession, assignment_id: OptionalIdQuery = None,
                     date_from: date | None = None, date_to: date | None = None) -> ReportOut:
    """Flagged-submission statistics for one assignment or a date range (SR-32).
    Instructors: own assignments only. Admins: all. Empty result gives `is_empty` and a message."""
    return ReportOut(**analytics_service.build_report(db, user, assignment_id, date_from, date_to))