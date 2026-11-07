"""Zależności FastAPI do uwierzytelniania i RBAC.

To jedyne miejsce, które wie, skąd pochodzi tożsamość. Przy przejściu na Keycloak
zmieni się wnętrze get_current_user (walidacja przez JWKS), a endpointy zostaną bez zmian.
"""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.identity.models import Role, User
from app.identity import tokens

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def _unauthorized(detail: str = "Nieprawidłowe lub wygasłe dane uwierzytelniające") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        claims = tokens.decode_access_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        user_id = int(claims["sub"])
    except (tokens.InvalidTokenError, KeyError, ValueError):
        raise _unauthorized()

    # Użytkownika czytamy z bazy przy każdym żądaniu: dezaktywacja konta lub zmiana roli
    # działa od razu, mimo że token jest jeszcze ważny.
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role):
    """Zależność wpuszczająca tylko podane role, np. Depends(require_roles(Role.ADMIN))."""
    def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Brak uprawnień do tej operacji")
        return user

    return dependency
