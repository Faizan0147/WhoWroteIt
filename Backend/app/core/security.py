"""Password hashing (Argon2) and login tokens (JWT, HS256). SR-01.

Nothing here logs passwords or tokens.
"""
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .errors import AppError

ALGORITHM = "HS256"
_hasher = PasswordHasher()  # salted automatically; parameters are stored inside each hash


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True when the hash was made with weaker parameters than the current ones."""
    return _hasher.check_needs_rehash(password_hash)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash("not-a-real-password")


def burn_verification_time(password: str) -> None:
    """Spend the same time as a real check, so a missing username is not revealed by a faster reply."""
    verify_password(_dummy_hash(), password)


def create_access_token(user_id: int, role: str, secret: str, expire_minutes: int,
                        now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    claims = {"sub": str(user_id), "role": role, "iat": issued,
              "exp": issued + timedelta(minutes=expire_minutes)}
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def invalid_token() -> AppError:
    return AppError(401, "INVALID_TOKEN", "Your session is invalid or has expired. Please log in again.",
                    headers={"WWW-Authenticate": "Bearer"})


def decode_access_token(token: str, secret: str) -> int:
    """Return the user id inside a valid, unexpired token signed with our secret."""
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp", "iat"]})
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise invalid_token() from exc


def is_institutional_email(email: str, domains: list[str]) -> bool:
    """SR-02: the address belongs to one of the allowed domains or a subdomain of one."""
    host = email.rsplit("@", 1)[-1].lower()
    return any(host == d or host.endswith("." + d) for d in domains)
