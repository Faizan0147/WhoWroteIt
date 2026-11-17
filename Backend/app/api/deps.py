"""Shared route dependencies: database session and the logged-in user."""
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import AppError
from app.core.security import decode_access_token, invalid_token
from app.database import get_db
from app.models import User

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
