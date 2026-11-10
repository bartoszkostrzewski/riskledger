"""Zdarzenia logowania w audit logu (ISO 27001 A.8.15)."""
import pytest
from sqlalchemy import func, select

from app.audit.models import AuditLog
from app.core.config import settings
from app.models import Role
from tests.conftest import TEST_PASSWORD, headers_for

WRONG = "zupelnie-zle-haslo"


def _login(client, email, password=TEST_PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def _events(client, auditor, user_id):
    r = client.get("/api/v1/audit-log", params={"entity_type": "users", "entity_id": user_id}, headers=auditor)
    assert r.status_code == 200
    return r.json()


@pytest.fixture
def auditor(make_user):
    return headers_for(make_user(Role.AUDITOR))


def test_successful_login_is_logged(client, make_user, auditor):
    user = make_user(Role.EMPLOYEE)
    assert _login(client, user.email).status_code == 200
    event = _events(client, auditor, user.id)[0]
    assert event["action"] == "login" and event["actor_id"] == user.id and event["changes"] == {}


def test_failed_login_is_logged_without_an_author_or_password(client, make_user, auditor):
    user = make_user(Role.EMPLOYEE)
    _login(client, user.email, WRONG)
    event = _events(client, auditor, user.id)[0]
    assert event["action"] == "login_failed"
    # Nie wiemy, kto próbował – próba nie jest przypisana właścicielowi konta.
    assert event["actor_id"] is None and event["actor_email"] == "unauthenticated"
    assert event["changes"] == {"failed_login_attempts": {"old": 0, "new": 1}}
    assert WRONG not in str(event)


def test_lock_is_logged_once(client, make_user, auditor, monkeypatch):
    monkeypatch.setattr(settings, "login_max_failed_attempts", 3)
    user = make_user(Role.EMPLOYEE)
    for _ in range(5):   # 3 próby blokują konto, 2 kolejne trafiają w blokadę
        _login(client, user.email, WRONG)
    actions = [e["action"] for e in _events(client, auditor, user.id)]
    assert actions == ["account_locked", "login_failed", "login_failed"]   # najnowsze pierwsze


def test_inactive_account_login_counts_as_failed(client, make_user, auditor):
    user = make_user(Role.EMPLOYEE, is_active=False)
    _login(client, user.email)
    assert _events(client, auditor, user.id)[0]["action"] == "login_failed"


def test_unknown_email_is_not_logged(client, db):
    before = db.scalar(select(func.count()).select_from(AuditLog))
    _login(client, "nikt@example.com", WRONG)
    assert db.scalar(select(func.count()).select_from(AuditLog)) == before


def test_employee_sees_own_logins_but_not_failed_attempts(client, make_user):
    user = make_user(Role.EMPLOYEE)
    _login(client, user.email, WRONG)
    _login(client, user.email)
    own = client.get("/api/v1/audit-log", headers=headers_for(user)).json()
    assert [e["action"] for e in own] == ["login"]


def test_login_events_keep_the_chain_valid(client, make_user, auditor):
    user = make_user(Role.EMPLOYEE)
    _login(client, user.email, WRONG)
    _login(client, user.email)
    assert client.get("/api/v1/audit-log/verify", headers=auditor).json()["valid"] is True
