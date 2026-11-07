from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.audit import service
from app.audit.schemas import AuditLogRead
from app.core.database import get_db
from app.identity.dependencies import permit
from app.identity.models import User
from app.permissions import Action

# Tylko odczyt: brak POST/PATCH/DELETE, wpisy powstają wyłącznie jako skutek innych operacji.
router = APIRouter(prefix="/api/v1/audit-log", tags=["audit"])

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AuditLogRead])
def list_audit_log(
    user: Annotated[User, Depends(permit(Action.AUDIT_READ_OWN))],
    db: Db,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_id: int | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Najnowsze wpisy jako pierwsze. Filtry łączą się warunkiem AND.

    Pełny dziennik widzi audytor; pracownik dostaje wyłącznie wpisy o własnych działaniach.
    """
    return service.list_entries(
        db, user, entity_type=entity_type, entity_id=entity_id, actor_id=actor_id, skip=skip, limit=limit,
    )
