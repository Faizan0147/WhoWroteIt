"""Administrative user and role management service (SR-05, UC-14)."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core import security
from app.core.errors import AppError
from app.models import User
from app.schemas.admin import CreateUserRequest

logger = logging.getLogger(__name__)


def _taken(db: Session, column, value: str) -> bool:
    return db.scalar(select(func.count()).select_from(User).where(func.lower(column) == value.lower())) > 0


def list_users(db: Session) -> list[User]:
    """List all user accounts ordered by user_id."""
    return list(db.scalars(select(User).order_by(User.user_id)).all())


def create_user(db: Session, data: CreateUserRequest, acting_admin: User) -> User:
    """Create a new user account of any role (SR-05)."""
    username = data.username.strip()
    email = data.email.strip().lower()

    if not security.is_institutional_email(email, settings.email_domains):
        raise AppError(422, "INVALID_EMAIL_DOMAIN",
                       "Use an institutional e-mail (" + ", ".join(settings.email_domains) + ").")
    if _taken(db, User.username, username):
        raise AppError(409, "USERNAME_TAKEN", "This username is already registered.")
    if _taken(db, User.email, email):
        raise AppError(409, "EMAIL_TAKEN", "This e-mail is already registered.")

    user = User(
        username=username,
        email=email,
        password_hash=security.hash_password(data.password),
        role=data.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info("Admin %s (user_id=%d) created user %s (user_id=%d) with role %s",
                acting_admin.username, acting_admin.user_id, user.username, user.user_id, user.role)
    return user


def update_user_role(db: Session, target_user_id: int, new_role: str, acting_admin: User) -> User:
    """Update a user's role. Admins cannot change their own role."""
    if acting_admin.user_id == target_user_id:
        raise AppError(409, "CANNOT_CHANGE_OWN_ACCOUNT", "Admins cannot change their own role.")

    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")

    old_role = user.role
    user.role = new_role
    db.commit()
    db.refresh(user)

    logger.info("Admin %s (user_id=%d) changed role of user %s (user_id=%d) from %s to %s",
                acting_admin.username, acting_admin.user_id, user.username, user.user_id, old_role, new_role)
    return user


def deactivate_user(db: Session, target_user_id: int, acting_admin: User) -> User:
    """Deactivate a user account. Admins cannot deactivate their own account."""
    if acting_admin.user_id == target_user_id:
        raise AppError(409, "CANNOT_CHANGE_OWN_ACCOUNT", "Admins cannot deactivate their own account.")

    user = db.get(User, target_user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")

    user.is_active = False
    db.commit()
    db.refresh(user)

    logger.info("Admin %s (user_id=%d) deactivated user %s (user_id=%d)",
                acting_admin.username, acting_admin.user_id, user.username, user.user_id)
    return user
