from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, computed_field, model_validator

from app.assets.models import AssetType, Classification
from app.risks import scoring
from app.risks.scoring import CIA_MAX, CIA_MIN

# strict: bez cichej zamiany tekstu, ułamka i wartości logicznej na liczbę ("3", 3.0, true → 422).
CiaScore = Annotated[int, Field(strict=True, ge=CIA_MIN, le=CIA_MAX, description="Skala 1–3")]


class AssetBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    asset_type: AssetType
    classification: Classification = Classification.INTERNAL
    location: str | None = Field(default=None, max_length=200)
    confidentiality: CiaScore
    integrity: CiaScore
    availability: CiaScore
    owner_id: int | None = None


class AssetCreate(AssetBase):
    pass


class AssetUpdate(BaseModel):
    """Częściowa aktualizacja: wysyłasz tylko pola do zmiany. null czyści pole opcjonalne."""
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    asset_type: AssetType | None = None
    classification: Classification | None = None
    location: str | None = Field(default=None, max_length=200)
    confidentiality: CiaScore | None = None
    integrity: CiaScore | None = None
    availability: CiaScore | None = None
    owner_id: int | None = None

    @model_validator(mode="after")
    def _required_fields_not_null(self):
        # Typ `X | None` jest potrzebny, żeby pole było opcjonalne w PATCH, ale jawny null
        # w polu wymaganym przez bazę (np. name) to błąd klienta, a nie „wyczyść pole”.
        required = ("name", "asset_type", "classification", "confidentiality", "integrity", "availability")
        nulls = [f for f in required if f in self.model_fields_set and getattr(self, f) is None]
        if nulls:
            raise ValueError(f"Pola nie mogą być puste: {', '.join(nulls)}")
        return self


class AssetRef(BaseModel):
    id: int
    name: str


class DependencyCreate(BaseModel):
    primary_asset_id: int = Field(description="Aktywo podstawowe (np. informacja, proces), które to aktywo wspiera")


class AssetRead(AssetBase):
    id: int
    effective_confidentiality: int = Field(description="Max z własnej oceny i ocen wspieranych aktywów (1–3)")
    effective_integrity: int
    effective_availability: int
    criticality: int = Field(description="max(C, I, A) z ocen efektywnych – z dziedziczeniem od wspieranych aktywów")
    criticality_inherited: bool = Field(description="Krytyczność wyższa od wynikającej z własnych ocen")
    supports: list[AssetRef] = Field(default_factory=list, description="Aktywa podstawowe, które to aktywo wspiera")
    supported_by: list[AssetRef] = Field(default_factory=list, description="Aktywa wspierające to aktywo")
    created_at: datetime
    archived_at: datetime | None
    my_relation: list[str] = Field(default_factory=list, description="Twoja relacja z obiektem, np. asset_owner")
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (edit, change_owner, archive, restore, report_risk, manage_components, "
                    "scan_vulnerabilities, manage_dependencies). Zapis i tak autoryzuje się ponownie",
    )

    @computed_field(description="Podpowiedź skutku (1–5) z krytyczności: 1→1, 2→3, 3→5. Risk Manager może ją zmienić")
    @property
    def suggested_impact(self) -> int:
        return scoring.suggested_impact(self.criticality)


AssetSort = Literal[
    "name", "-name", "asset_type", "-asset_type", "classification", "-classification", "criticality", "-criticality",
    "created_at", "-created_at",
]


# ───────────────────────────── Komponenty i podatności ─────────────────────────────
Ecosystem = Literal[
    "PyPI", "npm", "Maven", "Go", "NuGet", "crates.io", "RubyGems", "Packagist", "Pub", "Hex", "Debian", "Alpine",
    "Ubuntu",
]


class ComponentCreate(BaseModel):
    ecosystem: Ecosystem = Field(description="Ekosystem pakietu jak w OSV.dev, np. PyPI, npm, Maven")
    name: Annotated[str, Field(min_length=1, max_length=200)]
    version: Annotated[str, Field(min_length=1, max_length=100, description="Dokładna wersja, np. 4.2.1")]


class ComponentUpdate(BaseModel):
    version: Annotated[str, Field(min_length=1, max_length=100)]


class VulnerabilityRead(BaseModel):
    osv_id: str
    cve_ids: list[str] = Field(description="Identyfikatory CVE z aliasów OSV")
    summary: str | None
    severity_level: Literal["low", "medium", "high", "critical"] | None
    cvss_score: float | None = Field(description="Wynik bazowy CVSS v3 (0–10) policzony z wektora")
    fixed_versions: list[str] = Field(description="Wersje tego pakietu z poprawką")
    url: str = Field(description="Opis w OSV.dev")
    detected_at: datetime


class ComponentRead(BaseModel):
    id: int
    asset_id: int
    ecosystem: str
    name: str
    version: str
    last_scanned_at: datetime | None
    scan_error: str | None
    vulnerabilities: list[VulnerabilityRead]
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (edit, remove)")
