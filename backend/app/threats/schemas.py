from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.threats.models import ThreatSource

ThreatCode = Annotated[str, Field(min_length=1, max_length=30, description="Kod z katalogu, np. TH-01")]


class ThreatBase(BaseModel):
    code: ThreatCode | None = None
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    source: ThreatSource


class ThreatCreate(ThreatBase):
    pass


class ThreatUpdate(BaseModel):
    """Częściowa aktualizacja, jak w AssetUpdate."""
    code: ThreatCode | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    source: ThreatSource | None = None

    @model_validator(mode="after")
    def _required_fields_not_null(self):
        nulls = [f for f in ("name", "source") if f in self.model_fields_set and getattr(self, f) is None]
        if nulls:
            raise ValueError(f"Pola nie mogą być puste: {', '.join(nulls)}")
        return self


class ThreatRead(ThreatBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    archived_at: datetime | None
    my_relation: list[str] = Field(default_factory=list)
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (edit, archive, restore)")


ThreatSort = Literal["code", "-code", "name", "-name", "source", "-source"]
