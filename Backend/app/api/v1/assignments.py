from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, InstructorUser, requires_login
from app.core.errors import not_implemented
from app.schemas.assignments import AssignmentCreate, AssignmentOut, AssignmentUpdate
from app.schemas.common import error_responses
from app.services import access

router = APIRouter(prefix="/assignments", tags=["assignments"], dependencies=requires_login)


@router.get("", response_model=list[AssignmentOut], responses=error_responses(401))
def list_assignments(user: CurrentUser) -> list[AssignmentOut]:
    """Students: every assignment (to choose one for upload). Instructors: only their own. Admins: all."""
    not_implemented()


@router.post("", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED,
             responses=error_responses(401, 403, 422))
def create_assignment(body: AssignmentCreate, user: InstructorUser) -> AssignmentOut:
    """Instructors only (SR-25); 403 `FORBIDDEN` for other roles. The caller becomes the owner."""
    not_implemented()


@router.get("/{assignment_id}", response_model=AssignmentOut, responses=error_responses(401, 404))
def get_assignment(assignment_id: int, user: CurrentUser, db: DbSession) -> AssignmentOut:
    """404 for an instructor asking for another instructor's assignment (SR-04)."""
    access.assignment_for_view(db, user, assignment_id)
    not_implemented()


@router.patch("/{assignment_id}", response_model=AssignmentOut,
              responses=error_responses(401, 403, 404, 422))
def update_assignment(assignment_id: int, body: AssignmentUpdate, user: InstructorUser,
                      db: DbSession) -> AssignmentOut:
    """Owner instructor only (SR-25). 403 `FORBIDDEN` for other roles; 404 if it is not yours (SR-04)."""
    access.assignment_for_edit(db, user, assignment_id)
    not_implemented()
