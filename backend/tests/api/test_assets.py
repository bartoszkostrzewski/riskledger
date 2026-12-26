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
def rm(auth_headers):
    return auth_headers(Role.RISK_MANAGER)


@pytest.fixture
def auditor(auth_headers):
    return auth_headers(Role.AUDITOR)


def test_create_and_get_asset(client, rm):
    r = client.post("/api/v1/assets", json=ASSET, headers=rm)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["criticality"] == 3
    assert body["classification"] == "internal"

    r = client.get(f"/api/v1/assets/{body['id']}", headers=rm)
    assert r.status_code == 200
    assert r.json()["name"] == "Serwer plików"


def test_list_assets(client, rm):
    client.post("/api/v1/assets", json=ASSET, headers=rm)
    client.post("/api/v1/assets", json={**ASSET, "name": "CRM"}, headers=rm)
    r = client.get("/api/v1/assets", headers=rm)
    assert r.status_code == 200
    assert [a["name"] for a in r.json()] == ["CRM", "Serwer plików"]   # domyślnie po nazwie
    assert r.headers["x-total-count"] == "2"


def test_cia_outside_scale_is_rejected(client, rm):
    r = client.post("/api/v1/assets", json={**ASSET, "confidentiality": 4}, headers=rm)
    assert r.status_code == 422


def test_too_long_location_is_rejected_before_database(client, rm):
    # Kolumna ma 200 znaków; bez limitu w schemacie Postgres zwróciłby błąd 500 zamiast 422.
    assert client.post("/api/v1/assets", json={**ASSET, "location": "x" * 201}, headers=rm).status_code == 422


def test_cia_is_required(client, rm):
    payload = {k: v for k, v in ASSET.items() if k != "availability"}
    assert client.post("/api/v1/assets", json=payload, headers=rm).status_code == 422


def test_unknown_owner_returns_404(client, rm):
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": 999}, headers=rm)
    assert r.status_code == 404


def test_existing_owner_is_accepted(client, rm, make_user):
    owner = make_user(Role.EMPLOYEE)
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": owner.id}, headers=rm)
    assert r.status_code == 201
    assert r.json()["owner_id"] == owner.id


def test_missing_asset_returns_404(client, rm):
    assert client.get("/api/v1/assets/12345", headers=rm).status_code == 404


# ───────────────────────────── RBAC ─────────────────────────────
def test_requires_authentication(client):
    assert client.get("/api/v1/assets").status_code == 401
    assert client.post("/api/v1/assets", json=ASSET).status_code == 401


@pytest.mark.parametrize("role", [Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD, Role.AUDITOR])
def test_every_business_role_can_read(client, auth_headers, role):
    assert client.get("/api/v1/assets", headers=auth_headers(role)).status_code == 200


def test_admin_has_no_access_to_business_data(client, auth_headers):
    # Administrator zarządza kontami, ale nie widzi aktywów, zagrożeń ani ryzyk.
    r = client.get("/api/v1/assets", headers=auth_headers(Role.ADMIN))
    assert r.status_code == 403
    assert "danych biznesowych" in r.json()["detail"]


def test_board_cannot_create(client, auth_headers):
    assert client.post("/api/v1/assets", json=ASSET, headers=auth_headers(Role.BOARD)).status_code == 403


def test_risk_manager_can_create(client, auth_headers):
    assert client.post("/api/v1/assets", json=ASSET, headers=auth_headers(Role.RISK_MANAGER)).status_code == 201


def test_asset_owner_creates_asset_for_self(client, make_user):
    owner = make_user(Role.EMPLOYEE)
    r = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner))
    assert r.status_code == 201
    assert r.json()["owner_id"] == owner.id


def test_asset_owner_cannot_assign_someone_else(client, make_user):
    owner, other = make_user(Role.EMPLOYEE), make_user(Role.EMPLOYEE)
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": other.id}, headers=headers_for(owner))
    assert r.status_code == 403


# ───────────────────────────── Edycja (PATCH) ─────────────────────────────
@pytest.fixture
def asset_id(client, rm):
    return client.post("/api/v1/assets", json=ASSET, headers=rm).json()["id"]


def test_patch_updates_only_sent_fields(client, rm, asset_id):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"availability": 3, "location": "Serwerownia A"},
                     headers=rm)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["availability"] == 3 and body["location"] == "Serwerownia A"
    assert body["name"] == "Serwer plików" and body["integrity"] == 3   # reszta bez zmian
    assert body["criticality"] == 3


def test_patch_can_clear_optional_field(client, rm, asset_id):
    client.patch(f"/api/v1/assets/{asset_id}", json={"location": "Biuro"}, headers=rm)
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"location": None}, headers=rm)
    assert r.json()["location"] is None


@pytest.mark.parametrize("field", ["name", "asset_type", "confidentiality"])
def test_patch_rejects_null_in_required_field(client, rm, asset_id, field):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={field: None}, headers=rm).status_code == 422


def test_patch_validates_cia_scale(client, rm, asset_id):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"integrity": 0}, headers=rm).status_code == 422


def test_patch_missing_asset_returns_404(client, rm):
    assert client.patch("/api/v1/assets/999", json={"name": "X1"}, headers=rm).status_code == 404


def test_patch_unknown_owner_returns_404(client, rm, asset_id):
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"owner_id": 999}, headers=rm).status_code == 404


def test_patch_is_audited_with_diff(client, rm, auditor, asset_id):
    client.patch(f"/api/v1/assets/{asset_id}", json={"integrity": 1, "name": "Serwer plików"}, headers=rm)
    entries = client.get("/api/v1/audit-log", params={"entity_type": "assets", "entity_id": asset_id},
                         headers=auditor).json()
    assert [e["action"] for e in entries] == ["update", "create"]
    assert entries[0]["changes"] == {"integrity": {"old": 3, "new": 1}}


def test_risk_manager_can_edit_any_asset(client, rm, asset_id, auth_headers):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=auth_headers(Role.RISK_MANAGER))
    assert r.status_code == 200


def test_board_cannot_edit(client, asset_id, auth_headers):
    r = client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=auth_headers(Role.BOARD))
    assert r.status_code == 403


def test_asset_owner_edits_own_asset_only(client, make_user):
    owner, other = make_user(Role.EMPLOYEE), make_user(Role.EMPLOYEE)
    own_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner)).json()["id"]

    assert client.patch(f"/api/v1/assets/{own_id}", json={"name": "Mój NAS"},
                        headers=headers_for(owner)).status_code == 200
    assert client.patch(f"/api/v1/assets/{own_id}", json={"name": "Cudzy NAS"},
                        headers=headers_for(other)).status_code == 403


def test_asset_owner_cannot_hand_over_asset(client, make_user):
    owner, other = make_user(Role.EMPLOYEE), make_user(Role.EMPLOYEE)
    own_id = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner)).json()["id"]
    for new_owner in (other.id, None):
        r = client.patch(f"/api/v1/assets/{own_id}", json={"owner_id": new_owner}, headers=headers_for(owner))
        assert r.status_code == 403


# ───────────────────────────── Archiwizacja ─────────────────────────────
def test_archive_hides_asset_from_default_list(client, rm, asset_id):
    r = client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    assert r.status_code == 200
    assert r.json()["archived_at"] is not None

    assert client.get("/api/v1/assets", headers=rm).json() == []
    archived = client.get("/api/v1/assets", params={"include_archived": True}, headers=rm).json()
    assert [a["id"] for a in archived] == [asset_id]
    assert client.get(f"/api/v1/assets/{asset_id}", headers=rm).status_code == 200


def test_archive_twice_returns_409(client, rm, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    assert client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm).status_code == 409


def test_archived_asset_cannot_be_edited(client, rm, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"name": "NAS"}, headers=rm).status_code == 409


def test_restore_brings_asset_back(client, rm, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    r = client.post(f"/api/v1/assets/{asset_id}/restore", headers=rm)
    assert r.status_code == 200 and r.json()["archived_at"] is None
    assert [a["id"] for a in client.get("/api/v1/assets", headers=rm).json()] == [asset_id]


def test_restore_active_asset_returns_409(client, rm, asset_id):
    assert client.post(f"/api/v1/assets/{asset_id}/restore", headers=rm).status_code == 409


def test_archive_and_restore_are_audited(client, rm, auditor, asset_id):
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    client.post(f"/api/v1/assets/{asset_id}/restore", headers=rm)
    entries = client.get("/api/v1/audit-log", params={"entity_type": "assets", "entity_id": asset_id},
                         headers=auditor).json()
    assert [e["action"] for e in entries] == ["restore", "archive", "create"]
    assert entries[0]["changes"]["archived_at"]["new"] is None
    assert entries[1]["changes"]["archived_at"]["old"] is None


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.BOARD, Role.ADMIN, Role.AUDITOR])
def test_only_risk_manager_can_archive(client, asset_id, auth_headers, role):
    headers = auth_headers(role)
    assert client.post(f"/api/v1/assets/{asset_id}/archive", headers=headers).status_code == 403
    assert client.post(f"/api/v1/assets/{asset_id}/restore", headers=headers).status_code == 403


def test_risk_manager_can_archive(client, asset_id, auth_headers):
    assert client.post(f"/api/v1/assets/{asset_id}/archive",
                       headers=auth_headers(Role.RISK_MANAGER)).status_code == 200


def test_there_is_no_hard_delete(client, rm, asset_id):
    assert client.delete(f"/api/v1/assets/{asset_id}", headers=rm).status_code == 405


# ───────────────────────────── Role v1: odpowiedzialności i archiwum ─────────────────────────────
@pytest.mark.parametrize("role", [Role.ADMIN, Role.AUDITOR])
def test_admin_and_auditor_cannot_own_assets(client, rm, make_user, role):
    person = make_user(role)
    r = client.post("/api/v1/assets", json={**ASSET, "owner_id": person.id}, headers=rm)
    assert r.status_code == 422
    assert r.json()["field"] == "owner_id"   # formularz pokazuje błąd przy polu właściciela
    assert "Właścicielem aktywa może być" in r.json()["detail"]


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.RISK_MANAGER, Role.BOARD])
def test_eligible_roles_can_own_assets(client, rm, make_user, role):
    person = make_user(role)
    assert client.post("/api/v1/assets", json={**ASSET, "owner_id": person.id}, headers=rm).status_code == 201


def test_inactive_user_cannot_become_owner(client, rm, make_user, asset_id):
    person = make_user(Role.EMPLOYEE, is_active=False)
    assert client.patch(f"/api/v1/assets/{asset_id}", json={"owner_id": person.id}, headers=rm).status_code == 422


def test_board_owner_cannot_edit_own_asset(client, rm, make_user):
    board = make_user(Role.BOARD)
    asset = client.post("/api/v1/assets", json={**ASSET, "owner_id": board.id}, headers=rm).json()
    r = client.patch(f"/api/v1/assets/{asset['id']}", json={"name": "Zmiana"}, headers=headers_for(board))
    assert r.status_code == 403


def test_employee_does_not_see_archive(client, rm, asset_id, make_user):
    employee = make_user(Role.EMPLOYEE)
    client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm)
    assert client.get("/api/v1/assets", params={"include_archived": True},
                      headers=headers_for(employee)).status_code == 403
    assert client.get(f"/api/v1/assets/{asset_id}", headers=headers_for(employee)).status_code == 404


def test_owner_of_archived_asset_does_not_see_it_either(client, rm, make_user):
    owner = make_user(Role.EMPLOYEE)
    asset = client.post("/api/v1/assets", json={**ASSET, "owner_id": owner.id}, headers=rm).json()
    client.post(f"/api/v1/assets/{asset['id']}/archive", headers=rm)
    assert client.get(f"/api/v1/assets/{asset['id']}", headers=headers_for(owner)).status_code == 404


# ───────────────────────────── Podmiana id w URL (IDOR) ─────────────────────────────
def test_employee_cannot_edit_foreign_asset_by_swapping_id(client, make_user):
    alice, bob = make_user(Role.EMPLOYEE), make_user(Role.EMPLOYEE)
    alice_asset = client.post("/api/v1/assets", json=ASSET, headers=headers_for(alice)).json()["id"]
    bob_asset = client.post("/api/v1/assets", json={**ASSET, "name": "Laptop Boba"}, headers=headers_for(bob)).json()["id"]

    assert client.patch(f"/api/v1/assets/{alice_asset}", json={"name": "Mój"}, headers=headers_for(alice)).status_code == 200
    r = client.patch(f"/api/v1/assets/{bob_asset}", json={"name": "Mój"}, headers=headers_for(alice))
    assert r.status_code == 403
    assert client.get(f"/api/v1/assets/{bob_asset}", headers=headers_for(alice)).json()["name"] == "Laptop Boba"


def test_unknown_id_is_404_for_authorized_role(client, rm):
    assert client.patch("/api/v1/assets/987654", json={"name": "X1"}, headers=rm).status_code == 404
    assert client.post("/api/v1/assets/987654/archive", headers=rm).status_code == 404


# ───────────────────────────── Pola my_relation i can ─────────────────────────────
def test_owner_sees_relation_and_edit_rights(client, make_user):
    owner = make_user(Role.EMPLOYEE)
    body = client.post("/api/v1/assets", json=ASSET, headers=headers_for(owner)).json()
    assert body["my_relation"] == ["asset_owner"]
    # Sprzęt (ASSET to hardware): pakiety i skan podatności dotyczą tylko oprogramowania.
    assert body["can"] == {"edit": True, "change_owner": False, "archive": False, "restore": False, "report_risk": True,
                           "manage_components": False, "scan_vulnerabilities": False, "manage_dependencies": True}


def test_can_reflects_archived_state(client, rm, asset_id):
    body = client.post(f"/api/v1/assets/{asset_id}/archive", headers=rm).json()
    assert body["can"] == {"edit": False, "change_owner": False, "archive": False, "restore": True, "report_risk": False,
                           "manage_components": False, "scan_vulnerabilities": False, "manage_dependencies": False}


# ───────────────────────────── Filtry, sortowanie, strony ─────────────────────────────
def test_list_filters_sort_and_pages(client, rm, make_user):
    owner = make_user(Role.EMPLOYEE)
    for name, kind, cls, c in [("Serwer plików", "hardware", "internal", 1), ("CRM", "software", "confidential", 3),
                               ("Laptop zarządu", "hardware", "secret", 2), ("Strona WWW", "service", "public", 1)]:
        r = client.post("/api/v1/assets", json={
            **ASSET, "name": name, "asset_type": kind, "classification": cls, "confidentiality": c, "integrity": 1,
            "availability": 1, "location": "Serwerownia" if kind == "hardware" else None,
            "owner_id": owner.id if name == "CRM" else None,
        }, headers=rm)
        assert r.status_code == 201, r.text

    def names(**params):
        r = client.get("/api/v1/assets", params=params, headers=rm)
        assert r.status_code == 200, r.text
        return [a["name"] for a in r.json()], int(r.headers["x-total-count"])

    assert names(asset_type="hardware") == (["Laptop zarządu", "Serwer plików"], 2)
    assert names(classification="public") == (["Strona WWW"], 1)
    assert names(q="serwerownia") == (["Laptop zarządu", "Serwer plików"], 2)   # lokalizacja też się liczy
    assert names(sort="-criticality")[0][0] == "CRM"
    assert names(sort="classification")[0] == ["Strona WWW", "Serwer plików", "CRM", "Laptop zarządu"]
    assert names(sort="-name", skip=1, limit=2) == (["Serwer plików", "Laptop zarządu"], 4)
    # Najnowsze najpierw – rejestr pokazuje tak domyślnie (przy tej samej chwili decyduje kolejność dodania).
    assert names(sort="-created_at")[0] == ["Strona WWW", "Laptop zarządu", "CRM", "Serwer plików"]
    mine = client.get("/api/v1/assets", params={"mine": True}, headers=headers_for(owner))
    assert [a["name"] for a in mine.json()] == ["CRM"]


@pytest.mark.parametrize("params", [{"sort": "owner"}, {"limit": 0}, {"limit": 201}, {"skip": -1},
                                    {"classification": "top"}])
def test_list_rejects_bad_params(client, rm, params):
    assert client.get("/api/v1/assets", params=params, headers=rm).status_code == 422


def test_archived_assets_are_not_counted_by_default(client, rm):
    ids = [client.post("/api/v1/assets", json={**ASSET, "name": f"Aktywo {i}"}, headers=rm).json()["id"] for i in range(3)]
    client.post(f"/api/v1/assets/{ids[0]}/archive", json={}, headers=rm)
    assert client.get("/api/v1/assets", params={"limit": 1}, headers=rm).headers["x-total-count"] == "2"
    r = client.get("/api/v1/assets", params={"include_archived": True}, headers=rm)
    assert r.headers["x-total-count"] == "3"
