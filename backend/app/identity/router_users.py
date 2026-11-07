from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import recorder as audit
from app.identity.dependencies import require_roles
from app.core.database import get_db
from app.audit.models import AuditAction
from app.identity.models import Role, User
from app.identity.schemas import UserCreate, UserRead, UserUpdate
from app.identity import passwords

# Zarządzanie kontami tylko dla administratora. Brak DELETE: konta dezaktywujemy (is_active = false),
# bo do użytkowników odwołują się aktywa, ryzyka i plany, a później także audit log.
router = APIRouter(
    prefix="/api/v1/users",
    tags=["users"],
    dependencies=[Depends(require_roles(Role.ADMIN))],
)

AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]
Db = Annotated[Session, Depends(get_db)]


def _get_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika")
    return user


@router.get("", response_model=list[UserRead])
def list_users(db: Db):
    return db.scalars(select(User).order_by(User.id)).all()


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Db, current: AdminUser):
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=409, detail="Użytkownik o tym adresie e-mail już istnieje")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        hashed_password=passwords.hash_password(payload.password),
    )
    db.add(user)
    audit.record(db, actor=current, action=AuditAction.CREATE, entity=user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: Db):
    return _get_or_404(db, user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, db: Db, current: AdminUser):
    user = _get_or_404(db, user_id)
    before = audit.snapshot(user)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    # Chroni przed zablokowaniem systemu: admin nie może sam sobie odebrać dostępu.
    if user.id == current.id and (changes.get("is_active") is False or changes.get("role", Role.ADMIN) != Role.ADMIN):
        raise HTTPException(status_code=400, detail="Nie możesz dezaktywować swojego konta ani odebrać sobie roli admin")

    if "password" in changes:
        user.hashed_password = passwords.hash_password(changes.pop("password"))
    for field, value in changes.items():
        setattr(user, field, value)
    audit.record(db, actor=current, action=AuditAction.UPDATE, entity=user, before=before)
    db.commit()
    db.refresh(user)
    return user
