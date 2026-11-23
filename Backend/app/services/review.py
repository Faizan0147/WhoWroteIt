"""Instructor decisions on a submission (SR-23, SR-24) and their audit trail (NFR-18).

- Accept: the normal case. The instructor agrees with the system verdict; the submission shows that verdict
  and becomes Reviewed. The remark is optional. Not allowed while the system verdict is Needs_Review,
  because accepting it would decide nothing; the instructor must Override instead.
- Override: the submission shows the instructor's verdict and becomes Reviewed. It can be repeated; every
  record keeps the system's original verdict, so the machine's call is never lost.
- Escalate (shown to users as "Flag for investigation"): marks the submission for further action. Each
  escalation is recorded with its remark.

Routes have already checked that the caller is the instructor who owns the assignment.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ReviewAction, Submission, User


def _not_processed() -> AppError:
    return AppError(409, "NOT_PROCESSED", "This submission is still being analysed. Try again shortly.")


def _locked(db: Session, submission: Submission) -> Submission:
    """Reload under a row lock so two simultaneous actions are recorded one after the other."""
    locked = db.get(Submission, submission.submission_id, with_for_update=True, populate_existing=True)
    if locked.status == "Pending" or locked.aggregate_verdict is None:
        raise _not_processed()
    return locked


def system_verdict(db: Session, submission: Submission) -> str:
    """The verdict the analysis produced: kept by the first override, otherwise still on the submission."""
    first_override = db.scalar(
        select(ReviewAction.original_verdict)
        .where(ReviewAction.submission_id == submission.submission_id, ReviewAction.action_type == "Override")
        .order_by(ReviewAction.action_id).limit(1))
    return first_override or submission.aggregate_verdict


def _record(db: Session, action: ReviewAction) -> ReviewAction:
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


def accept(db: Session, instructor: User, submission: Submission, remark: str | None) -> ReviewAction:
    submission = _locked(db, submission)  # the row lock makes a second, simultaneous accept see this one
    latest = db.scalar(select(ReviewAction.action_type).where(ReviewAction.submission_id == submission.submission_id)
                       .order_by(ReviewAction.action_id.desc()).limit(1))
    if latest == "Accept":
        raise AppError(409, "ALREADY_ACCEPTED", "You have already accepted this verdict.")
    verdict = system_verdict(db, submission)
    if verdict == "Needs_Review":
        raise AppError(409, "VERDICT_UNDECIDED",
                       "The system could not decide this submission. Override it with a verdict instead.")
    action = ReviewAction(submission_id=submission.submission_id, instructor_id=instructor.user_id,
                          action_type="Accept", original_verdict=verdict, new_verdict=verdict, remark=remark)
    submission.aggregate_verdict = verdict
    submission.status = "Reviewed"
    return _record(db, action)


def override(db: Session, instructor: User, submission: Submission, new_verdict: str, remark: str) -> ReviewAction:
    submission = _locked(db, submission)
    action = ReviewAction(submission_id=submission.submission_id, instructor_id=instructor.user_id,
                          action_type="Override", original_verdict=system_verdict(db, submission),
                          new_verdict=new_verdict, remark=remark)
    submission.aggregate_verdict = new_verdict
    submission.status = "Reviewed"
    return _record(db, action)


def escalate(db: Session, instructor: User, submission: Submission, remark: str) -> ReviewAction:
    submission = _locked(db, submission)
    action = ReviewAction(submission_id=submission.submission_id, instructor_id=instructor.user_id,
                          action_type="Escalate", original_verdict=system_verdict(db, submission),
                          new_verdict=None, remark=remark)
    submission.is_escalated = True
    return _record(db, action)


def history(db: Session, submission: Submission) -> list[ReviewAction]:
    """Every accept, override and escalation, oldest first."""
    return list(db.scalars(select(ReviewAction).where(ReviewAction.submission_id == submission.submission_id)
                           .order_by(ReviewAction.created_at, ReviewAction.action_id)))
