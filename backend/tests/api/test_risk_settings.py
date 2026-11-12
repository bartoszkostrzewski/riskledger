"""Apetyt na ryzyko i progi poziomów: wersje, wniosek RM, decyzja zarządu i wpływ na poziomy ryzyk."""
import pytest
from sqlalchemy import select

from app.assets.models import Asset, AssetType
from app.audit.models import AuditLog
from app.models import Role
from app.risks.models import Risk, RiskStatus
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for

SETTINGS = "/api/v1/risk-settings"
PROPOSAL = {"appetite": 12, "low_max": 4, "medium_max": 12, "high_max": 20,
            "justification": "Zarząd przyjął wyższą tolerancję ryzyka na 2027 r."}


@pytest.fixture
def h(make_user):
    return {role: headers_for(make_user(role)) for role in Role}


def _propose(client, h, **changes):
    return client.post(f"{SETTINGS}/versions", json={**PROPOSAL, **changes}, headers=h[Role.RISK_MANAGER])


def test_initial_version(client, h):
    body = client.get(SETTINGS, headers=h[Role.EMPLOYEE]).json()
    assert (body["version"], body["appetite"], body["low_max"], body["medium_max"], body["high_max"]) == (1, 9, 4, 9, 16)
    assert body["status"] == "approved" and body["current"] is True
    assert client.get(SETTINGS, headers=h[Role.ADMIN]).status_code == 403


def test_proposal_and_approval_create_new_current_version(client, db, h):
    r = _propose(client, h)
    assert r.status_code == 201, r.text
    proposal = r.json()
    assert proposal["status"] == "pending" and proposal["version"] is None and proposal["current"] is False
    # Do czasu decyzji obowiązuje wersja 1.
    assert client.get(SETTINGS, headers=h[Role.RISK_MANAGER]).json()["version"] == 1

    versions = client.get(f"{SETTINGS}/versions", headers=h[Role.BOARD]).json()
    assert versions[0]["can"] == {"approve": True, "reject": True}
    assert client.get(f"{SETTINGS}/versions", headers=h[Role.RISK_MANAGER]).json()[0]["can"] == {
        "approve": False, "reject": False,
    }

    r = client.post(f"{SETTINGS}/versions/{proposal['id']}/approve", json={"note": "Uchwała zarządu nr 5"},
                    headers=h[Role.BOARD])
    assert r.status_code == 200 and r.json()["version"] == 2 and r.json()["current"] is True
    current = client.get(SETTINGS, headers=h[Role.AUDITOR]).json()
    assert (current["version"], current["appetite"], current["medium_max"]) == (2, 12, 12)
    actions = {(e.entity_type, e.action.value) for e in db.scalars(select(AuditLog)).all()}
    assert {("risk_settings", "create"), ("risk_settings", "approve")} <= actions


def test_rejection_keeps_current_version(client, h):
    proposal_id = _propose(client, h).json()["id"]
    assert client.post(f"{SETTINGS}/versions/{proposal_id}/reject", json={"note": ""},
                       headers=h[Role.BOARD]).status_code == 422
    r = client.post(f"{SETTINGS}/versions/{proposal_id}/reject", json={"note": "Za wysoka tolerancja"},
                    headers=h[Role.BOARD])
    assert r.json()["status"] == "rejected" and r.json()["version"] is None
    assert client.get(SETTINGS, headers=h[Role.BOARD]).json()["version"] == 1
    # Rozpatrzonego wniosku nie da się rozpatrzyć ponownie.
    assert client.post(f"{SETTINGS}/versions/{proposal_id}/approve", json={},
                       headers=h[Role.BOARD]).status_code == 409


def test_only_one_pending_proposal(client, h):
    assert _propose(client, h).status_code == 201
    assert _propose(client, h, appetite=10).status_code == 409


@pytest.mark.parametrize("changes", [
    {"appetite": 9, "low_max": 4, "medium_max": 9, "high_max": 16},   # bez zmian względem obowiązującej
    {"low_max": 9, "medium_max": 4},                                  # progi nie rosną
    {"high_max": 25},                                                 # poziom critical byłby pusty
    {"appetite": 0},
    {"justification": "krótko"},
])
def test_invalid_proposals(client, h, changes):
    assert _propose(client, h, **changes).status_code == 422


def test_roles(client, h):
    assert client.post(f"{SETTINGS}/versions", json=PROPOSAL, headers=h[Role.BOARD]).status_code == 403
    proposal_id = _propose(client, h).json()["id"]
    for role in (Role.RISK_MANAGER, Role.EMPLOYEE, Role.AUDITOR, Role.ADMIN):
        r = client.post(f"{SETTINGS}/versions/{proposal_id}/approve", json={}, headers=h[role])
        assert r.status_code == 403, role


def test_new_thresholds_change_risk_levels(client, db, h):
    asset = Asset(name="CRM", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2)
    threat = Threat(name="Wyciek", source=ThreatSource.HUMAN_DELIBERATE)
    db.add_all([asset, threat])
    db.flush()
    risk = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=3, impact=4, status=RiskStatus.ASSESSED)
    db.add(risk)
    db.commit()

    before = client.get(f"/api/v1/risks/{risk.id}", headers=h[Role.RISK_MANAGER]).json()
    assert (before["score"], before["level"], before["above_appetite"]) == (12, "high", True)

    proposal_id = _propose(client, h).json()["id"]
    client.post(f"{SETTINGS}/versions/{proposal_id}/approve", json={}, headers=h[Role.BOARD])

    after = client.get(f"/api/v1/risks/{risk.id}", headers=h[Role.RISK_MANAGER]).json()
    assert (after["score"], after["level"], after["above_appetite"]) == (12, "medium", False)
    levels = lambda lvl: [r["id"] for r in client.get("/api/v1/risks", params={"level": lvl},  # noqa: E731
                                                      headers=h[Role.RISK_MANAGER]).json()]
    assert levels("medium") == [risk.id] and levels("high") == []
