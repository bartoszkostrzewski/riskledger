from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity.dependencies import permit
from app.identity.models import User
from app.permissions import Action
from app.soa import service
from app.soa.schemas import EntryUpdate, SoaDecision, SoaRejection, SoaSubmit, SoaVersionDetail, SoaVersionRead

# Brak DELETE: wersje deklaracji to historia decyzji zarządu.
router = APIRouter(prefix="/api/v1/soa", tags=["soa"])

Db = Annotated[Session, Depends(get_db)]


@router.get("/versions", response_model=list[SoaVersionRead])
def list_versions(user: Annotated[User, Depends(permit(Action.SOA_LIST))], db: Db):
    """Wersje deklaracji stosowania, najnowsze pierwsze; `current` = obowiązująca (ostatnia zatwierdzona)."""
    return service.present_many(db, service.list_versions(db, user), user)


@router.post("/versions", response_model=SoaVersionDetail, status_code=status.HTTP_201_CREATED)
def create_draft(user: Annotated[User, Depends(permit(Action.SOA_CREATE_DRAFT))], db: Db):
    """Nowa wersja robocza (Risk Manager): kopia ostatniej wersji albo 93 kontrole Annex A przy pierwszej.

    409, gdy jest już wersja robocza albo wniosek czekający na decyzję.
    """
    return service.present_detail(db, service.create_draft(db, user), user)


@router.get("/versions/{version_id}", response_model=SoaVersionDetail)
def get_version(version_id: int, user: Annotated[User, Depends(permit(Action.SOA_READ))], db: Db):
    """Wersja z 93 pozycjami i ryzykami, których plany wskazują daną kontrolę (stan bieżący)."""
    return service.present_detail(db, service.get_version(db, user, version_id), user)


@router.patch("/versions/{version_id}/entries/{control_code}", response_model=SoaVersionDetail)
def update_entry(version_id: int, control_code: str, payload: EntryUpdate,
                 user: Annotated[User, Depends(permit(Action.SOA_UPDATE_ENTRY))], db: Db):
    """Zmiana pozycji w wersji roboczej (np. `A.8.13`). Wyłączenie kontroli zeruje stan wdrożenia."""
    return service.present_detail(db, service.update_entry(db, user, version_id, control_code, payload), user)


@router.post("/versions/{version_id}/submit", response_model=SoaVersionDetail)
def submit(version_id: int, payload: SoaSubmit, user: Annotated[User, Depends(permit(Action.SOA_SUBMIT))], db: Db):
    """Wysłanie do zatwierdzenia. 409 z listą `incomplete`, gdy pozycjom brakuje uzasadnienia lub stanu wdrożenia."""
    return service.present_detail(db, service.submit(db, user, version_id, payload), user)


@router.post("/versions/{version_id}/approve", response_model=SoaVersionDetail)
def approve(version_id: int, payload: SoaDecision, user: Annotated[User, Depends(permit(Action.SOA_APPROVE))], db: Db):
    """Zatwierdzenie przez członka zarządu (innego niż autor wersji). Wersja dostaje numer i zaczyna obowiązywać."""
    return service.present_detail(db, service.approve(db, user, version_id, payload), user)


@router.post("/versions/{version_id}/reject", response_model=SoaVersionDetail)
def reject(version_id: int, payload: SoaRejection, user: Annotated[User, Depends(permit(Action.SOA_REJECT))], db: Db):
    """Odrzucenie z uzasadnieniem. Risk Manager zakłada nową wersję roboczą – kopię odrzuconej."""
    return service.present_detail(db, service.reject(db, user, version_id, payload), user)
