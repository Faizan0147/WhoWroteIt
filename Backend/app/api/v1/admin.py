from fastapi import APIRouter, status

from app.api.deps import AdminUser, DbSession, requires_login
from app.schemas.admin import AdminUserOut, CreateUserRequest, UpdateRoleRequest
from app.schemas.common import error_responses
from app.services import admin as service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=requires_login)


@router.get("/users", response_model=list[AdminUserOut], responses=error_responses(401, 403))
def list_users(admin: AdminUser, db: DbSession) -> list[AdminUserOut]:
    """List all accounts (SR-05). Administrators only."""
    return [AdminUserOut.model_validate(u) for u in service.list_users(db)]


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED,
             responses=error_responses(401, 403, 409, 422))
def create_user(body: CreateUserRequest, admin: AdminUser, db: DbSession) -> AdminUserOut:
    """Create a user account of any role (SR-05). Administrators only."""
    return AdminUserOut.model_validate(service.create_user(db, body, admin))


@router.patch("/users/{user_id}/role", response_model=AdminUserOut,
              responses=error_responses(401, 403, 404, 409))
def update_user_role(user_id: int, body: UpdateRoleRequest, admin: AdminUser, db: DbSession) -> AdminUserOut:
    """Change a user's role (SR-05). Administrators cannot change their own role."""
    return AdminUserOut.model_validate(service.update_user_role(db, user_id, body.role, admin))


@router.post("/users/{user_id}/deactivate", response_model=AdminUserOut,
             responses=error_responses(401, 403, 404, 409))
def deactivate_user(user_id: int, admin: AdminUser, db: DbSession) -> AdminUserOut:
    """Deactivate a user account (SR-05). Administrators cannot deactivate their own account."""
    return AdminUserOut.model_validate(service.deactivate_user(db, user_id, admin))
