from app.models import Role, User

ASSET = {
    "name": "Serwer plików",
    "asset_type": "hardware",
    "confidentiality": 2,
    "integrity": 3,
    "availability": 1,
}


def test_create_and_get_asset(client):
    r = client.post("/api/v1/assets", json=ASSET)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["criticality"] == 3
    assert body["classification"] == "internal"

    r = client.get(f"/api/v1/assets/{body['id']}")
    assert r.status_code == 200
    assert r.json()["name"] == "Serwer plików"


def test_list_assets(client):
    client.post("/api/v1/assets", json=ASSET)
    client.post("/api/v1/assets", json={**ASSET, "name": "CRM"})
    r = client.get("/api/v1/assets")
    assert r.status_code == 200
    assert [a["name"] for a in r.json()] == ["Serwer plików", "CRM"]


def test_cia_outside_scale_is_rejected(client):
    r = client.post("/api/v1/assets", json={**ASSET, "confidentiality": 4})
    assert r.status_code == 422


def test_cia_is_required(client):
    payload = {k: v for k, v in ASSET.items() if k != "availability"}
    assert client.post("/api/v1/assets", json=payload).status_code == 422


def test_unknown_owner_returns_404(client):
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": 999})
    assert r.status_code == 404


def test_existing_owner_is_accepted(client, db):
    user = User(email="owner@example.com", full_name="Owner", hashed_password="x", role=Role.ASSET_OWNER)
    db.add(user)
    db.commit()
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": user.id})
    assert r.status_code == 201
    assert r.json()["owner_id"] == user.id


def test_missing_asset_returns_404(client):
    assert client.get("/api/v1/assets/12345").status_code == 404
