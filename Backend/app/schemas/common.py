"""Types shared by all schemas. Literal values match the PostgreSQL enums in docs/design/erd.dbml."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

Role = Literal["Student", "Instructor", "Admin"]
SubmissionStatus = Literal["Pending", "Processed", "Needs_Review", "Reviewed"]
Verdict = Literal["Human", "AI_Generated", "Needs_Review"]
Label = Literal["Human", "AI_Generated"]
ActionType = Literal["Override", "Escalate", "Accept"]
# What a student is allowed to see about their own upload (never the analysis result)
StudentState = Literal["Processing", "Complete"]


class OrmModel(BaseModel):
    """Response models can be built straight from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    """Body of every error response."""

    error: ErrorDetail


# Written out rather than taken from Python's http.HTTPStatus, whose wording changes between Python versions
# (3.13 renamed 422), which would make docs/api/openapi.json differ from one laptop to another.
ERROR_DESCRIPTIONS = {
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    409: "Conflict",
    413: "Content Too Large",
    422: "Validation Error",
    429: "Too Many Requests",
}


def error_responses(*status_codes: int) -> dict:
    """OpenAPI `responses=` entry documenting the standard error body for each code.
    422 is always included: any bad path, query or body value returns it in the standard format."""
    return {code: {"model": ErrorResponse, "description": ERROR_DESCRIPTIONS[code]}
            for code in sorted({*status_codes, 422})}
