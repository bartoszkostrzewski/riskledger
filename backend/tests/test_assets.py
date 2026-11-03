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
