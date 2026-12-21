"""API administracyjne Keycloaka: zakładanie kont (CLI `keycloak-provision`) i reset dostępu z panelu admina.

Źródłem kont jest aplikacja: administrator zakłada konto w RiskLedger, a to polecenie tworzy odpowiadające
mu konto w Keycloaku z hasłem tymczasowym (do zmiany przy pierwszym logowaniu). Administratorom aplikacji
dopisuje obowiązkową konfigurację TOTP – bez drugiego składnika backend ich nie wpuści.
Biblioteka standardowa (urllib) zamiast dodatkowej zależności: to kilka prostych wywołań REST.
"""
import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib import parse, request
from urllib.error import HTTPError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.mfa import MFA_REQUIRED_ROLES
from app.identity.models import User

REALM = "riskledger"
UPDATE_PASSWORD, CONFIGURE_TOTP = "UPDATE_PASSWORD", "CONFIGURE_TOTP"

# (metoda, url, nagłówki, ciało) → (status, odpowiedź JSON albo None). Podmieniane w testach.
Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, Any]]


def urllib_transport(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, Any]:
    # Adres z konfiguracji (KEYCLOAK_ADMIN_URL), nie od użytkownika; dopuszczamy tylko http(s).
    if not url.startswith(("http://", "https://")):
        raise KeycloakAdminError(f"Nieobsługiwany adres Keycloaka: {url}")
    req = request.Request(url, data=body, headers=headers, method=method)  # noqa: S310 – schemat sprawdzony wyżej
    try:
        with request.urlopen(req, timeout=10) as resp:  # noqa: S310
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except HTTPError as exc:
        raw = exc.read()
        return exc.code, json.loads(raw) if raw else None


class KeycloakAdminError(Exception):
    pass


class KeycloakAdmin:
    def __init__(self, base_url: str, username: str, password: str, transport: Transport = urllib_transport):
        self.base, self.transport = base_url.rstrip("/"), transport
        status, body = transport(
            "POST", f"{self.base}/realms/master/protocol/openid-connect/token",
            {"Content-Type": "application/x-www-form-urlencoded"},
            parse.urlencode({"client_id": "admin-cli", "grant_type": "password", "username": username,
                             "password": password}).encode(),
        )
        if status != 200:
            raise KeycloakAdminError(f"Logowanie do API administracyjnego Keycloaka nie powiodło się ({status})")
        self.token = body["access_token"]

    def _call(self, method: str, path: str, payload: Any = None) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        body = json.dumps(payload).encode() if payload is not None else None
        return self.transport(method, f"{self.base}/admin/realms/{REALM}{path}", headers, body)

    def find_user(self, email: str) -> dict | None:
        status, body = self._call("GET", f"/users?email={parse.quote(email)}&exact=true")
        if status != 200:
            raise KeycloakAdminError(f"Nie udało się wyszukać {email} ({status})")
        return body[0] if body else None

    def has_otp(self, user_id: str) -> bool:
        status, body = self._call("GET", f"/users/{user_id}/credentials")
        return status == 200 and any(c.get("type") == "otp" for c in body or [])

    def create_user(self, email: str, full_name: str, password: str, actions: list[str]) -> None:
        first, _, last = full_name.partition(" ")
        status, body = self._call("POST", "/users", {
            "username": email, "email": email, "emailVerified": True, "enabled": True,
            "firstName": first, "lastName": last or first,
            "credentials": [{"type": "password", "value": password, "temporary": True}],
            "requiredActions": actions,
        })
        if status != 201:
            raise KeycloakAdminError(f"Nie udało się utworzyć {email} ({status}): {body}")

    def require_actions(self, keycloak_user: dict, actions: list[str]) -> None:
        merged = sorted(set(keycloak_user.get("requiredActions", [])) | set(actions))
        status, body = self._call("PUT", f"/users/{keycloak_user['id']}", {"requiredActions": merged})
        if status != 204:
            raise KeycloakAdminError(f"Nie udało się ustawić wymaganych akcji ({status}): {body}")

    def set_temporary_password(self, user_id: str, password: str) -> None:
        """Hasło tymczasowe: Keycloak wymusi jego zmianę przy najbliższym logowaniu."""
        status, body = self._call("PUT", f"/users/{user_id}/reset-password",
                                  {"type": "password", "value": password, "temporary": True})
        if status != 204:
            raise KeycloakAdminError(f"Nie udało się ustawić hasła tymczasowego ({status}): {body}")

    def remove_otp(self, user_id: str) -> int:
        """Usuwa urządzenia TOTP (zgubiony telefon). Zwraca, ile usunięto."""
        status, body = self._call("GET", f"/users/{user_id}/credentials")
        if status != 200:
            raise KeycloakAdminError(f"Nie udało się odczytać poświadczeń ({status})")
        removed = 0
        for credential in body or []:
            if credential.get("type") == "otp":
                status, body = self._call("DELETE", f"/users/{user_id}/credentials/{credential['id']}")
                if status != 204:
                    raise KeycloakAdminError(f"Nie udało się usunąć TOTP ({status}): {body}")
                removed += 1
        return removed

    def logout(self, user_id: str) -> None:
        """Kończy wszystkie sesje użytkownika w Keycloaku (odświeżenie tokenu przestaje działać)."""
        status, body = self._call("POST", f"/users/{user_id}/logout")
        if status != 204:
            raise KeycloakAdminError(f"Nie udało się zakończyć sesji ({status}): {body}")


@dataclass(frozen=True)
class Provisioned:
    email: str
    status: str                       # "created", "exists", "mfa_required", "planned"
    temporary_password: str | None = None


def temporary_password() -> str:
    # Spełnia politykę realmu (min. 12 znaków); i tak trzeba je zmienić przy pierwszym logowaniu.
    return secrets.token_urlsafe(12) + "-Aa1"


def provision(db: Session, admin: KeycloakAdmin | None, *, dry_run: bool = False) -> list[Provisioned]:
    """Konta Keycloaka dla aktywnych użytkowników aplikacji. Istniejących kont nie zmienia (poza wymogiem TOTP)."""
    results = []
    for user in db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.id)):
        needs_mfa = user.role in MFA_REQUIRED_ROLES
        existing = admin.find_user(user.email) if admin else None
        if existing is None:
            if dry_run:
                results.append(Provisioned(user.email, "planned"))
                continue
            password = temporary_password()
            admin.create_user(user.email, user.full_name, password,
                              [UPDATE_PASSWORD, *([CONFIGURE_TOTP] if needs_mfa else [])])
            results.append(Provisioned(user.email, "created", password))
        elif needs_mfa and not admin.has_otp(existing["id"]):
            if not dry_run:
                admin.require_actions(existing, [CONFIGURE_TOTP])
            results.append(Provisioned(user.email, "mfa_required"))
        else:
            results.append(Provisioned(user.email, "exists"))
    return results
