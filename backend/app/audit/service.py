"""Audit log: zapis wpisów z serwisów (łącznik ORM ↔ audit/diff.py) i odczyt dziennika.

Wpis trafia do tej samej sesji co zmiana, więc zapisuje się w tym samym commicie:
albo jest i zmiana, i wpis, albo nie ma żadnego z nich.
"""
from typing import Any

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app import permissions
from app.audit import diff as audit_diff
from app.audit.models import AuditAction, AuditLog
from app.core.database import Base
from app.core.errors import Forbidden, ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action

# Pola techniczne, które tylko zaśmiecałyby diff (id jest i tak w entity_id).
IGNORED_FIELDS = frozenset({"id", "created_at", "updated_at"})
SYSTEM_ACTOR = "system"


# ───────────────────────────── Zapis ─────────────────────────────
def snapshot(entity: Base) -> dict[str, Any]:
    """Stan kolumn encji jako słownik JSON. Przy edycji wywołaj PRZED zmianą pól."""
    return {
        attr.key: audit_diff.to_jsonable(getattr(entity, attr.key))
        for attr in inspect(entity).mapper.column_attrs
        if attr.key not in IGNORED_FIELDS
    }


def record(
    db: Session,
    *,
    actor: User | None,
    action: AuditAction,
    entity: Base,
    before: dict[str, Any] | None = None,
) -> AuditLog | None:
    """Dodaje wpis do sesji (bez commita). Edycja bez faktycznych zmian nie jest logowana.

    actor=None oznacza operację systemową (np. z CLI na serwerze): autor zapisany jako „system”.
    """
    db.flush()   # nadaje id nowym encjom, zanim je zapiszemy w logu
    changes = audit_diff.diff(before or {}, snapshot(entity))
    if action == AuditAction.UPDATE and not changes:
        return None
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else SYSTEM_ACTOR,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        changes=changes,
    )
    db.add(entry)
    return entry


# ───────────────────────────── Odczyt ─────────────────────────────
def list_entries(
    db: Session, user: User, *,
    entity_type: str | None, entity_id: int | None, actor_id: int | None, skip: int, limit: int,
) -> list[AuditLog]:
    subject = subject_of(user)
    ensure(subject, Action.AUDIT_READ_OWN)
    if not permissions.authorize(subject, Action.AUDIT_READ):
        # Bez prawa do pełnego dziennika widać wyłącznie własne działania.
        if actor_id not in (None, user.id):
            raise Forbidden("Możesz przeglądać tylko historię własnych działań. Pełny audit log czyta Audytor")
        actor_id = user.id

    query = select(AuditLog).order_by(AuditLog.id.desc())
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        query = query.where(AuditLog.actor_id == actor_id)
    return db.scalars(query.offset(skip).limit(limit)).all()
