"""Zakładanie kont w Keycloaku (CLI keycloak-provision) z podmienionym HTTP – bez prawdziwego Keycloaka."""
import json

import pytest

from app.identity.keycloak_admin import CONFIGURE_TOTP, UPDATE_PASSWORD, KeycloakAdmin, KeycloakAdminError, provision
from app.models import Role


class FakeKeycloak:
    def __init__(self, users=None, otp=()):
        self.users = {u["email"]: u for u in users or []}
        self.otp = set(otp)
        self.calls: list[tuple[str, str, object]] = []

    def __call__(self, method, url, headers, body):
        payload = json.loads(body) if body and headers.get("Content-Type") == "application/json" else None
        self.calls.append((method, url, payload))
        if url.endswith("/realms/master/protocol/openid-connect/token"):
            return (200, {"access_token": "t"}) if b"password=ok" in body else (401, {"error": "invalid_grant"})
        assert headers["Authorization"] == "Bearer t"
        if method == "GET" and "/users?email=" in url:
            email = url.split("email=")[1].split("&")[0].replace("%40", "@")
            return 200, [self.users[email]] if email in self.users else []
        if method == "GET" and url.endswith("/credentials"):
            user_id = url.split("/users/")[1].split("/")[0]
            return 200, [{"type": "otp"}] if user_id in self.otp else [{"type": "password"}]
        if method == "POST" and url.endswith("/users"):
            return 201, None
        if method == "PUT":
            return 204, None
        raise AssertionError(f"nieoczekiwane wywołanie {method} {url}")


def test_creates_missing_accounts_with_temporary_password(db, make_user):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    make_user(Role.ADMIN, email="admin@firma.pl")
    make_user(Role.EMPLOYEE, email="byly@firma.pl", is_active=False)
    fake = FakeKeycloak()
    results = provision(db, KeycloakAdmin("http://kc:8080", "admin", "ok", transport=fake))

    assert [(r.email, r.status) for r in results] == [("jan@firma.pl", "created"), ("admin@firma.pl", "created")]
    assert all(r.temporary_password and len(r.temporary_password) >= 12 for r in results)
    created = [p for m, url, p in fake.calls if m == "POST" and url.endswith("/users")]
    assert created[0]["requiredActions"] == [UPDATE_PASSWORD]
    assert created[1]["requiredActions"] == [UPDATE_PASSWORD, CONFIGURE_TOTP]   # administrator: obowiązkowe TOTP
    assert created[0]["emailVerified"] is True and created[0]["credentials"][0]["temporary"] is True
    assert created[0]["credentials"][0]["value"] == results[0].temporary_password


def test_existing_accounts_are_left_alone_except_admin_without_otp(db, make_user):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    make_user(Role.ADMIN, email="admin@firma.pl")
    make_user(Role.ADMIN, email="admin2@firma.pl")
    fake = FakeKeycloak(
        users=[{"id": "u1", "email": "jan@firma.pl"}, {"id": "u2", "email": "admin@firma.pl", "requiredActions": []},
               {"id": "u3", "email": "admin2@firma.pl"}],
        otp={"u3"},
    )
    results = provision(db, KeycloakAdmin("http://kc:8080", "admin", "ok", transport=fake))
    assert [r.status for r in results] == ["exists", "mfa_required", "exists"]
    puts = [(url, p) for m, url, p in fake.calls if m == "PUT"]
    assert puts == [("http://kc:8080/admin/realms/riskledger/users/u2", {"requiredActions": [CONFIGURE_TOTP]})]


def test_dry_run_changes_nothing(db, make_user):
    make_user(Role.ADMIN, email="admin@firma.pl")
    fake = FakeKeycloak()
    results = provision(db, KeycloakAdmin("http://kc:8080", "admin", "ok", transport=fake), dry_run=True)
    assert [r.status for r in results] == ["planned"] and results[0].temporary_password is None
    assert all(method == "GET" or url.endswith("/token") for method, url, _ in fake.calls)


def test_wrong_admin_password():
    with pytest.raises(KeycloakAdminError):
        KeycloakAdmin("http://kc:8080", "admin", "zle", transport=FakeKeycloak())
