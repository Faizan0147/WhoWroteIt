"""Registration, login and account lockout (SR-01 to SR-03). Routers call these; they hold no HTTP logic."""
import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.core import security
from app.core.errors import AppError
from app.models import User
from app.schemas.auth import RegisterRequest


def _invalid_credentials() -> AppError:
    return AppError(401, "INVALID_CREDENTIALS", "Incorrect username or password.")


def _taken(db: Session, column, value: str) -> bool:
    return db.scalar(select(func.count()).select_from(User).where(func.lower(column) == value.lower())) > 0


def register_student(db: Session, data: RegisterRequest) -> User:
    """Create a Student. Instructors and admins are created by an admin (SR-05), never by sign-up."""
    username = data.username.strip()
    email = data.email.strip().lower()
    if not security.is_institutional_email(email, settings.email_domains):
        raise AppError(422, "INVALID_EMAIL_DOMAIN",
                       "Use your institutional e-mail (" + ", ".join(settings.email_domains) + ").")
    if _taken(db, User.username, username):
        raise AppError(409, "USERNAME_TAKEN", "This username is already registered.")
    if _taken(db, User.email, email):
        raise AppError(409, "EMAIL_TAKEN", "This e-mail is already registered.")

    user = User(username=username, email=email, password_hash=security.hash_password(data.password),
                role="Student")
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # someone registered the same name between the check and the insert
        db.rollback()
        raise AppError(409, "USERNAME_TAKEN", "This username or e-mail is already registered.") from exc
    db.refresh(user)
    return user


def _locked(locked_until: datetime, now: datetime) -> AppError:
    seconds = max(1, math.ceil((locked_until - now).total_seconds()))
    if seconds < 60:
        unit = "second" if seconds == 1 else "seconds"
        wait = f"{seconds} {unit}"
    else:
        minutes = max(1, math.ceil(seconds / 60))
        unit = "minute" if minutes == 1 else "minutes"
        wait = f"{minutes} {unit}"
    return AppError(403, "ACCOUNT_LOCKED",
                    f"Too many failed logins. This account is locked; try again in {wait}.")


def _record_failure(db: Session, user: User, now: datetime) -> None:
    """Count a wrong password; the last allowed one locks the account (SR-03). The count is increased in the
    database itself, so simultaneous attempts are all counted."""
    failures = db.execute(update(User).where(User.user_id == user.user_id)
                          .values(failed_login_count=User.failed_login_count + 1)
                          .returning(User.failed_login_count)).scalar_one()
    if failures >= settings.lockout_threshold:
        locked_until = now + timedelta(seconds=settings.lockout_seconds)
        db.execute(update(User).where(User.user_id == user.user_id)
                   .values(failed_login_count=0, locked_until=locked_until))
        db.commit()
        raise _locked(locked_until, now)
    db.commit()


def authenticate(db: Session, username: str, password: str) -> User:
    """Return the user for a correct username and password; never say which of the two was wrong.
    A locked account is refused before its password is even checked."""
    user = db.scalar(select(User).where(func.lower(User.username) == username.strip().lower()))
    if user is None:
        security.burn_verification_time(password)
        raise _invalid_credentials()
    now = datetime.now(UTC)
    if user.locked_until is not None and user.locked_until > now:
        raise _locked(user.locked_until, now)
    if not security.verify_password(user.password_hash, password):
        _record_failure(db, user, now)
        raise _invalid_credentials()

    changed = False
    if user.failed_login_count or user.locked_until is not None:  # a correct password clears earlier failures
        user.failed_login_count, user.locked_until = 0, None
        changed = True
    # Only reveal the account state to someone who knows the password
    if not user.is_active:
        if changed:
            db.commit()
        raise AppError(403, "ACCOUNT_INACTIVE", "This account has been deactivated. Contact an administrator.")
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
        changed = True
    if changed:
        db.commit()
    return user


def issue_token(user: User) -> tuple[str, int]:
    """(token, seconds until it expires)"""
    token = security.create_access_token(user.user_id, user.role, settings.jwt_secret,
                                         settings.jwt_expire_minutes)
    return token, settings.jwt_expire_minutes * 60
