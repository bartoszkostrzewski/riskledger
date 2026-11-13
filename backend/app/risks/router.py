from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action
from app.risks import acceptances, annex_a, dashboard, plans, service, settings
from app.risks.models import AcceptanceStatus, PlanStatus, RiskStatus
from app.risks.schemas import (
    AcceptanceApprove, AcceptanceRead, AcceptanceReject, AcceptanceRequest, AcceptanceRevoke,
    DashboardSummary, MatrixRead,
    AnnexAControlRead, AssessmentCreate, AssessmentRead, PlanCancel, PlanCreate, PlanRead, PlanUpdate, ReviewApprove,
    ReviewReject, RiskClose, RiskCreate, RiskRead, RiskUpdate, SettingsDecision, SettingsProposal, SettingsRead,
    SettingsRejection, SubmissionCreate, SubmissionRead, TreatmentChoice,
)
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


@router.get("/matrix", response_model=MatrixRead)
def risk_matrix(
    user: Annotated[User, Depends(permit(Action.RISK_MATRIX))],
    db: Db,
    mode: Literal["inherent", "residual"] = "inherent",
):
    """Macierz 5×5 otwartych ryzyk widocznych dla pytającego; poziomy i apetyt z obowiązującej wersji."""
    return dashboard.matrix(db, user, mode)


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


@router.post("/{risk_id}/close", response_model=RiskRead)
def close_risk(risk_id: int, payload: RiskClose, user: Annotated[User, Depends(permit(Action.RISK_CLOSE))], db: Db):
    """Zamknięcie z powodem: „przestało istnieć” (Risk Manager) albo „zredukowane” (właściciel ryzyka;
    wszystkie zadania zweryfikowane, ryzyko szczątkowe w granicach apetytu). Zamknięte jest tylko do odczytu."""
    return service.present_one(db, service.close_risk(db, user, risk_id, payload), user)


@router.post("/{risk_id}/plans", response_model=PlanRead, status_code=status.HTTP_201_CREATED)
def create_plan(risk_id: int, payload: PlanCreate, user: Annotated[User, Depends(permit(Action.PLAN_CREATE))], db: Db):
    """Nowe zadanie dla ryzyka (Risk Manager). Kontrola Annex A z listy `/api/v1/plans/annex-a-controls`."""
    return plans.present_one(db, plans.create_plan(db, user, risk_id, payload), user)


# ───────────────────────────── Plany mitygacji ─────────────────────────────
# Brak DELETE: zadania i zgłoszenia wykonania to dowód postępowania z ryzykiem.
plans_router = APIRouter(prefix="/api/v1/plans", tags=["plans"])


@plans_router.get("/annex-a-controls", response_model=list[AnnexAControlRead])
def annex_a_controls(_user: CurrentUser):
    """Kontrole ISO/IEC 27001:2022 Annex A (93) – dane referencyjne do wyboru w planie."""
    return [AnnexAControlRead(code=c.code, title=c.title, theme=c.theme) for c in annex_a.CONTROLS]


@plans_router.get("", response_model=list[PlanRead])
def list_plans(
    user: Annotated[User, Depends(permit(Action.PLAN_LIST))],
    db: Db,
    risk_id: int | None = None,
    responsible_id: int | None = None,
    status: PlanStatus | None = None,
    overdue: bool | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Plany widoczne dla pytającego: pracownik dostaje swoje zadania i plany swoich ryzyk lub aktywów."""
    found = plans.list_plans(db, user, risk_id=risk_id, responsible_id=responsible_id, status=status,
                             overdue=overdue, skip=skip, limit=limit)
    return plans.present_many(db, found, user)


@plans_router.get("/{plan_id}", response_model=PlanRead)
def get_plan(plan_id: int, user: CurrentUser, db: Db):
    return plans.present_one(db, plans.get_plan(db, user, plan_id), user)


@plans_router.patch("/{plan_id}", response_model=PlanRead)
def update_plan(plan_id: int, payload: PlanUpdate, user: Annotated[User, Depends(permit(Action.PLAN_UPDATE))], db: Db):
    """Tytuł, opis, kontrola Annex A, wykonawca i termin (Risk Manager)."""
    return plans.present_one(db, plans.update_plan(db, user, plan_id, payload), user)


@plans_router.post("/{plan_id}/start", response_model=PlanRead)
def start_plan(plan_id: int, user: Annotated[User, Depends(permit(Action.PLAN_START))], db: Db):
    """Wykonawca rozpoczyna zadanie (także po odrzuceniu zgłoszenia)."""
    return plans.present_one(db, plans.start_plan(db, user, plan_id), user)


@plans_router.get("/{plan_id}/submissions", response_model=list[SubmissionRead])
def list_submissions(plan_id: int, user: CurrentUser, db: Db):
    """Zgłoszenia wykonania z decyzjami, najnowsze pierwsze."""
    return plans.list_submissions(db, user, plan_id)


@plans_router.post("/{plan_id}/submissions", response_model=PlanRead, status_code=status.HTTP_201_CREATED)
def submit_plan(plan_id: int, payload: SubmissionCreate,
                user: Annotated[User, Depends(permit(Action.PLAN_SUBMIT))], db: Db):
    """Wykonawca zgłasza wykonanie z dowodem. Każde zgłoszenie to nowy wpis; poprzednie zostają."""
    return plans.present_one(db, plans.submit_plan(db, user, plan_id, payload), user)


@plans_router.post("/{plan_id}/verify", response_model=PlanRead)
def verify_plan(plan_id: int, payload: ReviewApprove, user: Annotated[User, Depends(permit(Action.PLAN_VERIFY))], db: Db):
    """Risk Manager inny niż wykonawca potwierdza wykonanie (jedyny RM – jako wyjątek no_independent_review)."""
    return plans.present_one(db, plans.verify_plan(db, user, plan_id, payload), user)


@plans_router.post("/{plan_id}/reject", response_model=PlanRead)
def reject_plan(plan_id: int, payload: ReviewReject, user: Annotated[User, Depends(permit(Action.PLAN_REJECT))], db: Db):
    """Odrzucenie zgłoszenia z uzasadnieniem; zadanie wraca do wykonawcy."""
    return plans.present_one(db, plans.reject_plan(db, user, plan_id, payload), user)


# ───────────────────────────── Apetyt i progi ─────────────────────────────
# Brak PATCH i DELETE: zatwierdzonej wersji się nie zmienia, zmiana to nowa wersja.
settings_router = APIRouter(prefix="/api/v1/risk-settings", tags=["risk-settings"])


@settings_router.get("", response_model=SettingsRead)
def current_settings(user: Annotated[User, Depends(permit(Action.RISK_SETTINGS_READ))], db: Db):
    """Obowiązujący apetyt na ryzyko i progi poziomów."""
    return settings.present_one(db, settings.get_current(db, user), user)


@settings_router.get("/versions", response_model=list[SettingsRead])
def settings_versions(user: Annotated[User, Depends(permit(Action.RISK_SETTINGS_HISTORY))], db: Db):
    """Wszystkie wersje i wnioski (oczekujące, zatwierdzone, odrzucone), najnowsze pierwsze."""
    active = settings.current(db).id
    return [settings.present(v, user, active) for v in settings.list_versions(db, user)]


@settings_router.post("/versions", response_model=SettingsRead, status_code=status.HTTP_201_CREATED)
def propose_settings(payload: SettingsProposal,
                     user: Annotated[User, Depends(permit(Action.RISK_SETTINGS_PROPOSE))], db: Db):
    """Wniosek Risk Managera o nowy apetyt lub progi. Naraz czeka najwyżej jeden wniosek (409)."""
    return settings.present_one(db, settings.propose(db, user, payload), user)


@settings_router.post("/versions/{settings_id}/approve", response_model=SettingsRead)
def approve_settings(settings_id: int, payload: SettingsDecision,
                     user: Annotated[User, Depends(permit(Action.RISK_SETTINGS_APPROVE))], db: Db):
    """Członek zarządu zatwierdza wniosek: powstaje nowa obowiązująca wersja."""
    return settings.present_one(db, settings.approve(db, user, settings_id, payload), user)


@settings_router.post("/versions/{settings_id}/reject", response_model=SettingsRead)
def reject_settings(settings_id: int, payload: SettingsRejection,
                    user: Annotated[User, Depends(permit(Action.RISK_SETTINGS_REJECT))], db: Db):
    """Odrzucenie wniosku z uzasadnieniem; obowiązująca wersja się nie zmienia."""
    return settings.present_one(db, settings.reject(db, user, settings_id, payload), user)


@plans_router.post("/{plan_id}/cancel", response_model=PlanRead)
def cancel_plan(plan_id: int, payload: PlanCancel, user: Annotated[User, Depends(permit(Action.PLAN_CANCEL))], db: Db):
    """Risk Manager anuluje niezakończone zadanie z uzasadnieniem; zadanie zostaje w historii."""
    return plans.present_one(db, plans.cancel_plan(db, user, plan_id, payload), user)


# ───────────────────────────── Akceptacja ryzyka ─────────────────────────────
@router.post("/{risk_id}/acceptances", response_model=AcceptanceRead, status_code=status.HTTP_201_CREATED)
def request_acceptance(risk_id: int, payload: AcceptanceRequest,
                       user: Annotated[User, Depends(permit(Action.ACCEPTANCE_REQUEST))], db: Db):
    """Właściciel ryzyka akceptuje ryzyko: w granicach apetytu decyzja od razu, ponad apetytem wniosek do zarządu."""
    return acceptances.present_one(db, acceptances.request(db, user, risk_id, payload), user)


@router.get("/{risk_id}/acceptances", response_model=list[AcceptanceRead])
def risk_acceptances(risk_id: int, user: CurrentUser, db: Db):
    """Akceptacje ryzyka, najnowsze pierwsze."""
    return acceptances.list_for_risk(db, user, risk_id)


# Brak PATCH i DELETE: decyzji się nie edytuje; zmienia się tylko jej status (przegląd, cofnięcie, wygaśnięcie).
acceptances_router = APIRouter(prefix="/api/v1/acceptances", tags=["acceptances"])


@acceptances_router.get("", response_model=list[AcceptanceRead])
def list_acceptances(
    user: Annotated[User, Depends(permit(Action.ACCEPTANCE_LIST))],
    db: Db,
    status: AcceptanceStatus | None = None,
    exception_only: bool = False,
):
    """Kolejki: `status=pending` (zarząd), `review_required` / `expired` (przegląd), `exception_only` (audytor)."""
    return acceptances.list_all(db, user, status=status, exception_only=exception_only)


@acceptances_router.post("/{acceptance_id}/approve", response_model=AcceptanceRead)
def approve_acceptance(acceptance_id: int, payload: AcceptanceApprove,
                       user: Annotated[User, Depends(permit(Action.ACCEPTANCE_APPROVE))], db: Db):
    """Członek zarządu inny niż właściciel ryzyka akceptuje ryzyko ponad apetytem."""
    return acceptances.present_one(db, acceptances.approve(db, user, acceptance_id, payload), user)


@acceptances_router.post("/{acceptance_id}/reject", response_model=AcceptanceRead)
def reject_acceptance(acceptance_id: int, payload: AcceptanceReject,
                      user: Annotated[User, Depends(permit(Action.ACCEPTANCE_REJECT))], db: Db):
    """Odrzucenie wniosku z uzasadnieniem."""
    return acceptances.present_one(db, acceptances.reject(db, user, acceptance_id, payload), user)


@acceptances_router.post("/{acceptance_id}/revoke", response_model=AcceptanceRead)
def revoke_acceptance(acceptance_id: int, payload: AcceptanceRevoke,
                      user: Annotated[User, Depends(permit(Action.ACCEPTANCE_REVOKE))], db: Db):
    """Cofnięcie przez akceptującego albo zarząd (oczekujący wniosek wycofuje jego autor); ryzyko wraca do decyzji."""
    return acceptances.present_one(db, acceptances.revoke(db, user, acceptance_id, payload), user)


# ───────────────────────────── Panele ─────────────────────────────
dashboard_router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@dashboard_router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(user: Annotated[User, Depends(permit(Action.DASHBOARD_READ))], db: Db):
    """Liczniki dla paneli (ryzyka, apetyt, zadania, akceptacje) z danych widocznych dla pytającego."""
    return dashboard.summary(db, user)
