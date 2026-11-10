"""Wnioski o role uprzywilejowane."""
import pytest

from app.assets.models import Asset, AssetType
from app.models import Role
from tests.conftest import headers_for

URL = "/api/v1/role-requests"
NEW_USER = {"email": "nowa@example.com", "full_name": "Nowa Osoba", "password": "dlugie-haslo-123"}


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture
def board(make_user):
    return make_user(Role.BOARD)


def _request(client, admin, user_id, role="risk_manager", justification="Nowy CISO od 1 grudnia"):
    return client.post(URL, json={"user_id": user_id, "role": role, "justification": justification},
                       headers=headers_for(admin))


def _role_of(client, admin, user_id):
    return client.get(f"/api/v1/users/{user_id}", headers=headers_for(admin)).json()["role"]


# ───────────────────────────── Bezpośrednie nadawanie ról ─────────────────────────────
@pytest.mark.parametrize("role", ["employee"])
def test_admin_grants_basic_roles_directly(client, admin, role):
    r = client.post("/api/v1/users", json={**NEW_USER, "role": role}, headers=headers_for(admin))
    assert r.status_code == 201


# "admin" na liście to test regresji: wcześniej admin mógł bez niczyjej zgody tworzyć kolejnych adminów.
@pytest.mark.parametrize("role", ["admin", "risk_manager", "board", "auditor"])
def test_privileged_roles_need_a_request(client, admin, make_user, role):
    r = client.post("/api/v1/users", json={**NEW_USER, "role": role}, headers=headers_for(admin))
    assert r.status_code == 403
    assert "wniosek" in r.json()["detail"]

    user = make_user(Role.EMPLOYEE)
    r = client.patch(f"/api/v1/users/{user.id}", json={"role": role}, headers=headers_for(admin))
    assert r.status_code == 403


def test_demotion_to_employee_is_direct(client, admin, make_user):
    rm = make_user(Role.RISK_MANAGER)
    r = client.patch(f"/api/v1/users/{rm.id}", json={"role": "employee"}, headers=headers_for(admin))
    assert r.status_code == 200


# ───────────────────────────── Ponowna aktywacja konta ─────────────────────────────
@pytest.mark.parametrize("role", [Role.ADMIN, Role.RISK_MANAGER, Role.BOARD, Role.AUDITOR])
def test_privileged_account_cannot_be_reactivated_with_its_role(client, admin, make_user, role):
    # Regresja: wcześniej admin mógł przywrócić dawne konto administratora bez zgody zarządu.
    dormant = make_user(role, is_active=False)
    r = client.patch(f"/api/v1/users/{dormant.id}", json={"is_active": True}, headers=headers_for(admin))
    assert r.status_code == 403
    assert "przywraca się jako Pracownik" in r.json()["detail"]
    assert client.get(f"/api/v1/users/{dormant.id}", headers=headers_for(admin)).json()["is_active"] is False


def test_privileged_account_can_be_reactivated_as_employee(client, admin, make_user):
    dormant = make_user(Role.ADMIN, is_active=False)
    r = client.patch(f"/api/v1/users/{dormant.id}", json={"is_active": True, "role": "employee"},
                     headers=headers_for(admin))
    assert r.status_code == 200
    assert r.json()["is_active"] is True and r.json()["role"] == "employee"


def test_employee_account_is_reactivated_directly(client, admin, make_user):
    dormant = make_user(Role.EMPLOYEE, is_active=False)
    r = client.patch(f"/api/v1/users/{dormant.id}", json={"is_active": True}, headers=headers_for(admin))
    assert r.status_code == 200 and r.json()["is_active"] is True


# ───────────────────────────── Składanie ─────────────────────────────
def test_admin_files_request_and_role_stays_until_approval(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    r = _request(client, admin, user.id)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending"
    assert body["previous_role"] == "employee" and body["requested_role"] == "risk_manager"
    assert body["requested_by_id"] == admin.id and body["user_name"] == user.full_name
    assert body["user_email"] == user.email   # jednoznaczny identyfikator osoby
    assert _role_of(client, admin, user.id) == "employee"


def test_request_for_basic_role_is_rejected(client, admin, make_user):
    user = make_user(Role.EMPLOYEE)
    assert _request(client, admin, user.id, role="employee").status_code == 422


def test_admin_cannot_request_role_for_themselves(client, admin):
    r = _request(client, admin, admin.id)
    assert r.status_code == 403
    assert "własnej roli" in r.json()["detail"]


def test_only_one_pending_request_per_person(client, admin, make_user):
    user = make_user(Role.EMPLOYEE)
    assert _request(client, admin, user.id).status_code == 201
    assert _request(client, admin, user.id, role="auditor").status_code == 409


@pytest.mark.parametrize("problem", ["same_role", "inactive", "short_justification", "unknown_user"])
def test_invalid_requests(client, admin, make_user, problem):
    user = make_user(Role.RISK_MANAGER if problem == "same_role" else Role.EMPLOYEE, is_active=problem != "inactive")
    user_id = 99999 if problem == "unknown_user" else user.id
    justification = "krótko" if problem == "short_justification" else "Uzasadnienie wniosku"
    expected = {"same_role": 409, "inactive": 409, "short_justification": 422, "unknown_user": 404}[problem]
    assert _request(client, admin, user_id, justification=justification).status_code == expected


# ───────────────────────────── Rozpatrywanie ─────────────────────────────
def test_board_member_approves_and_role_changes(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, user.id).json()["id"]

    r = client.post(f"{URL}/{request_id}/approve", json={"note": "Zgoda"}, headers=headers_for(board))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "approved" and body["decided_by_id"] == board.id
    assert body["governance_exception"] is False
    assert _role_of(client, admin, user.id) == "risk_manager"


def test_admin_role_is_granted_only_after_board_approval(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    r = _request(client, admin, user.id, role="admin", justification="Drugi administrator na czas urlopu")
    assert r.status_code == 201, r.text
    # Do decyzji zarządu konto ma dotychczasową rolę.
    assert _role_of(client, admin, user.id) == "employee"

    r = client.post(f"{URL}/{r.json()['id']}/approve", json={"note": "Zgoda"}, headers=headers_for(board))
    assert r.status_code == 200, r.text
    assert _role_of(client, admin, user.id) == "admin"


def test_reject_requires_note_and_keeps_role(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, user.id).json()["id"]
    assert client.post(f"{URL}/{request_id}/reject", json={}, headers=headers_for(board)).status_code == 422

    r = client.post(f"{URL}/{request_id}/reject", json={"note": "Brak potrzeby"}, headers=headers_for(board))
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert _role_of(client, admin, user.id) == "employee"


def test_decided_request_cannot_be_decided_again(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, user.id).json()["id"]
    client.post(f"{URL}/{request_id}/approve", json={}, headers=headers_for(board))
    assert client.post(f"{URL}/{request_id}/approve", json={}, headers=headers_for(board)).status_code == 409
    assert client.post(f"{URL}/{request_id}/reject", json={"note": "Za późno"},
                       headers=headers_for(board)).status_code == 409


@pytest.mark.parametrize("role", [Role.ADMIN, Role.RISK_MANAGER, Role.EMPLOYEE, Role.AUDITOR])
def test_only_board_decides(client, admin, make_user, role):
    user = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, user.id).json()["id"]
    r = client.post(f"{URL}/{request_id}/approve", json={}, headers=headers_for(make_user(role)))
    assert r.status_code == 403


def test_approval_checks_responsibilities_in_same_transaction(client, admin, board, db, make_user):
    owner = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, owner.id, role="auditor").json()["id"]
    # Po złożeniu wniosku osoba dostaje aktywo; audytor nie może być właścicielem aktywa.
    db.add(Asset(name="CRM", asset_type=AssetType.SOFTWARE, confidentiality=1, integrity=1, availability=1,
                 owner_id=owner.id))
    db.commit()

    r = client.post(f"{URL}/{request_id}/approve", json={}, headers=headers_for(board))
    assert r.status_code == 409
    assert r.json()["conflicts"][0]["type"] == "asset"
    assert _role_of(client, admin, owner.id) == "employee"
    pending = client.get(URL, params={"status": "pending"}, headers=headers_for(board)).json()
    assert [p["id"] for p in pending] == [request_id]


# ───────────────────────────── Rozdział obowiązków (5.1, 5.2) ─────────────────────────────
def test_board_member_cannot_approve_own_request_when_others_exist(client, admin, board, make_user):
    make_user(Role.BOARD)   # drugi członek zarządu
    request_id = _request(client, admin, board.id, role="auditor").json()["id"]
    r = client.post(f"{URL}/{request_id}/approve", json={"governance_exception": True, "note": "Uchwała"},
                    headers=headers_for(board))
    assert r.status_code == 403
    assert "inny członek zarządu" in r.json()["detail"]


def test_sole_board_member_needs_explicit_governance_exception(client, admin, board):
    request_id = _request(client, admin, board.id, role="auditor").json()["id"]

    r = client.post(f"{URL}/{request_id}/approve", json={}, headers=headers_for(board))
    assert r.status_code == 403 and "governance" in r.json()["detail"]

    r = client.post(f"{URL}/{request_id}/approve", json={"governance_exception": True},
                    headers=headers_for(board))
    assert r.status_code == 422   # wyjątek wymaga uzasadnienia

    r = client.post(f"{URL}/{request_id}/approve",
                    json={"governance_exception": True, "note": "Uchwała wspólników nr 3/2026"},
                    headers=headers_for(board))
    assert r.status_code == 200, r.text
    assert r.json()["governance_exception"] is True


def test_inactive_board_members_do_not_count_as_others(client, admin, board, make_user):
    make_user(Role.BOARD, is_active=False)
    request_id = _request(client, admin, board.id, role="auditor").json()["id"]
    r = client.post(f"{URL}/{request_id}/approve", json={"governance_exception": True, "note": "Uchwała"},
                    headers=headers_for(board))
    assert r.status_code == 200


# ───────────────────────────── Odczyt i audit log ─────────────────────────────
@pytest.mark.parametrize("role,status", [
    (Role.ADMIN, 200), (Role.BOARD, 200), (Role.AUDITOR, 200), (Role.RISK_MANAGER, 403), (Role.EMPLOYEE, 403),
])
def test_who_can_list_requests(client, make_user, role, status):
    assert client.get(URL, headers=headers_for(make_user(role))).status_code == status


def test_decision_is_audited_for_request_and_account(client, admin, board, make_user):
    user = make_user(Role.EMPLOYEE)
    request_id = _request(client, admin, user.id).json()["id"]
    client.post(f"{URL}/{request_id}/approve", json={"note": "OK"}, headers=headers_for(board))

    auditor = headers_for(make_user(Role.AUDITOR))
    entries = client.get("/api/v1/audit-log", params={"actor_id": board.id}, headers=auditor).json()
    assert [(e["action"], e["entity_type"]) for e in entries] == [("update", "users"), ("approve", "role_requests")]
    assert entries[0]["changes"]["role"] == {"old": "employee", "new": "risk_manager"}
    created = client.get("/api/v1/audit-log", params={"entity_type": "role_requests", "actor_id": admin.id},
                         headers=auditor).json()
    assert [e["action"] for e in created] == ["create"]
