"""Schemas for administrative user and role management (SR-05, UC-14)."""
from datetime import datetime

from pydantic import BaseModel, Field

from .auth import EMAIL_PATTERN
from .common import OrmModel, Role


class CreateUserRequest(BaseModel):
    """Admin creation of user accounts with designated roles."""

    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$",
                          description="Unique username or student ID")
    email: str = Field(max_length=120, pattern=EMAIL_PATTERN, description="User e-mail address")
    password: str = Field(min_length=8, max_length=128, description="Password (at least 8 characters)")
    role: Role = Field(description="Role to assign: Student, Instructor, or Admin")


class UpdateRoleRequest(BaseModel):
    """Request body for updating an account's role."""

    role: Role = Field(description="New role for the user")


class AdminUserOut(OrmModel):
    """User representation returned by administrative endpoints."""

    user_id: int
    username: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime | None = None
