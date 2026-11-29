from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.soa.models import Implementation, SoaStatus

LongText = Annotated[str, Field(min_length=5, max_length=4000)]


class EntryUpdate(BaseModel):
    """Zmiana pozycji w wersji roboczej; pola pominięte zostają bez zmian."""
    applicable: bool | None = None
    implementation: Implementation | None = Field(
        default=None, description="Stan wdrożenia (tylko dla kontroli mających zastosowanie)",
    )
    justification: Annotated[str | None, Field(max_length=4000)] = Field(
        default=None, description="Uzasadnienie włączenia albo wyłączenia kontroli",
    )


class SoaSubmit(BaseModel):
    change_summary: LongText = Field(description="Co zmieniono względem poprzedniej wersji (dla zarządu)")


class SoaDecision(BaseModel):
    note: Annotated[str | None, Field(max_length=4000)] = None


class SoaRejection(BaseModel):
    note: LongText = Field(description="Uzasadnienie odrzucenia (wymagane)")


class LinkedRisk(BaseModel):
    """Ryzyko postępowane tą kontrolą (plan mitygacji wskazuje kontrolę) – stan bieżący, nie z dnia wersji."""
    risk_id: int
    asset_name: str
    threat_name: str
    plan_id: int
    plan_title: str
    plan_status: str


class EntryRead(BaseModel):
    control_code: str
    title: str
    theme: str
    applicable: bool
    implementation: Implementation | None
    justification: str | None
    complete: bool = Field(description="Ma uzasadnienie i (jeśli ma zastosowanie) stan wdrożenia")
    linked_risks: list[LinkedRisk] = Field(default_factory=list)


class SoaCounts(BaseModel):
    applicable: int
    excluded: int
    implemented: int
    partially_implemented: int
    planned: int
    not_implemented: int
    incomplete: int = Field(description="Pozycje bez uzasadnienia albo stanu wdrożenia (blokują wysłanie)")


class SoaVersionRead(BaseModel):
    id: int
    version: int | None = Field(description="Numer nadawany przy zatwierdzeniu")
    status: SoaStatus
    current: bool = Field(description="Obowiązująca wersja (ostatnia zatwierdzona)")
    change_summary: str | None
    created_by_name: str
    created_at: datetime
    submitted_by_name: str | None
    submitted_at: datetime | None
    decided_by_name: str | None
    decided_at: datetime | None
    decision_note: str | None
    counts: SoaCounts
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (edit, submit, approve, reject)")


class SoaVersionDetail(SoaVersionRead):
    entries: list[EntryRead]
