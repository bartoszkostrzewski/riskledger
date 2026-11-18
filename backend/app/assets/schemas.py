from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.assets.models import AssetType, Classification
from app.risks import scoring
from app.risks.scoring import CIA_MAX, CIA_MIN

CiaScore = Annotated[int, Field(ge=CIA_MIN, le=CIA_MAX, description="Skala 1–3")]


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


class AssetRead(AssetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criticality: int
    created_at: datetime
    archived_at: datetime | None
    my_relation: list[str] = Field(default_factory=list, description="Twoja relacja z obiektem, np. asset_owner")
    can: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI (edit, change_owner, archive, restore, report_risk). Zapis i tak autoryzuje się ponownie",
    )

    @computed_field(description="Podpowiedź skutku (1–5) z krytyczności: 1→1, 2→3, 3→5. Risk Manager może ją zmienić")
    @property
    def suggested_impact(self) -> int:
        return scoring.suggested_impact(self.criticality)


AssetSort = Literal[
    "name", "-name", "asset_type", "-asset_type", "classification", "-classification", "criticality", "-criticality",
]
