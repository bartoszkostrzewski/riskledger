from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import recorder as audit
from app.identity.dependencies import CurrentUser, require_roles
from app.core.database import get_db
from app.assets.models import Asset
from app.audit.models import AuditAction
from app.identity.models import Role, User
from app.assets.schemas import AssetCreate, AssetRead, AssetUpdate

# Brak DELETE: aktywa archiwizujemy, bo odwołują się do nich ryzyka, plany i audit log.
router = APIRouter(prefix="/api/v1/assets", tags=["assets"])

AssetEditor = Annotated[User, Depends(require_roles(Role.ADMIN, Role.RISK_MANAGER, Role.ASSET_OWNER))]
# Wycofanie aktywa z ewidencji zmienia obraz ryzyka całej organizacji, więc decyduje admin albo RM.
AssetCurator = Annotated[User, Depends(require_roles(Role.ADMIN, Role.RISK_MANAGER))]


def _get_or_404(db: Session, asset_id: int) -> Asset:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono aktywa")
    return asset


def _ensure_owner_exists(db: Session, owner_id: int | None) -> None:
    if owner_id is not None and db.get(User, owner_id) is None:
        raise HTTPException(status_code=404, detail="Właściciel (user) nie istnieje")


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, user: AssetEditor, db: Session = Depends(get_db)):
    data = payload.model_dump()
    # Właściciel aktywa rejestruje aktywa tylko na siebie; przypisanie komuś innemu to zadanie admina/RM.
    if user.role == Role.ASSET_OWNER:
        if data["owner_id"] not in (None, user.id):
            raise HTTPException(status_code=403, detail="Możesz rejestrować aktywa tylko na siebie")
        data["owner_id"] = user.id
    _ensure_owner_exists(db, data["owner_id"])
    asset = Asset(**data)
    db.add(asset)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("", response_model=list[AssetRead])
def list_assets(
    _: CurrentUser,
    include_archived: bool = False,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Domyślnie tylko aktywa w ewidencji; `include_archived=true` dołącza zarchiwizowane."""
    query = select(Asset).order_by(Asset.id)
    if not include_archived:
        query = query.where(Asset.archived_at.is_(None))
    return db.scalars(query.offset(skip).limit(limit)).all()


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, _: CurrentUser, db: Session = Depends(get_db)):
    # Zarchiwizowane też zwracamy: historia ryzyk i audit log nadal się do nich odwołują.
    return _get_or_404(db, asset_id)


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(asset_id: int, payload: AssetUpdate, user: AssetEditor, db: Session = Depends(get_db)):
    asset = _get_or_404(db, asset_id)
    changes = payload.model_dump(exclude_unset=True)

    if user.role == Role.ASSET_OWNER:
        if asset.owner_id != user.id:
            raise HTTPException(status_code=403, detail="Możesz edytować tylko własne aktywa")
        if "owner_id" in changes and changes["owner_id"] != user.id:
            raise HTTPException(status_code=403, detail="Zmianę właściciela aktywa wykonuje admin lub Risk Manager")
    if asset.archived_at is not None:
        raise HTTPException(status_code=409, detail="Aktywo jest zarchiwizowane. Przywróć je, aby edytować")
    if "owner_id" in changes:
        _ensure_owner_exists(db, changes["owner_id"])

    before = audit.snapshot(asset)
    for field, value in changes.items():
        setattr(asset, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=asset, before=before)
    db.commit()
    db.refresh(asset)
    return asset


@router.post("/{asset_id}/archive", response_model=AssetRead)
def archive_asset(asset_id: int, user: AssetCurator, db: Session = Depends(get_db)):
    asset = _get_or_404(db, asset_id)
    if asset.archived_at is not None:
        raise HTTPException(status_code=409, detail="Aktywo jest już zarchiwizowane")
    before = audit.snapshot(asset)
    asset.archived_at = datetime.now(timezone.utc)
    audit.record(db, actor=user, action=AuditAction.ARCHIVE, entity=asset, before=before)
    db.commit()
    db.refresh(asset)
    return asset


@router.post("/{asset_id}/restore", response_model=AssetRead)
def restore_asset(asset_id: int, user: AssetCurator, db: Session = Depends(get_db)):
    asset = _get_or_404(db, asset_id)
    if asset.archived_at is None:
        raise HTTPException(status_code=409, detail="Aktywo nie jest zarchiwizowane")
    before = audit.snapshot(asset)
    asset.archived_at = None
    audit.record(db, actor=user, action=AuditAction.RESTORE, entity=asset, before=before)
    db.commit()
    db.refresh(asset)
    return asset
