from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.audit.models import AuditAction, FindingClassification, FindingStatus
from app.risks.schemas import AnnexAControl


class FieldChange(BaseModel):
    old: Any = None
    new: Any = None


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    actor_id: int | None
    actor_email: str
    action: AuditAction
    entity_type: str
    entity_id: int
    changes: dict[str, FieldChange]
    # Pozwala audytorowi zweryfikować łańcuch także własnym narzędziem, poza aplikacją.
    prev_hash: str
    hash: str
    hash_version: int


class CheckpointCheckRead(BaseModel):
    """Wynik sprawdzenia punktu kontrolnego z bazy albo z pliku poza bazą."""
    source: Literal["database", "file"]
    id: int | None
    created_at: datetime | None
    last_entry_id: int | None
    chain_hash: str
    status: Literal["timestamped", "tsa_failed"]
    gen_time: datetime | None
    tsa_name: str | None
    chain_matches: bool = Field(description="Wpis z punktu istnieje i ma ten sam hash co w chwili punktu")
    token_valid: bool | None = Field(description="Token TSA potwierdza punkt; null: brak tokenu albo nie sprawdzono")
    logged: bool | None = Field(description="W dzienniku jest wpis o utworzeniu punktu (null dla punktu z pliku)")
    file_present: bool | None = Field(description="Plik punktu leży w katalogu poza bazą; null: katalogu brak")
    problem: str | None = Field(description="Wykryte naruszenie; null – punkt zgodny")
    note: str | None = None
    ok: bool


class CheckpointRead(BaseModel):
    """Zapisany punkt kontrolny (tylko audytor)."""
    id: int
    created_at: datetime
    last_entry_id: int | None
    chain_hash: str
    entries: int
    hash_version: int
    status: Literal["timestamped", "tsa_failed"]
    gen_time: datetime | None
    tsa_name: str | None
    tsa_url: str
    error: str | None
    can: dict[str, bool] = Field(default_factory=dict, description="download_statement, download_token")


class AuditVerifyRead(BaseModel):
    """Wynik przeliczenia łańcucha hashy od pierwszego wpisu i sprawdzenia punktów kontrolnych."""
    valid: bool = Field(description="Łańcuch spójny i wszystkie punkty kontrolne zgodne")
    chain_valid: bool
    checkpoints_valid: bool
    first_problem: str | None = Field(default=None, description="Pierwszy niezgodny element (łańcuch albo punkt)")
    checkpoints: list[CheckpointCheckRead] = Field(default_factory=list)
    last_hash_version: int | None = Field(default=None, description="Wersja algorytmu ostatniego wpisu")
    entries_checked: int
    last_entry_id: int | None
    chain_hash: str = Field(description="Hash ostatniego poprawnego wpisu – zapisz go jako checkpoint poza systemem")
    first_broken_id: int | None = None
    reason: str | None = None
    checkpoint_matches: bool | None = Field(default=None, description="None, gdy nie podano checkpointu")
    algorithm: str
    hash_version: int
    verified_at: datetime


# ───────────────────────────── Ustalenia audytowe ─────────────────────────────
class FindingCreate(BaseModel):
    title: Annotated[str, Field(min_length=3, max_length=200)]
    description: Annotated[str, Field(min_length=10, max_length=4000)]
    classification: FindingClassification
    asset_id: int | None = None
    risk_id: int | None = None
    annex_a_control: AnnexAControl = None


class FindingPlan(BaseModel):
    """Działanie korygujące (Risk Manager): co, kto odpowiada, do kiedy."""
    corrective_action: Annotated[str, Field(min_length=10, max_length=4000)]
    action_owner_id: int
    action_due_date: date | None = None


class FindingReport(BaseModel):
    response: Annotated[str, Field(min_length=5, max_length=4000, description="Co zrobiono i gdzie jest dowód")]


class FindingClose(BaseModel):
    note: Annotated[str, Field(max_length=4000)] | None = None


class FindingReject(BaseModel):
    note: Annotated[str, Field(min_length=5, max_length=4000, description="Dlaczego wykonanie nie wystarcza")]


class FindingRead(BaseModel):
    id: int
    title: str
    description: str
    classification: FindingClassification
    requires_action: bool = Field(description="Niezgodność: zamknięcie dopiero po działaniu korygującym")
    status: FindingStatus
    asset_id: int | None
    asset_name: str | None
    risk_id: int | None
    risk_label: str | None
    annex_a_control: str | None
    annex_a_title: str | None
    reported_by_id: int
    reported_by_name: str
    reported_at: datetime
    corrective_action: str | None
    action_owner_id: int | None
    action_owner_name: str | None
    action_due_date: date | None
    overdue: bool
    action_planned_by_name: str | None
    response: str | None
    response_by_name: str | None
    response_on_behalf_of_name: str | None
    response_at: datetime | None
    review_note: str | None = Field(description="Ostatnie odrzucenie wykonania przez audytora")
    closed_by_name: str | None
    closed_at: datetime | None
    close_note: str | None
    conflict_of_interest: str | None = Field(
        default=None, description="Dla audytora: odpowiadał za powiązany obszar (np. był właścicielem aktywa)",
    )
    my_relation: list[str] = Field(default_factory=list, description="reporter, action_owner, delegate")
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (plan, report, close, reject)")
