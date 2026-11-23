import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.errors import AppError, not_implemented, register_error_handlers
from app.main import app
from app.models import User
from app.rate_limit import RateLimiter, make_rate_limit
from app.schemas.submissions import StudentSubmissionOut, SubmissionStatusOut
from scripts.export_openapi import CONTRACT_PATH, render

client = TestClient(app)


@pytest.fixture
def authed():
    """Client whose requests count as a logged-in instructor, without touching the database."""
    app.dependency_overrides[get_current_user] = lambda: User(user_id=1, username="inst1",
                                                               email="inst1@neduet.edu.pk", role="Instructor")
    yield TestClient(app)
    app.dependency_overrides.pop(get_current_user, None)


def test_committed_contract_matches_code():
    """Fails when an endpoint changed but docs/api/openapi.json was not regenerated."""
    assert CONTRACT_PATH.read_text(encoding="utf-8") == render(), \
        "Run `python -m scripts.export_openapi` from Backend/ and commit docs/api/openapi.json"


def test_contract_lists_every_endpoint():
    paths = app.openapi()["paths"]
    expected = {
        ("post", "/api/v1/auth/register"), ("post", "/api/v1/auth/login"), ("get", "/api/v1/auth/me"),
        ("get", "/api/v1/assignments"), ("post", "/api/v1/assignments"),
        ("get", "/api/v1/assignments/{assignment_id}"), ("patch", "/api/v1/assignments/{assignment_id}"),
        ("delete", "/api/v1/assignments/{assignment_id}"),
        ("post", "/api/v1/assignments/{assignment_id}/submissions"),
        ("get", "/api/v1/assignments/{assignment_id}/submissions"),
        ("get", "/api/v1/me/submissions"), ("get", "/api/v1/submissions/{submission_id}/status"),
        ("get", "/api/v1/submissions/{submission_id}"), ("get", "/api/v1/functions/{function_id}"),
        ("post", "/api/v1/submissions/{submission_id}/override"),
        ("post", "/api/v1/submissions/{submission_id}/escalate"),
        ("get", "/api/v1/submissions/{submission_id}/review-actions"),
    }
    actual = {(m, p) for p, ops in paths.items() for m in ops}
    assert expected <= actual


def test_protected_routes_declare_bearer_auth():
    op = app.openapi()["paths"]["/api/v1/assignments"]["get"]
    assert op["security"] == [{"HTTPBearer": []}]


def test_sr04_protected_route_without_token_returns_401():
    r = client.get("/api/v1/assignments")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHENTICATED"
    assert r.headers["WWW-Authenticate"] == "Bearer"


def test_unbuilt_endpoint_returns_501_in_standard_format():
    r = TestClient(_mini_app()).get("/unbuilt")
    assert r.status_code == 501
    assert r.json() == {"error": {"code": "NOT_IMPLEMENTED", "message": "This endpoint is not implemented yet."}}


@pytest.mark.parametrize("path, message", [
    ("/api/v1/assignments/99999999999", "Assignment not found."),
    ("/api/v1/submissions/99999999999/status", "Submission not found."),
    ("/api/v1/functions/2147483648", "Function not found."),
    ("/api/v1/assignments/0", "Assignment not found."),
])
def test_ids_that_cannot_exist_are_not_found_not_a_crash(authed, path, message):
    """Larger than the database's integer type used to reach PostgreSQL and fail with 500."""
    r = authed.get(path)
    assert r.status_code == 404 and r.json()["error"] == {"code": "NOT_FOUND", "message": message}


def test_unknown_route_uses_standard_format():
    r = client.get("/api/v1/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_sr02_short_password_rejected_without_echoing_it():
    r = client.post("/api/v1/auth/register",
                    json={"username": "CS-086", "email": "a@neduet.edu.pk", "password": "short7!"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "Password must be at least 8 characters."
    assert "short7!" not in r.text


def test_validation_messages_are_plain_english_in_field_order():
    r = client.post("/api/v1/auth/register", json={"username": "a b", "email": "bad", "password": ""})
    assert r.json()["error"]["message"] == (
        "Username can only use letters, numbers, dots (.), dashes (-) and underscores (_). "
        "Enter a valid e-mail address, such as name@neduet.edu.pk. Password must be at least 8 characters.")
    r = client.post("/api/v1/auth/login", json={"username": ""})
    assert r.json()["error"]["message"] == "Username is required. Password is required."


def test_sr02_malformed_email_rejected():
    r = client.post("/api/v1/auth/register",
                    json={"username": "CS-086", "email": "not-an-email", "password": "longenough"})
    assert r.status_code == 422


def test_sr23_blank_remark_rejected(authed):
    r = authed.post("/api/v1/submissions/1/override", json={"new_verdict": "Human", "remark": "   "})
    assert r.status_code == 422 and r.json()["error"]["message"] == "Remark is required."


def _mini_app() -> FastAPI:
    mini = FastAPI(dependencies=[Depends(make_rate_limit(RateLimiter(max_requests=1)))])
    register_error_handlers(mini)

    @mini.get("/ok")
    def ok():
        return {}

    @mini.get("/boom")
    def boom():
        raise RuntimeError("secret student code here")

    @mini.get("/unbuilt")
    def unbuilt():
        not_implemented()

    @mini.get("/conflict")
    def conflict():
        raise AppError(409, "DUPLICATE_SUBMISSION", "This file was already submitted.")

    return mini


def test_nfr04_rate_limit_uses_standard_format_and_keeps_retry_after():
    c = TestClient(_mini_app())
    c.get("/ok")
    r = c.get("/ok")
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "TOO_MANY_REQUESTS"
    assert "Retry-After" in r.headers


def test_app_error_maps_to_status_and_code():
    r = TestClient(_mini_app()).get("/conflict", headers={"Authorization": "Bearer x"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_SUBMISSION"


def test_nfr16_internal_error_is_generic():
    r = TestClient(_mini_app(), raise_server_exceptions=False).get("/boom", headers={"Authorization": "Bearer y"})
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret" not in r.text


@pytest.mark.parametrize("model", [StudentSubmissionOut, SubmissionStatusOut])
def test_student_views_have_no_analysis_fields(model):
    leaked = {"aggregate_verdict", "aggregate_confidence", "plagiarism_score", "functions"}
    assert leaked.isdisjoint(model.model_fields)
