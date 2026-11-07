from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action
from app.threats import service
from app.threats.models import ThreatSource
from app.threats.schemas import ThreatCreate, ThreatRead, ThreatUpdate

# Brak DELETE: ryzyka odwołują się do zagrożeń (FK RESTRICT), więc zagrożenia archiwizujemy.
router = APIRouter(prefix="/api/v1/threats", tags=["threats"])

Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=ThreatRead, status_code=status.HTTP_201_CREATED)
def create_threat(payload: ThreatCreate, user: Annotated[User, Depends(permit(Action.THREAT_CREATE))], db: Db):
    return service.create_threat(db, user, payload)


@router.get("", response_model=list[ThreatRead])
def list_threats(
    user: Annotated[User, Depends(permit(Action.THREAT_LIST))],
    db: Db,
    source: ThreatSource | None = None,
    include_archived: bool = False,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Katalog posortowany po kodzie (zagrożenia bez kodu na końcu)."""
    return service.list_threats(db, user, source=source, include_archived=include_archived, skip=skip, limit=limit)


@router.get("/{threat_id}", response_model=ThreatRead)
def get_threat(threat_id: int, user: CurrentUser, db: Db):
    return service.get_threat(db, user, threat_id)


@router.patch("/{threat_id}", response_model=ThreatRead)
def update_threat(threat_id: int, payload: ThreatUpdate, user: Annotated[User, Depends(permit(Action.THREAT_UPDATE))], db: Db):
    return service.update_threat(db, user, threat_id, payload)


@router.post("/{threat_id}/archive", response_model=ThreatRead)
def archive_threat(threat_id: int, user: Annotated[User, Depends(permit(Action.THREAT_ARCHIVE))], db: Db):
    """Zarchiwizowane zagrożenie znika z katalogu, ale istniejące ryzyka nadal je wskazują."""
    return service.set_archived(db, user, threat_id, archived=True)


@router.post("/{threat_id}/restore", response_model=ThreatRead)
def restore_threat(threat_id: int, user: Annotated[User, Depends(permit(Action.THREAT_RESTORE))], db: Db):
    return service.set_archived(db, user, threat_id, archived=False)
