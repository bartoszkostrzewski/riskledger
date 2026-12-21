"""Endpointy modułu tożsamości: logowanie, konta i wnioski o role (trzy routery, jeden plik)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.identity import delegations, password_reset, role_requests, security, service
from app.identity.dependencies import AuthenticatedUser, CurrentUser, permit
from app.identity.models import RoleRequestStatus, User
from app.identity.schemas import (
    AuthConfig, DelegationCreate, DelegationRead,
    PasswordChange, PasswordResetRequest, PasswordResetResult, ResponsibilitiesRead, RoleRequestApprove, RoleRequestCreate, RoleRequestRead, RoleRequestReject, Token,
    MeRead, UserCreate, UserDirectoryEntry, UserRead, UserUpdate,
)
from app.permissions import Action

Db = Annotated[Session, Depends(get_db)]


# ───────────────────────────── Logowanie ─────────────────────────────
auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@auth_router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db):
    """Logowanie formularzem OAuth2: w polu `username` podaj e-mail.

    Po serii nieudanych prób konto jest czasowo blokowane (ustawienia `login_*` w konfiguracji).
    Przy logowaniu przez Keycloak (AUTH_MODE=oidc) endpoint jest wyłączony (404).
    """
    if settings.auth_mode != "local":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Logowanie hasłem jest wyłączone – zaloguj się przez Keycloak")
    user = service.authenticate(db, form.username, form.password)

    # Ten sam komunikat dla złego hasła, nieznanego e-maila, konta nieaktywnego i zablokowanego –
    # nie zdradzamy, które konta istnieją ani które są zablokowane.
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nieprawidłowy e-mail lub hasło",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = security.create_access_token(
        str(user.id),
        role=user.role.value,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.access_token_expire_minutes,
    )
    return Token(access_token=token, expires_in=settings.access_token_expire_minutes * 60)


@auth_router.get("/config", response_model=AuthConfig)
def auth_config():
    """Sposób logowania dla frontendu (bez uwierzytelnienia): tryb i dane klienta OIDC. Nic poufnego."""
    if settings.auth_mode == "oidc":
        return AuthConfig(mode="oidc", issuer=settings.oidc_issuer, client_id=settings.oidc_client_id)
    return AuthConfig(mode="local")


@auth_router.get("/me", response_model=MeRead)
def me(user: AuthenticatedUser):
    """Dostępne także przy wymuszonej zmianie hasła: frontend po polu `must_change_password` pokazuje formularz."""
    return service.present_me(user)


@auth_router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange, user: AuthenticatedUser, db: Db):
    """Zmiana własnego hasła. Po resecie przez administratora to jedyna operacja (poza /me), na którą API pozwala."""
    service.change_own_password(db, user, payload)


@auth_router.get("/me/responsibilities", response_model=ResponsibilitiesRead)
def my_responsibilities(user: CurrentUser, db: Db):
    """Twoje odpowiedzialności: aktywa, których jesteś właścicielem, ryzyka i zadania (sekcja „Moje”)."""
    return service.my_responsibilities(db, user)


# ───────────────────────────── Konta ─────────────────────────────
# Brak DELETE: konta dezaktywujemy (is_active = false), bo do użytkowników odwołują się
# aktywa, ryzyka, plany i audit log.
users_router = APIRouter(prefix="/api/v1/users", tags=["users"])


@users_router.get("", response_model=list[UserRead])
def list_users(user: Annotated[User, Depends(permit(Action.USER_LIST))], db: Db):
    return [service.present(u, user) for u in service.list_users(db, user)]


@users_router.get("/directory", response_model=list[UserDirectoryEntry])
def user_directory(user: Annotated[User, Depends(permit(Action.USER_DIRECTORY))], db: Db):
    """Imię, nazwisko i rola wszystkich kont – do wyboru właściciela aktywa, ryzyka lub wykonawcy zadania.

    E-mail (unikalny klucz) dostaje tylko osoba, która wyznacza właścicieli; pozostali widzą null.
    """
    return service.list_directory(db, user)


@users_router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, user: Annotated[User, Depends(permit(Action.USER_CREATE))], db: Db):
    return service.present(service.create_user(db, user, payload), user)


@users_router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, user: Annotated[User, Depends(permit(Action.USER_READ))], db: Db):
    return service.present(service.get_user(db, user, user_id), user)


@users_router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, user: Annotated[User, Depends(permit(Action.USER_UPDATE))], db: Db):
    return service.present(service.update_user(db, user, user_id, payload), user)


@users_router.post("/{user_id}/password-reset", response_model=PasswordResetResult)
def reset_keycloak_password(user_id: int, payload: PasswordResetRequest, response: Response,
                            user: Annotated[User, Depends(permit(Action.USER_RESET_CREDENTIALS))], db: Db):
    """Hasło tymczasowe w Keycloaku (opcjonalnie też usunięcie TOTP); zmiana wymagana przy pierwszym logowaniu.

    Hasło jest w odpowiedzi tylko raz i nigdzie nie jest zapisywane. Sesje osoby są kończone, zlecenie trafia do audit logu.
    """
    response.headers["Cache-Control"] = "no-store"
    return password_reset.reset_password(db, user, user_id, payload)


# ───────────────────────────── Wnioski o role ─────────────────────────────
# Role uprzywilejowane (Administrator, Risk Manager, Zarząd, Audytor): admin składa wniosek, członek zarządu decyduje.
role_requests_router = APIRouter(prefix="/api/v1/role-requests", tags=["role-requests"])


@role_requests_router.get("", response_model=list[RoleRequestRead])
def list_role_requests(
    user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_LIST))], db: Db, status: RoleRequestStatus | None = None,
):
    return role_requests.present_all(db, role_requests.list_requests(db, user, status=status), user)


@role_requests_router.post("", response_model=RoleRequestRead, status_code=status.HTTP_201_CREATED)
def create_role_request(payload: RoleRequestCreate, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_CREATE))], db: Db):
    return role_requests.present(db, role_requests.create_request(db, user, payload), user)


@role_requests_router.post("/{request_id}/approve", response_model=RoleRequestRead)
def approve_role_request(
    request_id: int, payload: RoleRequestApprove, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_APPROVE))], db: Db,
):
    """Zatwierdza wniosek i zmienia rolę w jednej transakcji. Rozpatruje członek zarządu inny niż osoba z wniosku."""
    return role_requests.present(db, role_requests.approve(db, user, request_id, payload), user)


@role_requests_router.post("/{request_id}/reject", response_model=RoleRequestRead)
def reject_role_request(
    request_id: int, payload: RoleRequestReject, user: Annotated[User, Depends(permit(Action.ROLE_REQUEST_REJECT))], db: Db,
):
    return role_requests.present(db, role_requests.reject(db, user, request_id, payload), user)


# ───────────────────────────── Zastępstwa ─────────────────────────────
# Brak DELETE: zastępstwo się odwołuje, a historia (kto kogo zastępował i kiedy) zostaje.
delegations_router = APIRouter(prefix="/api/v1/delegations", tags=["delegations"])


@delegations_router.get("", response_model=list[DelegationRead])
def list_delegations(user: Annotated[User, Depends(permit(Action.DELEGATION_LIST))], db: Db):
    """RM, zarząd i audytor widzą wszystkie zastępstwa; pozostali – te, w których są stroną."""
    return [delegations.present(d, user) for d in delegations.list_delegations(db, user)]


@delegations_router.post("", response_model=DelegationRead, status_code=status.HTTP_201_CREATED)
def create_delegation(payload: DelegationCreate, user: Annotated[User, Depends(permit(Action.DELEGATION_CREATE))],
                      db: Db):
    """Zastępstwo za siebie albo (Risk Manager) za inną osobę. Zastępca musi móc pełnić przejmowane odpowiedzialności."""
    return delegations.present(delegations.create(db, user, payload), user)


@delegations_router.post("/{delegation_id}/revoke", response_model=DelegationRead)
def revoke_delegation(delegation_id: int, user: Annotated[User, Depends(permit(Action.DELEGATION_REVOKE))], db: Db):
    """Odwołanie przed terminem: osoba zastępowana, autor zastępstwa albo Risk Manager."""
    return delegations.present(delegations.revoke(db, user, delegation_id), user)
