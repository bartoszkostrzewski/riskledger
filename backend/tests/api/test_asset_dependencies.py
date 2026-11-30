"""Zależności aktywów: aktywo wspierające dziedziczy oceny CIA aktywów podstawowych, które wspiera."""
import pytest
from sqlalchemy import select

from app.audit.models import AuditAction, AuditLog
from app.models import Role
from tests.conftest import headers_for

ASSETS = "/api/v1/assets"


@pytest.fixture
def rm(make_user):
    return headers_for(make_user(Role.RISK_MANAGER))


def _asset(client, headers, name, c, i, a, kind="hardware", **extra):
    r = client.post(ASSETS, json={"name": name, "asset_type": kind, "confidentiality": c, "integrity": i,
                                  "availability": a, **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _link(client, headers, supporting, primary):
    return client.post(f"{ASSETS}/{supporting}/dependencies", json={"primary_asset_id": primary}, headers=headers)


def test_supporting_asset_inherits_cia_and_criticality(client, db, rm):
    data = _asset(client, rm, "Baza klientów", 3, 2, 1, kind="information")
    server = _asset(client, rm, "Serwer bazy", 1, 1, 2)
    assert (server["criticality"], server["criticality_inherited"], server["suggested_impact"]) == (2, False, 3)

    r = _link(client, rm, server["id"], data["id"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert (body["effective_confidentiality"], body["effective_integrity"], body["effective_availability"]) == (3, 2, 2)
    assert (body["confidentiality"], body["criticality"], body["criticality_inherited"]) == (1, 3, True)
    assert body["suggested_impact"] == 5
    assert body["supports"] == [{"id": data["id"], "name": "Baza klientów"}]
    assert client.get(f"{ASSETS}/{data['id']}", headers=rm).json()["supported_by"] == [
        {"id": server["id"], "name": "Serwer bazy"}]
    entry = db.scalar(select(AuditLog).where(AuditLog.entity_type == "asset_dependencies"))
    assert entry.action == AuditAction.CREATE


def test_risk_uses_inherited_criticality_for_suggested_impact(client, rm, make_user):
    data = _asset(client, rm, "Dane kadrowe", 3, 3, 1, kind="information")
    laptop = _asset(client, rm, "Laptop kadr", 1, 1, 1)
    _link(client, rm, laptop["id"], data["id"])
    threat = client.post("/api/v1/threats", json={"name": "Kradzież", "source": "human_deliberate"}, headers=rm).json()
    risk = client.post("/api/v1/risks", json={"asset_id": laptop["id"], "threat_id": threat["id"]}, headers=rm).json()
    assert (risk["asset_criticality"], risk["suggested_impact"]) == (3, 5)


def test_transitive_inheritance_and_sorting_by_effective_criticality(client, rm):
    data = _asset(client, rm, "Baza klientów", 3, 1, 1, kind="information")
    app_ = _asset(client, rm, "CRM", 1, 1, 1, kind="software")
    server = _asset(client, rm, "Serwer", 1, 1, 1)
    _link(client, rm, app_["id"], data["id"])
    _link(client, rm, server["id"], app_["id"])
    assert client.get(f"{ASSETS}/{server['id']}", headers=rm).json()["criticality"] == 3
    names = [a["name"] for a in client.get(ASSETS, params={"sort": "-criticality"}, headers=rm).json()]
    assert set(names[:3]) == {"Baza klientów", "CRM", "Serwer"}


def test_cycle_self_and_duplicate_are_rejected(client, rm):
    a = _asset(client, rm, "Aplikacja", 2, 2, 2, kind="software")
    b = _asset(client, rm, "Serwer", 1, 1, 1)
    assert _link(client, rm, b["id"], a["id"]).status_code == 201
    assert _link(client, rm, b["id"], a["id"]).status_code == 409           # duplikat
    assert _link(client, rm, a["id"], b["id"]).status_code == 409           # cykl
    assert _link(client, rm, a["id"], a["id"]).status_code == 422           # samo siebie
    assert _link(client, rm, a["id"], 987654).status_code == 404


def test_remove_dependency_restores_own_ratings(client, db, rm):
    data = _asset(client, rm, "Baza klientów", 3, 3, 3, kind="information")
    server = _asset(client, rm, "Serwer", 1, 1, 1)
    _link(client, rm, server["id"], data["id"])
    r = client.delete(f"{ASSETS}/{server['id']}/dependencies/{data['id']}", headers=rm)
    assert r.status_code == 200 and r.json()["criticality"] == 1 and r.json()["supports"] == []
    assert client.delete(f"{ASSETS}/{server['id']}/dependencies/{data['id']}", headers=rm).status_code == 404
    deleted = db.scalar(select(AuditLog).where(AuditLog.entity_type == "asset_dependencies",
                                               AuditLog.action == AuditAction.DELETE))
    assert deleted.changes["primary_asset_id"] == {"old": data["id"], "new": None}


def test_archived_primary_stops_passing_ratings(client, rm):
    data = _asset(client, rm, "Stare dane", 3, 3, 3, kind="information")
    server = _asset(client, rm, "Serwer", 1, 1, 1)
    _link(client, rm, server["id"], data["id"])
    client.post(f"{ASSETS}/{data['id']}/archive", headers=rm)
    body = client.get(f"{ASSETS}/{server['id']}", headers=rm).json()
    assert body["criticality"] == 1 and body["supports"] == []
    assert _link(client, rm, server["id"], data["id"]).status_code == 409     # z archiwum nie łączymy


def test_owner_links_own_asset_but_not_someone_elses(client, rm, make_user):
    owner = make_user(Role.EMPLOYEE)
    mine = _asset(client, headers_for(owner), "Mój laptop", 1, 1, 1)
    data = _asset(client, rm, "Baza klientów", 3, 1, 1, kind="information")
    assert _link(client, headers_for(owner), mine["id"], data["id"]).status_code == 201
    assert _link(client, headers_for(owner), data["id"], mine["id"]).status_code == 403
