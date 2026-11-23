"""Shared route dependencies: database session, the logged-in user and role checks (SR-04)."""
from typing import Annotated

from fastapi import Depends, Path, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import AppError
from app.core.security import decode_access_token, invalid_token
from app.database import get_db
from app.models import User
from app.schemas.common import Role
from app.services.access import forbidden

# Token sent as `Authorization: Bearer <jwt>`
bearer_scheme = HTTPBearer(auto_error=False, description="JWT from POST /api/v1/auth/login")

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    """The user behind the bearer token. Loaded from the database on every request, so a deactivated
    account or a changed role takes effect immediately."""
    if credentials is None:
        raise AppError(401, "UNAUTHENTICATED", "Please log in.", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, decode_access_token(credentials.credentials, settings.jwt_secret))
    if user is None or not user.is_active:
        raise invalid_token()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

requires_login = [Depends(get_current_user)]


def require_role(*roles: Role):
    """Dependency that lets only the given roles through; anyone else gets 403 `FORBIDDEN`."""
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise forbidden()
        return user
    return check


StudentUser = Annotated[User, Depends(require_role("Student"))]
InstructorUser = Annotated[User, Depends(require_role("Instructor"))]
# Instructors and admins: may read analysis results (SR-30); admins never act on them
StaffUser = Annotated[User, Depends(require_role("Instructor", "Admin"))]
AdminUser = Annotated[User, Depends(require_role("Admin"))]



# Database ids are 32-bit; a larger number in a URL would crash the query, so it is refused up front
MAX_ID = 2_147_483_647
Id = Annotated[int, Path(ge=1, le=MAX_ID)]
OptionalIdQuery = Annotated[int | None, Query(ge=1, le=MAX_ID)]
