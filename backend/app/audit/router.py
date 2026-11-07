from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.dependencies import require_roles
from app.core.database import get_db
from app.audit.models import AuditLog
from app.identity.models import Role
from app.audit.schemas import AuditLogRead

# Tylko odczyt: brak POST/PATCH/DELETE, wpisy powstają wyłącznie jako skutek innych operacji.
router = APIRouter(
    prefix="/api/v1/audit-log",
    tags=["audit"],
    dependencies=[Depends(require_roles(Role.ADMIN, Role.RISK_MANAGER))],
)

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AuditLogRead])
def list_audit_log(
    db: Db,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_id: int | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Najnowsze wpisy jako pierwsze. Filtry łączą się warunkiem AND."""
    query = select(AuditLog).order_by(AuditLog.id.desc())
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        query = query.where(AuditLog.actor_id == actor_id)
    return db.scalars(query.offset(skip).limit(limit)).all()
