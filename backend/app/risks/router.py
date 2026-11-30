from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.listing import PAGED_RESPONSES, TOTAL_HEADER
from app.identity.dependencies import CurrentUser, permit
from app.identity.models import User
from app.permissions import Action
from app.risks import acceptances, annex_a, dashboard, fair_service, plans, service, settings
from app.risks.models import AcceptanceStatus, PlanStatus, RiskStatus
from app.risks.schemas import (
    AcceptanceApprove, AcceptanceRead, AcceptanceReject, AcceptanceRequest, AcceptanceRevoke,
    DashboardSummary, FairCreate, FairRead, FairSummary, MatrixRead,
    AnnexAControlRead, AssessmentCreate, AssessmentRead, PlanCancel, PlanCreate, PlanRead, PlanSort, PlanUpdate,
    ReviewApprove, RiskSort,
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


@router.get("", response_model=list[RiskRead], responses=PAGED_RESPONSES)
def list_risks(
    user: Annotated[User, Depends(permit(Action.RISK_LIST))],
    db: Db,
    response: Response,
    asset_id: int | None = None,
    threat_id: int | None = None,
    status: RiskStatus | None = None,
    level: RiskLevel | None = None,
    risk_owner_id: int | None = None,
    assessed: Annotated[bool | None, Query(description="false = tylko nieocenione (czekają na Risk Managera)")] = None,
    q: Annotated[str | None, Query(max_length=100, description="Fragment nazwy aktywa, zagrożenia lub kodu")] = None,
    mine: Annotated[bool, Query(description="Tylko ryzyka, w których mam odpowiedzialność")] = False,
    likelihood: Annotated[int | None, Query(ge=1, le=5, description="Komórka macierzy (razem z `impact`)")] = None,
    impact: Annotated[int | None, Query(ge=1, le=5)] = None,
    residual: Annotated[bool, Query(description="Komórka macierzy ocen szczątkowych zamiast nieodłącznych")] = False,
    review_due: Annotated[bool | None, Query(description="true = otwarte ryzyka z terminem przeglądu dziś lub wcześniej")] = None,
    sort: RiskSort = "-score",
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Ryzyka widoczne dla pytającego: pracownik dostaje tylko te, za które odpowiada (aktywo albo ryzyko).

    Domyślnie `-score`: najpierw nieocenione, potem od najwyższego wyniku. Komórka macierzy
    (`likelihood` + `impact`) obejmuje, jak macierz, tylko otwarte ryzyka. Liczba wyników w `X-Total-Count`.
    """
    if (likelihood is None) != (impact is None):
        raise HTTPException(status_code=422, detail="Komórka macierzy wymaga obu pól: likelihood i impact")
    page = service.browse_risks(
        db, user, asset_id=asset_id, threat_id=threat_id, status=status, level=level, risk_owner_id=risk_owner_id,
        assessed=assessed, q=q, mine=mine, cell=(likelihood, impact) if likelihood is not None else None,
        residual=residual, sort=sort, skip=skip, limit=limit, review=review_due,
    )
    response.headers[TOTAL_HEADER] = str(page.total)
    return page.items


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


@router.get("/{risk_id}/fair", response_model=list[FairRead])
def fair_history(risk_id: int, user: Annotated[User, Depends(permit(Action.FAIR_READ))], db: Db):
    """Analizy FAIR ryzyka, najnowsza pierwsza (obowiązuje najnowsza)."""
    return [fair_service.present(e) for e in fair_service.history(db, user, risk_id)]


@router.post("/{risk_id}/fair", response_model=FairRead, status_code=status.HTTP_201_CREATED)
def fair_run(risk_id: int, payload: FairCreate, user: Annotated[User, Depends(permit(Action.FAIR_RUN))], db: Db):
    """Symulacja Monte Carlo (10 000 lat) dla szacunków częstości i straty w PLN (Risk Manager).

    Wynik: średnia roczna strata (ALE), percentyle, szansa na stratę i krzywa przekroczenia strat. Ziarno
    losowania jest zapisywane, więc wynik da się odtworzyć. Każda analiza zostaje w historii i audit logu.
    """
    return fair_service.present(fair_service.run(db, user, risk_id, payload))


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


@plans_router.get("", response_model=list[PlanRead], responses=PAGED_RESPONSES)
def list_plans(
    user: Annotated[User, Depends(permit(Action.PLAN_LIST))],
    db: Db,
    response: Response,
    risk_id: int | None = None,
    responsible_id: int | None = None,
    status: PlanStatus | None = None,
    overdue: bool | None = None,
    open_only: Annotated[bool, Query(description="Bez zadań zweryfikowanych i anulowanych")] = False,
    q: Annotated[str | None, Query(max_length=100, description="Fragment tytułu, aktywa, zagrożenia lub kontroli")] = None,
    mine: Annotated[bool, Query(description="Tylko zadania, których jestem wykonawcą")] = False,
    sort: PlanSort = "due_date",
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Plany widoczne dla pytającego: pracownik dostaje swoje zadania i plany swoich ryzyk lub aktywów.

    Domyślnie według terminu (bez terminu na końcu). Liczba wyników w `X-Total-Count`.
    """
    page = plans.browse_plans(db, user, risk_id=risk_id, responsible_id=responsible_id, status=status,
                              overdue=overdue, open_only=open_only, q=q, mine=mine, sort=sort, skip=skip, limit=limit)
    response.headers[TOTAL_HEADER] = str(page.total)
    return page.items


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


@dashboard_router.get("/fair", response_model=FairSummary)
def dashboard_fair(user: Annotated[User, Depends(permit(Action.FAIR_SUMMARY))], db: Db):
    """Łączna ekspozycja w PLN (suma ALE otwartych ryzyk z analizą FAIR) i 5 największych ryzyk."""
    return fair_service.summary(db, user)


@dashboard_router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(user: Annotated[User, Depends(permit(Action.DASHBOARD_READ))], db: Db):
    """Liczniki dla paneli (ryzyka, apetyt, zadania, akceptacje) z danych widocznych dla pytającego."""
    return dashboard.summary(db, user)
