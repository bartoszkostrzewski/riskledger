"""Weryfikacja tokenów dostępowych z Keycloaka (OIDC): podpis RS256 kluczem z JWKS, `iss`, `aud`, `exp`.

Klucze pobieramy z adresu JWKS i trzymamy w pamięci (PyJWKClient); nowy klucz po rotacji w Keycloaku
zostanie dociągnięty przy pierwszym tokenie z nieznanym `kid`. Algorytm jest przypięty na RS256 –
token „podpisany” HS256 albo bez podpisu (alg=none) zostaje odrzucony.
"""
from typing import Any

import jwt
from jwt import PyJWKClient, PyJWKClientError

from app.core.config import settings

ALGORITHMS = ["RS256"]
LEEWAY_SECONDS = 30   # różnica zegarów między kontenerami

_jwks: PyJWKClient | None = None


class InvalidToken(Exception):
    """Token nieważny: zły podpis, wystawca, odbiorca, wygasły albo uszkodzony."""


class ProviderUnavailable(Exception):
    """Nie da się pobrać kluczy z Keycloaka (usługa logowania niedostępna)."""


def _signing_key(token: str) -> Any:
    global _jwks
    if _jwks is None:
        _jwks = PyJWKClient(settings.oidc_jwks_url, cache_keys=True, lifespan=600, timeout=5)
    try:
        return _jwks.get_signing_key_from_jwt(token).key
    except PyJWKClientError as exc:
        # Nieznany kid albo brak połączenia: PyJWT zgłasza oba tak samo, a odróżnia je treść.
        if "Unable to find a signing key" in str(exc):
            raise InvalidToken(str(exc)) from exc
        raise ProviderUnavailable(str(exc)) from exc
    except jwt.DecodeError as exc:
        raise InvalidToken(str(exc)) from exc


def decode_token(token: str) -> dict[str, Any]:
    key = _signing_key(token)
    try:
        return jwt.decode(
            token, key, algorithms=ALGORITHMS, audience=settings.oidc_audience, issuer=settings.oidc_issuer,
            leeway=LEEWAY_SECONDS, options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidToken(str(exc)) from exc
