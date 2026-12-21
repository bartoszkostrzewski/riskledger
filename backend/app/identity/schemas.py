from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, computed_field, model_validator

from app.identity.models import Role, RoleRequestStatus
from app.permissions.responsibilities import Responsibility, can_hold

PASSWORD_MIN_LENGTH = 12
# Długie hasło (fraza) jest lepsze niż wymuszanie znaków specjalnych (NIST SP 800-63B).
Password = Annotated[str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)]
# E-mail przechowujemy małymi literami, żeby „Jan@Firma.pl” i „jan@firma.pl” były tym samym kontem.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 – typ tokenu OAuth2, nie sekret
    expires_in: int = Field(description="Ważność tokenu w sekundach")


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    must_change_password: bool = Field(description="Hasło nadane przez administratora – trzeba je zmienić")
    locked_until: datetime | None = Field(
        description="Konto zablokowane po serii nieudanych logowań do tej chwili; odblokowuje je też reset hasła",
    )
    created_at: datetime
    my_relation: list[str] = Field(default_factory=list, description="self, gdy to Twoje konto")
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (edit, change_role, change_active, reset_password, reset_keycloak_password, request_role)")


class MeRead(UserRead):
    """Zalogowany użytkownik. `abilities` mówi UI, które operacje bez konkretnego obiektu są dostępne
    (np. przycisk „Dodaj aktywo”), żeby frontend nie powielał reguł ról."""
    abilities: dict[str, bool] = Field(
        default_factory=dict,
        description="Wskazówka dla UI: list_assets, create_asset, assign_asset_owner, view_archived_assets, "
                    "list_threats, create_threat, view_archived_threats, list_risks, create_risk, assess_risks, "
                    "assign_risk_owner, list_plans, view_risk_settings, propose_risk_settings, list_delegations, "
                    "create_delegation, delegate_for_others, list_findings, create_finding, download_risk_register, "
                    "view_soa, edit_soa, download_soa, download_asset_register",
    )


class UserDirectoryEntry(BaseModel):
    """Katalog osób dla wszystkich zalogowanych: bez dat i, poza osobami przypisującymi odpowiedzialności,
    bez e-maili (minimalizacja danych)."""
    id: int
    full_name: str
    role: Role
    is_active: bool
    email: str | None = Field(
        default=None,
        description="Tylko dla osób, które przekazują odpowiedzialności (wyznaczają właścicieli albo zastępcę): "
                    "unikalny klucz, żeby nie pomylić osób o tym samym imieniu i nazwisku. Dla pozostałych null",
    )

    @computed_field(description="Odpowiedzialności, które ta osoba może pełnić (np. asset_owner)")
    @property
    def eligible_for(self) -> list[Responsibility]:
        return [r for r in Responsibility if can_hold(self.role, r)]


class UserCreate(BaseModel):
    email: NormalizedEmail
    full_name: str = Field(min_length=2, max_length=120)
    role: Role
    # Wymagane w trybie local; przy Keycloaku (oidc) hasło ustawia się w Keycloaku, więc pole zostaje puste.
    password: Password | None = None


class PasswordChange(BaseModel):
    # Obecne hasło bez min_length: konta sprzed wprowadzenia limitu też muszą móc je podać.
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class UserUpdate(BaseModel):
    """Częściowa aktualizacja. Zamiast usuwać konto, ustaw is_active = false."""
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    is_active: bool | None = None
    password: Password | None = None


class PasswordResetRequest(BaseModel):
    reset_otp: bool = Field(default=False, description="Także nowe urządzenie TOTP (zgubiony telefon): usuwa obecne")


class PasswordResetResult(BaseModel):
    email: str
    temporary_password: str = Field(description="Pokazywane raz; Keycloak wymusi zmianę przy pierwszym logowaniu")
    otp_reset: bool


# ───────────────────────────── Wnioski o role ─────────────────────────────
class RoleRequestCreate(BaseModel):
    user_id: int
    role: Role = Field(description="Rola uprzywilejowana: admin, risk_manager, board albo auditor")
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
    user_email: str = Field(description="Jednoznacznie identyfikuje osobę; imię i nazwisko mogą się powtarzać")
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
    warnings: list[str] = Field(
        default_factory=list,
        description="Ostrzeżenia dla rozpatrującego, np. o przekroczeniu zalecanej liczby administratorów",
    )
    my_relation: list[str] = Field(default_factory=list, description="subject, gdy wniosek dotyczy Ciebie")
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (decide)")


class ResponsibilityItem(BaseModel):
    type: str
    id: int
    name: str


class ResponsibilitiesRead(BaseModel):
    """Odpowiedzialności zalogowanego: relacje z obiektami, niezależne od roli."""
    asset_owner: list[ResponsibilityItem]
    risk_owner: list[ResponsibilityItem]
    assignee: list[ResponsibilityItem]


# ───────────────────────────── Zastępstwa ─────────────────────────────
class DelegationCreate(BaseModel):
    """Zastępstwo na czas nieobecności. Bez delegator_id – za siebie; za inną osobę ustawia je Risk Manager."""
    delegator_id: int | None = Field(default=None, description="Osoba zastępowana (domyślnie Ty)")
    delegate_id: int
    covers_assets: bool = Field(default=False, description="Odpowiedzialność właściciela aktywa")
    covers_risks: bool = Field(default=False, description="Odpowiedzialność właściciela ryzyka")
    covers_tasks: bool = Field(default=False, description="Zadania (wykonawca planu mitygacji)")
    starts_on: date
    ends_on: date
    reason: Annotated[str, Field(min_length=5, max_length=2000)]

    @model_validator(mode="after")
    def _consistent(self):
        if not (self.covers_assets or self.covers_risks or self.covers_tasks):
            raise ValueError("Zastępstwo musi obejmować co najmniej jeden rodzaj odpowiedzialności")
        if self.ends_on < self.starts_on:
            raise ValueError("Koniec zastępstwa nie może być przed jego początkiem")
        return self


class DelegationRead(BaseModel):
    id: int
    delegator_id: int
    delegator_name: str
    delegate_id: int
    delegate_name: str
    covers_assets: bool
    covers_risks: bool
    covers_tasks: bool
    starts_on: date
    ends_on: date
    reason: str
    status: Literal["planned", "active", "expired", "revoked"] = Field(description="Liczone z dat i odwołania")
    created_by_name: str
    created_at: datetime
    revoked_by_name: str | None
    revoked_at: datetime | None
    my_relation: list[str] = Field(default_factory=list, description="delegator (zastępowany) albo delegate (zastępca)")
    can: dict[str, bool] = Field(default_factory=dict, description="Wskazówka dla UI (revoke)")


class AuthConfig(BaseModel):
    """Jak logować się do aplikacji: hasłem w aplikacji (local) albo przez Keycloak (oidc, Authorization Code + PKCE)."""
    mode: Literal["local", "oidc"]
    issuer: str | None = Field(default=None, description="Adres realmu Keycloaka (OIDC authority)")
    client_id: str | None = Field(default=None, description="Publiczny klient frontendu")
