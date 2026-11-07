from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.models import AuditLog
from app.core.authz import ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action


def list_entries(
    db: Session, user: User, *,
    entity_type: str | None, entity_id: int | None, actor_id: int | None, skip: int, limit: int,
) -> list[AuditLog]:
    ensure(subject_of(user), Action.AUDIT_READ)
    query = select(AuditLog).order_by(AuditLog.id.desc())
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        query = query.where(AuditLog.actor_id == actor_id)
    return db.scalars(query.offset(skip).limit(limit)).all()
