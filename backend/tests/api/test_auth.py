from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.models import Role
from app.identity import security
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
    old = security.create_access_token(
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


def test_me_includes_relation_and_can(client, make_user):
    user = make_user(Role.EMPLOYEE)
    body = client.get("/api/v1/auth/me", headers=headers_for(user)).json()
    assert body["my_relation"] == ["self"]
    assert body["can"] == {"edit": False, "change_role": False, "change_active": False,
                           "reset_password": False, "reset_keycloak_password": False, "request_role": False}


def test_my_responsibilities(client, db, make_user):
    from app.assets.models import Asset, AssetType

    owner = make_user(Role.EMPLOYEE)
    db.add(Asset(name="CRM", asset_type=AssetType.SOFTWARE, confidentiality=1, integrity=1, availability=1,
                 owner_id=owner.id))
    db.commit()
    r = client.get("/api/v1/auth/me/responsibilities", headers=headers_for(owner))
    assert r.status_code == 200
    body = r.json()
    assert [a["name"] for a in body["asset_owner"]] == ["CRM"]
    assert body["risk_owner"] == [] and body["assignee"] == []


ABILITIES = {"list_assets", "create_asset", "assign_asset_owner", "view_archived_assets",
             "list_threats", "create_threat", "view_archived_threats", "list_risks", "create_risk",
             "assess_risks", "assign_risk_owner", "list_plans",
             "view_risk_settings", "propose_risk_settings", "list_delegations", "create_delegation",
             "delegate_for_others", "list_findings", "create_finding", "download_risk_register",
             "view_soa", "edit_soa", "download_soa", "download_asset_register"}


@pytest.mark.parametrize("role, granted", [
    (Role.RISK_MANAGER, ABILITIES - {"create_finding"}),   # ustalenia zgłasza tylko audytor
    (Role.EMPLOYEE, {"list_assets", "create_asset", "list_threats", "list_risks", "create_risk", "list_plans",
                    "view_risk_settings", "list_delegations", "create_delegation", "list_findings"}),
    (Role.BOARD, {"list_assets", "view_archived_assets", "list_threats", "view_archived_threats", "list_risks",
                 "list_plans", "view_risk_settings", "list_delegations", "create_delegation", "list_findings",
                 "download_risk_register", "view_soa", "download_soa", "download_asset_register"}),
    (Role.AUDITOR, {"list_assets", "view_archived_assets", "list_threats", "view_archived_threats", "list_risks",
                   "list_plans", "view_risk_settings", "list_delegations", "list_findings", "create_finding",
                   "download_risk_register", "view_soa", "download_soa", "download_asset_register"}),
    (Role.ADMIN, set()),   # bez dostępu do danych biznesowych
])
def test_me_abilities(client, make_user, role, granted):
    body = client.get("/api/v1/auth/me", headers=headers_for(make_user(role))).json()
    assert body["abilities"] == {name: name in granted for name in ABILITIES}
