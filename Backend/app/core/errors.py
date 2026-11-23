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


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Name each failed field and the rule it broke, but never echo the submitted values back
    problems = sorted({
        f"{field}: {reason}" if field else reason
        for e in exc.errors()
        for field in [".".join(str(p) for p in e["loc"] if p != "body")]
        # a regex means nothing to a user
        for reason in ["Invalid format" if e["type"] == "string_pattern_mismatch"
                       else e["msg"].removeprefix("Value error, ")]
    })
    message = "Invalid request: " + "; ".join(problems) if problems else "Invalid request."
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
