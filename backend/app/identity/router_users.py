from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity import service
from app.identity.dependencies import permit
from app.identity.models import User
from app.identity.schemas import UserCreate, UserDirectoryEntry, UserRead, UserUpdate
from app.permissions import Action

# Brak DELETE: konta dezaktywujemy (is_active = false), bo do użytkowników odwołują się
# aktywa, ryzyka, plany i audit log.
router = APIRouter(prefix="/api/v1/users", tags=["users"])

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[UserRead])
def list_users(user: Annotated[User, Depends(permit(Action.USER_LIST))], db: Db):
    return [service.present(u, user) for u in service.list_users(db, user)]


@router.get("/directory", response_model=list[UserDirectoryEntry])
def user_directory(user: Annotated[User, Depends(permit(Action.USER_DIRECTORY))], db: Db):
    """Imię, nazwisko i rola wszystkich kont – do wyboru właściciela aktywa lub wykonawcy zadania."""
    return service.list_directory(db, user)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, user: Annotated[User, Depends(permit(Action.USER_CREATE))], db: Db):
    return service.present(service.create_user(db, user, payload), user)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, user: Annotated[User, Depends(permit(Action.USER_READ))], db: Db):
    return service.present(service.get_user(db, user, user_id), user)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, user: Annotated[User, Depends(permit(Action.USER_UPDATE))], db: Db):
    return service.present(service.update_user(db, user, user_id, payload), user)
