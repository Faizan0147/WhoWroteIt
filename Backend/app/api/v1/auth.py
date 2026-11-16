from fastapi import APIRouter, status

from app.api.deps import requires_login
from app.core.errors import not_implemented
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.schemas.common import error_responses

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             responses=error_responses(409, 422))
def register(body: RegisterRequest) -> UserOut:
    """Create a Student account (SR-02). 409 `USERNAME_TAKEN` / `EMAIL_TAKEN` (case-insensitive)."""
    not_implemented()


@router.post("/login", response_model=TokenResponse, responses=error_responses(401, 403, 422))
def login(body: LoginRequest) -> TokenResponse:
    """Log in (SR-01). 401 `INVALID_CREDENTIALS`; 403 `ACCOUNT_LOCKED` after 5 failures for 30 min (SR-03)
    or `ACCOUNT_INACTIVE`."""
    not_implemented()


@router.get("/me", response_model=UserOut, dependencies=requires_login, responses=error_responses(401))
def me() -> UserOut:
    """The logged-in user; the frontend uses `role` to choose the dashboard."""
    not_implemented()
