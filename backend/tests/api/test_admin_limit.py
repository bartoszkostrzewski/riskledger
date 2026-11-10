"""Ostrzeżenie o liczbie kont administratora: widzi je zarząd przy wniosku, trafia do logu i do CLI."""
import logging

import pytest

from app.cli import __main__ as cli
from app.models import Role
from tests.conftest import headers_for

URL = "/api/v1/role-requests"


@pytest.fixture
def board(make_user):
    return make_user(Role.BOARD)


def _request(client, admin, user_id, role):
    r = client.post(URL, json={"user_id": user_id, "role": role, "justification": "Uzasadnienie wniosku"},
                    headers=headers_for(admin))
    assert r.status_code == 201, r.text
    return r.json()


def test_admin_request_within_limit_has_no_warning(client, make_user):
    admin = make_user(Role.ADMIN)   # 1 admin + 1 z wniosku = 2, w granicy
    body = _request(client, admin, make_user(Role.EMPLOYEE).id, "admin")
    assert body["warnings"] == []


def test_admin_request_above_limit_warns_the_board(client, make_user, board):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN)            # już 2 aktywnych adminów
    body = _request(client, admin, make_user(Role.EMPLOYEE).id, "admin")
    assert len(body["warnings"]) == 1 and "3 aktywnych kont administratora" in body["warnings"][0]

    # Zarząd widzi ostrzeżenie na liście wniosków do decyzji.
    pending = client.get(URL, params={"status": "pending"}, headers=headers_for(board)).json()
    assert pending[0]["warnings"] == body["warnings"]


def test_inactive_admins_do_not_count(client, make_user):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN, is_active=False)
    make_user(Role.ADMIN, is_active=False)
    assert _request(client, admin, make_user(Role.EMPLOYEE).id, "admin")["warnings"] == []


def test_other_roles_never_warn(client, make_user):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN)
    make_user(Role.ADMIN)
    assert _request(client, admin, make_user(Role.EMPLOYEE).id, "risk_manager")["warnings"] == []


def test_decided_requests_have_no_warning(client, make_user, board):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN)
    request_id = _request(client, admin, make_user(Role.EMPLOYEE).id, "admin")["id"]
    r = client.post(f"{URL}/{request_id}/reject", json={"note": "Wystarczą dwa konta"}, headers=headers_for(board))
    assert r.status_code == 200 and r.json()["warnings"] == []


def test_approval_above_limit_is_logged_without_personal_data(client, make_user, board, caplog):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN)
    target = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, target.id, "admin")["id"]

    with caplog.at_level(logging.WARNING, logger="app.security"):
        r = client.post(f"{URL}/{request_id}/approve", json={"note": "Zgoda"}, headers=headers_for(board))
    assert r.status_code == 200
    [event] = [rec for rec in caplog.records if rec.getMessage() == "admin_limit_exceeded"]
    assert event.fields == {"active_admins": 3, "role_request_id": request_id}
    logged = " ".join(f"{rec.getMessage()} {getattr(rec, 'fields', '')}" for rec in caplog.records)
    assert target.email not in logged and target.full_name not in logged


def test_cli_warns_but_still_creates_admin(db, make_user, monkeypatch, capsys):
    make_user(Role.ADMIN)
    make_user(Role.ADMIN)
    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    monkeypatch.setenv("RISKLEDGER_ADMIN_PASSWORD", "awaryjne-haslo-admina")

    assert cli.main(["create-admin", "--email", "trzeci@firma.pl", "--name", "Trzeci Admin"]) == 0
    out = capsys.readouterr()
    assert "Utworzono administratora trzeci@firma.pl" in out.out
    assert "3 aktywnych kont administratora" in out.err
