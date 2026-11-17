"""Ownership rules (SR-04): which assignment, submission or function a user may see or act on.

- Students: any assignment (to choose one for upload); only their own submissions.
- Instructors: only their own assignments and the submissions to them.
- Admins: may read everything, but never create or edit assignments or review verdicts.

A row the caller may not see raises the same 404 as a missing row, so IDs cannot be probed.
Role checks (403) happen first, in the route dependencies (`app.api.deps`).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Assignment, Function, Submission, User


def _not_found(what: str) -> AppError:
    return AppError(404, "NOT_FOUND", f"{what} not found.")


def forbidden() -> AppError:
    return AppError(403, "FORBIDDEN", "Your role is not allowed to do this.")


def _owns_assignment(db: Session, user: User, assignment_id: int) -> bool:
    owner = db.scalar(select(Assignment.instructor_id).where(Assignment.assignment_id == assignment_id))
    return owner == user.user_id


def assignment_for_view(db: Session, user: User, assignment_id: int) -> Assignment:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or (user.role == "Instructor" and assignment.instructor_id != user.user_id):
        raise _not_found("Assignment")
    return assignment


def assignment_for_edit(db: Session, user: User, assignment_id: int) -> Assignment:
    """Owner instructor only (SR-25)."""
    if user.role != "Instructor":
        raise forbidden()
    return assignment_for_view(db, user, assignment_id)


def can_view_submission(db: Session, user: User, submission: Submission) -> bool:
    if user.role == "Admin":
        return True
    if user.role == "Student":
        return submission.student_id == user.user_id
    return _owns_assignment(db, user, submission.assignment_id)


def submission_for_view(db: Session, user: User, submission_id: int) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None or not can_view_submission(db, user, submission):
        raise _not_found("Submission")
    return submission


def submission_for_review(db: Session, user: User, submission_id: int) -> Submission:
    """Override and escalate: the instructor who owns the assignment (SR-23, SR-24)."""
    if user.role != "Instructor":
        raise forbidden()
    return submission_for_view(db, user, submission_id)


def function_for_view(db: Session, user: User, function_id: int) -> Function:
    """Function-level results are for instructors and admins only (SR-22, SR-30)."""
    if user.role == "Student":
        raise forbidden()
    function = db.get(Function, function_id)
    if function is None or not can_view_submission(db, user, function.submission):
        raise _not_found("Function")
    return function
