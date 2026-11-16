from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.schemas.common import error_responses
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             responses=error_responses(409, 422))
def register(body: RegisterRequest, db: DbSession) -> UserOut:
    """Create a Student account (SR-02). 409 `USERNAME_TAKEN` / `EMAIL_TAKEN` (case-insensitive);
    422 `INVALID_EMAIL_DOMAIN` for a non-institutional e-mail."""
    return UserOut.model_validate(auth_service.register_student(db, body))


@router.post("/login", response_model=TokenResponse, responses=error_responses(401, 403, 422))
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    """Log in (SR-01). 401 `INVALID_CREDENTIALS`; 403 `ACCOUNT_LOCKED` after 5 failures for 30 min (SR-03)
    or `ACCOUNT_INACTIVE`."""
    user = auth_service.authenticate(db, body.username, body.password)
    token, expires_in = auth_service.issue_token(user)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut, responses=error_responses(401))
def me(user: CurrentUser) -> UserOut:
    """The logged-in user; the frontend uses `role` to choose the dashboard."""
    return UserOut.model_validate(user)
