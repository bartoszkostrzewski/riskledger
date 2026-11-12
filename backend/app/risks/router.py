from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action
from app.risks import service
from app.risks.models import RiskStatus
from app.risks.schemas import AssessmentCreate, AssessmentRead, RiskCreate, RiskRead, RiskUpdate, TreatmentChoice
from app.risks.scoring import RiskLevel

# Brak DELETE: rejestr ryzyk to historia decyzji. Ryzyko kończy się zamknięciem, a nie usunięciem.
router = APIRouter(prefix="/api/v1/risks", tags=["risks"])

Db = Annotated[Session, Depends(get_db)]


@router.post("", response_model=RiskRead, status_code=status.HTTP_201_CREATED)
def create_risk(payload: RiskCreate, user: Annotated[User, Depends(permit(Action.RISK_CREATE))], db: Db):
    """Zgłoszenie (właściciel aktywa, bez oceny) albo rejestracja przez Risk Managera (opcjonalnie z oceną).

    409, gdy para (aktywo, zagrożenie) jest już w rejestrze albo aktywo lub zagrożenie są zarchiwizowane.
    """
    return service.present_one(db, service.create_risk(db, user, payload), user)


@router.get("", response_model=list[RiskRead])
def list_risks(
    user: Annotated[User, Depends(permit(Action.RISK_LIST))],
    db: Db,
    asset_id: int | None = None,
    threat_id: int | None = None,
    status: RiskStatus | None = None,
    level: RiskLevel | None = None,
    risk_owner_id: int | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Ryzyka widoczne dla pytającego: pracownik dostaje tylko te, za które odpowiada (aktywo albo ryzyko)."""
    risks = service.list_risks(db, user, asset_id=asset_id, threat_id=threat_id, status=status, level=level,
                               risk_owner_id=risk_owner_id, skip=skip, limit=limit)
    return service.present_many(db, risks, user)


@router.get("/{risk_id}", response_model=RiskRead)
def get_risk(risk_id: int, user: CurrentUser, db: Db):
    return service.present_one(db, service.get_risk(db, user, risk_id), user)


@router.patch("/{risk_id}", response_model=RiskRead)
def update_risk(risk_id: int, payload: RiskUpdate, user: Annotated[User, Depends(permit(Action.RISK_UPDATE))], db: Db):
    """Opis, podatność, proponowana strategia i właściciel ryzyka (Risk Manager)."""
    return service.present_one(db, service.update_risk(db, user, risk_id, payload), user)


@router.get("/{risk_id}/assessments", response_model=list[AssessmentRead])
def list_assessments(risk_id: int, user: CurrentUser, db: Db):
    """Historia ocen, najnowsza pierwsza."""
    return service.list_assessments(db, user, risk_id)


@router.post("/{risk_id}/assessments", response_model=RiskRead, status_code=status.HTTP_201_CREATED)
def assess_risk(risk_id: int, payload: AssessmentCreate,
                user: Annotated[User, Depends(permit(Action.RISK_ASSESS))], db: Db):
    """Nowa ocena (Risk Manager): dopisuje wpis do historii i ustawia bieżącą ocenę ryzyka."""
    return service.present_one(db, service.assess_risk(db, user, risk_id, payload), user)


@router.post("/{risk_id}/treatment", response_model=RiskRead)
def choose_treatment(risk_id: int, payload: TreatmentChoice,
                     user: Annotated[User, Depends(permit(Action.RISK_CHOOSE_TREATMENT))], db: Db):
    """Wybór strategii przez właściciela ryzyka. Wymaga oceny; akceptacja czeka na osobną decyzję."""
    return service.present_one(db, service.choose_treatment(db, user, risk_id, payload), user)
