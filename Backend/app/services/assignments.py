"""Assignments (SR-25): create, list, view, edit and delete. Access rules live in `access.py`."""
from datetime import UTC, datetime

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models import Assignment, Submission, User
from app.schemas.assignments import AssignmentCreate, AssignmentUpdate
from app.services import access


def _title_taken() -> AppError:
    return AppError(409, "TITLE_TAKEN", "You already have an assignment with this title.")


def _has_title(db: Session, instructor_id: int, title: str, exclude_id: int | None = None) -> bool:
    query = select(func.count()).select_from(Assignment).where(
        Assignment.instructor_id == instructor_id, func.lower(Assignment.title) == title.lower())
    if exclude_id is not None:
        query = query.where(Assignment.assignment_id != exclude_id)
    return db.scalar(query) > 0


def _save(db: Session, assignment: Assignment) -> Assignment:
    try:
        db.commit()
    except IntegrityError as exc:  # same title saved between the check and the commit
        db.rollback()
        raise _title_taken() from exc
    db.refresh(assignment)
    return assignment


def list_for(db: Session, user: User) -> list[Assignment]:
    """Instructors see their own; students and admins see all. Open ones first (soonest due, then undated),
    then past-due ones, most recently due first."""
    past = Assignment.due_date < datetime.now(UTC)
    query = select(Assignment).options(selectinload(Assignment.instructor))
    if user.role == "Instructor":
        query = query.where(Assignment.instructor_id == user.user_id)
    query = query.order_by(case((past, 1), else_=0), case((past, None), else_=Assignment.due_date).asc().nulls_last(),
                           Assignment.due_date.desc(), Assignment.assignment_id.desc())
    return list(db.scalars(query))


def create(db: Session, instructor: User, data: AssignmentCreate) -> Assignment:
    if data.due_date is not None and data.due_date < datetime.now(UTC):
        raise AppError(422, "DUE_DATE_IN_PAST", "The due date is in the past.")
    if _has_title(db, instructor.user_id, data.title):
        raise _title_taken()
    assignment = Assignment(instructor_id=instructor.user_id, title=data.title,
                            description=data.description, due_date=data.due_date)
    db.add(assignment)
    return _save(db, assignment)


def update(db: Session, instructor: User, assignment_id: int, data: AssignmentUpdate) -> Assignment:
    assignment = access.assignment_for_edit(db, instructor, assignment_id)
    changes = data.model_dump(exclude_unset=True)
    if "title" in changes and _has_title(db, instructor.user_id, changes["title"], exclude_id=assignment_id):
        raise _title_taken()
    for field, value in changes.items():
        setattr(assignment, field, value)
    return _save(db, assignment)


def delete(db: Session, instructor: User, assignment_id: int) -> None:
    """Only while nobody has submitted to it; results are never deleted this way (SR-29)."""
    assignment = access.assignment_for_edit(db, instructor, assignment_id)
    has_submissions = db.scalar(select(func.count()).select_from(Submission)
                                .where(Submission.assignment_id == assignment_id)) > 0
    if has_submissions:
        raise AppError(409, "HAS_SUBMISSIONS", "This assignment already has submissions and cannot be deleted.")
    db.delete(assignment)
    try:
        db.commit()
    except IntegrityError as exc:  # a submission arrived between the check and the delete
        db.rollback()
        raise AppError(409, "HAS_SUBMISSIONS",
                       "This assignment already has submissions and cannot be deleted.") from exc
