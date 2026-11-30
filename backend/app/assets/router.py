from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.assets import components, service
from app.assets.models import AssetType, Classification
from app.assets.schemas import (
    AssetCreate, AssetRead, AssetSort, AssetUpdate, ComponentCreate, ComponentRead, ComponentUpdate, DependencyCreate,
)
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
    return service.present_one(db, service.create_asset(db, user, payload), user)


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
    return service.present_one(db, service.get_asset(db, user, asset_id), user)


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(asset_id: int, payload: AssetUpdate, user: Annotated[User, Depends(permit(Action.ASSET_UPDATE))], db: Db):
    return service.present_one(db, service.update_asset(db, user, asset_id, payload), user)


@router.post("/{asset_id}/archive", response_model=AssetRead)
def archive_asset(asset_id: int, user: Annotated[User, Depends(permit(Action.ASSET_ARCHIVE))], db: Db):
    return service.present_one(db, service.set_archived(db, user, asset_id, archived=True), user)


@router.post("/{asset_id}/restore", response_model=AssetRead)
def restore_asset(asset_id: int, user: Annotated[User, Depends(permit(Action.ASSET_RESTORE))], db: Db):
    return service.present_one(db, service.set_archived(db, user, asset_id, archived=False), user)


# ───────────────────────────── Zależności (aktywa podstawowe i wspierające) ─────────────────────────────
@router.post("/{asset_id}/dependencies", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def add_dependency(
    asset_id: int, payload: DependencyCreate, user: Annotated[User, Depends(permit(Action.ASSET_LINK))], db: Db,
):
    """To aktywo (wspierające, np. serwer) wspiera aktywo podstawowe (np. bazę klientów).

    Aktywo wspierające dziedziczy oceny CIA: efektywna ocena = max z własnej i ocen wspieranych aktywów,
    także pośrednio. Zależność tworząca cykl – 409. Zwraca aktywo wspierające z nowymi ocenami efektywnymi.
    """
    return service.present_one(db, service.add_dependency(db, user, asset_id, payload.primary_asset_id), user)


@router.delete("/{asset_id}/dependencies/{primary_asset_id}", response_model=AssetRead)
def remove_dependency(
    asset_id: int, primary_asset_id: int, user: Annotated[User, Depends(permit(Action.ASSET_UNLINK))], db: Db,
):
    """Usuwa zależność (wpis w audit logu zostaje). Zwraca aktywo wspierające z przeliczonymi ocenami."""
    return service.present_one(db, service.remove_dependency(db, user, asset_id, primary_asset_id), user)


# ───────────────────────────── Pakiety (komponenty) i podatności ─────────────────────────────
@router.get("/{asset_id}/components", response_model=list[ComponentRead])
def list_components(asset_id: int, user: Annotated[User, Depends(permit(Action.COMPONENT_LIST))], db: Db):
    """Pakiety aktywa z podatnościami wykrytymi przy ostatnim sprawdzeniu w OSV.dev (najpoważniejsze pierwsze)."""
    asset, found = components.list_components(db, user, asset_id)
    return [components.present(c, user, asset) for c in found]


@router.post("/{asset_id}/components", response_model=ComponentRead, status_code=status.HTTP_201_CREATED)
def add_component(asset_id: int, payload: ComponentCreate,
                  user: Annotated[User, Depends(permit(Action.COMPONENT_ADD))], db: Db):
    """Pakiet w aktywie typu oprogramowanie (Risk Manager albo właściciel aktywa). Sprawdzenie w OSV: zadanie w tle
    albo `POST …/components/scan`."""
    component = components.add(db, user, asset_id, payload)
    return components.present(component, user, component.asset)


@router.post("/{asset_id}/components/scan", response_model=list[ComponentRead])
def scan_components(asset_id: int, user: Annotated[User, Depends(permit(Action.VULN_SCAN))], db: Db):
    """„Sprawdź teraz”: pakiety aktywa w OSV.dev (Risk Manager). Błąd OSV zostaje w `scan_error` pakietów."""
    components.scan_now(db, user, asset_id)
    asset, found = components.list_components(db, user, asset_id)
    return [components.present(c, user, asset) for c in found]


@router.patch("/{asset_id}/components/{component_id}", response_model=ComponentRead)
def update_component(asset_id: int, component_id: int, payload: ComponentUpdate,
                     user: Annotated[User, Depends(permit(Action.COMPONENT_UPDATE))], db: Db):
    """Nowa wersja pakietu (np. po aktualizacji). Dotychczasowe podatności znikają do najbliższego sprawdzenia."""
    component = components.update(db, user, asset_id, component_id, payload)
    return components.present(component, user, component.asset)


@router.delete("/{asset_id}/components/{component_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_component(asset_id: int, component_id: int,
                     user: Annotated[User, Depends(permit(Action.COMPONENT_REMOVE))], db: Db):
    """Usunięcie pakietu z opisu aktywa (np. po odinstalowaniu); zostaje wpis w audit logu."""
    components.remove(db, user, asset_id, component_id)
