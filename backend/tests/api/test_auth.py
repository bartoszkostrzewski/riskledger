from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.models import Role
from app.identity import tokens
from tests.conftest import TEST_PASSWORD, headers_for, token_for


def _login(client, email, password=TEST_PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def test_login_returns_bearer_token(client, make_user):
    user = make_user(Role.RISK_MANAGER)
    r = _login(client, user.email)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == user.email
    assert me.json()["role"] == "risk_manager"
    assert "hashed_password" not in me.json()


def test_login_email_is_case_insensitive(client, make_user):
    user = make_user(email="jan@firma.pl")
    assert _login(client, "  Jan@Firma.PL ").status_code == 200
    assert user.email == "jan@firma.pl"


def test_wrong_password_unknown_email_and_inactive_get_same_answer(client, make_user):
    active = make_user()
    inactive = make_user(is_active=False)
    responses = [
        _login(client, active.email, "wrong-password-123"),
        _login(client, "nobody@example.com"),
        _login(client, inactive.email),
    ]
    assert {r.status_code for r in responses} == {401}
    assert len({r.json()["detail"] for r in responses}) == 1


def test_me_requires_token(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_garbage_token_is_rejected(client):
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_expired_token_is_rejected(client, make_user):
    user = make_user()
    old = tokens.create_access_token(
        str(user.id), role="admin", secret=settings.jwt_secret, algorithm=settings.jwt_algorithm,
        expires_minutes=1, now=datetime.now(timezone.utc) - timedelta(minutes=5),
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_deactivation_revokes_existing_token(client, db, make_user):
    user = make_user()
    headers = headers_for(user)
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    user.is_active = False
    db.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_role_comes_from_database_not_from_token(client, db, make_user):
    # Token wystawiony dla admina; po degradacji w bazie ten sam token nie daje już uprawnień admina.
    user = make_user(Role.ADMIN)
    token = token_for(user)
    user.role = Role.BOARD
    db.commit()
    r = client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403
