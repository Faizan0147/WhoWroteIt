"""Administrative user and role management service (SR-05, UC-14)."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core import security
from app.core.errors import AppError
from app.models import Assignment, User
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


def _hand_over_assignments(db: Session, user: User, transfer_to: int | None, acting_admin: User) -> None:
    """An instructor who stops being one must pass their assignments on, or nobody could review them."""
    owned = list(db.scalars(select(Assignment).where(Assignment.instructor_id == user.user_id)))
    if not owned:
        return
    count = f"{len(owned)} assignment{'s' if len(owned) != 1 else ''}"
    if transfer_to is None:
        raise AppError(409, "OWNS_ASSIGNMENTS",
                       f"{user.username} owns {count}. Choose another instructor to take them over.")
    target = db.get(User, transfer_to)
    if target is None or not target.is_active or target.role != "Instructor" or target.user_id == user.user_id:
        raise AppError(422, "INVALID_TRANSFER",
                       f"Choose an active instructor other than {user.username} to take over the assignments.")
    taken = set(db.scalars(select(func.lower(Assignment.title)).where(Assignment.instructor_id == target.user_id)))
    clash = next((a.title for a in owned if a.title.lower() in taken), None)
    if clash:
        raise AppError(409, "TITLE_TAKEN",
                       f'{target.username} already has an assignment called "{clash}". Rename one of them first.')
    for assignment in owned:
        assignment.instructor_id = target.user_id
    logger.info("Admin %s (user_id=%d) moved %s from %s (user_id=%d) to %s (user_id=%d)",
                acting_admin.username, acting_admin.user_id, count, user.username, user.user_id,
                target.username, target.user_id)


def update_user_role(db: Session, target_user_id: int, new_role: str, acting_admin: User,
                     transfer_to: int | None = None) -> User:
    """Update a user's role. Admins cannot change their own role. An instructor's assignments move to
    `transfer_to` when they stop being an instructor."""
    if acting_admin.user_id == target_user_id:
        raise AppError(409, "CANNOT_CHANGE_OWN_ACCOUNT", "Admins cannot change their own role.")

    user = db.get(User, target_user_id, with_for_update=True)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")

    if user.role == "Instructor" and new_role != "Instructor":
        _hand_over_assignments(db, user, transfer_to, acting_admin)
    old_role = user.role
    user.role = new_role
    db.commit()
    db.refresh(user)

    logger.info("Admin %s (user_id=%d) changed role of user %s (user_id=%d) from %s to %s",
                acting_admin.username, acting_admin.user_id, user.username, user.user_id, old_role, new_role)
    return user


def deactivate_user(db: Session, target_user_id: int, acting_admin: User, transfer_to: int | None = None) -> User:
    """Deactivate a user account. Admins cannot deactivate their own account. An instructor's assignments
    move to `transfer_to`."""
    if acting_admin.user_id == target_user_id:
        raise AppError(409, "CANNOT_CHANGE_OWN_ACCOUNT", "Admins cannot deactivate their own account.")

    user = db.get(User, target_user_id, with_for_update=True)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "User not found.")

    if user.role == "Instructor":
        _hand_over_assignments(db, user, transfer_to, acting_admin)
    user.is_active = False
    db.commit()
    db.refresh(user)

    logger.info("Admin %s (user_id=%d) deactivated user %s (user_id=%d)",
                acting_admin.username, acting_admin.user_id, user.username, user.user_id)
    return user
