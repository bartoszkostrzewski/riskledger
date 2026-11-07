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
    "role": "asset_owner",
    "password": "a-long-enough-password",
}


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)


def get_log(client, headers, **params):
    r = client.get("/api/v1/audit-log", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_asset_creation_is_logged(client, admin):
    asset_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(admin)).json()["id"]

    [entry] = get_log(client, headers_for(admin), entity_type="assets")
    assert entry["action"] == "create"
    assert entry["entity_id"] == asset_id
    assert entry["actor_id"] == admin.id
    assert entry["actor_email"] == admin.email
    assert entry["changes"]["asset_type"] == {"old": None, "new": "hardware"}
    assert "id" not in entry["changes"] and "created_at" not in entry["changes"]


def test_user_creation_masks_password(client, admin):
    client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin))

    [entry] = get_log(client, headers_for(admin), entity_type="users")
    assert entry["changes"]["email"]["new"] == "jan@example.com"
    assert entry["changes"]["hashed_password"] == {"old": None, "new": "***"}


def test_user_update_logs_only_changed_fields(client, admin):
    user_id = client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin)).json()["id"]
    client.patch(f"/api/v1/users/{user_id}", json={"role": "risk_manager", "full_name": "Jan Kowalski"},
                 headers=headers_for(admin))

    entry = get_log(client, headers_for(admin), entity_type="users", entity_id=user_id)[0]
    assert entry["action"] == "update"
    assert entry["changes"] == {"role": {"old": "asset_owner", "new": "risk_manager"}}


def test_noop_update_is_not_logged(client, admin):
    user_id = client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin)).json()["id"]
    client.patch(f"/api/v1/users/{user_id}", json={"full_name": "Jan Kowalski"}, headers=headers_for(admin))

    assert len(get_log(client, headers_for(admin), entity_type="users", entity_id=user_id)) == 1


def test_rejected_operation_leaves_no_entry(client, admin):
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": 999}, headers=headers_for(admin))
    assert r.status_code == 404
    assert get_log(client, headers_for(admin)) == []


def test_newest_first_and_filter_by_actor(client, admin, make_user):
    rm = make_user(Role.RISK_MANAGER)
    client.post("/api/v1/assets", json=ASSET, headers=headers_for(admin))
    client.post("/api/v1/assets", json={**ASSET, "name": "CRM"}, headers=headers_for(rm))

    entries = get_log(client, headers_for(admin))
    assert [e["changes"]["name"]["new"] for e in entries] == ["CRM", "Serwer plików"]
    assert [e["actor_id"] for e in get_log(client, headers_for(admin), actor_id=rm.id)] == [rm.id]


def test_limit_is_capped(client, admin):
    r = client.get("/api/v1/audit-log", headers=headers_for(admin), params={"limit": 1000})
    assert r.status_code == 422


# ───────────────────────────── RBAC ─────────────────────────────
def test_requires_authentication(client):
    assert client.get("/api/v1/audit-log").status_code == 401


@pytest.mark.parametrize("role", [Role.ADMIN, Role.RISK_MANAGER])
def test_admin_and_risk_manager_can_read(client, auth_headers, role):
    assert client.get("/api/v1/audit-log", headers=auth_headers(role)).status_code == 200


@pytest.mark.parametrize("role", [Role.ASSET_OWNER, Role.BOARD])
def test_other_roles_cannot_read(client, auth_headers, role):
    assert client.get("/api/v1/audit-log", headers=auth_headers(role)).status_code == 403


def test_log_is_read_only(client, auth_headers):
    headers = auth_headers(Role.ADMIN)
    assert client.post("/api/v1/audit-log", json={}, headers=headers).status_code == 405
    assert client.delete("/api/v1/audit-log", headers=headers).status_code == 405
