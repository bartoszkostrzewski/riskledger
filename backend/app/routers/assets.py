from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_roles
from app.database import get_db
from app.models import Asset, Role, User
from app.schemas import AssetCreate, AssetRead

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])

AssetEditor = Annotated[User, Depends(require_roles(Role.ADMIN, Role.RISK_MANAGER, Role.ASSET_OWNER))]


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, user: AssetEditor, db: Session = Depends(get_db)):
    data = payload.model_dump()
    # Właściciel aktywa rejestruje aktywa tylko na siebie; przypisanie komuś innemu to zadanie admina/RM.
    if user.role == Role.ASSET_OWNER:
        if data["owner_id"] not in (None, user.id):
            raise HTTPException(status_code=403, detail="Możesz rejestrować aktywa tylko na siebie")
        data["owner_id"] = user.id
    if data["owner_id"] is not None and db.get(User, data["owner_id"]) is None:
        raise HTTPException(status_code=404, detail="Właściciel (user) nie istnieje")
    asset = Asset(**data)
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("", response_model=list[AssetRead])
def list_assets(_: CurrentUser, skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    return db.scalars(select(Asset).order_by(Asset.id).offset(skip).limit(limit)).all()


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, _: CurrentUser, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono aktywa")
    return asset
