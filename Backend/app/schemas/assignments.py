"""Assignments (SR-25, plan task 43 / UC-11)."""
from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from .common import OrmModel


def _clean_title(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("Title is required.")
    return value


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = None
    # With a time zone, e.g. "2026-12-01T23:59:00+05:00"; must not be in the past
    due_date: AwareDatetime | None = None

    _title = field_validator("title")(_clean_title)


class AssignmentUpdate(BaseModel):
    """Only the fields that are sent are changed. Send `null` to clear the description or due date.
    Any due date is allowed here, including a past one (to close an assignment)."""

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    due_date: AwareDatetime | None = None

    _title = field_validator("title")(_clean_title)

    @model_validator(mode="after")
    def title_cannot_be_cleared(self):
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Title is required.")
        return self


class AssignmentOut(OrmModel):
    assignment_id: int
    instructor_id: int
    instructor_username: str = Field(description="Username of the owning instructor")
    title: str
    description: str | None
    due_date: AwareDatetime | None
