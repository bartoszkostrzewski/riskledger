import pytest

from app.models import Role
from tests.conftest import headers_for

NEW_USER = {
    "email": "Nowy.Uzytkownik@Firma.pl",
    "full_name": "Nowy Użytkownik",
    "role": "employee",
    "password": "dlugie-haslo-123",
}


@pytest.fixture
def admin_user(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture
def admin(admin_user):
    return headers_for(admin_user)


def test_admin_creates_user_who_can_log_in(client, admin):
    r = client.post("/api/v1/users", json=NEW_USER, headers=admin)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == "nowy.uzytkownik@firma.pl"
    assert body["role"] == "employee"
    assert body["is_active"] is True
    assert "password" not in body and "hashed_password" not in body

    login = client.post("/api/v1/auth/login", data={"username": NEW_USER["email"], "password": NEW_USER["password"]})
    assert login.status_code == 200


def test_duplicate_email_returns_409(client, admin):
    client.post("/api/v1/users", json=NEW_USER, headers=admin)
    r = client.post("/api/v1/users", json={**NEW_USER, "email": "NOWY.uzytkownik@firma.pl"}, headers=admin)
    assert r.status_code == 409


@pytest.mark.parametrize("field,value", [("password", "za-krotkie"), ("email", "nie-email"), ("role", "superuser")])
def test_invalid_input_returns_422(client, admin, field, value):
    assert client.post("/api/v1/users", json={**NEW_USER, field: value}, headers=admin).status_code == 422


@pytest.mark.parametrize("role", [Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD])
def test_non_admin_cannot_manage_users(client, auth_headers, role):
    headers = auth_headers(role)
    assert client.get("/api/v1/users", headers=headers).status_code == 403
    assert client.post("/api/v1/users", json=NEW_USER, headers=headers).status_code == 403


def test_list_includes_inactive_users(client, admin, make_user):
    make_user(Role.BOARD, is_active=False)
    r = client.get("/api/v1/users", headers=admin)
    assert r.status_code == 200
    assert any(u["is_active"] is False for u in r.json())


def test_deactivate_and_change_role(client, admin, make_user):
    # Odebranie roli uprzywilejowanej (zmiana na Pracownika) nie wymaga wniosku.
    make_user(Role.BOARD)   # drugi członek zarządu: ostatniego nie wolno usunąć z zarządu
    user = make_user(Role.BOARD)
    r = client.patch(f"/api/v1/users/{user.id}", json={"is_active": False, "role": "employee"}, headers=admin)
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    assert r.json()["role"] == "employee"


def test_password_reset_by_admin(client, admin, make_user):
    user = make_user(Role.BOARD)
    r = client.patch(f"/api/v1/users/{user.id}", json={"password": "zupelnie-nowe-haslo"}, headers=admin)
    assert r.status_code == 200
    login = client.post("/api/v1/auth/login", data={"username": user.email, "password": "zupelnie-nowe-haslo"})
    assert login.status_code == 200


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "board"}])
def test_admin_cannot_lock_themselves_out(client, admin, admin_user, change):
    r = client.patch(f"/api/v1/users/{admin_user.id}", json=change, headers=admin)
    assert r.status_code == 400


def test_admin_can_rename_themselves(client, admin, admin_user):
    r = client.patch(f"/api/v1/users/{admin_user.id}", json={"full_name": "Nowe Imię"}, headers=admin)
    assert r.status_code == 200


def test_unknown_user_returns_404(client, admin):
    assert client.get("/api/v1/users/9999", headers=admin).status_code == 404
    assert client.patch("/api/v1/users/9999", json={"full_name": "X Y"}, headers=admin).status_code == 404


def test_no_delete_endpoint(client, admin, make_user):
    user = make_user()
    assert client.delete(f"/api/v1/users/{user.id}", headers=admin).status_code == 405


# ───────────────────────────── Role v1 ─────────────────────────────
def test_auditor_reads_accounts_but_cannot_change_them(client, auth_headers, make_user):
    auditor = auth_headers(Role.AUDITOR)
    user = make_user(Role.EMPLOYEE)
    assert client.get("/api/v1/users", headers=auditor).status_code == 200
    assert client.get(f"/api/v1/users/{user.id}", headers=auditor).status_code == 200
    assert client.post("/api/v1/users", json=NEW_USER, headers=auditor).status_code == 403
    assert client.patch(f"/api/v1/users/{user.id}", json={"full_name": "X Y"}, headers=auditor).status_code == 403


@pytest.mark.parametrize("role", list(Role))
def test_directory_is_available_to_everyone_emails_only_for_assigners(client, auth_headers, make_user, role):
    make_user(Role.EMPLOYEE)
    r = client.get("/api/v1/users/directory", headers=auth_headers(role))
    assert r.status_code == 200
    entries = r.json()
    assert entries and all(
        set(entry) == {"id", "full_name", "role", "is_active", "email", "eligible_for"} for entry in entries
    )
    # E-mail (unikalny klucz) dla przekazujących odpowiedzialności: RM wyznacza właścicieli, a pracownik i zarząd
    # ustawiają zastępcę. Administrator i audytor dostają same nazwiska.
    if role in (Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD):
        assert all(entry["email"] for entry in entries)
    else:
        assert all(entry["email"] is None for entry in entries)


def test_directory_lists_eligible_responsibilities(client, make_user):
    # admin i audytor nie mogą mieć odpowiedzialności (rozdział obowiązków, niezależność audytu).
    expected = {
        Role.EMPLOYEE: ["asset_owner", "risk_owner", "assignee"],
        Role.RISK_MANAGER: ["asset_owner", "assignee"],
        Role.BOARD: ["asset_owner", "risk_owner"],
        Role.AUDITOR: [],
        Role.ADMIN: [],
    }
    ids = {role: make_user(role).id for role in expected}
    body = client.get("/api/v1/users/directory", headers=headers_for(make_user(Role.EMPLOYEE))).json()
    entries = {e["id"]: e for e in body}
    for role, eligible in expected.items():
        assert entries[ids[role]]["eligible_for"] == eligible


def _asset_owned_by(db, owner):
    from app.assets.models import Asset, AssetType
    asset = Asset(name="Laptop", asset_type=AssetType.HARDWARE, confidentiality=1, integrity=1,
                  availability=1, owner_id=owner.id)
    db.add(asset)
    db.commit()
    return asset


def test_deactivation_blocked_by_responsibilities(client, admin, db, make_user):
    # Zmianę roli przy odpowiedzialnościach sprawdza test zatwierdzania wniosku (test_role_requests.py),
    # bo role, które nie mogą mieć odpowiedzialności (admin, audytor), nadaje się już tylko wnioskiem.
    owner = make_user(Role.EMPLOYEE)
    asset = _asset_owned_by(db, owner)
    r = client.patch(f"/api/v1/users/{owner.id}", json={"is_active": False}, headers=admin)
    assert r.status_code == 409
    body = r.json()
    assert "przepisać" in body["detail"]
    assert body["conflicts"] == [{"type": "asset", "id": asset.id, "name": "Laptop", "responsibility": "asset_owner"}]
    # Nic nie zostało przepisane ani zmienione automatycznie.
    assert client.get(f"/api/v1/users/{owner.id}", headers=admin).json()["is_active"] is True


def test_archived_assets_do_not_block_deactivation(client, admin, db, make_user):
    from datetime import datetime, timezone
    owner = make_user(Role.EMPLOYEE)
    asset = _asset_owned_by(db, owner)
    asset.archived_at = datetime.now(timezone.utc)
    db.commit()
    assert client.patch(f"/api/v1/users/{owner.id}", json={"is_active": False}, headers=admin).status_code == 200
