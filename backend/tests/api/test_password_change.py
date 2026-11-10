"""Wymuszona zmiana hasła po nadaniu go przez administratora (nowe konto, reset)."""
import pytest

from app.models import Role
from tests.conftest import TEST_PASSWORD, headers_for

ME = "/api/v1/auth/me"
CHANGE = "/api/v1/auth/change-password"
START_PASSWORD = "haslo-od-admina-123"
NEW_PASSWORD = "moje-wlasne-haslo-456"
NEW_USER = {"email": "nowa@example.com", "full_name": "Nowa Osoba", "role": "employee", "password": START_PASSWORD}


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)


def _login(client, email, password):
    r = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _create_and_login(client, admin):
    """Admin zakłada konto, a jego właściciel loguje się hasłem startowym."""
    assert client.post("/api/v1/users", json=NEW_USER, headers=headers_for(admin)).status_code == 201
    return _login(client, NEW_USER["email"], START_PASSWORD)


def _change(client, headers, current=START_PASSWORD, new=NEW_PASSWORD):
    return client.post(CHANGE, json={"current_password": current, "new_password": new}, headers=headers)


# ───────────────────────────── Ustawianie flagi ─────────────────────────────
def test_account_created_by_admin_must_change_password(client, admin):
    headers = _create_and_login(client, admin)
    me = client.get(ME, headers=headers)
    assert me.status_code == 200
    assert me.json()["must_change_password"] is True


def test_password_reset_by_admin_sets_the_flag(client, admin, make_user):
    user = make_user(Role.EMPLOYEE)
    r = client.patch(f"/api/v1/users/{user.id}", json={"password": "reset-przez-admina-1"}, headers=headers_for(admin))
    assert r.status_code == 200
    assert r.json()["must_change_password"] is True


def test_admin_changing_own_password_is_not_blocked(client, admin):
    r = client.patch(f"/api/v1/users/{admin.id}", json={"password": "nowe-haslo-admina-1"}, headers=headers_for(admin))
    assert r.status_code == 200
    assert r.json()["must_change_password"] is False


def test_other_account_changes_do_not_set_the_flag(client, admin, make_user):
    user = make_user(Role.EMPLOYEE)
    r = client.patch(f"/api/v1/users/{user.id}", json={"full_name": "Inne Nazwisko"}, headers=headers_for(admin))
    assert r.json()["must_change_password"] is False


# ───────────────────────────── Blokada ─────────────────────────────
@pytest.mark.parametrize("method,path", [
    ("GET", "/api/v1/assets"),
    ("GET", "/api/v1/assets/1"),          # endpoint z CurrentUser zamiast permit()
    ("GET", "/api/v1/threats"),
    ("GET", "/api/v1/users/directory"),
    ("GET", "/api/v1/audit-log"),
    ("GET", "/api/v1/auth/me/responsibilities"),
])
def test_everything_else_is_blocked_until_password_change(client, admin, method, path):
    headers = _create_and_login(client, admin)
    r = client.request(method, path, headers=headers)
    assert r.status_code == 403
    assert r.json()["code"] == "password_change_required"


def test_change_unblocks_the_account(client, admin):
    headers = _create_and_login(client, admin)
    assert client.get("/api/v1/assets", headers=headers).status_code == 403

    assert _change(client, headers).status_code == 204
    assert client.get(ME, headers=headers).json()["must_change_password"] is False
    assert client.get("/api/v1/assets", headers=headers).status_code == 200
    # Stare hasło przestaje działać, nowe działa.
    assert client.post("/api/v1/auth/login", data={"username": NEW_USER["email"], "password": START_PASSWORD}).status_code == 401
    _login(client, NEW_USER["email"], NEW_PASSWORD)


# ───────────────────────────── Walidacja ─────────────────────────────
def test_wrong_current_password_is_rejected_and_flag_stays(client, admin):
    headers = _create_and_login(client, admin)
    r = _change(client, headers, current="to-nie-jest-moje-haslo")
    assert r.status_code == 400
    assert client.get(ME, headers=headers).json()["must_change_password"] is True


def test_new_password_must_differ(client, admin):
    headers = _create_and_login(client, admin)
    assert _change(client, headers, new=START_PASSWORD).status_code == 422


def test_new_password_must_be_long_enough(client, admin):
    headers = _create_and_login(client, admin)
    assert _change(client, headers, new="za-krotkie").status_code == 422


def test_change_requires_authentication(client):
    assert _change(client, {}).status_code == 401


def test_voluntary_change_works_without_the_flag(client, make_user):
    user = make_user(Role.EMPLOYEE)
    assert _change(client, headers_for(user), current=TEST_PASSWORD).status_code == 204
    _login(client, user.email, NEW_PASSWORD)


# ───────────────────────────── Audit log ─────────────────────────────
def test_password_change_is_logged_without_secrets(client, admin, make_user):
    headers = _create_and_login(client, admin)
    me_id = client.get(ME, headers=headers).json()["id"]
    assert _change(client, headers).status_code == 204

    auditor = headers_for(make_user(Role.AUDITOR))
    entries = client.get("/api/v1/audit-log", params={"entity_type": "users", "entity_id": me_id}, headers=auditor).json()
    change = entries[0]
    assert change["action"] == "update" and change["actor_id"] == me_id
    assert change["changes"]["must_change_password"] == {"old": True, "new": False}
    assert change["changes"]["hashed_password"] == {"old": "***", "new": "***"}
    assert NEW_PASSWORD not in str(entries) and START_PASSWORD not in str(entries)
