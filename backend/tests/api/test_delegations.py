"""Zastępstwa: zakres, daty, odwołanie, decyzje „w imieniu” i rozdział obowiązków."""
from datetime import date, timedelta

import pytest

from app.assets.models import Asset, AssetType
from app.identity.models import Delegation
from app.models import Role
from app.risks.models import MitigationPlan, PlanStatus, Risk, RiskStatus
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for

DELEGATIONS = "/api/v1/delegations"
TODAY = date.today()


@pytest.fixture
def people(make_user):
    return {
        "rm": make_user(Role.RISK_MANAGER), "rm2": make_user(Role.RISK_MANAGER),
        "owner": make_user(Role.EMPLOYEE), "deputy": make_user(Role.EMPLOYEE), "third": make_user(Role.EMPLOYEE),
        "board": make_user(Role.BOARD), "auditor": make_user(Role.AUDITOR),
    }


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def risk(db, people):
    """Ryzyko 3×3 (w apetycie) właściciela `owner` i jego zadanie w realizacji."""
    asset = Asset(name="CRM", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2,
                  owner_id=people["owner"].id)
    threat = Threat(name="Wyciek", source=ThreatSource.HUMAN_DELIBERATE)
    db.add_all([asset, threat])
    db.flush()
    r = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=3, impact=3, status=RiskStatus.ASSESSED,
             risk_owner_id=people["owner"].id)
    db.add(r)
    db.flush()
    db.add(MitigationPlan(risk_id=r.id, title="Szyfrowanie dysków", status=PlanStatus.IN_PROGRESS,
                          responsible_id=people["owner"].id))
    db.commit()
    return r


def _delegate(client, h, who="owner", **body):
    payload = {"delegate_id": None, "covers_risks": True, "covers_tasks": True, "starts_on": TODAY.isoformat(),
               "ends_on": (TODAY + timedelta(days=14)).isoformat(), "reason": "Urlop wypoczynkowy", **body}
    return client.post(DELEGATIONS, json=payload, headers=h[who])


def _plan_id(client, h, risk_id, who="rm"):
    return client.get("/api/v1/plans", params={"risk_id": risk_id}, headers=h[who]).json()[0]["id"]


# ───────────────────────────── Działanie zastępstwa ─────────────────────────────
def test_deputy_acts_for_risk_owner(client, h, people, risk):
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).status_code == 404   # przed zastępstwem
    r = _delegate(client, h, delegate_id=people["deputy"].id)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "active" and r.json()["my_relation"] == ["delegator"]

    seen = client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).json()
    assert "delegate" in seen["my_relation"] and seen["can"]["choose_treatment"] is True
    assert client.post(f"/api/v1/risks/{risk.id}/treatment", json={"treatment": "accept"},
                       headers=h["deputy"]).status_code == 200
    # Akceptacja w apetycie przez zastępcę: zdecydował zastępca, w imieniu właściciela.
    acceptance = client.post(f"/api/v1/risks/{risk.id}/acceptances", json={
        "justification": "Koszt zabezpieczeń zbyt wysoki", "valid_until": (TODAY + timedelta(days=90)).isoformat(),
    }, headers=h["deputy"]).json()
    assert acceptance["decided_by_name"] == people["deputy"].full_name
    assert acceptance["on_behalf_of_name"] == people["owner"].full_name


def test_deputy_submits_task_on_behalf(client, h, people, risk):
    _delegate(client, h, delegate_id=people["deputy"].id)
    plan_id = _plan_id(client, h, risk.id)
    r = client.post(f"/api/v1/plans/{plan_id}/submissions", json={"evidence": "Dyski zaszyfrowane"}, headers=h["deputy"])
    assert r.status_code == 201, r.text
    submission = client.get(f"/api/v1/plans/{plan_id}/submissions", headers=h["rm"]).json()[0]
    assert submission["submitted_by_name"] == people["deputy"].full_name
    assert submission["on_behalf_of_name"] == people["owner"].full_name


def test_scope_limits_what_deputy_can_do(client, h, people, risk):
    _delegate(client, h, delegate_id=people["deputy"].id, covers_risks=False, covers_tasks=True)
    assert client.post(f"/api/v1/risks/{risk.id}/treatment", json={"treatment": "accept"},
                       headers=h["deputy"]).status_code == 404   # ryzyko poza zakresem: nie widzi go
    plan_id = _plan_id(client, h, risk.id)
    assert client.post(f"/api/v1/plans/{plan_id}/submissions", json={"evidence": "Zrobione"},
                       headers=h["deputy"]).status_code == 201


def test_planned_expired_and_revoked_give_no_rights(client, db, h, people, risk):
    planned = _delegate(client, h, delegate_id=people["deputy"].id,
                        starts_on=(TODAY + timedelta(days=3)).isoformat()).json()
    assert planned["status"] == "planned"
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).status_code == 404

    active = _delegate(client, h, delegate_id=people["deputy"].id).json()
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).status_code == 200
    r = client.post(f"{DELEGATIONS}/{active['id']}/revoke", headers=h["owner"])
    assert r.json()["status"] == "revoked" and r.json()["revoked_by_name"] == people["owner"].full_name
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).status_code == 404

    expired = db.get(Delegation, planned["id"])
    expired.starts_on, expired.ends_on = TODAY - timedelta(days=10), TODAY - timedelta(days=1)
    db.commit()
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["deputy"]).status_code == 404
    assert client.post(f"{DELEGATIONS}/{planned['id']}/revoke", headers=h["owner"]).status_code == 409


def test_no_chaining(client, h, people, risk):
    """Zastępca nie przekazuje dalej cudzych odpowiedzialności."""
    _delegate(client, h, delegate_id=people["deputy"].id)
    _delegate(client, h, who="deputy", delegate_id=people["third"].id)
    assert client.get(f"/api/v1/risks/{risk.id}", headers=h["third"]).status_code == 404


# ───────────────────────────── Rozdział obowiązków ─────────────────────────────
def test_rm_deputy_cannot_verify_task_of_person_they_replace(client, h, people, risk):
    _delegate(client, h, delegate_id=people["rm"].id, covers_risks=False, covers_tasks=True)
    plan_id = _plan_id(client, h, risk.id)
    client.post(f"/api/v1/plans/{plan_id}/submissions", json={"evidence": "Zrobione"}, headers=h["owner"])
    assert client.get(f"/api/v1/plans/{plan_id}", headers=h["rm"]).json()["can"]["verify"] is False
    assert client.post(f"/api/v1/plans/{plan_id}/verify", json={}, headers=h["rm"]).status_code == 403
    assert client.post(f"/api/v1/plans/{plan_id}/verify", json={}, headers=h["rm2"]).status_code == 200


# ───────────────────────────── Kto ustawia i walidacja ─────────────────────────────
def test_who_creates_and_revokes(client, h, people):
    assert _delegate(client, h, who="third", delegator_id=people["owner"].id,
                     delegate_id=people["deputy"].id).status_code == 403
    for who in ("auditor",):
        assert _delegate(client, h, who=who, delegate_id=people["deputy"].id).status_code == 403
    by_rm = _delegate(client, h, who="rm", delegator_id=people["owner"].id, delegate_id=people["deputy"].id).json()
    assert by_rm["created_by_name"] == people["rm"].full_name and by_rm["delegator_id"] == people["owner"].id
    assert client.post(f"{DELEGATIONS}/{by_rm['id']}/revoke", headers=h["deputy"]).status_code == 403
    assert client.post(f"{DELEGATIONS}/{by_rm['id']}/revoke", headers=h["owner"]).status_code == 200


@pytest.mark.parametrize("who, body, status", [
    ("owner", {"delegate": "rm", "covers_risks": True, "covers_tasks": False}, 422),   # RM nie jest właścicielem ryzyka
    ("owner", {"delegate": "auditor", "covers_risks": False, "covers_tasks": True}, 422),
    ("owner", {"delegate": "owner"}, 422),                                             # sam siebie
    ("owner", {"delegate": "deputy", "covers_risks": False, "covers_tasks": False}, 422),
    ("owner", {"delegate": "deputy", "starts_on": (TODAY - timedelta(days=1)).isoformat()}, 422),
    ("owner", {"delegate": "deputy", "ends_on": (TODAY - timedelta(days=1)).isoformat()}, 422),
    ("owner", {"delegate": "deputy", "reason": "x"}, 422),
])
def test_validation(client, h, people, who, body, status):
    body = dict(body)
    delegate = people[body.pop("delegate")]
    assert _delegate(client, h, who=who, delegate_id=delegate.id, **body).status_code == status


def test_inactive_deputy_is_rejected(client, db, h, people):
    people["deputy"].is_active = False
    db.commit()
    assert _delegate(client, h, delegate_id=people["deputy"].id).status_code == 422


def test_list_visibility(client, h, people):
    _delegate(client, h, delegate_id=people["deputy"].id)
    assert len(client.get(DELEGATIONS, headers=h["deputy"]).json()) == 1
    assert client.get(DELEGATIONS, headers=h["third"]).json() == []
    assert len(client.get(DELEGATIONS, headers=h["auditor"]).json()) == 1
