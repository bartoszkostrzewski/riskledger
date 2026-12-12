"""Logowanie przez Keycloak (AUTH_MODE=oidc): weryfikacja tokenu, wiązanie kont, rola z bazy, MFA administratora.

Tokeny podpisuje testowy klucz RSA, a pobieranie klucza z JWKS jest podmienione – testy nie potrzebują Keycloaka.
"""
import base64
import hashlib
import hmac
import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import func, select

from app.audit.models import AuditAction, AuditLog
from app.identity.models import MfaSession
from app.core.config import settings
from app.identity import oidc
from app.models import Role
from tests.conftest import TEST_PASSWORD

ISSUER = "http://localhost:8080/realms/riskledger"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ME = "/api/v1/auth/me"


@pytest.fixture(autouse=True)
def oidc_mode(monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "oidc")
    monkeypatch.setattr(settings, "oidc_issuer", ISSUER)
    monkeypatch.setattr(settings, "oidc_audience", "riskledger-api")
    monkeypatch.setattr(oidc, "_signing_key", lambda _token: KEY.public_key())


def token(sub="kc-1", email="jan@firma.pl", *, verified=True, amr=("pwd",), key=KEY, algorithm="RS256", **overrides):
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": ["riskledger-api", "account"], "sub": sub, "iat": now, "exp": now + 300,
              "email": email, "email_verified": verified, "amr": list(amr), **overrides}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "test"})


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def get_me(client, tok):
    return client.get(ME, headers={"Authorization": f"Bearer {tok}"})


def test_first_login_links_account_by_verified_email(client, db, make_user):
    user = make_user(Role.EMPLOYEE, email="jan@firma.pl")
    r = get_me(client, token(email="Jan@Firma.PL"))
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "jan@firma.pl"
    db.refresh(user)
    assert user.external_id == "kc-1"
    entry = db.scalar(select(AuditLog).where(AuditLog.entity_type == "users", AuditLog.action == AuditAction.UPDATE))
    assert entry.actor_id == user.id and entry.changes["external_id"]["new"] == "kc-1"
    # Potem rozpoznajemy po `sub` – zmiana e-maila w Keycloaku nie odcina konta.
    assert get_me(client, token(email="jan.nowak@firma.pl")).status_code == 200


@pytest.mark.parametrize("claims, code", [
    ({"email": "obcy@firma.pl"}, "account_not_provisioned"),           # konta nie zakłada się automatycznie
    ({"verified": False}, "email_not_verified"),
    ({"email": None}, "email_not_verified"),
])
def test_unlinked_login_is_refused(client, make_user, claims, code):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    r = get_me(client, token(**claims))
    assert r.status_code == 403 and r.json()["code"] == code


def test_account_linked_to_another_keycloak_user(client, db, make_user):
    user = make_user(Role.EMPLOYEE, email="jan@firma.pl")
    user.external_id = "kc-stary"
    db.commit()
    r = get_me(client, token(sub="kc-nowy"))
    assert r.status_code == 403 and r.json()["code"] == "account_linked_elsewhere"


def test_role_comes_from_database_not_from_token(client, db, make_user):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    tok = token(realm_access={"roles": ["admin"]}, role="admin")
    body = get_me(client, tok).json()
    assert body["role"] == "employee"
    assert client.get("/api/v1/users", headers={"Authorization": f"Bearer {tok}"}).status_code == 403


@pytest.mark.parametrize("bad", [
    {"aud": "inny-klient"},
    {"iss": "http://evil.example/realms/riskledger"},
    {"exp": int(time.time()) - 120},          # po uwzględnieniu 30 s tolerancji zegara
])
def test_wrong_audience_issuer_or_expired_token(client, make_user, bad):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    assert get_me(client, token(**bad)).status_code == 401


def test_token_signed_with_other_key_or_hs256_is_rejected(client, make_user):
    make_user(Role.EMPLOYEE, email="jan@firma.pl")
    assert get_me(client, token(key=OTHER_KEY)).status_code == 401
    # Pomieszanie algorytmów: „podpis” HS256 kluczem publicznym (znanym każdemu) nie może przejść jako RS256.
    # PyJWT nie pozwala zbudować takiego tokenu, więc składamy go ręcznie.
    public_pem = KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    header, payload, _ = token().split(".")
    forged_header = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "test"}).encode())
    signature = _b64(hmac.new(public_pem, f"{forged_header}.{payload}".encode(), hashlib.sha256).digest())
    assert get_me(client, f"{forged_header}.{payload}.{signature}").status_code == 401


def test_inactive_account_is_refused(client, make_user):
    make_user(Role.EMPLOYEE, email="jan@firma.pl", is_active=False)
    assert get_me(client, token()).status_code == 401


@pytest.mark.parametrize("amr, status", [(["pwd"], 403), ([], 403), (["pwd", "otp"], 200)])
def test_admin_needs_second_factor(client, make_user, amr, status):
    make_user(Role.ADMIN, email="admin@firma.pl")
    r = get_me(client, token(email="admin@firma.pl", amr=amr))
    assert r.status_code == status
    if status == 403:
        assert r.json()["code"] == "mfa_required"


def test_admin_renewed_token_from_verified_session(client, db, make_user):
    """Keycloak wpisuje `otp` tylko do pierwszego tokenu; odnowione tokeny tej samej sesji mają pusty `amr`."""
    make_user(Role.ADMIN, email="admin@firma.pl")
    session = {"email": "admin@firma.pl", "sid": "sesja-1", "auth_time": 1_797_000_000}
    # Odnowiony token sesji, której jeszcze nie potwierdzono kodem: odmowa.
    assert get_me(client, token(amr=[], **session)).status_code == 403
    assert get_me(client, token(amr=["pwd", "otp"], **session)).status_code == 200
    assert get_me(client, token(amr=[], **session)).status_code == 200            # odnowienie po logowaniu z kodem
    assert get_me(client, token(amr=["pwd", "otp"], **session)).status_code == 200   # bez duplikatu wpisu
    assert db.scalar(select(func.count()).select_from(MfaSession)) == 1


@pytest.mark.parametrize("other", [
    {"sid": "sesja-2"},                       # inna sesja (nowe logowanie)
    {"auth_time": 1_797_000_999},             # ta sama sesja, ale ponowne uwierzytelnienie bez kodu
    {"sid": None},                            # token bez identyfikatora sesji
])
def test_renewed_token_from_other_session_needs_second_factor(client, make_user, other):
    make_user(Role.ADMIN, email="admin@firma.pl")
    session = {"email": "admin@firma.pl", "sid": "sesja-1", "auth_time": 1_797_000_000}
    assert get_me(client, token(amr=["pwd", "otp"], **session)).status_code == 200
    r = get_me(client, token(amr=[], **{**session, **other}))
    assert r.status_code == 403 and r.json()["code"] == "mfa_required"


def test_verified_session_belongs_to_one_account(client, make_user):
    make_user(Role.ADMIN, email="admin@firma.pl")
    make_user(Role.ADMIN, email="drugi@firma.pl")
    session = {"sid": "sesja-1", "auth_time": 1_797_000_000}
    assert get_me(client, token(email="admin@firma.pl", amr=["pwd", "otp"], **session)).status_code == 200
    assert get_me(client, token(sub="kc-2", email="drugi@firma.pl", amr=[], **session)).status_code == 403


def test_keycloak_unavailable(client, monkeypatch):
    def unavailable(_token):
        raise oidc.ProviderUnavailable("connection refused")
    monkeypatch.setattr(oidc, "_signing_key", unavailable)
    assert get_me(client, token()).status_code == 503


def test_password_endpoints_are_off(client, db, make_user):
    make_user(Role.ADMIN, email="admin@firma.pl")
    emp = make_user(Role.EMPLOYEE, email="jan@firma.pl")
    admin_h = {"Authorization": f"Bearer {token(sub='kc-a', email='admin@firma.pl', amr=['pwd', 'otp'])}"}

    login = client.post("/api/v1/auth/login", data={"username": "jan@firma.pl", "password": TEST_PASSWORD})
    assert login.status_code == 404
    r = client.post("/api/v1/auth/change-password", json={"current_password": TEST_PASSWORD,
                                                          "new_password": "Nowe-haslo-12345"},
                    headers={"Authorization": f"Bearer {token()}"})
    assert r.status_code == 409
    r = client.patch(f"/api/v1/users/{emp.id}", json={"password": "Reset-hasla-12345"}, headers=admin_h)
    assert r.status_code == 409 and r.json()["field"] == "password"
    assert client.get(f"/api/v1/users/{emp.id}", headers=admin_h).json()["can"]["reset_password"] is False

    # Nowe konto bez hasła (ustawia je Keycloak); z hasłem – 422.
    created = client.post("/api/v1/users", json={"email": "nowa@firma.pl", "full_name": "Nowa Osoba", "role": "employee"},
                          headers=admin_h)
    assert created.status_code == 201, created.text
    assert created.json()["must_change_password"] is False
    with_password = client.post("/api/v1/users", json={"email": "druga@firma.pl", "full_name": "Druga Osoba",
                                                        "role": "employee", "password": "Startowe-haslo-123"},
                                headers=admin_h)
    assert with_password.status_code == 422 and with_password.json()["field"] == "password"


def test_local_password_flag_does_not_block_oidc_user(client, db, make_user):
    user = make_user(Role.EMPLOYEE, email="jan@firma.pl")
    user.must_change_password = True
    db.commit()
    tok = {"Authorization": f"Bearer {token()}"}
    assert client.get(ME, headers=tok).json()["must_change_password"] is False
    assert client.get("/api/v1/assets", headers=tok).status_code == 200


def test_auth_config_is_public(client):
    assert client.get("/api/v1/auth/config").json() == {"mode": "oidc", "issuer": ISSUER, "client_id": "riskledger-frontend"}


def test_auth_config_in_local_mode(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "local")
    assert client.get("/api/v1/auth/config").json() == {"mode": "local", "issuer": None, "client_id": None}
