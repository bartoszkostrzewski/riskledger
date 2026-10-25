from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import AssetType, Classification

Score = Field(ge=1, le=5, description="Skala 1–5")


class AssetBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    asset_type: AssetType
    classification: Classification = Classification.INTERNAL
    location: str | None = None
    confidentiality: int = Score
    integrity: int = Score
    availability: int = Score
    owner_id: int | None = None


class AssetCreate(AssetBase):
    pass


class AssetRead(AssetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criticality: int
    created_at: datetime
