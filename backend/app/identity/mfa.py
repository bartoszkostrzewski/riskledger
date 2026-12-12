"""Obowiązkowe MFA przy logowaniu przez Keycloak (czyste: rola + claim `amr` → decyzja).

Rola jest w bazie aplikacji, więc Keycloak nie wie, kto jest administratorem – to backend sprawdza, czy token
potwierdza drugi składnik. Keycloak wpisuje do `amr` wartości referencyjne kroków logowania (realm:
„pwd” przy haśle, „otp” przy kodzie TOTP). Logowanie, w którym TOTP był dopiero konfigurowany, daje pusty
`amr` – wtedy trzeba zalogować się ponownie, już z kodem.

`amr` jest tylko w pierwszym tokenie po logowaniu: tokeny odnowione (refresh_token) i z cichego logowania
(prompt=none) mają go pustym. Dlatego potwierdzenie zapamiętujemy dla sesji Keycloaka (`sid` + `auth_time`,
identity/mfa_sessions.py) – kolejne tokeny tej samej sesji są potwierdzone tym samym logowaniem z kodem.
"""
from collections.abc import Iterable

from app.identity.roles import Role

# Administrator zarządza kontami: przejęcie jego konta jest najgroźniejsze.
MFA_REQUIRED_ROLES = frozenset({Role.ADMIN})
SECOND_FACTORS = frozenset({"otp", "hwk", "swk"})   # TOTP albo klucz sprzętowy/programowy (WebAuthn)

MFA_REQUIRED_MESSAGE = (
    "Konto administratora wymaga logowania z drugim składnikiem (kod TOTP). Jeśli właśnie skonfigurowano "
    "aplikację uwierzytelniającą, wyloguj się i zaloguj ponownie – tym razem z kodem."
)


def has_second_factor(amr: Iterable[str] | None) -> bool:
    return bool(SECOND_FACTORS.intersection(amr or ()))

