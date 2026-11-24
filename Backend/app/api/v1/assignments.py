from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession, Id, InstructorUser, requires_login
from app.schemas.assignments import AssignmentCreate, AssignmentOut, AssignmentUpdate
from app.schemas.common import error_responses
from app.services import access
from app.services import assignments as service

router = APIRouter(prefix="/assignments", tags=["assignments"], dependencies=requires_login)


@router.get("", response_model=list[AssignmentOut], responses=error_responses(401))
def list_assignments(user: CurrentUser, db: DbSession) -> list[AssignmentOut]:
    """Students: every assignment (to choose one for upload). Instructors: only their own. Admins: all.
    Open assignments first (soonest due, then undated), then past-due ones, most recently due first."""
    return [AssignmentOut.model_validate(a) for a in service.list_for(db, user)]


@router.post("", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED,
             responses=error_responses(401, 403, 409, 422))
def create_assignment(body: AssignmentCreate, user: InstructorUser, db: DbSession) -> AssignmentOut:
    """Instructors only (SR-25); 403 `FORBIDDEN` for other roles. The caller becomes the owner.
    409 `TITLE_TAKEN` if you already have one with this title (any case); 422 `DUE_DATE_IN_PAST`.
    Uploads after the due date are still accepted; results show the upload time."""
    return AssignmentOut.model_validate(service.create(db, user, body))


@router.get("/{assignment_id}", response_model=AssignmentOut, responses=error_responses(401, 404))
def get_assignment(assignment_id: Id, user: CurrentUser, db: DbSession) -> AssignmentOut:
    """404 for an instructor asking for another instructor's assignment (SR-04)."""
    return AssignmentOut.model_validate(access.assignment_for_view(db, user, assignment_id))


@router.patch("/{assignment_id}", response_model=AssignmentOut,
              responses=error_responses(401, 403, 404, 409, 422))
def update_assignment(assignment_id: Id, body: AssignmentUpdate, user: InstructorUser,
                      db: DbSession) -> AssignmentOut:
    """Owner instructor only (SR-25). 403 `FORBIDDEN` for other roles; 404 if it is not yours (SR-04);
    409 `TITLE_TAKEN`. Any due date may be set here, including a past one."""
    return AssignmentOut.model_validate(service.update(db, user, assignment_id, body))


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT,
               responses=error_responses(401, 403, 404, 409))
def delete_assignment(assignment_id: Id, user: InstructorUser, db: DbSession) -> Response:
    """Owner instructor only, and only while it has no submissions: 409 `HAS_SUBMISSIONS` otherwise (SR-29)."""
    service.delete(db, user, assignment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
