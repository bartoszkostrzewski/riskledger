from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.audit.models import AuditLog
from app.core.authz import ensure
from app.core.errors import Forbidden
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action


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
