import pytest

from app.cli.commands import seed_threats
from app.models import Role, Threat
from app.threats.catalog import THREATS

THREAT = {"code": "TH-99", "name": "Testowe zagrożenie", "source": "technical"}
URL = "/api/v1/threats"


@pytest.fixture
def admin(auth_headers):
    return auth_headers(Role.ADMIN)


def _create(client, headers, **overrides):
    r = client.post(URL, json={**THREAT, **overrides}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_and_get_threat(client, admin):
    created = _create(client, admin)
    assert created["source"] == "technical"
    assert created["archived_at"] is None

    r = client.get(f"{URL}/{created['id']}", headers=admin)
    assert r.status_code == 200
    assert r.json()["name"] == "Testowe zagrożenie"


def test_get_missing_threat_returns_404(client, admin):
    assert client.get(f"{URL}/999", headers=admin).status_code == 404


def test_invalid_source_is_rejected(client, admin):
    assert client.post(URL, json={**THREAT, "source": "aliens"}, headers=admin).status_code == 422


@pytest.mark.parametrize("field", ["code", "name"])
def test_duplicate_code_or_name_returns_409(client, admin, field):
    _create(client, admin)
    other = {"code": "TH-98", "name": "Inna nazwa", field: THREAT[field]}
    assert client.post(URL, json={**THREAT, **other}, headers=admin).status_code == 409


def test_list_sorted_by_code_and_filtered_by_source(client, admin):
    _create(client, admin, code="TH-02", name="Bb", source="environmental")
    _create(client, admin, code="TH-01", name="Aa")
    _create(client, admin, code=None, name="Bez kodu")

    r = client.get(URL, headers=admin)
    assert [t["name"] for t in r.json()] == ["Aa", "Bb", "Bez kodu"]

    r = client.get(URL, params={"source": "environmental"}, headers=admin)
    assert [t["name"] for t in r.json()] == ["Bb"]


def test_update_threat(client, admin):
    threat = _create(client, admin)
    r = client.patch(f"{URL}/{threat['id']}", json={"description": "Opis"}, headers=admin)
    assert r.status_code == 200
    assert r.json()["description"] == "Opis"
    assert r.json()["name"] == THREAT["name"]


def test_update_keeping_own_name_is_not_a_conflict(client, admin):
    threat = _create(client, admin)
    r = client.patch(f"{URL}/{threat['id']}", json={"name": THREAT["name"]}, headers=admin)
    assert r.status_code == 200


def test_update_to_taken_name_returns_409(client, admin):
    _create(client, admin)
    other = _create(client, admin, code="TH-98", name="Inne")
    r = client.patch(f"{URL}/{other['id']}", json={"name": THREAT["name"]}, headers=admin)
    assert r.status_code == 409


def test_update_rejects_null_in_required_field(client, admin):
    threat = _create(client, admin)
    assert client.patch(f"{URL}/{threat['id']}", json={"name": None}, headers=admin).status_code == 422


def test_archive_hides_from_list_and_blocks_editing(client, admin):
    threat = _create(client, admin)
    r = client.post(f"{URL}/{threat['id']}/archive", headers=admin)
    assert r.status_code == 200
    assert r.json()["archived_at"] is not None

    assert client.get(URL, headers=admin).json() == []
    assert len(client.get(URL, params={"include_archived": True}, headers=admin).json()) == 1
    assert client.patch(f"{URL}/{threat['id']}", json={"name": "X y"}, headers=admin).status_code == 409
    assert client.post(f"{URL}/{threat['id']}/archive", headers=admin).status_code == 409

    r = client.post(f"{URL}/{threat['id']}/restore", headers=admin)
    assert r.status_code == 200
    assert r.json()["archived_at"] is None
    assert client.post(f"{URL}/{threat['id']}/restore", headers=admin).status_code == 409


@pytest.mark.parametrize("role", [Role.ASSET_OWNER, Role.BOARD])
def test_only_admin_and_risk_manager_can_modify(client, admin, auth_headers, role):
    threat = _create(client, admin)
    headers = auth_headers(role)
    assert client.post(URL, json={**THREAT, "code": "TH-50", "name": "Nowe"}, headers=headers).status_code == 403
    assert client.patch(f"{URL}/{threat['id']}", json={"description": "x"}, headers=headers).status_code == 403
    assert client.post(f"{URL}/{threat['id']}/archive", headers=headers).status_code == 403
    # Odczyt katalogu jest dla wszystkich zalogowanych.
    assert client.get(URL, headers=headers).status_code == 200


def test_risk_manager_can_create(client, auth_headers):
    r = client.post(URL, json=THREAT, headers=auth_headers(Role.RISK_MANAGER))
    assert r.status_code == 201


def test_requires_authentication(client):
    assert client.get(URL).status_code == 401


def test_changes_are_audited(client, admin):
    threat = _create(client, admin)
    client.patch(f"{URL}/{threat['id']}", json={"source": "environmental"}, headers=admin)
    client.post(f"{URL}/{threat['id']}/archive", headers=admin)

    r = client.get("/api/v1/audit-log", params={"entity_type": "threats", "entity_id": threat["id"]}, headers=admin)
    entries = r.json()
    assert [e["action"] for e in entries] == ["archive", "update", "create"]
    assert entries[1]["changes"] == {"source": {"old": "technical", "new": "environmental"}}


# ───────────────────────────── Seed ─────────────────────────────
def test_seed_threats_is_idempotent(db):
    assert seed_threats(db) == len(THREATS)
    assert seed_threats(db) == 0
    assert db.query(Threat).count() == len(THREATS)


def test_seed_skips_threat_with_existing_name(db):
    db.add(Threat(name=THREATS[0]["name"], source=THREATS[0]["source"]))
    db.commit()
    assert seed_threats(db) == len(THREATS) - 1


def test_catalog_has_unique_codes_and_names():
    assert len({t["code"] for t in THREATS}) == len(THREATS)
    assert len({t["name"] for t in THREATS}) == len(THREATS)
