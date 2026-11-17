"""Assignments (SR-25, plan task 43 / UC-11)."""
from datetime import datetime

from pydantic import BaseModel, Field

from .common import OrmModel


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = None
    due_date: datetime | None = None


class AssignmentUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    due_date: datetime | None = None


class AssignmentOut(OrmModel):
    assignment_id: int
    instructor_id: int
    title: str
    description: str | None
    due_date: datetime | None
