from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from typing import Annotated

from app.models import AssetType, Classification
from app.services.risk import CIA_MAX, CIA_MIN

CiaScore = Annotated[int, Field(ge=CIA_MIN, le=CIA_MAX, description="Skala 1–3")]


class AssetBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    asset_type: AssetType
    classification: Classification = Classification.INTERNAL
    location: str | None = None
    confidentiality: CiaScore
    integrity: CiaScore
    availability: CiaScore
    owner_id: int | None = None


class AssetCreate(AssetBase):
    pass


class AssetRead(AssetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criticality: int
    created_at: datetime
