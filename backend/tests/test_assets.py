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


@pytest.fixture
def admin(auth_headers):
    return auth_headers(Role.ADMIN)


def test_create_and_get_asset(client, admin):
    r = client.post("/api/v1/assets", json=ASSET, headers=admin)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["criticality"] == 3
    assert body["classification"] == "internal"

    r = client.get(f"/api/v1/assets/{body['id']}", headers=admin)
    assert r.status_code == 200
    assert r.json()["name"] == "Serwer plików"


def test_list_assets(client, admin):
    client.post("/api/v1/assets", json=ASSET, headers=admin)
    client.post("/api/v1/assets", json={**ASSET, "name": "CRM"}, headers=admin)
    r = client.get("/api/v1/assets", headers=admin)
    assert r.status_code == 200
    assert [a["name"] for a in r.json()] == ["Serwer plików", "CRM"]


def test_cia_outside_scale_is_rejected(client, admin):
    r = client.post("/api/v1/assets", json={**ASSET, "confidentiality": 4}, headers=admin)
    assert r.status_code == 422


def test_cia_is_required(client, admin):
    payload = {k: v for k, v in ASSET.items() if k != "availability"}
    assert client.post("/api/v1/assets", json=payload, headers=admin).status_code == 422


def test_unknown_owner_returns_404(client, admin):
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": 999}, headers=admin)
    assert r.status_code == 404


def test_existing_owner_is_accepted(client, admin, make_user):
    owner = make_user(Role.ASSET_OWNER)
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": owner.id}, headers=admin)
    assert r.status_code == 201
    assert r.json()["owner_id"] == owner.id


def test_missing_asset_returns_404(client, admin):
    assert client.get("/api/v1/assets/12345", headers=admin).status_code == 404


# ───────────────────────────── RBAC ─────────────────────────────
def test_requires_authentication(client):
    assert client.get("/api/v1/assets").status_code == 401
    assert client.post("/api/v1/assets", json=ASSET).status_code == 401


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read(client, auth_headers, role):
    assert client.get("/api/v1/assets", headers=auth_headers(role)).status_code == 200


def test_board_cannot_create(client, auth_headers):
    assert client.post("/api/v1/assets", json=ASSET, headers=auth_headers(Role.BOARD)).status_code == 403


def test_risk_manager_can_create(client, auth_headers):
    assert client.post("/api/v1/assets", json=ASSET, headers=auth_headers(Role.RISK_MANAGER)).status_code == 201


def test_asset_owner_creates_asset_for_self(client, make_user):
    owner = make_user(Role.ASSET_OWNER)
    r = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner))
    assert r.status_code == 201
    assert r.json()["owner_id"] == owner.id


def test_asset_owner_cannot_assign_someone_else(client, make_user):
    owner, other = make_user(Role.ASSET_OWNER), make_user(Role.ASSET_OWNER)
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": other.id}, headers=headers_for(owner))
    assert r.status_code == 403


# ───────────────────────────── Edycja (PATCH) ─────────────────────────────
@pytest.fixture
def asset_id(client, admin):
    return client.post("/api/v1/assets", json=ASSET, headers=admin).json()["id"]


def test_patch_updates_only_sent_fields(client, admin, asset_id):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"availability": 3, "location": "Serwerownia A"},
                     headers=admin)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["availability"] == 3 and body["location"] == "Serwerownia A"
    assert body["name"] == "Serwer plików" and body["integrity"] == 3   # reszta bez zmian
    assert body["criticality"] == 3


def test_patch_can_clear_optional_field(client, admin, asset_id):
    client.patch(f"/api/v1/assets/{asset_id}", json={"location": "Biuro"}, headers=admin)
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"location": None}, headers=admin)
    assert r.json()["location"] is None


@pytest.mark.parametrize("field", ["name", "asset_type", "confidentiality"])
def test_patch_rejects_null_in_required_field(client, admin, asset_id, field):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={field: None}, headers=admin).status_code == 422


def test_patch_validates_cia_scale(client, admin, asset_id):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"integrity": 0}, headers=admin).status_code == 422


def test_patch_missing_asset_returns_404(client, admin):
    assert client.patch("/api/v1/assets/999", json={"name": "X1"}, headers=admin).status_code == 404


def test_patch_unknown_owner_returns_404(client, admin, asset_id):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"owner_id": 999}, headers=admin).status_code == 404


def test_patch_is_audited_with_diff(client, admin, asset_id):
    client.patch(f"/api/v1/assets/{asset_id}", json={"integrity": 1, "name": "Serwer plików"}, headers=admin)
    entries = client.get("/api/v1/audit-log", params={"entity_type": "assets", "entity_id": asset_id},
                         headers=admin).json()
    assert [e["action"] for e in entries] == ["update", "create"]
    assert entries[0]["changes"] == {"integrity": {"old": 3, "new": 1}}


def test_risk_manager_can_edit_any_asset(client, admin, asset_id, auth_headers):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=auth_headers(Role.RISK_MANAGER))
    assert r.status_code == 200


def test_board_cannot_edit(client, asset_id, auth_headers):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=auth_headers(Role.BOARD))
    assert r.status_code == 403


def test_asset_owner_edits_own_asset_only(client, make_user):
    owner, other = make_user(Role.ASSET_OWNER), make_user(Role.ASSET_OWNER)
    own_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner)).json()["id"]

    assert client.patch(f"/api/v1/assets/{own_id}", json={"name": "Mój NAS"},
                        headers=headers_for(owner)).status_code == 200
    assert client.patch(f"/api/v1/assets/{own_id}", json={"name": "Cudzy NAS"},
                        headers=headers_for(other)).status_code == 403


def test_asset_owner_cannot_hand_over_asset(client, make_user):
    owner, other = make_user(Role.ASSET_OWNER), make_user(Role.ASSET_OWNER)
    own_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner)).json()["id"]
    for new_owner in (other.id, None):
        r = client.patch(f"/api/v1/assets/{own_id}", json={"owner_id": new_owner}, headers=headers_for(owner))
        assert r.status_code == 403


# ───────────────────────────── Archiwizacja ─────────────────────────────
def test_archive_hides_asset_from_default_list(client, admin, asset_id):
    r = client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin)
    assert r.status_code == 200
    assert r.json()["archived_at"] is not None

    assert client.get("/api/v1/assets", headers=admin).json() == []
    archived = client.get("/api/v1/assets", params={"include_archived": True}, headers=admin).json()
    assert [a["id"] for a in archived] == [asset_id]
    assert client.get(f"/api/v1/assets/{asset_id}", headers=admin).status_code == 200


def test_archive_twice_returns_409(client, admin, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin)
    assert client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin).status_code == 409


def test_archived_asset_cannot_be_edited(client, admin, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin)
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=admin).status_code == 409


def test_restore_brings_asset_back(client, admin, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin)
    r = client.post(f"/api/v1/assets/{asset_id}/restore", headers=admin)
    assert r.status_code == 200 and r.json()["archived_at"] is None
    assert [a["id"] for a in client.get("/api/v1/assets", headers=admin).json()] == [asset_id]


def test_restore_active_asset_returns_409(client, admin, asset_id):
    assert client.post(f"/api/v1/assets/{asset_id}/restore", headers=admin).status_code == 409


def test_archive_and_restore_are_audited(client, admin, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=admin)
    client.post(f"/api/v1/assets/{asset_id}/restore", headers=admin)
    entries = client.get("/api/v1/audit-log", params={"entity_type": "assets", "entity_id": asset_id},
                         headers=admin).json()
    assert [e["action"] for e in entries] == ["restore", "archive", "create"]
    assert entries[0]["changes"]["archived_at"]["new"] is None
    assert entries[1]["changes"]["archived_at"]["old"] is None


@pytest.mark.parametrize("role", [Role.ASSET_OWNER, Role.BOARD])
def test_only_admin_and_risk_manager_can_archive(client, asset_id, auth_headers, role):
    headers = auth_headers(role)
    assert client.post(f"/api/v1/assets/{asset_id}/archive", headers=headers).status_code == 403
    assert client.post(f"/api/v1/assets/{asset_id}/restore", headers=headers).status_code == 403


def test_risk_manager_can_archive(client, asset_id, auth_headers):
    assert client.post(f"/api/v1/assets/{asset_id}/archive",
                       headers=auth_headers(Role.RISK_MANAGER)).status_code == 200


def test_there_is_no_hard_delete(client, admin, asset_id):
    assert client.delete(f"/api/v1/assets/{asset_id}", headers=admin).status_code == 405
