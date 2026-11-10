"""Zależności FastAPI do uwierzytelniania i RBAC.

To jedyne miejsce, które wie, skąd pochodzi tożsamość. Przy przejściu na Keycloak
zmieni się wnętrze get_current_user (walidacja przez JWKS), a endpointy zostaną bez zmian.
"""
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import Forbidden
from app import permissions
from app.identity import security
from app.identity.models import User
from app.permissions import Action, Subject

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def _unauthorized(detail: str = "Nieprawidłowe lub wygasłe dane uwierzytelniające") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


PASSWORD_CHANGE_REQUIRED = "password_change_required"


def get_authenticated_user(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Ważny token i aktywne konto. Nie sprawdza wymuszonej zmiany hasła – patrz get_current_user."""
    try:
        claims = security.decode_access_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        user_id = int(claims["sub"])
    except (security.InvalidTokenError, KeyError, ValueError):
        raise _unauthorized()

    # Użytkownika czytamy z bazy przy każdym żądaniu: dezaktywacja konta lub zmiana roli
    # działa od razu, mimo że token jest jeszcze ważny.
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    request.state.user_id = user.id   # tylko id – do logu technicznego (core/logging.py)
    return user


# Tylko dla /auth/me i /auth/change-password: tam musi trafić osoba, która dopiero ma zmienić hasło.
AuthenticatedUser = Annotated[User, Depends(get_authenticated_user)]


def get_current_user(user: AuthenticatedUser) -> User:
    """Zalogowany użytkownik, który może korzystać z aplikacji. Domyślna zależność każdego endpointu.

    Blokadę sprawdzamy tutaj, a nie w poszczególnych endpointach, więc nowy endpoint nie może jej przypadkiem ominąć.
    """
    if user.must_change_password:
        raise Forbidden(
            "Hasło zostało nadane przez administratora. Zmień je, aby korzystać z aplikacji",
            code=PASSWORD_CHANGE_REQUIRED,
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def subject_of(user: User) -> Subject:
    return Subject(id=user.id, role=user.role, is_active=user.is_active)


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
