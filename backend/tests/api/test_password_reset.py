"""Hasło tymczasowe z panelu admina (Keycloak) – z podmienionym HTTP, bez prawdziwego Keycloaka."""
import json

import pytest

from app.audit.models import AuditLog
from app.identity import password_reset, service
from app.identity.keycloak_admin import CONFIGURE_TOTP, KeycloakAdmin
from app.models import Role
from tests.conftest import headers_for


class FakeKeycloak:
    def __init__(self, users=(), otp=(), password_ok=True):
        self.users = {u["email"]: u for u in users}
        self.otp = set(otp)
        self.password_ok = password_ok
        self.calls: list[tuple[str, str, object]] = []

    def __call__(self, method, url, headers, body):
        payload = json.loads(body) if body and headers.get("Content-Type") == "application/json" else None
        self.calls.append((method, url, payload))
        if url.endswith("/protocol/openid-connect/token"):
            return 200, {"access_token": "t"}
        if method == "GET" and "/users?email=" in url:
            email = url.split("email=")[1].split("&")[0].replace("%40", "@")
            return 200, [self.users[email]] if email in self.users else []
        if url.endswith("/reset-password"):
            return (204, None) if self.password_ok else (400, {"error": "invalidPasswordMinLengthMessage"})
        if method == "GET" and url.endswith("/credentials"):
            user_id = url.split("/users/")[1].split("/")[0]
            return 200, [{"id": "c-pw", "type": "password"}, *([{"id": "c-otp", "type": "otp"}] if user_id in self.otp else [])]
        if method in ("DELETE", "PUT", "POST"):
            return 204, None
        raise AssertionError(f"nieoczekiwane wywołanie {method} {url}")

    def paths(self, method):
        return [url.split("/admin/realms/riskledger")[-1] for m, url, _ in self.calls if m == method]

    def password_calls(self):
        return [p for _, url, p in self.calls if url.endswith("/reset-password")]


@pytest.fixture
def keycloak(monkeypatch):
    fake = FakeKeycloak(users=[{"id": "kc-jan", "email": "jan@firma.pl", "requiredActions": []}], otp={"kc-jan"})
    monkeypatch.setattr(service, "credentials_in_keycloak", lambda: True)
    monkeypatch.setattr(password_reset, "connect", lambda: KeycloakAdmin("http://kc:8080", "admin", "x", transport=fake))
    return fake


def _reset(client, admin, target, **body):
    return client.post(f"/api/v1/users/{target.id}/password-reset", json=body, headers=headers_for(admin))


def test_sets_temporary_password_ends_sessions_and_audits_without_it(client, db, make_user, keycloak):
    admin, jan = make_user(Role.ADMIN), make_user(Role.EMPLOYEE, email="jan@firma.pl")
    r = _reset(client, admin, jan)
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["email"] == "jan@firma.pl" and body["otp_reset"] is False
    password = body["temporary_password"]
    assert len(password) >= 12

    assert keycloak.password_calls() == [{"type": "password", "value": password, "temporary": True}]
    assert keycloak.paths("POST")[-1] == "/users/kc-jan/logout"
    assert keycloak.paths("DELETE") == []          # TOTP zostaje, gdy o to nie proszono

    entry = db.query(AuditLog).filter_by(entity_type="users", entity_id=jan.id).order_by(AuditLog.id.desc()).first()
    assert entry.actor_email == admin.email
    assert set(entry.changes) == {"password", "sessions"}
    assert password not in json.dumps(entry.changes)


def test_each_reset_gets_a_new_password(client, make_user, keycloak):
    admin, jan = make_user(Role.ADMIN), make_user(Role.EMPLOYEE, email="jan@firma.pl")
    first, second = (_reset(client, admin, jan).json()["temporary_password"] for _ in range(2))
    assert first != second


def test_lost_phone_removes_otp_and_requires_new_device(client, make_user, keycloak):
    admin, jan = make_user(Role.ADMIN), make_user(Role.EMPLOYEE, email="jan@firma.pl")
    r = _reset(client, admin, jan, reset_otp=True)
    assert r.status_code == 200, r.text
    assert r.json()["otp_reset"] is True
    assert keycloak.paths("DELETE") == ["/users/kc-jan/credentials/c-otp"]
    [required] = [p for m, url, p in keycloak.calls if m == "PUT" and url.endswith("/users/kc-jan")]
    assert required == {"requiredActions": [CONFIGURE_TOTP]}


def test_keycloak_refusal_changes_nothing_else(client, db, make_user, keycloak):
    keycloak.password_ok = False
    admin, jan = make_user(Role.ADMIN), make_user(Role.EMPLOYEE, email="jan@firma.pl")
    before = db.query(AuditLog).count()
    r = _reset(client, admin, jan, reset_otp=True)
    assert r.status_code == 503
    assert "temporary_password" not in r.text
    assert keycloak.paths("DELETE") == [] and "/users/kc-jan/logout" not in keycloak.paths("POST")
    assert db.query(AuditLog).count() == before


@pytest.mark.parametrize(("case", "status"), [("self", 400), ("inactive", 409), ("not_in_keycloak", 409)])
def test_refusals(client, make_user, keycloak, case, status):
    admin = make_user(Role.ADMIN, email="admin@firma.pl")
    target = {
        "self": admin,
        "inactive": make_user(Role.EMPLOYEE, email="jan@firma.pl", is_active=False),
        "not_in_keycloak": make_user(Role.EMPLOYEE, email="nowy@firma.pl"),
    }[case]
    r = _reset(client, admin, target)
    assert r.status_code == status, r.text
    assert keycloak.password_calls() == []


def test_local_mode_points_to_set_password(client, make_user):
    admin, jan = make_user(Role.ADMIN), make_user(Role.EMPLOYEE)
    r = _reset(client, admin, jan)
    assert r.status_code == 409
    body = client.get(f"/api/v1/users/{jan.id}", headers=headers_for(admin)).json()
    assert body["can"]["reset_keycloak_password"] is False and body["can"]["reset_password"] is True
