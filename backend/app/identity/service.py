"""Operacje na kontach użytkowników (transakcyjne, z wpisem w audit logu)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import recorder as audit
from app.audit.models import AuditAction
from app.core.authz import ensure
from app.core.errors import BadRequest, Conflict, NotFound
from app.identity import passwords
from app.identity.dependencies import subject_of
from app.identity.models import Role, User
from app.identity.schemas import UserCreate, UserUpdate
from app.permissions import Action, UserFacts

NOT_FOUND = "Nie znaleziono użytkownika"


def facts_of(user: User) -> UserFacts:
    return UserFacts(id=user.id, role=user.role, is_active=user.is_active)


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound(NOT_FOUND)
    return user


def list_users(db: Session, actor: User) -> list[User]:
    ensure(subject_of(actor), Action.USER_LIST)
    return db.scalars(select(User).order_by(User.id)).all()


def get_user(db: Session, actor: User, user_id: int) -> User:
    user = _get(db, user_id)
    ensure(subject_of(actor), Action.USER_READ, facts_of(user), not_found=NOT_FOUND)
    return user


def create_user(db: Session, actor: User, payload: UserCreate) -> User:
    ensure(subject_of(actor), Action.USER_CREATE)
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise Conflict("Użytkownik o tym adresie e-mail już istnieje")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        hashed_password=passwords.hash_password(payload.password),
    )
    db.add(user)
    audit.record(db, actor=actor, action=AuditAction.CREATE, entity=user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, actor: User, user_id: int, payload: UserUpdate) -> User:
    user = _get(db, user_id)
    ensure(subject_of(actor), Action.USER_UPDATE, facts_of(user))
    before = audit.snapshot(user)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    # Chroni przed zablokowaniem systemu: admin nie może sam sobie odebrać dostępu.
    if user.id == actor.id and (changes.get("is_active") is False or changes.get("role", Role.ADMIN) != Role.ADMIN):
        raise BadRequest("Nie możesz dezaktywować swojego konta ani odebrać sobie roli admin")

    if "password" in changes:
        user.hashed_password = passwords.hash_password(changes.pop("password"))
    for field, value in changes.items():
        setattr(user, field, value)
    audit.record(db, actor=actor, action=AuditAction.UPDATE, entity=user, before=before)
    db.commit()
    db.refresh(user)
    return user
