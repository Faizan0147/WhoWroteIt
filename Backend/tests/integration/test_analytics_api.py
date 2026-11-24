"""Analytics API integration tests against PostgreSQL (SR-32, UC-10)."""
import pytest
from sqlalchemy import Connection, text

from app.config import settings
from app.core.security import create_access_token


def _user(conn: Connection, username: str, role: str) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES (:u, :e, 'x', :r) RETURNING user_id"),
                        {"u": username, "e": f"{username}@neduet.edu.pk", "r": role}).scalar_one()


@pytest.fixture
def as_user(client, conn):
    made: dict[str, int] = {}

    def make(name: str, role: str = "Instructor"):
        if name not in made:
            made[name] = _user(conn, name, role)
        headers = {"Authorization": "Bearer " + create_access_token(made[name], role, settings.jwt_secret, 60)}

        def call(method: str, path: str = "", **kwargs):
            return getattr(client, method)("/api/v1/analytics/report" + path, headers=headers, **kwargs)
        call.user_id = made[name]
        return call
    return make


def test_empty_analytics_report(as_user):
    r = as_user("inst1")("get")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["is_empty"] is True
    assert data["total_submissions"] == 0
    assert "No submissions" in data["message"]


def test_invalid_date_range_returns_422(as_user):
    r = as_user("inst1")("get", params={"date_from": "2026-11-20", "date_to": "2026-11-10"})
    assert r.status_code == 422, r.text
    assert r.json()["error"] == {"code": "INVALID_DATE_RANGE",
                                 "message": "The start date must be on or before the end date."}


def test_other_instructor_assignment_returns_404(as_user, conn):
    other_id = _user(conn, "inst2", "Instructor")
    assign_id = conn.execute(
        text("INSERT INTO assignments (title, instructor_id) VALUES ('Lab 1', :i) RETURNING assignment_id"),
        {"i": other_id}
    ).scalar_one()

    r = as_user("inst1")("get", params={"assignment_id": assign_id})
    assert r.status_code == 404, r.text
