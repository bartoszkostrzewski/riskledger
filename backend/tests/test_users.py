import pytest

from app.models import Role
from tests.conftest import headers_for

NEW_USER = {
    "email": "Nowy.Uzytkownik@Firma.pl",
    "full_name": "Nowy Użytkownik",
    "role": "asset_owner",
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
    assert body["role"] == "asset_owner"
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


@pytest.mark.parametrize("role", [Role.RISK_MANAGER, Role.ASSET_OWNER, Role.BOARD])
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
    user = make_user(Role.ASSET_OWNER)
    r = client.patch(f"/api/v1/users/{user.id}", json={"is_active": False, "role": "board"}, headers=admin)
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    assert r.json()["role"] == "board"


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
