"""Password hashing and tokens, no database. SR-01, SR-02."""
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    is_institutional_email,
    needs_rehash,
    verify_password,
)

SECRET = "unit-test-secret-0123456789-abcdefghijklmnop"


def test_sr01_hash_is_salted_and_not_plain_text():
    a, b = hash_password("correct horse"), hash_password("correct horse")
    assert a != b                                  # different salt each time
    assert "correct horse" not in a and a.startswith("$argon2id$")


def test_sr01_verify_accepts_right_and_rejects_wrong_password():
    h = hash_password("correct horse")
    assert verify_password(h, "correct horse")
    assert not verify_password(h, "Correct horse")
    assert not verify_password("not-a-hash", "correct horse")


def test_fresh_hash_does_not_need_rehash():
    assert not needs_rehash(hash_password("pw123456"))


def test_token_round_trip():
    token = create_access_token(42, "Instructor", SECRET, 60)
    assert decode_access_token(token, SECRET) == 42
    assert jwt.decode(token, SECRET, algorithms=["HS256"])["role"] == "Instructor"


def _rejected(token: str, secret: str = SECRET) -> bool:
    with pytest.raises(AppError) as err:
        decode_access_token(token, secret)
    return err.value.status_code == 401 and err.value.code == "INVALID_TOKEN"


def test_expired_token_rejected():
    old = datetime.now(UTC) - timedelta(hours=9)
    assert _rejected(create_access_token(1, "Student", SECRET, 480, now=old))


def test_token_signed_with_another_secret_rejected():
    assert _rejected(create_access_token(1, "Admin", "another-secret-0123456789-abcdefghijklmn", 60))


def test_tampered_token_rejected():
    head, body, sig = create_access_token(1, "Student", SECRET, 60).split(".")
    assert _rejected(f"{head}.{body}x.{sig}")


def test_unsigned_token_rejected():
    forged = jwt.encode({"sub": "1", "role": "Admin", "iat": datetime.now(UTC),
                         "exp": datetime.now(UTC) + timedelta(hours=1)}, key=None, algorithm="none")
    assert _rejected(forged)


def test_token_without_expiry_rejected():
    assert _rejected(jwt.encode({"sub": "1", "iat": datetime.now(UTC)}, SECRET, algorithm="HS256"))


@pytest.mark.parametrize("email, ok", [
    ("cs086@neduet.edu.pk", True), ("cs086@cloud.neduet.edu.pk", True), ("CS086@NEDUET.EDU.PK", True),
    ("cs086@gmail.com", False), ("cs086@fakeneduet.edu.pk", False), ("cs086@neduet.edu.pk.evil.com", False),
])
def test_sr02_institutional_email(email, ok):
    assert is_institutional_email(email, ["neduet.edu.pk"]) is ok


@pytest.mark.parametrize("secret", ["too-short", "CHANGE_ME_TO_A_LONG_RANDOM_STRING"])
def test_weak_or_example_jwt_secret_refused_at_startup(secret):
    from pydantic import ValidationError

    from app.config import Settings

    with pytest.raises(ValidationError):
        Settings(database_url="postgresql+psycopg://u:p@localhost/x", jwt_secret=secret, _env_file=None)
