import pytest

from app.cli.commands import seed_threats
from app.models import Role, Threat
from app.threats.catalog import THREATS

THREAT = {"code": "TH-99", "name": "Testowe zagrożenie", "source": "technical"}
URL = "/api/v1/threats"


@pytest.fixture
def rm(auth_headers):
    return auth_headers(Role.RISK_MANAGER)


@pytest.fixture
def auditor(auth_headers):
    return auth_headers(Role.AUDITOR)


def _create(client, headers, **overrides):
    r = client.post(URL, json={**THREAT, **overrides}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_and_get_threat(client, rm):
    created = _create(client, rm)
    assert created["source"] == "technical"
    assert created["archived_at"] is None

    r = client.get(f"{URL}/{created['id']}", headers=rm)
    assert r.status_code == 200
    assert r.json()["name"] == "Testowe zagrożenie"


def test_get_missing_threat_returns_404(client, rm):
    assert client.get(f"{URL}/999", headers=rm).status_code == 404


def test_invalid_source_is_rejected(client, rm):
    assert client.post(URL, json={**THREAT, "source": "aliens"}, headers=rm).status_code == 422


@pytest.mark.parametrize("field", ["code", "name"])
def test_duplicate_code_or_name_returns_409(client, rm, field):
    _create(client, rm)
    other = {"code": "TH-98", "name": "Inna nazwa", field: THREAT[field]}
    r = client.post(URL, json={**THREAT, **other}, headers=rm)
    assert r.status_code == 409 and r.json()["field"] == field   # formularz pokazuje błąd przy tym polu


def test_list_sorted_by_code_and_filtered_by_source(client, rm):
    _create(client, rm, code="TH-02", name="Bb", source="environmental")
    _create(client, rm, code="TH-01", name="Aa")
    _create(client, rm, code=None, name="Bez kodu")

    r = client.get(URL, headers=rm)
    assert [t["name"] for t in r.json()] == ["Aa", "Bb", "Bez kodu"]

    r = client.get(URL, params={"source": "environmental"}, headers=rm)
    assert [t["name"] for t in r.json()] == ["Bb"]


def test_update_threat(client, rm):
    threat = _create(client, rm)
    r = client.patch(f"{URL}/{threat['id']}", json={"description": "Opis"}, headers=rm)
    assert r.status_code == 200
    assert r.json()["description"] == "Opis"
    assert r.json()["name"] == THREAT["name"]


def test_update_keeping_own_name_is_not_a_conflict(client, rm):
    threat = _create(client, rm)
    r = client.patch(f"{URL}/{threat['id']}", json={"name": THREAT["name"]}, headers=rm)
    assert r.status_code == 200


def test_update_to_taken_name_returns_409(client, rm):
    _create(client, rm)
    other = _create(client, rm, code="TH-98", name="Inne")
    r = client.patch(f"{URL}/{other['id']}", json={"name": THREAT["name"]}, headers=rm)
    assert r.status_code == 409


def test_update_rejects_null_in_required_field(client, rm):
    threat = _create(client, rm)
    assert client.patch(f"{URL}/{threat['id']}", json={"name": None}, headers=rm).status_code == 422


def test_archive_hides_from_list_and_blocks_editing(client, rm):
    threat = _create(client, rm)
    r = client.post(f"{URL}/{threat['id']}/archive", headers=rm)
    assert r.status_code == 200
    assert r.json()["archived_at"] is not None

    assert client.get(URL, headers=rm).json() == []
    assert len(client.get(URL, params={"include_archived": True}, headers=rm).json()) == 1
    assert client.patch(f"{URL}/{threat['id']}", json={"name": "X y"}, headers=rm).status_code == 409
    assert client.post(f"{URL}/{threat['id']}/archive", headers=rm).status_code == 409

    r = client.post(f"{URL}/{threat['id']}/restore", headers=rm)
    assert r.status_code == 200
    assert r.json()["archived_at"] is None
    assert client.post(f"{URL}/{threat['id']}/restore", headers=rm).status_code == 409


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.BOARD, Role.AUDITOR])
def test_only_risk_manager_can_modify(client, rm, auth_headers, role):
    threat = _create(client, rm)
    headers = auth_headers(role)
    assert client.post(URL, json={**THREAT, "code": "TH-50", "name": "Nowe"}, headers=headers).status_code == 403
    assert client.patch(f"{URL}/{threat['id']}", json={"description": "x"}, headers=headers).status_code == 403
    assert client.post(f"{URL}/{threat['id']}/archive", headers=headers).status_code == 403
    # Odczyt katalogu jest dla wszystkich ról biznesowych.
    assert client.get(URL, headers=headers).status_code == 200


def test_risk_manager_can_create(client, auth_headers):
    r = client.post(URL, json=THREAT, headers=auth_headers(Role.RISK_MANAGER))
    assert r.status_code == 201


def test_requires_authentication(client):
    assert client.get(URL).status_code == 401


def test_changes_are_audited(client, rm, auditor):
    threat = _create(client, rm)
    client.patch(f"{URL}/{threat['id']}", json={"source": "environmental"}, headers=rm)
    client.post(f"{URL}/{threat['id']}/archive", headers=rm)

    r = client.get("/api/v1/audit-log", params={"entity_type": "threats", "entity_id": threat["id"]}, headers=auditor)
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


def test_admin_cannot_read_or_modify_threats(client, rm, auth_headers):
    threat = _create(client, rm)
    admin = auth_headers(Role.ADMIN)
    assert client.get(URL, headers=admin).status_code == 403
    assert client.get(f"{URL}/{threat['id']}", headers=admin).status_code == 403
    assert client.post(URL, json={**THREAT, "code": "TH-51", "name": "Inne"}, headers=admin).status_code == 403


def test_employee_does_not_see_archived_threats(client, rm, auth_headers):
    threat = _create(client, rm)
    client.post(f"{URL}/{threat['id']}/archive", headers=rm)
    employee = auth_headers(Role.EMPLOYEE)
    assert client.get(URL, params={"include_archived": True}, headers=employee).status_code == 403
    # Zarchiwizowany obiekt jest dla pracownika „niewidoczny”, a nie „zabroniony”.
    assert client.get(f"{URL}/{threat['id']}", headers=employee).status_code == 404


def test_list_search_sort_and_total(client, rm):
    _create(client, rm, code="TH-02", name="Phishing", description="Wyłudzenie haseł e-mailem")
    _create(client, rm, code="TH-01", name="Pożar")
    _create(client, rm, code=None, name="Awaria zasilania")

    def get(**params):
        r = client.get(URL, params=params, headers=rm)
        assert r.status_code == 200, r.text
        return [t["name"] for t in r.json()], int(r.headers["x-total-count"])

    assert get() == (["Pożar", "Phishing", "Awaria zasilania"], 3)   # po kodzie, bez kodu na końcu
    assert get(sort="name") == (["Awaria zasilania", "Phishing", "Pożar"], 3)
    assert get(q="e-mail") == (["Phishing"], 1)                       # opis też się liczy
    assert get(q="th-0", limit=1) == (["Pożar"], 2)
    assert client.get(URL, params={"sort": "created"}, headers=rm).status_code == 422
