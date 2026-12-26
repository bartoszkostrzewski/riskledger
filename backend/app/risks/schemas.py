from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.risks import annex_a, scoring
from app.risks.models import (
    AcceptanceStatus, CloseReason, PlanStatus, RiskStatus, SettingsStatus, SubmissionDecision, TreatmentStrategy,
)
from app.risks.scoring import RISK_MAX, RISK_MIN, RiskLevel

# strict: bez cichej zamiany tekstu, ułamka i wartości logicznej na liczbę ("3", 3.0, true → 422).
RiskScale = Annotated[int, Field(strict=True, ge=RISK_MIN, le=RISK_MAX, description="Skala 1–5")]
LongText = Annotated[str, Field(max_length=4000)]


class AssessmentCreate(BaseModel):
    """Ocena Risk Managera. Wartości szczątkowe podaje się parą albo wcale."""
    likelihood: RiskScale
    impact: RiskScale
    residual_likelihood: RiskScale | None = None
    residual_impact: RiskScale | None = None
    rationale: LongText | None = None
    next_review_on: date | None = Field(
        default=None,
        description="Termin następnego przeglądu. Domyślnie według poziomu ryzyka (szczątkowego, jeśli podano): "
                    "krytyczne – 3 miesiące, wysokie – 6, średnie i niskie – 12",
    )

    @model_validator(mode="after")
    def _residual_as_pair(self):
        if (self.residual_likelihood is None) != (self.residual_impact is None):
            raise ValueError("Ocena szczątkowa wymaga obu wartości: residual_likelihood i residual_impact")
        if self.residual_likelihood is not None and self.residual_impact is not None:
            scoring.validate_residual(self.likelihood, self.impact, self.residual_likelihood, self.residual_impact)
        return self

    @model_validator(mode="after")
    def _review_in_future(self):
        if self.next_review_on is not None and self.next_review_on <= date.today():
            raise ValueError("Termin następnego przeglądu musi być późniejszy niż dzisiaj")
        return self


class AssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    likelihood: int
    impact: int
    score: int
    level: RiskLevel
    residual_likelihood: int | None
    residual_impact: int | None
    residual_score: int | None
    residual_level: RiskLevel | None
    rationale: str | None
    next_review_on: date | None
    assessed_by_id: int
    assessed_by_name: str
    assessed_at: datetime


class RiskCreate(BaseModel):
    """Zgłoszenie (właściciel aktywa) albo rejestracja (Risk Manager).

    Ocenę i właściciela ryzyka może podać od razu tylko Risk Manager; zgłoszenie bez oceny ma status `identified`.
    """
    asset_id: int
    threat_id: int
    description: LongText | None = None
    vulnerability: LongText | None = None
    risk_owner_id: int | None = None
    assessment: AssessmentCreate | None = None


class RiskUpdate(BaseModel):
    """Częściowa aktualizacja (Risk Manager). null czyści pole. Ocenę zmienia się przez /assessments."""
    description: LongText | None = None
    vulnerability: LongText | None = None
    proposed_treatment: TreatmentStrategy | None = None
    risk_owner_id: int | None = None


class TreatmentChoice(BaseModel):
    """Decyzja właściciela ryzyka o strategii postępowania."""
    treatment: TreatmentStrategy


class RiskClose(BaseModel):
    """Zamknięcie ryzyka z powodem. Kto może i jakie warunki – zależy od powodu."""
    reason: CloseReason
    justification: Annotated[str, Field(min_length=10, max_length=4000)]
    evidence: LongText | None = Field(default=None, description="Opcjonalny dowód, np. link do dokumentu")


class RiskRead(BaseModel):
    id: int
    asset_id: int
    asset_name: str
    asset_criticality: int
    suggested_impact: int = Field(description="Podpowiedź skutku z krytyczności aktywa (1→1, 2→3, 3→5)")
    threat_id: int
    threat_code: str | None
    threat_name: str
    description: str | None
    vulnerability: str | None

    likelihood: int | None
    impact: int | None
    score: int | None = Field(description="P × S; null, dopóki ryzyko nie zostało ocenione")
    level: RiskLevel | None
    above_appetite: bool | None = Field(description="Wynik większy od obowiązującego apetytu; null przed oceną")
    residual_likelihood: int | None
    residual_impact: int | None
    residual_score: int | None
    residual_level: RiskLevel | None
    assessed_at: datetime | None = Field(description="Data ostatniej oceny")
    next_review_on: date | None = Field(description="Termin następnego przeglądu (ponownej oceny)")
    review_due: bool = Field(description="Otwarte ryzyko, którego termin przeglądu minął albo przypada dziś")

    proposed_treatment: TreatmentStrategy | None
    treatment: TreatmentStrategy | None
    status: RiskStatus
    risk_owner_id: int | None
    risk_owner_name: str | None
    reported_by_id: int | None
    reported_by_name: str | None
    created_at: datetime
    close_reason: CloseReason | None
    closed_at: datetime | None
    closed_by_name: str | None
    closed_on_behalf_of_name: str | None = Field(default=None, description="Zamknięcie przez zastępcę – w czyim imieniu")
    close_justification: str | None
    close_evidence: str | None
    acceptance_id: int | None = Field(default=None, description="Bieżąca akceptacja (oczekująca, ważna, do przeglądu)")
    acceptance_status: AcceptanceStatus | None = None
    acceptance_valid_until: date | None = None
    close_blockers: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Niespełnione warunki zamknięcia dla każdego powodu (pusta lista = warunki spełnione)",
    )

    my_relation: list[str] = Field(default_factory=list, description="asset_owner, risk_owner")
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (assess, edit, assign_owner, choose_treatment, add_plan, close_no_longer_exists, "
                    "close_reduced). "
                    "Zapis i tak autoryzuje się ponownie",
    )


# ───────────────────────────── Plany mitygacji ─────────────────────────────
def _annex_a_code(value: str | None) -> str | None:
    if value is None:
        return None
    if not annex_a.is_valid(value):
        raise ValueError("Nieznana kontrola ISO/IEC 27001:2022 Annex A (np. A.8.13)")
    return annex_a.normalize(value)


AnnexAControl = Annotated[str | None, Field(max_length=20, description="Np. A.8.13"), AfterValidator(_annex_a_code)]
Title = Annotated[str, Field(min_length=3, max_length=200)]


class PlanCreate(BaseModel):
    title: Title
    description: LongText | None = None
    annex_a_control: AnnexAControl = None
    responsible_id: int | None = None
    due_date: date | None = None


class PlanUpdate(BaseModel):
    """Częściowa aktualizacja (Risk Manager). null czyści pole opcjonalne."""
    title: Title | None = None
    description: LongText | None = None
    annex_a_control: AnnexAControl = None
    responsible_id: int | None = None
    due_date: date | None = None

    @model_validator(mode="after")
    def _title_not_null(self):
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Pole title nie może być puste")
        return self


class SubmissionCreate(BaseModel):
    evidence: Annotated[str, Field(min_length=5, max_length=4000,
                                   description="Co zrobiono i gdzie jest dowód (np. link do raportu)")]


class ReviewApprove(BaseModel):
    note: LongText | None = None


class PlanCancel(BaseModel):
    reason: Annotated[str, Field(min_length=10, max_length=4000, description="Dlaczego zadanie nie będzie realizowane")]


class ReviewReject(BaseModel):
    note: Annotated[str, Field(min_length=5, max_length=4000, description="Uzasadnienie odrzucenia (wymagane)")]


class SubmissionRead(BaseModel):
    id: int
    evidence: str
    submitted_by_id: int
    submitted_by_name: str
    submitted_at: datetime
    decision: SubmissionDecision | None
    decided_by_id: int | None
    decided_by_name: str | None
    decided_at: datetime | None
    decision_note: str | None
    on_behalf_of_name: str | None = Field(default=None, description="Zgłoszenie przez zastępcę – w czyim imieniu")
    exception: str | None = Field(description="np. no_independent_review – wyjątek od rozdziału obowiązków")


class PlanRead(BaseModel):
    id: int
    risk_id: int
    asset_name: str
    threat_name: str
    title: str
    description: str | None
    annex_a_control: str | None
    annex_a_title: str | None
    status: PlanStatus
    responsible_id: int | None
    responsible_name: str | None
    due_date: date | None
    overdue: bool = Field(description="Termin minął, a zadanie nie jest zweryfikowane")
    completed_at: date | None
    created_by_name: str | None
    created_at: datetime
    verification_exception: str | None = Field(description="Wyjątek przy weryfikacji (np. no_independent_review)")
    cancelled_at: datetime | None
    cancelled_by_name: str | None
    cancel_reason: str | None
    my_relation: list[str] = Field(default_factory=list, description="assignee, risk_owner, asset_owner")
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (edit, start, submit, verify, reject, cancel). "
                    "Zapis i tak autoryzuje się ponownie",
    )


class AnnexAControlRead(BaseModel):
    code: str
    title: str
    theme: str


# ───────────────────────────── Apetyt i progi ─────────────────────────────
ScoreValue = Annotated[int, Field(ge=1, le=25, description="Wynik P × S (1–25)")]


class SettingsProposal(BaseModel):
    """Wniosek Risk Managera o nową wersję apetytu i progów. Zatwierdza zarząd."""
    appetite: ScoreValue = Field(description="Najwyższy akceptowalny wynik; ryzyko z większym wynikiem jest ponad apetytem")
    low_max: ScoreValue
    medium_max: ScoreValue
    high_max: ScoreValue
    justification: Annotated[str, Field(min_length=10, max_length=4000)]

    @model_validator(mode="after")
    def _consistent(self):
        scoring.validate_settings(self.appetite, scoring.Thresholds(self.low_max, self.medium_max, self.high_max))
        return self


class SettingsDecision(BaseModel):
    note: LongText | None = None


class SettingsRejection(BaseModel):
    note: Annotated[str, Field(min_length=5, max_length=4000, description="Uzasadnienie odrzucenia (wymagane)")]


class SettingsRead(BaseModel):
    id: int
    version: int | None = Field(description="Numer wersji; tylko zatwierdzone mają numer")
    appetite: int
    low_max: int
    medium_max: int
    high_max: int
    justification: str
    status: SettingsStatus
    current: bool = Field(description="Obowiązująca wersja")
    requested_by_name: str | None
    requested_at: datetime
    decided_by_name: str | None
    decided_at: datetime | None = Field(description="Po zatwierdzeniu: data, od której wersja obowiązuje")
    decision_note: str | None
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (approve, reject)")


# ───────────────────────────── Akceptacja ryzyka ─────────────────────────────
class AcceptanceRequest(BaseModel):
    """Akceptacja właściciela ryzyka. W granicach apetytu obowiązuje od razu, ponad apetytem trafia do zarządu."""
    justification: Annotated[str, Field(min_length=10, max_length=4000)]
    controls: LongText | None = Field(default=None, description="Istniejące zabezpieczenia, które ograniczają ryzyko")
    valid_until: date = Field(description="Termin ważności akceptacji (po nim ryzyko wraca do decyzji)")


class AcceptanceApprove(BaseModel):
    note: LongText | None = None
    governance_exception: bool = Field(
        default=False, description="Jedyny członek zarządu decyduje o akceptacji własnego ryzyka (oznaczony wyjątek)",
    )


class AcceptanceReject(BaseModel):
    note: Annotated[str, Field(min_length=5, max_length=4000, description="Uzasadnienie odrzucenia (wymagane)")]
    governance_exception: bool = False


class AcceptanceRevoke(BaseModel):
    reason: Annotated[str, Field(min_length=10, max_length=4000)]


class AcceptanceRead(BaseModel):
    id: int
    risk_id: int
    asset_name: str
    threat_name: str
    status: AcceptanceStatus = Field(description="Status z uwzględnieniem terminu ważności (expired liczone z daty)")
    accepted_score: int
    appetite: int = Field(description="Apetyt w chwili wniosku")
    settings_version: int | None
    within_appetite: bool
    justification: str
    controls: str | None
    valid_until: date
    requested_by_name: str
    requested_at: datetime
    decided_by_name: str | None
    decided_at: datetime | None
    decision_note: str | None
    exception: str | None = Field(description="governance – jedyny członek zarządu zdecydował o własnym ryzyku")
    on_behalf_of_name: str | None = Field(default=None, description="Wniosek / decyzja zastępcy – w czyim imieniu")
    review_reason: str | None
    revoked_by_name: str | None
    revoked_at: datetime | None
    revoke_reason: str | None
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (approve, reject, revoke; approve_governance – tylko z wyjątkiem governance)",
    )


# ───────────────────────────── Macierz i podsumowanie ─────────────────────────────
class MatrixCellRead(BaseModel):
    likelihood: int
    impact: int
    score: int
    level: RiskLevel
    above_appetite: bool
    count: int


class MatrixRead(BaseModel):
    mode: Literal["inherent", "residual"]
    settings_version: int | None
    appetite: int
    cells: list[MatrixCellRead] = Field(description="25 komórek, wiersze od P = 5 do P = 1, w wierszu S od 1 do 5")
    not_assessed: int = Field(description="Otwarte ryzyka bez oceny w tym trybie (np. bez oceny szczątkowej)")


class DashboardSummary(BaseModel):
    """Liczniki dla paneli – liczone z ryzyk, zadań i akceptacji, które pytający może zobaczyć."""
    appetite: int
    settings_version: int | None
    risks_open: int
    risks_unassessed: int
    risks_high_or_critical: int
    risks_above_appetite: int
    risks_above_appetite_without_treatment: int
    risks_without_owner: int
    risks_accepted: int
    risks_review_due: int = Field(description="Otwarte ryzyka z terminem przeglądu dziś lub wcześniej")
    plans_total: int = Field(description="Zadania bez anulowanych")
    plans_verified: int
    plans_submitted: int
    plans_overdue: int
    plans_progress: int = Field(description="Procent zweryfikowanych zadań (0–100)")
    acceptances_pending: int
    acceptances_to_review: int = Field(description="Do przeglądu albo wygasłe")


RiskSort = Literal[
    "id", "-id", "asset", "-asset", "score", "-score", "residual_score", "-residual_score", "status", "-status",
    "risk_owner", "-risk_owner", "next_review", "-next_review",
]
PlanSort = Literal[
    "title", "-title", "asset", "-asset", "due_date", "-due_date", "status", "-status", "responsible", "-responsible",
]


# ───────────────────────────── FAIR (Monte Carlo) ─────────────────────────────
Frequency = Annotated[float, Field(ge=0, le=10_000, description="Zdarzenia straty na rok")]
LossPln = Annotated[float, Field(ge=0, le=1_000_000_000_000, description="Strata z jednego zdarzenia w PLN")]


class FairCreate(BaseModel):
    """Szacunki trzypunktowe (minimum / najbardziej prawdopodobna / maksimum) dla częstości i straty."""
    frequency_min: Frequency
    frequency_most_likely: Frequency
    frequency_max: Frequency
    loss_min: LossPln
    loss_most_likely: LossPln
    loss_max: LossPln
    rationale: Annotated[str, Field(min_length=10, max_length=4000,
                                    description="Skąd szacunki: dane o incydentach, raporty branżowe, opinia ekspercka")]

    @model_validator(mode="after")
    def _ordered(self) -> "FairCreate":
        if not self.frequency_min <= self.frequency_most_likely <= self.frequency_max:
            raise ValueError("Częstość: minimum ≤ najbardziej prawdopodobna ≤ maksimum")
        if not self.loss_min <= self.loss_most_likely <= self.loss_max:
            raise ValueError("Strata: minimum ≤ najbardziej prawdopodobna ≤ maksimum")
        if self.frequency_max == 0 or self.loss_max == 0:
            raise ValueError("Przy zerowej częstości albo stracie nie ma czego symulować")
        return self


class LecPoint(BaseModel):
    loss: float = Field(description="Kwota straty w roku (PLN)")
    probability: float = Field(description="Szansa, że strata w roku przekroczy tę kwotę")


class FairRead(BaseModel):
    id: int
    risk_id: int
    frequency_min: float
    frequency_most_likely: float
    frequency_max: float
    loss_min: float
    loss_most_likely: float
    loss_max: float
    rationale: str
    iterations: int
    seed: int = Field(description="Ziarno losowania – ten sam wynik da się odtworzyć")
    ale: float = Field(description="Średnia roczna strata (PLN)")
    p10: float
    p50: float = Field(description="Mediana rocznej straty (PLN)")
    p90: float
    p95: float
    probability_of_loss: float = Field(description="Odsetek lat z jakąkolwiek stratą")
    lec: list[LecPoint] = Field(description="Krzywa przekroczenia strat (LEC)")
    created_by_name: str
    created_at: datetime


class FairRiskItem(BaseModel):
    risk_id: int
    asset_name: str
    threat_name: str
    ale: float
    p90: float
    assessed_at: datetime


class FairSummary(BaseModel):
    total_ale: float = Field(description="Suma średnich rocznych strat otwartych ryzyk z analizą FAIR (PLN)")
    risks_with_fair: int
    open_risks: int
    top: list[FairRiskItem] = Field(description="Największe ryzyka według ALE")
