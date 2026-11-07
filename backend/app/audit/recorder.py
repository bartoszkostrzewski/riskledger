"""Zapis do audit logu z poziomu routerów (łącznik ORM ↔ audit/diff.py).

Wpis trafia do tej samej sesji co zmiana, więc zapisuje się w tym samym commicie:
albo jest i zmiana, i wpis, albo nie ma żadnego z nich.
"""
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.database import Base
from app.audit.models import AuditAction, AuditLog
from app.identity.models import User
from app.audit import diff as audit_svc

# Pola techniczne, które tylko zaśmiecałyby diff (id jest i tak w entity_id).
IGNORED_FIELDS = frozenset({"id", "created_at", "updated_at"})
SYSTEM_ACTOR = "system"


def snapshot(entity: Base) -> dict[str, Any]:
    """Stan kolumn encji jako słownik JSON. Przy edycji wywołaj PRZED zmianą pól."""
    return {
        attr.key: audit_svc.to_jsonable(getattr(entity, attr.key))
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
    changes = audit_svc.diff(before or {}, snapshot(entity))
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
