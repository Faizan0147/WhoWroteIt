"""Role checks (SR-04) and the per-user rate-limit key (NFR-04), without a database."""
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.api.deps import get_current_user
from app.config import settings
from app.core.security import create_access_token
from app.database import get_db
from app.main import app
from app.models import User
from app.rate_limit import client_key

OVERRIDE = {"new_verdict": "Human", "remark": "Checked in viva."}
ESCALATE = {"remark": "Refer to the committee."}
PY_FILE = {"file": ("a.py", b"def f():\n    return 1\n", "text/x-python")}


@pytest.fixture
def as_role():
    """Returns a client whose requests come from a user with the given role. Role checks run before
    any database work, so the database is replaced with nothing."""
    def make(role: str) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: User(
            user_id=7, username="u7", email="u7@neduet.edu.pk", role=role, is_active=True)
        app.dependency_overrides[get_db] = lambda: None
        return TestClient(app)
    yield make
    app.dependency_overrides.clear()


FORBIDDEN = [
    # Students submit only
    ("Student", "post", "/api/v1/assignments", {"json": {"title": "A1"}}),
    ("Student", "patch", "/api/v1/assignments/1", {"json": {"title": "A1"}}),
    ("Student", "get", "/api/v1/assignments/1/submissions", {}),
    ("Student", "get", "/api/v1/submissions/1", {}),
    ("Student", "get", "/api/v1/functions/1", {}),
    ("Student", "post", "/api/v1/submissions/1/override", {"json": OVERRIDE}),
    ("Student", "post", "/api/v1/submissions/1/escalate", {"json": ESCALATE}),
    ("Student", "get", "/api/v1/submissions/1/review-actions", {}),
    # Instructors do not upload
    ("Instructor", "post", "/api/v1/assignments/1/submissions", {"files": PY_FILE}),
    ("Instructor", "get", "/api/v1/me/submissions", {}),
    # Admins read but never create, edit, upload or review
    ("Admin", "post", "/api/v1/assignments", {"json": {"title": "A1"}}),
    ("Admin", "patch", "/api/v1/assignments/1", {"json": {"title": "A1"}}),
    ("Admin", "post", "/api/v1/assignments/1/submissions", {"files": PY_FILE}),
    ("Admin", "get", "/api/v1/me/submissions", {}),
    ("Admin", "post", "/api/v1/submissions/1/override", {"json": OVERRIDE}),
    ("Admin", "post", "/api/v1/submissions/1/escalate", {"json": ESCALATE}),
]


@pytest.mark.parametrize("role, method, path, kwargs", FORBIDDEN)
def test_sr04_wrong_role_gets_403(as_role, role, method, path, kwargs):
    r = getattr(as_role(role), method)(path, **kwargs)
    assert r.status_code == 403, r.text
    assert r.json() == {"error": {"code": "FORBIDDEN", "message": "Your role is not allowed to do this."}}


@pytest.mark.parametrize("role, path", [
    ("Student", "/api/v1/assignments"), ("Instructor", "/api/v1/assignments"), ("Admin", "/api/v1/assignments"),
    ("Student", "/api/v1/me/submissions"),
])
def test_sr04_allowed_role_passes_role_check(as_role, role, path):
    assert as_role(role).get(path).status_code == 501  # reaches the (not yet built) handler


def _request(authorization: str | None = None) -> Request:
    headers = [(b"authorization", authorization.encode())] if authorization else []
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.5", 1234)})


def _token(user_id: int, role: str = "Student") -> str:
    return create_access_token(user_id, role, settings.jwt_secret, 60)


def test_nfr04_rate_limit_key_is_the_user_not_the_token():
    first, second = _token(42), _token(42, "Student")
    assert client_key(_request(f"Bearer {first}")) == "user:42"
    assert client_key(_request(f"Bearer {second}")) == "user:42"  # logging in again shares the limit
    assert client_key(_request(f"Bearer {_token(43)}")) == "user:43"


def test_nfr04_rate_limit_key_fallbacks():
    assert client_key(_request()) == "ip:10.0.0.5"
    forged = client_key(_request("Bearer not-a-real-token"))
    assert forged.startswith("tok:") and "not-a-real-token" not in forged
