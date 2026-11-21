"""Analytics report for instructors and admins (SR-32, UC-10, #82)."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics import generate_report
from app.core.errors import AppError
from app.models import Assignment, Submission, User
from app.services import access, system_config


def build_report(db: Session, user: User, assignment_id: int | None,
                 date_from: date | None, date_to: date | None) -> dict:
    """Instructors see only their own assignments; admins see all (read-only)."""
    if assignment_id is not None:
        access.assignment_for_view(db, user, assignment_id)   # 404 if missing or not owned

    query = select(
        Submission.assignment_id, Submission.upload_timestamp, Submission.aggregate_verdict,
        Submission.plagiarism_score, Submission.is_escalated)
    owned = None
    if user.role == "Instructor":
        owned = set(db.scalars(select(Assignment.assignment_id)
                               .where(Assignment.instructor_id == user.user_id)))
        query = query.where(Submission.assignment_id.in_(owned))

    rows = [dict(r) for r in db.execute(query).mappings()]
    threshold = system_config.plagiarism_alert_threshold(db)
    try:
        return generate_report(rows, assignment_id, date_from, date_to, owned,
                               plagiarism_threshold=threshold)
    except ValueError as e:
        raise AppError(422, "INVALID_DATE_RANGE", str(e))
