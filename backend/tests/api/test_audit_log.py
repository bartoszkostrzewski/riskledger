import pytest

from app.models import Role
from tests.conftest import headers_for

ASSET = {
    "name": "Serwer plików",
    "asset_type": "hardware",
    "confidentiality": 2,
    "integrity": 3,
    "availability": 1,
}
NEW_USER = {
    "email": "jan@example.com",
    "full_name": "Jan Kowalski",
    "role": "employee",
    "password": "a-long-enough-password",
}


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture
def rm(make_user):
    return make_user(Role.RISK_MANAGER)


@pytest.fixture
def auditor(make_user):
    return headers_for(make_user(Role.AUDITOR))


def get_log(client, headers, **params):
    r = client.get("/api/v1/audit-log", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_asset_creation_is_logged(client, rm, auditor):
    asset_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(rm)).json()["id"]

    [entry] = get_log(client, auditor, entity_type="assets")
    assert entry["action"] == "create"
    assert entry["entity_id"] == asset_id
    assert entry["actor_id"] == rm.id
    assert entry["actor_email"] == rm.email
    assert entry["changes"]["asset_type"] == {"old": None, "new": "hardware"}
    assert "id" not in entry["changes"] and "created_at" not in entry["changes"]


def test_user_creation_masks_password(client, admin, auditor):
    client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin))

    [entry] = get_log(client, auditor, entity_type="users")
    assert entry["changes"]["email"]["new"] == "jan@example.com"
    assert entry["changes"]["hashed_password"] == {"old": None, "new": "***"}


def test_user_update_logs_only_changed_fields(client, admin, auditor):
    user_id = client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin)).json()["id"]
    # full_name bez zmian, is_active zmienione: w logu ma być tylko is_active.
    client.patch(f"/api/v1/users/{user_id}", json={"is_active": False, "full_name": "Jan Kowalski"},
                 headers=headers_for(admin))

    entry = get_log(client, auditor, entity_type="users", entity_id=user_id)[0]
    assert entry["action"] == "update"
    assert entry["changes"] == {"is_active": {"old": True, "new": False}}


def test_noop_update_is_not_logged(client, admin, auditor):
    user_id = client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin)).json()["id"]
    client.patch(f"/api/v1/users/{user_id}", json={"full_name": "Jan Kowalski"}, headers=headers_for(admin))

    assert len(get_log(client, auditor, entity_type="users", entity_id=user_id)) == 1


def test_rejected_operation_leaves_no_entry(client, rm, auditor):
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": 999}, headers=headers_for(rm))
    assert r.status_code == 404
    assert get_log(client, auditor) == []


def test_newest_first_and_filter_by_actor(client, rm, make_user, auditor):
    other_rm = make_user(Role.RISK_MANAGER)
    client.post("/api/v1/assets", json=ASSET, headers=headers_for(rm))
    client.post("/api/v1/assets", json={**ASSET, "name": "CRM"}, headers=headers_for(other_rm))

    entries = get_log(client, auditor)
    assert [e["changes"]["name"]["new"] for e in entries] == ["CRM", "Serwer plików"]
    assert [e["actor_id"] for e in get_log(client, auditor, actor_id=other_rm.id)] == [other_rm.id]


def test_limit_is_capped(client, auditor):
    r = client.get("/api/v1/audit-log", headers=auditor, params={"limit": 1000})
    assert r.status_code == 422


# ───────────────────────────── RBAC ─────────────────────────────
def test_requires_authentication(client):
    assert client.get("/api/v1/audit-log").status_code == 401


def test_only_auditor_reads_full_log(client, auditor):
    assert client.get("/api/v1/audit-log", headers=auditor).status_code == 200


@pytest.mark.parametrize("role", [Role.ADMIN, Role.RISK_MANAGER, Role.BOARD])
def test_other_roles_cannot_read(client, auth_headers, role):
    r = client.get("/api/v1/audit-log", headers=auth_headers(role))
    assert r.status_code == 403
    assert "Audytor" in r.json()["detail"]


def test_employee_sees_only_own_actions(client, rm, make_user):
    alice, bob = make_user(Role.EMPLOYEE), make_user(Role.EMPLOYEE)
    client.post("/api/v1/assets", json=ASSET, headers=headers_for(alice))
    client.post("/api/v1/assets", json={**ASSET, "name": "Laptop Boba"}, headers=headers_for(bob))
    client.post("/api/v1/assets", json={**ASSET, "name": "Od RM"}, headers=headers_for(rm))

    entries = get_log(client, headers_for(alice))
    assert [e["actor_id"] for e in entries] == [alice.id]
    assert get_log(client, headers_for(alice), actor_id=alice.id) == entries
    # Próba podejrzenia cudzych działań przez filtr kończy się odmową, a nie pustą listą.
    assert client.get("/api/v1/audit-log", params={"actor_id": bob.id},
                      headers=headers_for(alice)).status_code == 403


def test_log_is_read_only(client, auditor):
    assert client.post("/api/v1/audit-log", json={}, headers=auditor).status_code == 405
    assert client.delete("/api/v1/audit-log", headers=auditor).status_code == 405
