"""Tokeny JWT – czysta logika bez FastAPI/ORM, żeby dało się ją testować i później podmienić na Keycloak."""
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt


class InvalidTokenError(Exception):
    """Token nieprawidłowy, podrobiony albo wygasły."""


def create_access_token(
    subject: str, *, role: str, secret: str, algorithm: str, expires_minutes: int,
    now: datetime | None = None,
) -> str:
    now = now or datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,  # tylko informacyjnie dla klienta; uprawnienia API biorą rolę z bazy
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(token: str, *, secret: str, algorithm: str) -> dict[str, Any]:
    try:
        # Jawna lista algorytmów chroni przed atakiem „alg: none” i podmianą algorytmu.
        return jwt.decode(token, secret, algorithms=[algorithm], options={"require": ["exp", "iat", "sub"]})
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
