"""Pola `can` i `my_relation`, z których frontend włącza przyciski (zamiast własnych warunków na rolach)."""
import pytest

from app.models import Role
from tests.conftest import headers_for

URL = "/api/v1/role-requests"


def _user_entry(client, admin, user_id):
    return {u["id"]: u for u in client.get("/api/v1/users", headers=headers_for(admin)).json()}[user_id]


# ───────────────────────────── Konta ─────────────────────────────
def test_admin_can_manage_other_accounts(client, make_user):
    admin, other = make_user(Role.ADMIN), make_user(Role.EMPLOYEE)
    entry = _user_entry(client, admin, other.id)
    assert entry["can"] == {"edit": True, "change_role": True, "change_active": True,
                            "reset_password": True, "reset_keycloak_password": False, "request_role": True}
    assert entry["my_relation"] == []


def test_admin_own_row_blocks_lockout_actions(client, make_user):
    admin = make_user(Role.ADMIN)
    entry = _user_entry(client, admin, admin.id)
    assert entry["my_relation"] == ["self"]
    assert entry["can"]["edit"] is True   # np. zmiana imienia
    assert not any(entry["can"][k] for k in ("change_role", "change_active", "reset_password", "reset_keycloak_password", "request_role"))


def test_inactive_account_offers_reactivation_but_not_reset_or_request(client, make_user):
    admin, dormant = make_user(Role.ADMIN), make_user(Role.EMPLOYEE, is_active=False)
    can = _user_entry(client, admin, dormant.id)["can"]
    assert can["change_active"] is True
    assert can["reset_password"] is False and can["request_role"] is False


def test_auditor_sees_accounts_without_actions(client, make_user):
    auditor, other = make_user(Role.AUDITOR), make_user(Role.EMPLOYEE)
    entry = _user_entry(client, auditor, other.id)
    assert not any(entry["can"].values())


@pytest.mark.parametrize("key", ["change_role", "change_active", "reset_password"])
def test_can_matches_what_the_api_actually_allows_on_own_account(client, make_user, key):
    """Spójność: jeśli `can` mówi „nie”, API też odmawia."""
    admin = make_user(Role.ADMIN)
    change = {"change_role": {"role": "employee"}, "change_active": {"is_active": False},
              "reset_password": {"password": "nowe-haslo-admina-1"}}[key]
    assert _user_entry(client, admin, admin.id)["can"][key] is False
    r = client.patch(f"/api/v1/users/{admin.id}", json=change, headers=headers_for(admin))
    # Zmiana własnego hasła przez PATCH jest technicznie dozwolona (admin zna je sam), ale UI kieruje do
    # /auth/change-password; roli i aktywności API odmawia.
    assert r.status_code == (200 if key == "reset_password" else 400)


# ───────────────────────────── Wnioski o role ─────────────────────────────
def _request(client, admin, user_id):
    r = client.post(URL, json={"user_id": user_id, "role": "auditor", "justification": "Nowy audytor"},
                    headers=headers_for(admin))
    assert r.status_code == 201, r.text
    return r.json()


def test_board_member_can_decide_on_someone_else(client, make_user):
    admin, board, target = make_user(Role.ADMIN), make_user(Role.BOARD), make_user(Role.EMPLOYEE)
    _request(client, admin, target.id)
    [req] = client.get(URL, headers=headers_for(board)).json()
    assert req["can"] == {"decide": True} and req["my_relation"] == []


def test_own_request_with_other_board_members_cannot_be_decided(client, make_user):
    admin, board = make_user(Role.ADMIN), make_user(Role.BOARD)
    make_user(Role.BOARD)
    _request(client, admin, board.id)
    [req] = client.get(URL, headers=headers_for(board)).json()
    assert req["my_relation"] == ["subject"] and req["can"] == {"decide": False}


def test_own_request_of_sole_board_member_is_decidable_as_exception(client, make_user):
    admin, board = make_user(Role.ADMIN), make_user(Role.BOARD)
    _request(client, admin, board.id)
    [req] = client.get(URL, headers=headers_for(board)).json()
    # UI pokaże formularz z obowiązkowym potwierdzeniem wyjątku governance.
    assert req["my_relation"] == ["subject"] and req["can"] == {"decide": True}


@pytest.mark.parametrize("role", [Role.ADMIN, Role.AUDITOR])
def test_non_board_viewers_cannot_decide(client, make_user, role):
    admin, target = make_user(Role.ADMIN), make_user(Role.EMPLOYEE)
    _request(client, admin, target.id)
    viewer = admin if role == Role.ADMIN else make_user(Role.AUDITOR)
    [req] = client.get(URL, headers=headers_for(viewer)).json()
    assert req["can"] == {"decide": False}


def test_decided_request_is_no_longer_decidable(client, make_user):
    admin, board, target = make_user(Role.ADMIN), make_user(Role.BOARD), make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, target.id)["id"]
    body = client.post(f"{URL}/{request_id}/reject", json={"note": "Nie teraz"}, headers=headers_for(board)).json()
    assert body["can"] == {"decide": False}
