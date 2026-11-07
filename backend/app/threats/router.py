from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import recorder as audit
from app.identity.dependencies import CurrentUser, require_roles
from app.core.database import get_db
from app.audit.models import AuditAction
from app.identity.models import Role, User
from app.threats.models import Threat, ThreatSource
from app.threats.schemas import ThreatCreate, ThreatRead, ThreatUpdate

# Brak DELETE: ryzyka odwołują się do zagrożeń (FK RESTRICT), więc zagrożenia archiwizujemy.
router = APIRouter(prefix="/api/v1/threats", tags=["threats"])

# Katalog zagrożeń jest wspólny dla całej organizacji, więc zmienia go admin albo Risk Manager.
ThreatEditor = Annotated[User, Depends(require_roles(Role.ADMIN, Role.RISK_MANAGER))]
Db = Annotated[Session, Depends(get_db)]


def _get_or_404(db: Session, threat_id: int) -> Threat:
    threat = db.get(Threat, threat_id)
    if threat is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zagrożenia")
    return threat


def _ensure_unique(db: Session, *, code: str | None, name: str | None, exclude_id: int | None = None) -> None:
    """Czytelny błąd 409 zamiast IntegrityError z bazy (UNIQUE na code i name)."""
    for column, value, label in ((Threat.code, code, "tym kodzie"), (Threat.name, name, "tej nazwie")):
        if value is None:
            continue
        query = select(Threat.id).where(column == value)
        if exclude_id is not None:
            query = query.where(Threat.id != exclude_id)
        if db.scalar(query) is not None:
            raise HTTPException(status_code=409, detail=f"Zagrożenie o {label} już istnieje")


@router.post("", response_model=ThreatRead, status_code=status.HTTP_201_CREATED)
def create_threat(payload: ThreatCreate, user: ThreatEditor, db: Db):
    _ensure_unique(db, code=payload.code, name=payload.name)
    threat = Threat(**payload.model_dump())
    db.add(threat)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=threat)
    db.commit()
    db.refresh(threat)
    return threat


@router.get("", response_model=list[ThreatRead])
def list_threats(
    _: CurrentUser,
    db: Db,
    source: ThreatSource | None = None,
    include_archived: bool = False,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Katalog posortowany po kodzie (zagrożenia bez kodu na końcu)."""
    query = select(Threat).order_by(Threat.code.is_(None), Threat.code, Threat.id)
    if source is not None:
        query = query.where(Threat.source == source)
    if not include_archived:
        query = query.where(Threat.archived_at.is_(None))
    return db.scalars(query.offset(skip).limit(limit)).all()


@router.get("/{threat_id}", response_model=ThreatRead)
def get_threat(threat_id: int, _: CurrentUser, db: Db):
    return _get_or_404(db, threat_id)


@router.patch("/{threat_id}", response_model=ThreatRead)
def update_threat(threat_id: int, payload: ThreatUpdate, user: ThreatEditor, db: Db):
    threat = _get_or_404(db, threat_id)
    if threat.archived_at is not None:
        raise HTTPException(status_code=409, detail="Zagrożenie jest zarchiwizowane. Przywróć je, aby edytować")
    changes = payload.model_dump(exclude_unset=True)
    _ensure_unique(db, code=changes.get("code"), name=changes.get("name"), exclude_id=threat.id)

    before = audit.snapshot(threat)
    for field, value in changes.items():
        setattr(threat, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=threat, before=before)
    db.commit()
    db.refresh(threat)
    return threat


@router.post("/{threat_id}/archive", response_model=ThreatRead)
def archive_threat(threat_id: int, user: ThreatEditor, db: Db):
    """Zarchiwizowane zagrożenie znika z katalogu, ale istniejące ryzyka nadal je wskazują."""
    threat = _get_or_404(db, threat_id)
    if threat.archived_at is not None:
        raise HTTPException(status_code=409, detail="Zagrożenie jest już zarchiwizowane")
    before = audit.snapshot(threat)
    threat.archived_at = datetime.now(timezone.utc)
    audit.record(db, actor=user, action=AuditAction.ARCHIVE, entity=threat, before=before)
    db.commit()
    db.refresh(threat)
    return threat


@router.post("/{threat_id}/restore", response_model=ThreatRead)
def restore_threat(threat_id: int, user: ThreatEditor, db: Db):
    threat = _get_or_404(db, threat_id)
    if threat.archived_at is None:
        raise HTTPException(status_code=409, detail="Zagrożenie nie jest zarchiwizowane")
    before = audit.snapshot(threat)
    threat.archived_at = None
    audit.record(db, actor=user, action=AuditAction.RESTORE, entity=threat, before=before)
    db.commit()
    db.refresh(threat)
    return threat
