"""Log techniczny: JSON z samymi metadanymi; bez haseł, tokenów, e-maili i treści żądań."""
import json
import logging

import pytest

from app.core.logging import JsonFormatter
from app.models import Role
from tests.conftest import TEST_PASSWORD, headers_for

FORMATTER = JsonFormatter()


def _formatted(caplog) -> list[dict]:
    return [json.loads(FORMATTER.format(rec)) for rec in caplog.records if rec.name.startswith("app.")]


@pytest.fixture
def capture(caplog):
    caplog.set_level(logging.INFO, logger="app")
    return caplog


def test_request_is_logged_as_json_with_metadata_only(client, make_user, capture):
    user = make_user(Role.RISK_MANAGER)
    r = client.get("/api/v1/assets?include_archived=true", headers=headers_for(user))
    assert r.status_code == 200

    [entry] = [e for e in _formatted(capture) if e["event"] == "request"]
    assert entry["method"] == "GET" and entry["path"] == "/api/v1/assets" and entry["status"] == 200
    assert entry["user_id"] == user.id and entry["level"] == "INFO"
    assert entry["request_id"] == r.headers["X-Request-ID"]
    assert "include_archived" not in json.dumps(entry)   # bez query stringów


def test_path_is_the_route_template(client, make_user, capture):
    client.get("/api/v1/assets/12345", headers=headers_for(make_user(Role.RISK_MANAGER)))
    [entry] = [e for e in _formatted(capture) if e["event"] == "request"]
    assert entry["path"] == "/api/v1/assets/{asset_id}" and entry["status"] == 404


def test_login_never_logs_password_token_or_email(client, make_user, capture):
    user = make_user(Role.EMPLOYEE, email="poufny.adres@firma.pl")
    ok = client.post("/api/v1/auth/login", data={"username": user.email, "password": TEST_PASSWORD})
    client.post("/api/v1/auth/login", data={"username": user.email, "password": "bledne-haslo-xyz"})

    text = json.dumps(_formatted(capture), ensure_ascii=False)
    for secret in (TEST_PASSWORD, "bledne-haslo-xyz", ok.json()["access_token"], "poufny.adres@firma.pl"):
        assert secret not in text


def test_failed_login_is_a_security_event(client, make_user, capture):
    user = make_user(Role.EMPLOYEE)
    client.post("/api/v1/auth/login", data={"username": user.email, "password": "bledne-haslo-xyz"})
    events = [e for e in _formatted(capture) if e["logger"] == "app.security"]
    assert [e["event"] for e in events] == ["login_failed"]
    assert events[0]["level"] == "WARNING" and events[0]["user_id"] is None


def test_forbidden_request_is_a_security_event(client, make_user, capture):
    admin = make_user(Role.ADMIN)
    assert client.get("/api/v1/assets", headers=headers_for(admin)).status_code == 403
    [event] = [e for e in _formatted(capture) if e["logger"] == "app.security"]
    assert event["event"] == "access_denied" and event["user_id"] == admin.id and event["path"] == "/api/v1/assets"


def test_lock_and_attempts_during_lock_are_security_events(client, make_user, capture, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "login_max_failed_attempts", 2)
    user = make_user(Role.EMPLOYEE)
    for _ in range(3):
        client.post("/api/v1/auth/login", data={"username": user.email, "password": "bledne-haslo-xyz"})
    events = [e["event"] for e in _formatted(capture) if e["logger"] == "app.security" and e.get("user_id") == user.id]
    assert events == ["account_locked", "login_during_lock"]
