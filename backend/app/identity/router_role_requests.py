from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity import role_requests as service
from app.identity.dependencies import permit
from app.identity.models import RoleRequestStatus, User
from app.identity.schemas import RoleRequestApprove, RoleRequestCreate, RoleRequestRead, RoleRequestReject
from app.permissions import Action

# Role uprzywilejowane (Risk Manager, Zarząd, Audytor): admin składa wniosek, członek zarządu decyduje.
router = APIRouter(prefix="/api/v1/role-requests", tags=["role-requests"])

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[RoleRequestRead])
def list_role_requests(
    user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_LIST))], db: Db, status: RoleRequestStatus | None = None,
):
    return service.list_requests(db, user, status=status)


@router.post("", response_model=RoleRequestRead, status_code=status.HTTP_201_CREATED)
def create_role_request(payload: RoleRequestCreate, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_CREATE))], db: Db):
    return service.create_request(db, user, payload)


@router.post("/{request_id}/approve", response_model=RoleRequestRead)
def approve_role_request(
    request_id: int, payload: RoleRequestApprove, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_APPROVE))], db: Db,
):
    """Zatwierdza wniosek i zmienia rolę w jednej transakcji. Rozpatruje członek zarządu inny niż osoba z wniosku."""
    return service.approve(db, user, request_id, payload)


@router.post("/{request_id}/reject", response_model=RoleRequestRead)
def reject_role_request(
    request_id: int, payload: RoleRequestReject, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_REJECT))], db: Db,
):
    return service.reject(db, user, request_id, payload)
