"""Administrative user and role management unit tests (SR-05, UC-14)."""
from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.database import get_db
from app.main import app
from app.models import User
from app.schemas.admin import CreateUserRequest
from app.services import admin as service


def make_admin(user_id=1, username="admin1") -> User:
    return User(user_id=user_id, username=username, email="admin1@neduet.edu.pk",
                role="Admin", is_active=True, created_at=datetime.now(UTC))


def make_user(user_id=2, username="inst2", role="Instructor", is_active=True) -> User:
    return User(user_id=user_id, username=username, email=f"{username}@neduet.edu.pk",
                role=role, is_active=is_active, created_at=datetime.now(UTC))


# --- Service Unit Tests ---

def test_admin_cannot_change_own_role():
    admin = make_admin(user_id=1)
    db = MagicMock()
    with pytest.raises(AppError) as exc:
        service.update_user_role(db, target_user_id=1, new_role="Instructor", acting_admin=admin)
    assert exc.value.status_code == 409
    assert exc.value.code == "CANNOT_CHANGE_OWN_ACCOUNT"


def test_admin_cannot_deactivate_self():
    admin = make_admin(user_id=1)
    db = MagicMock()
    with pytest.raises(AppError) as exc:
        service.deactivate_user(db, target_user_id=1, acting_admin=admin)
    assert exc.value.status_code == 409
    assert exc.value.code == "CANNOT_CHANGE_OWN_ACCOUNT"


def test_update_nonexistent_user_returns_404():
    admin = make_admin(user_id=1)
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(AppError) as exc:
        service.update_user_role(db, target_user_id=999, new_role="Instructor", acting_admin=admin)
    assert exc.value.status_code == 404
    assert exc.value.code == "USER_NOT_FOUND"


def test_deactivate_nonexistent_user_returns_404():
    admin = make_admin(user_id=1)
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(AppError) as exc:
        service.deactivate_user(db, target_user_id=999, acting_admin=admin)
    assert exc.value.status_code == 404
    assert exc.value.code == "USER_NOT_FOUND"


def test_create_user_invalid_email_domain():
    admin = make_admin(user_id=1)
    db = MagicMock()
    req = CreateUserRequest(username="testuser", email="test@gmail.com",
                            password="password123", role="Student")
    with pytest.raises(AppError) as exc:
        service.create_user(db, req, acting_admin=admin)
    assert exc.value.status_code == 422
    assert exc.value.code == "INVALID_EMAIL_DOMAIN"


def test_create_user_success():
    admin = make_admin(user_id=1)
    db = MagicMock()
    db.scalar.return_value = 0  # neither username nor email taken

    req = CreateUserRequest(username="newinst", email="newinst@neduet.edu.pk",
                            password="password123", role="Instructor")
    user = service.create_user(db, req, acting_admin=admin)
    assert user.username == "newinst"
    assert user.role == "Instructor"
    assert user.is_active is True
    db.add.assert_called_once()
    db.commit.assert_called_once()


def test_update_user_role_success():
    admin = make_admin(user_id=1)
    target = make_user(user_id=2, role="Student")
    db = MagicMock()
    db.get.return_value = target

    updated = service.update_user_role(db, target_user_id=2, new_role="Instructor", acting_admin=admin)
    assert updated.role == "Instructor"
    db.commit.assert_called_once()


def test_deactivate_user_success():
    admin = make_admin(user_id=1)
    target = make_user(user_id=2, is_active=True)
    db = MagicMock()
    db.get.return_value = target

    updated = service.deactivate_user(db, target_user_id=2, acting_admin=admin)
    assert updated.is_active is False
    db.commit.assert_called_once()


# --- Endpoint Route Tests ---

@pytest.fixture
def admin_client():
    admin = make_admin(user_id=1)
    app.dependency_overrides[get_current_user] = lambda: admin
    mock_db = MagicMock()
    app.dependency_overrides[get_db] = lambda: mock_db
    client = TestClient(app)
    client.mock_db = mock_db
    yield client
    app.dependency_overrides.clear()


def test_admin_list_users_endpoint(admin_client):
    admin_client.mock_db.scalars.return_value.all.return_value = [
        make_admin(1), make_user(2, "inst1", "Instructor")
    ]
    r = admin_client.get("/api/v1/admin/users")
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 2
    assert data[0]["username"] == "admin1"
    assert data[1]["username"] == "inst1"


def test_admin_create_user_endpoint(admin_client):
    admin_client.mock_db.scalar.return_value = 0

    def fake_refresh(u):
        u.user_id = 42
        u.created_at = datetime.now(UTC)
    admin_client.mock_db.refresh.side_effect = fake_refresh

    payload = {
        "username": "prof_ali",
        "email": "prof_ali@neduet.edu.pk",
        "password": "password123",
        "role": "Instructor",
    }
    r = admin_client.post("/api/v1/admin/users", json=payload)
    assert r.status_code == 201
    assert r.json()["user_id"] == 42
    assert r.json()["username"] == "prof_ali"
    assert r.json()["role"] == "Instructor"


def test_admin_change_own_role_endpoint_returns_409(admin_client):
    r = admin_client.patch("/api/v1/admin/users/1/role", json={"role": "Instructor"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CANNOT_CHANGE_OWN_ACCOUNT"


def test_admin_deactivate_self_endpoint_returns_409(admin_client):
    r = admin_client.post("/api/v1/admin/users/1/deactivate")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CANNOT_CHANGE_OWN_ACCOUNT"


def test_create_user_refuses_a_password_of_only_spaces():
    with pytest.raises(ValidationError, match="only spaces"):
        CreateUserRequest(username="inst9", email="inst9@neduet.edu.pk", password=" " * 8, role="Instructor")
