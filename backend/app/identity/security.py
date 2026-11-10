"""Hasła i tokeny JWT – czysta logika bez FastAPI/ORM, żeby dało się ją testować i później podmienić na Keycloak."""
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

# ───────────────────────────── Hasła ─────────────────────────────
_hasher = PasswordHash.recommended()  # Argon2id z zalecanymi parametrami

# Hash porównywany, gdy konto nie istnieje: odpowiedź trwa tyle samo, więc po czasie
# nie da się odgadnąć, które adresy e-mail mają konta (enumeracja użytkowników).
_DUMMY_HASH = _hasher.hash("dummy-password-for-constant-time")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    if hashed is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    try:
        return _hasher.verify(password, hashed)
    except UnknownHashError:
        return False


# ───────────────────────────── Tokeny JWT ─────────────────────────────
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
