"""Upload validation and storage (SR-06 to SR-09).

A rejected file is never stored or analysed (SR-07). An accepted one is saved as `Pending` and the
student gets an answer immediately (SR-09); analysis runs afterwards. Error messages never quote the
submitted code (SR-30).
"""
import hashlib
from dataclasses import dataclass
from pathlib import PureWindowsPath
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.upload_limit import too_large_message
from app.ml_bridge import parse_source
from app.models import Assignment, Submission, User
from app.services import access, system_config

UTF8_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True)
class ValidFile:
    filename: str
    source: str
    file_hash: str  # SHA-256 of the uploaded bytes


def _rejected(code: str, message: str, status: int = 400) -> AppError:
    return AppError(status, code, message)


def clean_filename(raw: str | None) -> str:
    """Base name only (browsers may send a full Windows path), no control characters, at most 255."""
    name = PureWindowsPath(raw or "").name
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[-255:]


def read_limited(stream: BinaryIO, max_bytes: int) -> bytes:
    """Read at most max_bytes; a larger file is rejected without reading the rest."""
    data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise _rejected("FILE_TOO_LARGE", too_large_message(max_bytes), 413)
    return data


def validate(raw_filename: str | None, data: bytes) -> ValidFile:
    """Check, in order: .py name, not empty, UTF-8 text, valid Python syntax (SR-07)."""
    filename = clean_filename(raw_filename)
    if not filename.lower().endswith(".py") or filename.lower() == ".py":
        raise _rejected("NOT_PYTHON_FILE", "Only Python source files (.py) can be uploaded.")
    file_hash = hashlib.sha256(data).hexdigest()
    body = data.removeprefix(UTF8_BOM)  # Notepad adds a BOM
    if not body.strip():
        raise _rejected("EMPTY_FILE", "The file is empty.")
    if b"\x00" in body:
        raise _rejected("NOT_UTF8", "The file is not a text file (it contains binary data).")
    try:
        source = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _rejected("NOT_UTF8", "The file is not valid UTF-8 text. Save it as UTF-8 and upload again.") from exc

    parsed = parse_source(source, filename=filename)
    if not parsed.is_valid:
        if parsed.error_line is not None:
            detail = parsed.error_message.rstrip()
            end = "" if detail.endswith((".", "?", "!")) else "."
            message = f"Syntax error on line {parsed.error_line}: {detail}{end}"
        else:
            message = "The file could not be parsed as Python."
        raise _rejected("SYNTAX_ERROR", message)
    return ValidFile(filename=filename, source=source, file_hash=file_hash)


def _duplicate() -> AppError:
    return AppError(409, "DUPLICATE_SUBMISSION", "You have already submitted this exact file for this assignment.")


def accept_upload(db: Session, student: User, assignment_id: int, raw_filename: str | None,
                  stream: BinaryIO) -> Submission:
    """Validate and store as Pending. 404 for an unknown assignment, 409 for an identical re-upload (SR-08)."""
    access.assignment_for_view(db, student, assignment_id)
    valid = validate(raw_filename, read_limited(stream, system_config.max_file_size(db)))

    already = db.scalar(select(func.count()).select_from(Submission).where(
        Submission.student_id == student.user_id, Submission.assignment_id == assignment_id,
        Submission.file_hash == valid.file_hash))
    if already:
        raise _duplicate()

    submission = Submission(student_id=student.user_id, assignment_id=assignment_id, filename=valid.filename,
                            file_hash=valid.file_hash, source_code=valid.source)
    db.add(submission)
    try:
        db.commit()
    except IntegrityError as exc:  # the same file arrived twice at the same moment
        db.rollback()
        raise _duplicate() from exc
    db.refresh(submission)
    return submission


def student_state(status: str) -> str:
    """What a student may know: only whether analysis has finished, never the model result."""
    return "Processing" if status == "Pending" else "Complete"


def student_status_message(status: str, has_feedback: bool = False) -> str:
    if status == "Pending":
        return "Analysis is in progress."
    if has_feedback or status == "Reviewed":
        return "Your instructor has posted a review."
    return "Analysis is complete. Waiting for your instructor’s review."


def instructor_feedback_for(db: Session, submission: Submission):
    """Latest Override or Escalate remark for the student. Never model confidence or plagiarism."""
    from app.models import ReviewAction
    from app.schemas.submissions import InstructorFeedback

    action = db.scalar(
        select(ReviewAction)
        .where(ReviewAction.submission_id == submission.submission_id)
        .order_by(ReviewAction.action_id.desc())
        .limit(1))
    if action is None:
        return None
    return InstructorFeedback(
        action_type=action.action_type,
        verdict=action.new_verdict,
        remark=action.remark,
        reviewed_at=action.created_at,
    )


def list_for_student(db: Session, student: User) -> list[tuple[Submission, str]]:
    """The student's own uploads with assignment titles, newest first."""
    rows = db.execute(
        select(Submission, Assignment.title)
        .join(Assignment, Assignment.assignment_id == Submission.assignment_id)
        .where(Submission.student_id == student.user_id)
        .order_by(Submission.upload_timestamp.desc(), Submission.submission_id.desc()))
    return [(row[0], row[1]) for row in rows]
