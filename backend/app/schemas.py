from datetime import datetime

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from typing import Annotated

from app.models import AssetType, Classification, Role
from app.services.risk import CIA_MAX, CIA_MIN

CiaScore = Annotated[int, Field(ge=CIA_MIN, le=CIA_MAX, description="Skala 1–3")]

PASSWORD_MIN_LENGTH = 12
# Długie hasło (fraza) jest lepsze niż wymuszanie znaków specjalnych (NIST SP 800-63B).
Password = Annotated[str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)]
# E-mail przechowujemy małymi literami, żeby „Jan@Firma.pl” i „jan@firma.pl” były tym samym kontem.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


# ───────────────────────────── Auth / użytkownicy ─────────────────────────────
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Ważność tokenu w sekundach")


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    email: NormalizedEmail
    full_name: str = Field(min_length=2, max_length=120)
    role: Role
    password: Password


class UserUpdate(BaseModel):
    """Częściowa aktualizacja. Zamiast usuwać konto, ustaw is_active = false."""
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    is_active: bool | None = None
    password: Password | None = None


# ───────────────────────────── Aktywa ─────────────────────────────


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
