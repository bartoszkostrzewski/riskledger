"""Zależności FastAPI do uwierzytelniania i RBAC.

To jedyne miejsce, które wie, skąd pochodzi tożsamość: lokalny token (AUTH_MODE=local) albo token
z Keycloaka sprawdzany kluczem z JWKS (AUTH_MODE=oidc). Endpointy nie zależą od trybu.
"""
from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2AuthorizationCodeBearer, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import Forbidden
from app import permissions
from app.identity import mfa, oidc, security
from app.identity.models import Delegation, User
from app.permissions import Action, Subject

# Oba schematy czytają ten sam nagłówek Authorization: Bearer; różnią się tylko tym, jak Swagger zdobywa token
# (formularz hasła albo logowanie w Keycloaku z PKCE).
oauth2_scheme = (
    OAuth2AuthorizationCodeBearer(
        authorizationUrl=f"{settings.oidc_issuer}/protocol/openid-connect/auth",
        tokenUrl=f"{settings.oidc_issuer}/protocol/openid-connect/token",
    )
    if settings.auth_mode == "oidc"
    else OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
)


def _unauthorized(detail: str = "Nieprawidłowe lub wygasłe dane uwierzytelniające") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


PASSWORD_CHANGE_REQUIRED = "password_change_required"  # noqa: S105 – kod błędu, nie hasło
MFA_REQUIRED = "mfa_required"


def _user_from_local_token(db: Session, token: str) -> User | None:
    """Tryb local: token HS256 wystawiony przez /auth/login."""
    try:
        claims = security.decode_access_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        user_id = int(claims["sub"])
    except (security.InvalidTokenError, KeyError, ValueError):
        raise _unauthorized() from None   # szczegóły błędu tokenu nie trafiają do odpowiedzi
    return db.get(User, user_id)


def _user_from_oidc(db: Session, token: str) -> User | None:
    """Tryb oidc: token z Keycloaka. Rolę i aktywność bierzemy z bazy aplikacji, nie z tokenu."""
    try:
        claims = oidc.decode_token(token)
    except oidc.InvalidToken:
        raise _unauthorized() from None
    except oidc.ProviderUnavailable:
        raise HTTPException(  # noqa: B904 – przyczyna jest w logu technicznym, nie w odpowiedzi
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Usługa logowania (Keycloak) jest niedostępna – spróbuj za chwilę")
    # Import lokalny: serwis kont importuje ten moduł (subject_of).
    from app.identity.service import user_for_oidc_claims
    from app.identity.mfa_sessions import session_verified
    user = user_for_oidc_claims(db, claims)
    if user.is_active and user.role in mfa.MFA_REQUIRED_ROLES and not session_verified(db, user, claims):
        raise Forbidden(mfa.MFA_REQUIRED_MESSAGE, code=MFA_REQUIRED)
    return user


def get_authenticated_user(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Ważny token i aktywne konto. Nie sprawdza wymuszonej zmiany hasła – patrz get_current_user."""
    user = _user_from_oidc(db, token) if settings.auth_mode == "oidc" else _user_from_local_token(db, token)

    # Użytkownika czytamy z bazy przy każdym żądaniu: dezaktywacja konta lub zmiana roli
    # działa od razu, mimo że token jest jeszcze ważny.
    if user is None or not user.is_active:
        raise _unauthorized()
    request.state.user_id = user.id   # tylko id – do logu technicznego (core/logging.py)
    # Zastępstwa wczytujemy raz na żądanie; silnik uprawnień dostaje je w Subject (subject_of).
    user._substitutes = load_substitutes(db, user.id)
    return user


# Tylko dla /auth/me i /auth/change-password: tam musi trafić osoba, która dopiero ma zmienić hasło.
AuthenticatedUser = Annotated[User, Depends(get_authenticated_user)]


def get_current_user(user: AuthenticatedUser) -> User:
    """Zalogowany użytkownik, który może korzystać z aplikacji. Domyślna zależność każdego endpointu.

    Blokadę sprawdzamy tutaj, a nie w poszczególnych endpointach, więc nowy endpoint nie może jej przypadkiem ominąć.
    """
    # Przy logowaniu przez Keycloak hasłami zarządza Keycloak – flaga z trybu lokalnego nie obowiązuje.
    if user.must_change_password and settings.auth_mode == "local":
        raise Forbidden(
            "Hasło zostało nadane przez administratora. Zmień je, aby korzystać z aplikacji",
            code=PASSWORD_CHANGE_REQUIRED,
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def load_substitutes(db: Session, user_id: int, today: date | None = None) -> frozenset[tuple[str, int]]:
    """Aktywne zastępstwa użytkownika: pary (odpowiedzialność, osoba zastępowana). Wygasłe i odwołane – pomijane."""
    day = today or date.today()
    rows = db.scalars(select(Delegation).where(
        Delegation.delegate_id == user_id, Delegation.revoked_at.is_(None),
        Delegation.starts_on <= day, Delegation.ends_on >= day,
    )).all()
    return frozenset((scope, d.delegator_id) for d in rows for scope in d.scopes())


def subject_of(user: User) -> Subject:
    substitutes = getattr(user, "_substitutes", None)
    if substitutes is None:
        # Poza żądaniem HTTP (CLI, wywołania serwisów w testach) – wprost z bazy.
        session = object_session(user)
        substitutes = load_substitutes(session, user.id) if session is not None else frozenset()
    return Subject(id=user.id, role=user.role, is_active=user.is_active, substitutes=substitutes)


def permit(action: Action):
    """Zależność sprawdzająca w silniku uprawnień operację bez konkretnego obiektu (np. lista, tworzenie).

    Działa przed walidacją treści żądania, więc nieuprawniony klient dostaje 403, a nie opis błędów walidacji.
    Uprawnienia do konkretnego rekordu sprawdza serwis, który zna fakty o obiekcie.
    """
    def dependency(user: CurrentUser) -> User:
        decision = permissions.authorize(subject_of(user), action)
        if not decision:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)
        return user

    return dependency
