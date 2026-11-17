"""Rate limiting (NFR-04): max 50 requests per minute per user."""
import hashlib
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

from app.config import settings
from app.core.errors import AppError
from app.core.security import decode_access_token

MAX_REQUESTS = 50
WINDOW_SECONDS = 60


class RateLimiter:
    """Sliding-window limiter, kept in memory (fine for version 1)."""

    def __init__(self, max_requests=MAX_REQUESTS, window=WINDOW_SECONDS,
                 clock=time.monotonic):
        self.max_requests = max_requests
        self.window = window
        self.clock = clock
        self._hits = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str):
        """Return (allowed, retry_after_seconds)."""
        now = self.clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.max_requests:
                return False, int(self.window - (now - hits[0])) + 1
            hits.append(now)
            return True, 0


def client_key(request: Request) -> str:
    """Identify the caller: the user id from a valid login token, so logging in again does not reset the
    limit. A token that does not verify falls back to its hash; no token at all falls back to the IP."""
    auth = request.headers.get("authorization")
    if auth:
        scheme, _, token = auth.partition(" ")
        if scheme.lower() == "bearer" and token:
            try:
                return f"user:{decode_access_token(token, settings.jwt_secret)}"
            except AppError:
                pass
        return "tok:" + hashlib.sha256(auth.encode()).hexdigest()[:16]
    host = request.client.host if request.client else "unknown"
    return "ip:" + host


def make_rate_limit(limiter: RateLimiter):
    def rate_limit(request: Request):
        allowed, retry_after = limiter.check(client_key(request))
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. The limit is 50 requests per minute.",
                headers={"Retry-After": str(retry_after)},
            )
    return rate_limit


limiter = RateLimiter()
rate_limit = make_rate_limit(limiter)