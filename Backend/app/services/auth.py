"""Registration and login (SR-01, SR-02). Routers call these; they hold no HTTP logic."""
from sqlalchemy import func, select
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


def authenticate(db: Session, username: str, password: str) -> User:
    """Return the user for a correct username and password; never say which of the two was wrong."""
    user = db.scalar(select(User).where(func.lower(User.username) == username.strip().lower()))
    if user is None:
        security.burn_verification_time(password)
        raise _invalid_credentials()
    if not security.verify_password(user.password_hash, password):
        raise _invalid_credentials()
    # Only reveal the account state to someone who knows the password
    if not user.is_active:
        raise AppError(403, "ACCOUNT_INACTIVE", "This account has been deactivated. Contact an administrator.")
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
        db.commit()
    return user


def issue_token(user: User) -> tuple[str, int]:
    """(token, seconds until it expires)"""
    token = security.create_access_token(user.user_id, user.role, settings.jwt_secret,
                                         settings.jwt_expire_minutes)
    return token, settings.jwt_expire_minutes * 60
