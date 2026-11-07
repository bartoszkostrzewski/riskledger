from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.identity.models import Role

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
