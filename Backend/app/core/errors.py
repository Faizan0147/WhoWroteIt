"""One error format for the whole API: {"error": {"code": ..., "message": ...}}.

Messages never contain submitted code or personal data (SR-30, NFR-16).
"""
import logging
from typing import NoReturn

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

# Default machine codes for plain HTTP errors (e.g. 404 for an unknown route, 429 from the rate limiter)
STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "FILE_TOO_LARGE",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
    501: "NOT_IMPLEMENTED",
}


class AppError(Exception):
    """Raise this from services; it becomes an HTTP error with the standard body."""

    def __init__(self, status_code: int, code: str, message: str,
                 headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def not_implemented() -> NoReturn:
    """Placeholder body for contract routes that are not built yet."""
    raise AppError(501, "NOT_IMPLEMENTED", "This endpoint is not implemented yet.")


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return JSONResponse(error_body(exc.code, exc.message), status_code=exc.status_code, headers=exc.headers)


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = STATUS_CODES.get(exc.status_code, "HTTP_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else code.replace("_", " ").capitalize()
    return JSONResponse(error_body(code, message), status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


# How fields are named in messages, and plain-English rules for fields checked with a pattern
FIELD_LABELS = {"username": "Username", "email": "E-mail", "password": "Password", "title": "Title",
                "description": "Description", "due_date": "Due date", "remark": "Remark", "new_verdict": "Verdict",
                "file": "File"}
PATTERN_HINTS = {
    "username": "Username can only use letters, numbers, dots (.), dashes (-) and underscores (_).",
    "email": "Enter a valid e-mail address, such as name@neduet.edu.pk.",
}


def _sentence(text: str) -> str:
    text = text.strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")


def _friendly(error: dict) -> str:
    """One plain-English sentence per problem. Uses only the rule, never the submitted value."""
    kind, ctx = error["type"], error.get("ctx") or {}
    name = next((p for p in reversed(error["loc"]) if isinstance(p, str) and p != "body"), "")
    label = FIELD_LABELS.get(name, name.replace("_", " ").capitalize() or "The request")
    if kind == "missing" or (kind == "string_too_short" and ctx.get("min_length") == 1):
        return f"{label} is required."
    if kind == "string_too_short":
        return f"{label} must be at least {ctx['min_length']} characters."
    if kind == "string_too_long":
        return f"{label} can be at most {ctx['max_length']} characters."
    if kind == "string_pattern_mismatch":
        return PATTERN_HINTS.get(name, f"{label} is not in the right format.")
    if kind == "timezone_aware":
        return f"{label} must include a time zone."
    if kind in ("literal_error", "enum"):
        return f"{label} must be one of {ctx.get('expected', 'the allowed values')}."
    if kind in ("int_parsing", "int_type", "int_from_float"):
        return f"{label} must be a whole number."
    if kind in ("greater_than_equal", "greater_than"):
        return f"{label} must be at least {ctx.get('ge', ctx.get('gt'))}."
    if kind in ("less_than_equal", "less_than"):
        return f"{label} must be at most {ctx.get('le', ctx.get('lt'))}."
    if kind == "json_invalid":
        return "The request could not be read. Please try again."
    if kind == "value_error":
        return _sentence(error["msg"].removeprefix("Value error, "))
    return _sentence(f"{label}: {error['msg']}")


_ID_OUT_OF_RANGE = ("greater_than_equal", "less_than_equal")


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = exc.errors()
    # An id in the URL that cannot exist (0, negative, too large) is simply "not found", like any unknown id
    if errors and all(e["loc"][0] == "path" and e["type"] in _ID_OUT_OF_RANGE for e in errors):
        thing = str(errors[0]["loc"][-1]).removesuffix("_id").replace("_", " ")
        return JSONResponse(error_body("NOT_FOUND", f"{thing.capitalize()} not found."), status_code=404)
    problems = list(dict.fromkeys(_friendly(e) for e in errors))  # field order, no repeats
    message = " ".join(problems) or "The request is not valid."
    return JSONResponse(error_body("VALIDATION_ERROR", message), status_code=422)


async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error: %s", type(exc).__name__)  # no message: it may contain user data
    return JSONResponse(error_body("INTERNAL_ERROR", "Something went wrong. Please try again."),
                        status_code=500)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
