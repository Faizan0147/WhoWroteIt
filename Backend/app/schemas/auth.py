"""Registration and login (SR-01, SR-02)."""
from pydantic import BaseModel, Field, field_validator

from .common import OrmModel, Role

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def password_not_blank(value: str) -> str:
    """Spaces count toward the length, but a password of only spaces is refused."""
    if not value.strip():
        raise ValueError("Password cannot be only spaces.")
    return value


class RegisterRequest(BaseModel):
    """Self-registration always creates a Student. Instructors and admins are created by an admin (SR-05)."""

    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$",
                          description="Student ID for students, e.g. CS-086. Letters, digits, . _ - only")
    email: str = Field(max_length=120, pattern=EMAIL_PATTERN, description="Institutional e-mail")
    password: str = Field(min_length=8, max_length=128)

    _password_not_blank = field_validator("password")(password_not_blank)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserOut(OrmModel):
    user_id: int
    username: str
    email: str
    role: Role


class TokenResponse(BaseModel):
    """Send the token on every later request as `Authorization: Bearer <access_token>`."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the token expires")
    user: UserOut
