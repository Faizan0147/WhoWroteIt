"""Account lockout through the login API against PostgreSQL (SR-03, NFR-06)."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Connection, text

from app.core.security import hash_password

PASSWORD = "longenough1"


@pytest.fixture
def user_id(conn: Connection) -> int:
    return conn.execute(text("INSERT INTO users (username, email, password_hash, role) "
                             "VALUES ('CS-086', 'cs086@neduet.edu.pk', :h, 'Student') RETURNING user_id"),
                        {"h": hash_password(PASSWORD)}).scalar_one()


def login(client, password: str, username: str = "CS-086"):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def state(conn: Connection, user_id: int):
    return conn.execute(text("SELECT failed_login_count, locked_until FROM users WHERE user_id = :u"),
                        {"u": user_id}).one()


def test_sr03_four_failures_do_not_lock(client, conn, user_id):
    for _ in range(4):
        assert login(client, "wrong-password").json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert state(conn, user_id).failed_login_count == 4
    assert login(client, PASSWORD).status_code == 200


def test_sr03_fifth_failure_locks_for_30_minutes(client, conn, user_id):
    for _ in range(4):
        login(client, "wrong-password")
    r = login(client, "wrong-password")
    assert r.status_code == 403
    error = r.json()["error"]
    assert error["code"] == "ACCOUNT_LOCKED" and "30 minutes" in error["message"]
    row = state(conn, user_id)
    assert row.failed_login_count == 0
    remaining = row.locked_until - datetime.now(UTC)
    assert timedelta(minutes=29) < remaining <= timedelta(minutes=30)


def test_sr03_locked_account_refuses_even_the_right_password(client, conn, user_id):
    for _ in range(5):
        login(client, "wrong-password")
    for password in (PASSWORD, "wrong-password"):
        r = login(client, password)
        assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_LOCKED"
    assert state(conn, user_id).failed_login_count == 0   # attempts while locked are not counted


def test_sr03_lock_expires_and_login_clears_it(client, conn, user_id):
    conn.execute(text("UPDATE users SET locked_until = now() - interval '1 second' WHERE user_id = :u"),
                 {"u": user_id})
    assert login(client, PASSWORD).status_code == 200
    assert tuple(state(conn, user_id)) == (0, None)


def test_message_counts_down_the_minutes_left(client, conn, user_id):
    conn.execute(text("UPDATE users SET locked_until = now() + interval '61 seconds' WHERE user_id = :u"),
                 {"u": user_id})
    assert "2 minutes" in login(client, PASSWORD).json()["error"]["message"]
    conn.execute(text("UPDATE users SET locked_until = now() + interval '20 seconds' WHERE user_id = :u"),
                 {"u": user_id})
    assert "1 minute." in login(client, PASSWORD).json()["error"]["message"]


def test_sr03_only_consecutive_failures_count(client, conn, user_id):
    for _ in range(4):
        login(client, "wrong-password")
    assert login(client, PASSWORD).status_code == 200       # resets the count
    assert state(conn, user_id).failed_login_count == 0
    for _ in range(4):
        login(client, "wrong-password")
    assert login(client, PASSWORD).status_code == 200       # still not locked


def test_username_case_does_not_give_extra_attempts(client, user_id):
    for name in ("cs-086", "CS-086", "Cs-086", "cS-086"):
        login(client, "wrong-password", name)
    assert login(client, "wrong-password", "CS-086").json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_unknown_username_is_never_locked(client):
    for _ in range(6):
        assert login(client, "wrong-password", "nobody").json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_failed_logins_on_a_deactivated_account_still_count(client, conn, user_id):
    conn.execute(text("UPDATE users SET is_active = false WHERE user_id = :u"), {"u": user_id})
    for _ in range(5):
        login(client, "wrong-password")
    assert login(client, PASSWORD).json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_lockout_settings_are_configurable(client, conn, user_id, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "lockout_threshold", 2)
    monkeypatch.setattr(settings, "lockout_minutes", 5)
    login(client, "wrong-password")
    r = login(client, "wrong-password")
    assert r.json()["error"]["code"] == "ACCOUNT_LOCKED" and "5 minutes" in r.json()["error"]["message"]
