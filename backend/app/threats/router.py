from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.listing import PAGED_RESPONSES, TOTAL_HEADER
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action
from app.threats import service
from app.threats.models import ThreatSource
from app.threats.schemas import ThreatCreate, ThreatRead, ThreatSort, ThreatUpdate

# Brak DELETE: ryzyka odwołują się do zagrożeń (FK RESTRICT), więc zagrożenia archiwizujemy.
router = APIRouter(prefix="/api/v1/threats", tags=["threats"])

Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=ThreatRead, status_code=status.HTTP_201_CREATED)
def create_threat(payload: ThreatCreate, user: Annotated[User, Depends(permit(Action.THREAT_CREATE))], db: Db):
    return service.present(service.create_threat(db, user, payload), user)


@router.get("", response_model=list[ThreatRead], responses=PAGED_RESPONSES)
def list_threats(
    user: Annotated[User, Depends(permit(Action.THREAT_LIST))],
    db: Db,
    response: Response,
    source: ThreatSource | None = None,
    include_archived: bool = False,
    q: Annotated[str | None, Query(max_length=100, description="Fragment kodu, nazwy lub opisu")] = None,
    sort: ThreatSort = "code",
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Domyślnie po kodzie (zagrożenia bez kodu na końcu). Liczba wszystkich pasujących w `X-Total-Count`."""
    page = service.browse_threats(db, user, source=source, include_archived=include_archived, q=q, sort=sort,
                                  skip=skip, limit=limit)
    response.headers[TOTAL_HEADER] = str(page.total)
    return page.items


@router.get("/{threat_id}", response_model=ThreatRead)
def get_threat(threat_id: int, user: CurrentUser, db: Db):
    return service.present(service.get_threat(db, user, threat_id), user)


@router.patch("/{threat_id}", response_model=ThreatRead)
def update_threat(threat_id: int, payload: ThreatUpdate, user: Annotated[User, Depends(permit(Action.THREAT_UPDATE))], db: Db):
    return service.present(service.update_threat(db, user, threat_id, payload), user)


@router.post("/{threat_id}/archive", response_model=ThreatRead)
def archive_threat(threat_id: int, user: Annotated[User, Depends(permit(Action.THREAT_ARCHIVE))], db: Db):
    """Zarchiwizowane zagrożenie znika z katalogu, ale istniejące ryzyka nadal je wskazują."""
    return service.present(service.set_archived(db, user, threat_id, archived=True), user)


@router.post("/{threat_id}/restore", response_model=ThreatRead)
def restore_threat(threat_id: int, user: Annotated[User, Depends(permit(Action.THREAT_RESTORE))], db: Db):
    return service.present(service.set_archived(db, user, threat_id, archived=False), user)
