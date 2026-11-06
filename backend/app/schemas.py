from datetime import datetime

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, model_validator

from typing import Annotated, Any

from app.models import AssetType, AuditAction, Classification, Role, ThreatSource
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


class AssetUpdate(BaseModel):
    """Częściowa aktualizacja: wysyłasz tylko pola do zmiany. null czyści pole opcjonalne."""
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    asset_type: AssetType | None = None
    classification: Classification | None = None
    location: str | None = None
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


# ───────────────────────────── Zagrożenia ─────────────────────────────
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


# ───────────────────────────── Audit log ─────────────────────────────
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
