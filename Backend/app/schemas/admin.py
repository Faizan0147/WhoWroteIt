"""Schemas for administrative user and role management (SR-05, UC-14)."""
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .auth import EMAIL_PATTERN, password_not_blank
from .common import OrmModel, Role


class CreateUserRequest(BaseModel):
    """Admin creation of user accounts with designated roles."""

    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$",
                          description="Unique username or student ID")
    email: str = Field(max_length=120, pattern=EMAIL_PATTERN, description="User e-mail address")
    password: str = Field(min_length=8, max_length=128, description="Password (at least 8 characters)")
    role: Role = Field(description="Role to assign: Student, Instructor, or Admin")

    _password_not_blank = field_validator("password")(password_not_blank)


TransferTo = Field(
    default=None, ge=1, le=2_147_483_647,
    description="Required when the user is an instructor who owns assignments: the active instructor who "
                "takes them over. Without it the request is refused with 409 `OWNS_ASSIGNMENTS`.")


class UpdateRoleRequest(BaseModel):
    """Request body for updating an account's role."""

    role: Role = Field(description="New role for the user")
    transfer_to: int | None = TransferTo


class DeactivateRequest(BaseModel):
    """Optional body for deactivating an account."""

    transfer_to: int | None = TransferTo


class AdminUserOut(OrmModel):
    """User representation returned by administrative endpoints."""

    user_id: int
    username: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime | None = None
