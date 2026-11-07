from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.identity.models import Role, RoleRequestStatus

PASSWORD_MIN_LENGTH = 12
# Długie hasło (fraza) jest lepsze niż wymuszanie znaków specjalnych (NIST SP 800-63B).
Password = Annotated[str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)]
# E-mail przechowujemy małymi literami, żeby „Jan@Firma.pl” i „jan@firma.pl” były tym samym kontem.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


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


class UserDirectoryEntry(BaseModel):
    """Katalog osób dla wszystkich zalogowanych: bez e-maili i dat (minimalizacja danych)."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    role: Role
    is_active: bool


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


# ───────────────────────────── Wnioski o role ─────────────────────────────
class RoleRequestCreate(BaseModel):
    user_id: int
    role: Role = Field(description="Rola uprzywilejowana: risk_manager, board albo auditor")
    justification: str = Field(min_length=10, max_length=2000, description="Uzasadnienie biznesowe wniosku")


class RoleRequestApprove(BaseModel):
    note: str | None = Field(default=None, max_length=2000)
    governance_exception: bool = Field(
        default=False,
        description="Jednoosobowy zarząd rozpatruje wniosek dotyczący siebie; wymaga uzasadnienia w `note`",
    )


class RoleRequestReject(BaseModel):
    note: str = Field(min_length=5, max_length=2000, description="Uzasadnienie odrzucenia")
    governance_exception: bool = False


class RoleRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    user_name: str
    requested_role: Role
    previous_role: Role
    justification: str
    status: RoleRequestStatus
    requested_by_id: int
    requested_by_name: str
    created_at: datetime
    decided_by_id: int | None
    decided_by_name: str | None
    decided_at: datetime | None
    decision_note: str | None
    governance_exception: bool
