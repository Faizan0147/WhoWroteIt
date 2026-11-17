"""Refuses oversized requests from their Content-Length header, before the body is read (SR-07).

FastAPI reads the whole multipart body before a route runs, so the route alone cannot stop a huge upload
early. This middleware rejects anything above the largest size an admin may configure (plus room for the
multipart headers); the route then applies the exact limit currently set in system_config.
"""
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_body
from app.models import CONFIG_RANGES

MULTIPART_OVERHEAD = 64 * 1024
HARD_LIMIT = int(CONFIG_RANGES["MAX_FILE_SIZE"][2]) + MULTIPART_OVERHEAD


def too_large_message(limit_bytes: int) -> str:
    return f"The file is too large. The limit is {limit_bytes / (1024 * 1024):g} MB."


class UploadSizeLimit:
    def __init__(self, app: ASGIApp, max_bytes: int = HARD_LIMIT) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            length = dict(scope["headers"]).get(b"content-length", b"")
            if length.isdigit() and int(length) > self.max_bytes:
                limit = int(CONFIG_RANGES["MAX_FILE_SIZE"][2])
                response = JSONResponse(error_body("FILE_TOO_LARGE", too_large_message(limit)), status_code=413)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
