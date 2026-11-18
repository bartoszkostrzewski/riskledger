from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.assets import service
from app.assets.models import AssetType, Classification
from app.assets.schemas import AssetCreate, AssetRead, AssetSort, AssetUpdate
from app.core.database import get_db
from app.core.listing import PAGED_RESPONSES, TOTAL_HEADER
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action

# Brak DELETE: aktywa archiwizujemy, bo odwołują się do nich ryzyka, plany i audit log.
router = APIRouter(prefix="/api/v1/assets", tags=["assets"])

Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, user: Annotated[User, Depends(permit(Action.ASSET_CREATE))], db: Db):
    return service.present(service.create_asset(db, user, payload), user)


@router.get("", response_model=list[AssetRead], responses=PAGED_RESPONSES)
def list_assets(
    user: Annotated[User, Depends(permit(Action.ASSET_LIST))],
    db: Db,
    response: Response,
    include_archived: bool = False,
    asset_type: AssetType | None = None,
    classification: Classification | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Fragment nazwy lub lokalizacji")] = None,
    mine: Annotated[bool, Query(description="Tylko aktywa, których jestem właścicielem")] = False,
    sort: AssetSort = "name",
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Domyślnie tylko aktywa w ewidencji; `include_archived=true` dołącza zarchiwizowane.

    `sort` z `-` sortuje malejąco. Liczba wszystkich pasujących aktywów jest w nagłówku `X-Total-Count`.
    """
    page = service.browse_assets(db, user, include_archived=include_archived, asset_type=asset_type,
                                 classification=classification, q=q, mine=mine, sort=sort, skip=skip, limit=limit)
    response.headers[TOTAL_HEADER] = str(page.total)
    return page.items


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, user: CurrentUser, db: Db):
    # Zarchiwizowane też zwracamy: historia ryzyk i audit log nadal się do nich odwołują.
    return service.present(service.get_asset(db, user, asset_id), user)


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(asset_id: int, payload: AssetUpdate, user: Annotated[User, Depends(permit(Action.ASSET_UPDATE))], db: Db):
    return service.present(service.update_asset(db, user, asset_id, payload), user)


@router.post("/{asset_id}/archive", response_model=AssetRead)
def archive_asset(asset_id: int, user: Annotated[User, Depends(permit(Action.ASSET_ARCHIVE))], db: Db):
    return service.present(service.set_archived(db, user, asset_id, archived=True), user)


@router.post("/{asset_id}/restore", response_model=AssetRead)
def restore_asset(asset_id: int, user: Annotated[User, Depends(permit(Action.ASSET_RESTORE))], db: Db):
    return service.present(service.set_archived(db, user, asset_id, archived=False), user)
