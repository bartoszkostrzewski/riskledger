"""Akceptacja ryzyka: właściciel w apetycie, zarząd ponad apetytem, przegląd, wygaśnięcie, cofnięcie, zamknięcie."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.assets.models import Asset, AssetType
from app.audit.models import AuditLog
from app.models import Role
from app.risks.models import RiskAcceptance
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for

RISKS, ACCEPTANCES = "/api/v1/risks", "/api/v1/acceptances"
VALID_UNTIL = (date.today() + timedelta(days=180)).isoformat()
REQUEST = {"justification": "Koszt zabezpieczeń przewyższa możliwą stratę", "valid_until": VALID_UNTIL}


@pytest.fixture
def people(make_user):
    return {
        "rm": make_user(Role.RISK_MANAGER),
        "owner": make_user(Role.EMPLOYEE),
        "stranger": make_user(Role.EMPLOYEE),
        "board": make_user(Role.BOARD),
        "board2": make_user(Role.BOARD),
        "auditor": make_user(Role.AUDITOR),
    }


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def make_risk(client, db, h, people):
    """Ryzyko ocenione (P×S), z właścicielem i wybraną strategią akceptacji."""
    counter = iter(range(1, 100))

    def _make(likelihood=3, impact=3, owner="owner", treatment="accept"):
        n = next(counter)
        asset = Asset(name=f"System {n}", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2)
        threat = Threat(name=f"Zagrożenie {n}", source=ThreatSource.TECHNICAL)
        db.add_all([asset, threat])
        db.commit()
        r = client.post(RISKS, json={"asset_id": asset.id, "threat_id": threat.id, "risk_owner_id": people[owner].id,
                                     "assessment": {"likelihood": likelihood, "impact": impact}}, headers=h["rm"])
        risk_id = r.json()["id"]
        client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": treatment}, headers=h[owner])
        return risk_id
    return _make


def _request(client, h, risk_id, who="owner", **extra):
    return client.post(f"{RISKS}/{risk_id}/acceptances", json={**REQUEST, **extra}, headers=h[who])


def _risk(client, h, risk_id, who="rm"):
    return client.get(f"{RISKS}/{risk_id}", headers=h[who]).json()


# ───────────────────────────── W granicach apetytu ─────────────────────────────
def test_owner_accepts_within_appetite(client, db, h, people, make_risk):
    risk_id = make_risk()   # 9 = apetyt: w granicach
    assert _risk(client, h, risk_id, "owner")["can"]["request_acceptance"] is True
    r = _request(client, h, risk_id, controls="Kopie zapasowe, monitoring")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "valid" and body["within_appetite"] is True
    assert (body["accepted_score"], body["appetite"], body["settings_version"]) == (9, 9, 1)
    assert body["decided_by_name"] == people["owner"].full_name

    risk = _risk(client, h, risk_id)
    assert risk["status"] == "accepted" and risk["acceptance_status"] == "valid"
    assert risk["acceptance_valid_until"] == VALID_UNTIL
    assert _risk(client, h, risk_id, "owner")["can"]["request_acceptance"] is False
    assert _request(client, h, risk_id).status_code == 409   # druga ważna akceptacja
    assert {e.entity_type for e in db.scalars(select(AuditLog)).all()} >= {"risk_acceptances"}


@pytest.mark.parametrize("who, status", [("stranger", 404), ("rm", 403), ("board", 403), ("auditor", 403)])
def test_only_risk_owner_requests(client, h, make_risk, who, status):
    assert _request(client, h, make_risk(), who=who).status_code == status


def test_request_preconditions(client, db, h, people, make_risk):
    planned = make_risk(treatment="mitigate")
    assert _request(client, h, planned).status_code == 409   # strategia inna niż akceptacja
    risk_id = make_risk()
    assert _request(client, h, risk_id, valid_until=date.today().isoformat()).status_code == 422
    assert _request(client, h, risk_id, justification="krótko").status_code == 422


# ───────────────────────────── Ponad apetytem: zarząd ─────────────────────────────
def test_board_approves_above_appetite(client, h, people, make_risk):
    risk_id = make_risk(4, 5)   # 20 > 9
    pending = _request(client, h, risk_id).json()
    assert pending["status"] == "pending" and pending["within_appetite"] is False
    assert _risk(client, h, risk_id)["status"] == "assessed"
    assert _request(client, h, risk_id).status_code == 409   # jeden wniosek naraz

    queue = client.get(ACCEPTANCES, params={"status": "pending"}, headers=h["board"]).json()
    assert [a["id"] for a in queue] == [pending["id"]] and queue[0]["can"]["approve"] is True
    assert client.post(f"{ACCEPTANCES}/{pending['id']}/approve", json={}, headers=h["rm"]).status_code == 403

    r = client.post(f"{ACCEPTANCES}/{pending['id']}/approve", json={"note": "Uchwała 7/2026"}, headers=h["board"])
    assert r.status_code == 200 and r.json()["status"] == "valid" and r.json()["exception"] is None
    assert _risk(client, h, risk_id)["status"] == "accepted"


def test_board_rejects_with_note(client, h, make_risk):
    risk_id = make_risk(4, 5)
    pending_id = _request(client, h, risk_id).json()["id"]
    assert client.post(f"{ACCEPTANCES}/{pending_id}/reject", json={"note": ""}, headers=h["board"]).status_code == 422
    r = client.post(f"{ACCEPTANCES}/{pending_id}/reject", json={"note": "Wymagamy redukcji"}, headers=h["board"])
    assert r.json()["status"] == "rejected"
    assert _risk(client, h, risk_id)["status"] == "assessed"
    assert _request(client, h, risk_id).status_code == 201   # można złożyć ponownie


def test_board_member_does_not_accept_own_risk(client, h, make_risk):
    risk_id = make_risk(4, 5, owner="board")
    pending_id = _request(client, h, risk_id, who="board").json()["id"]
    r = client.post(f"{ACCEPTANCES}/{pending_id}/approve", json={}, headers=h["board"])
    assert r.status_code == 403 and "inny członek zarządu" in r.json()["detail"]
    assert client.post(f"{ACCEPTANCES}/{pending_id}/approve", json={}, headers=h["board2"]).status_code == 200


def test_sole_board_member_needs_governance_exception(client, db, h, people, make_risk):
    people["board2"].is_active = False
    db.commit()
    risk_id = make_risk(4, 5, owner="board")
    pending_id = _request(client, h, risk_id, who="board").json()["id"]
    assert client.post(f"{ACCEPTANCES}/{pending_id}/approve", json={}, headers=h["board"]).status_code == 403
    r = client.post(f"{ACCEPTANCES}/{pending_id}/approve", json={"governance_exception": True, "note": "Uchwała wspólników"},
                    headers=h["board"])
    assert r.status_code == 200 and r.json()["exception"] == "governance"
    exceptions = client.get(ACCEPTANCES, params={"exception_only": True}, headers=h["auditor"]).json()
    assert [a["id"] for a in exceptions] == [pending_id]


# ───────────────────────────── Przegląd i wygaśnięcie ─────────────────────────────
def test_higher_assessment_requires_review_and_new_decision(client, h, make_risk):
    risk_id = make_risk()
    first = _request(client, h, risk_id).json()
    client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 4, "impact": 4}, headers=h["rm"])
    risk = _risk(client, h, risk_id)
    assert risk["acceptance_status"] == "review_required" and risk["status"] == "accepted"
    history = client.get(f"{RISKS}/{risk_id}/acceptances", headers=h["owner"]).json()
    assert "wzrosła z 9 do 16" in history[0]["review_reason"]

    # Nowa decyzja: 16 > apetyt, więc wniosek do zarządu; po zatwierdzeniu poprzednia jest zastąpiona.
    pending = _request(client, h, risk_id).json()
    assert pending["status"] == "pending"
    client.post(f"{ACCEPTANCES}/{pending['id']}/approve", json={}, headers=h["board"])
    statuses = {a["id"]: a["status"] for a in client.get(f"{RISKS}/{risk_id}/acceptances", headers=h["rm"]).json()}
    assert statuses == {pending["id"]: "valid", first["id"]: "superseded"}


def test_lower_appetite_requires_review(client, h, make_risk):
    risk_id = make_risk()   # zaakceptowane 9 przy apetycie 9
    _request(client, h, risk_id)
    proposal = client.post("/api/v1/risk-settings/versions", json={
        "appetite": 6, "low_max": 4, "medium_max": 9, "high_max": 16, "justification": "Niższa tolerancja na 2027",
    }, headers=h["rm"]).json()
    client.post(f"/api/v1/risk-settings/versions/{proposal['id']}/approve", json={}, headers=h["board"])
    history = client.get(f"{RISKS}/{risk_id}/acceptances", headers=h["rm"]).json()
    assert history[0]["status"] == "review_required" and "Nowy apetyt (6)" in history[0]["review_reason"]


def test_expired_acceptance_allows_new_one(client, db, h, make_risk):
    risk_id = make_risk()
    first_id = _request(client, h, risk_id).json()["id"]
    db.get(RiskAcceptance, first_id).valid_until = date.today() - timedelta(days=1)
    db.commit()
    risk = _risk(client, h, risk_id, "owner")
    assert risk["acceptance_status"] == "expired" and risk["can"]["request_acceptance"] is True
    assert client.get(ACCEPTANCES, params={"status": "expired"}, headers=h["rm"]).json()[0]["id"] == first_id

    assert _request(client, h, risk_id).json()["status"] == "valid"
    db.expire_all()
    assert db.get(RiskAcceptance, first_id).status.value == "expired"   # zapisane przy nowej decyzji


# ───────────────────────────── Cofnięcie i strategia ─────────────────────────────
def test_owner_revokes_own_acceptance(client, h, make_risk):
    risk_id = make_risk()
    acceptance_id = _request(client, h, risk_id).json()["id"]
    assert client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"},
                       headers=h["owner"]).status_code == 409   # najpierw cofnij akceptację
    for who in ("rm", "auditor", "stranger"):
        r = client.post(f"{ACCEPTANCES}/{acceptance_id}/revoke", json={"reason": "Zmiana sytuacji"}, headers=h[who])
        assert r.status_code in (403, 404), who
    r = client.post(f"{ACCEPTANCES}/{acceptance_id}/revoke", json={"reason": "Nowy kontrakt z klientem"},
                    headers=h["owner"])
    assert r.json()["status"] == "revoked" and r.json()["revoke_reason"] == "Nowy kontrakt z klientem"
    assert _risk(client, h, risk_id)["status"] == "assessed"


def test_board_revokes_and_owner_withdraws_pending(client, h, make_risk):
    accepted = make_risk()
    acceptance_id = _request(client, h, accepted).json()["id"]
    assert client.post(f"{ACCEPTANCES}/{acceptance_id}/revoke", json={"reason": "Decyzja zarządu"},
                       headers=h["board"]).status_code == 200

    above = make_risk(4, 5)
    pending_id = _request(client, h, above).json()["id"]
    r = client.post(f"{ACCEPTANCES}/{pending_id}/revoke", json={"reason": "Wycofuję wniosek"}, headers=h["owner"])
    assert r.json()["status"] == "revoked"
    assert client.post(f"{ACCEPTANCES}/{pending_id}/approve", json={}, headers=h["board"]).status_code == 409


# ───────────────────────────── Zamknięcie i reguła apetytu ─────────────────────────────
def test_close_accepted_risk(client, h, make_risk):
    risk_id = make_risk()
    _request(client, h, risk_id)
    risk = _risk(client, h, risk_id, "owner")
    assert risk["can"]["close_accepted"] is True and risk["close_blockers"]["accepted"] == []
    close = {"reason": "accepted", "justification": "Ryzyko zaakceptowane, nie wymaga dalszego monitoringu"}
    assert client.post(f"{RISKS}/{risk_id}/close", json=close, headers=h["rm"]).status_code == 403
    r = client.post(f"{RISKS}/{risk_id}/close", json=close, headers=h["owner"])
    assert r.status_code == 200 and r.json()["close_reason"] == "accepted"


def test_close_accepted_needs_valid_acceptance(client, h, make_risk):
    risk_id = make_risk()
    _request(client, h, risk_id)
    client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 5, "impact": 5}, headers=h["rm"])
    risk = _risk(client, h, risk_id, "owner")
    assert risk["can"]["close_accepted"] is False and "ważną akceptacją" in risk["close_blockers"]["accepted"][0]


def test_above_appetite_mitigation_needs_a_plan(client, h, people, make_risk):
    risk_id = make_risk(4, 5, treatment="accept")
    r = client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["owner"])
    assert r.status_code == 409 and "co najmniej jedno zadanie" in r.json()["detail"]
    client.post(f"{RISKS}/{risk_id}/plans", json={"title": "Segmentacja sieci"}, headers=h["rm"])
    r = client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["owner"])
    assert r.status_code == 200 and r.json()["status"] == "treating"


def test_can_flags_for_governance(client, db, h, people, make_risk):
    """Właściciel-pracownik nie dostaje formularza decyzji; jedyny członek zarządu – tylko z wyjątkiem."""
    employee_risk = make_risk(4, 5)
    _request(client, h, employee_risk)
    mine = client.get(f"{RISKS}/{employee_risk}/acceptances", headers=h["owner"]).json()[0]["can"]
    assert mine == {"approve": False, "reject": False, "approve_governance": False, "revoke": True}

    people["board2"].is_active = False
    db.commit()
    board_risk = make_risk(4, 5, owner="board")
    _request(client, h, board_risk, who="board")
    own = client.get(f"{RISKS}/{board_risk}/acceptances", headers=h["board"]).json()[0]["can"]
    assert own["approve"] is False and own["approve_governance"] is True
