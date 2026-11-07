"""Testy generowane z macierzy uprawnień (scenarios.py): silnik (unit) i endpointy (API)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import count
from typing import Any

import pytest
from fastapi.routing import APIRoute

from app import permissions
from app.assets.models import Asset, AssetType
from app.main import app
from app.identity.roles import Role
from app.permissions import Action, AssetFacts, Subject, ThreatFacts, UserFacts
from app.threats.models import Threat, ThreatSource
from tests.authorization.scenarios import OWNER_ROLE, RULES, SCENARIOS, Scenario
from tests.conftest import headers_for

ME, OTHER = 1, 2


# ───────────────────────────── Silnik (czyste funkcje) ─────────────────────────────
def facts_for(sc: Scenario, me: int = ME, other: int = OTHER) -> Any:
    archived = sc.state == "archived"
    name = sc.action.name
    if name.startswith("ASSET_") and name not in ("ASSET_LIST", "ASSET_LIST_ARCHIVED"):
        return AssetFacts(owner_id=me if sc.basis == "asset_owner" else other, archived=archived)
    if name.startswith("THREAT_") and name not in ("THREAT_LIST", "THREAT_LIST_ARCHIVED", "THREAT_CREATE"):
        return ThreatFacts(archived=archived)
    if name in ("USER_READ", "USER_UPDATE"):
        return UserFacts(id=other, role=OWNER_ROLE)
    return None


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_engine(sc: Scenario):
    decision = permissions.authorize(Subject(id=ME, role=sc.role), sc.action, facts_for(sc))
    assert decision.allowed is sc.allowed, decision.reason
    if not sc.allowed:
        assert decision.reason, "odmowa musi wyjaśniać, kto może wykonać operację"
        if sc.action.name.endswith("_READ"):
            # Przy innych akcjach 404 wynika z wcześniejszego sprawdzenia odczytu w serwisie.
            assert decision.hide is (sc.deny_status == 404)


def test_every_action_has_rules_in_matrix():
    assert {r.action for r in RULES} == set(Action)


@pytest.mark.parametrize("role", list(Role))
def test_inactive_subject_is_always_denied(role):
    subject = Subject(id=ME, role=role, is_active=False)
    assert not any(permissions.authorize(subject, action, None) for action in Action)


# ───────────────────────────── Endpointy (HTTP) ─────────────────────────────
@dataclass(frozen=True)
class Call:
    method: str
    path: str                    # szablon jak w routerze, np. /api/v1/assets/{asset_id}
    body: Any = None
    params: dict | None = None


_emails = count(1)

ENDPOINTS: dict[Action, Any] = {
    Action.USER_LIST: lambda w: Call("GET", "/api/v1/users"),
    Action.USER_READ: lambda w: Call("GET", "/api/v1/users/{user_id}"),
    Action.USER_CREATE: lambda w: Call("POST", "/api/v1/users", {
        "email": f"nowy{next(_emails)}@example.com", "full_name": "Nowe Konto",
        "role": OWNER_ROLE.value, "password": "dlugie-haslo-123",
    }),
    Action.USER_UPDATE: lambda w: Call("PATCH", "/api/v1/users/{user_id}", {"full_name": "Zmienione Nazwisko"}),
    Action.USER_DIRECTORY: lambda w: Call("GET", "/api/v1/users/directory"),

    Action.ASSET_LIST: lambda w: Call("GET", "/api/v1/assets"),
    Action.ASSET_LIST_ARCHIVED: lambda w: Call("GET", "/api/v1/assets", params={"include_archived": "true"}),
    Action.ASSET_READ: lambda w: Call("GET", "/api/v1/assets/{asset_id}"),
    Action.ASSET_CREATE: lambda w: Call("POST", "/api/v1/assets", {
        "name": "Nowe aktywo", "asset_type": "software", "confidentiality": 1, "integrity": 1, "availability": 1,
        "owner_id": w.asset_owner_id,
    }),
    Action.ASSET_UPDATE: lambda w: Call("PATCH", "/api/v1/assets/{asset_id}", {"name": "Nowa nazwa"}),
    Action.ASSET_CHANGE_OWNER: lambda w: Call("PATCH", "/api/v1/assets/{asset_id}", {"owner_id": w.colleague_id}),
    Action.ASSET_ARCHIVE: lambda w: Call("POST", "/api/v1/assets/{asset_id}/archive"),
    Action.ASSET_RESTORE: lambda w: Call("POST", "/api/v1/assets/{asset_id}/restore"),

    Action.THREAT_LIST: lambda w: Call("GET", "/api/v1/threats"),
    Action.THREAT_LIST_ARCHIVED: lambda w: Call("GET", "/api/v1/threats", params={"include_archived": "true"}),
    Action.THREAT_READ: lambda w: Call("GET", "/api/v1/threats/{threat_id}"),
    Action.THREAT_CREATE: lambda w: Call("POST", "/api/v1/threats", {"name": "Nowe zagrożenie", "source": "technical"}),
    Action.THREAT_UPDATE: lambda w: Call("PATCH", "/api/v1/threats/{threat_id}", {"description": "Opis"}),
    Action.THREAT_ARCHIVE: lambda w: Call("POST", "/api/v1/threats/{threat_id}/archive"),
    Action.THREAT_RESTORE: lambda w: Call("POST", "/api/v1/threats/{threat_id}/restore"),

    # Pełny dziennik = także cudze działania; własne działania = bez filtra (API zawęża sam).
    Action.AUDIT_READ: lambda w: Call("GET", "/api/v1/audit-log", params={"actor_id": w.user_id}),
    Action.AUDIT_READ_OWN: lambda w: Call("GET", "/api/v1/audit-log"),
}

# Endpointy dostępne dla każdego zalogowanego albo bez logowania – poza macierzą akcji.
OUTSIDE_MATRIX = {("POST", "/api/v1/auth/login"), ("GET", "/api/v1/auth/me"), ("GET", "/health")}


@dataclass
class World:
    me: Any
    asset_id: int
    asset_owner_id: int
    threat_id: int
    user_id: int
    colleague_id: int


@pytest.fixture
def world(db, make_user):
    def build(sc: Scenario) -> World:
        me = make_user(sc.role)
        other = make_user(OWNER_ROLE)
        colleague = make_user(OWNER_ROLE)
        archived_at = datetime.now(timezone.utc) if sc.state == "archived" else None
        owner_id = me.id if sc.basis == "asset_owner" else other.id
        asset = Asset(name="Serwer", asset_type=AssetType.HARDWARE, confidentiality=2, integrity=2,
                      availability=2, owner_id=owner_id, archived_at=archived_at)
        threat = Threat(name="Awaria", source=ThreatSource.TECHNICAL, archived_at=archived_at)
        db.add_all([asset, threat])
        db.commit()
        return World(me, asset.id, owner_id, threat.id, other.id, colleague.id)
    return build


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_endpoint(sc: Scenario, client, world):
    w = world(sc)
    call = ENDPOINTS[sc.action](w)
    url = call.path.format(asset_id=w.asset_id, threat_id=w.threat_id, user_id=w.user_id)
    r = client.request(call.method, url, json=call.body, params=call.params, headers=headers_for(w.me))
    if sc.allowed:
        assert r.status_code in (200, 201), r.text
    else:
        assert r.status_code == sc.deny_status, r.text
        assert r.json()["detail"]


def test_matrix_covers_every_endpoint():
    routes = {
        (method, route.path)
        for route in app.routes if isinstance(route, APIRoute)
        for method in route.methods
    }
    dummy = World(None, 0, 0, 0, 0, 0)
    covered = {(c.method, c.path) for c in (fn(dummy) for fn in ENDPOINTS.values())} | OUTSIDE_MATRIX
    assert routes - covered == set(), "endpoint bez scenariuszy w macierzy uprawnień"
    assert set(ENDPOINTS) == set(Action)
