from dataclasses import asdict
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.audit import chain, service
from app.audit.schemas import AuditLogRead, AuditVerifyRead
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


@router.get("/verify", response_model=AuditVerifyRead)
def verify_audit_log(
    user: Annotated[User, Depends(permit(Action.AUDIT_VERIFY))],
    db: Db,
    checkpoint_entry_id: Annotated[int | None, Query(ge=1)] = None,
    checkpoint_hash: Annotated[str | None, Query(pattern="^[0-9a-f]{64}$")] = None,
):
    """Przelicza łańcuch hashy od pierwszego wpisu (tylko audytor).

    Podaj zapisany wcześniej checkpoint (`checkpoint_entry_id` + `checkpoint_hash`), żeby wykryć także
    usunięcie ostatnich wpisów albo przepisanie łańcucha od nowa. Każda weryfikacja zostaje w dzienniku
    jako `integrity_verified` (dowód regularnego przeglądu).
    """
    if (checkpoint_entry_id is None) != (checkpoint_hash is None):
        raise HTTPException(status_code=422, detail="Checkpoint wymaga obu pól: checkpoint_entry_id i checkpoint_hash")
    checkpoint = chain.Checkpoint(checkpoint_entry_id, checkpoint_hash) if checkpoint_entry_id else None
    result = service.verify_for(db, user, checkpoint)
    return AuditVerifyRead(
        **asdict(result), algorithm=chain.ALGORITHM, hash_version=chain.HASH_VERSION,
        verified_at=datetime.now(timezone.utc),
    )
