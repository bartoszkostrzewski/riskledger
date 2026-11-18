"""Plany mitygacji: cykl zadania, rozdział obowiązków przy weryfikacji i widoczność."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.assets.models import Asset, AssetType
from app.audit.models import AuditLog
from app.models import Role
from app.risks.models import Risk, RiskStatus
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for

PLANS = "/api/v1/plans"


@pytest.fixture
def people(make_user):
    return {
        "rm": make_user(Role.RISK_MANAGER),
        "rm2": make_user(Role.RISK_MANAGER),
        "doer": make_user(Role.EMPLOYEE),
        "risk_owner": make_user(Role.EMPLOYEE),
        "stranger": make_user(Role.EMPLOYEE),
        "board": make_user(Role.BOARD),
        "auditor": make_user(Role.AUDITOR),
    }


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def risk(db, people):
    asset = Asset(name="Serwer plików", asset_type=AssetType.HARDWARE, confidentiality=2, integrity=3,
                  availability=2, owner_id=people["risk_owner"].id)
    threat = Threat(name="Ransomware", source=ThreatSource.HUMAN_DELIBERATE)
    db.add_all([asset, threat])
    db.flush()
    r = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=4, impact=5, status=RiskStatus.TREATING,
             risk_owner_id=people["risk_owner"].id)
    db.add(r)
    db.commit()
    return r


def _plan(client, h, risk, people, **extra):
    body = {"title": "Kopie zapasowe offline", "annex_a_control": "a.8.13", "responsible_id": people["doer"].id, **extra}
    r = client.post(f"/api/v1/risks/{risk.id}/plans", json=body, headers=h["rm"])
    assert r.status_code == 201, r.text
    return r.json()


def _do(client, method, path, headers, json=None):
    return client.request(method, f"{PLANS}{path}", json=json, headers=headers)


# ───────────────────────────── Tworzenie ─────────────────────────────
def test_rm_creates_plan_with_annex_a_control(client, h, people, risk):
    plan = _plan(client, h, risk, people)
    assert plan["status"] == "assigned"
    assert plan["annex_a_control"] == "A.8.13" and plan["annex_a_title"] == "Information backup"
    assert plan["responsible_name"] == people["doer"].full_name
    assert plan["asset_name"] == "Serwer plików" and plan["threat_name"] == "Ransomware"


@pytest.mark.parametrize("payload", [
    {"title": "Kopie", "annex_a_control": "A.12.3.1"},   # numeracja z ISO 27001:2013
    {"title": "Kopie", "annex_a_control": "A.8.35"},
    {"title": "Ko"},                                      # za krótki tytuł
])
def test_invalid_plan(client, h, risk, payload):
    assert client.post(f"/api/v1/risks/{risk.id}/plans", json=payload, headers=h["rm"]).status_code == 422


@pytest.mark.parametrize("who, status", [("rm2", 201), ("doer", 201), ("board", 422), ("auditor", 422)])
def test_assignee_must_be_eligible(client, h, people, risk, who, status):
    r = client.post(f"/api/v1/risks/{risk.id}/plans", json={"title": "Szkolenie", "responsible_id": people[who].id},
                    headers=h["rm"])
    assert r.status_code == status, r.text


def test_only_rm_creates_plans(client, h, risk):
    for who in ("doer", "risk_owner", "board", "auditor"):
        assert client.post(f"/api/v1/risks/{risk.id}/plans", json={"title": "Plan"}, headers=h[who]).status_code == 403


def test_no_plans_for_risk_on_archived_asset(client, db, h, people, risk):
    risk.asset.archived_at = datetime.now(timezone.utc)
    db.commit()
    r = client.post(f"/api/v1/risks/{risk.id}/plans", json={"title": "Plan"}, headers=h["rm"])
    assert r.status_code == 409


# ───────────────────────────── Cykl zadania ─────────────────────────────
def test_full_cycle_with_rejection(client, db, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]

    assert _do(client, "GET", f"/{plan_id}", h["doer"]).json()["can"] == {
        "edit": False, "start": True, "submit": True, "verify": False, "reject": False, "cancel": False,
    }
    assert _do(client, "POST", f"/{plan_id}/start", h["doer"]).json()["status"] == "in_progress"
    r = _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Kopie na taśmie, raport v1"})
    assert r.status_code == 201 and r.json()["status"] == "submitted"
    # Drugie zgłoszenie, dopóki pierwsze czeka – 409.
    assert _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Jeszcze raz"}).status_code == 409

    r = _do(client, "POST", f"/{plan_id}/reject", h["rm"], {"note": "Brak testu odtworzenia"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert _do(client, "POST", f"/{plan_id}/start", h["doer"]).json()["status"] == "in_progress"
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Test odtworzenia OK, raport v2"})

    r = _do(client, "POST", f"/{plan_id}/verify", h["rm"], {"note": "Dowód kompletny"})
    body = r.json()
    assert body["status"] == "verified" and body["completed_at"] == date.today().isoformat()
    assert body["verification_exception"] is None
    assert all(v is False for v in body["can"].values())

    history = _do(client, "GET", f"/{plan_id}/submissions", h["risk_owner"]).json()
    assert [(s["decision"], s["evidence"]) for s in history] == [
        ("verified", "Test odtworzenia OK, raport v2"), ("rejected", "Kopie na taśmie, raport v1"),
    ]
    assert history[1]["decision_note"] == "Brak testu odtworzenia"
    actions = {(e.entity_type, e.action.value) for e in db.scalars(select(AuditLog)).all()}
    assert {("plan_submissions", "create"), ("plan_submissions", "reject"), ("plan_submissions", "approve")} <= actions


def test_reject_requires_note(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Zrobione"})
    assert _do(client, "POST", f"/{plan_id}/reject", h["rm"], {"note": ""}).status_code == 422


def test_cannot_review_without_submission(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    assert _do(client, "POST", f"/{plan_id}/verify", h["rm"], {}).status_code == 409


def test_only_assignee_works_on_task(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    assert _do(client, "POST", f"/{plan_id}/start", h["rm"]).status_code == 403          # RM nie jest wykonawcą
    assert _do(client, "POST", f"/{plan_id}/start", h["risk_owner"]).status_code == 403  # widzi plan, ale nie realizuje
    assert _do(client, "POST", f"/{plan_id}/start", h["stranger"]).status_code == 404    # nie widzi planu


def test_verified_plan_cannot_be_edited(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Zrobione"})
    _do(client, "POST", f"/{plan_id}/verify", h["rm"], {})
    assert _do(client, "PATCH", f"/{plan_id}", h["rm"], {"title": "Inny tytuł"}).status_code == 409


def test_assignee_change_blocked_while_submitted(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Zrobione"})
    r = _do(client, "PATCH", f"/{plan_id}", h["rm"], {"responsible_id": people["stranger"].id})
    assert r.status_code == 409


# ───────────────────────────── Rozdział obowiązków ─────────────────────────────
def test_rm_does_not_verify_own_task_when_another_rm_exists(client, h, people, risk):
    plan_id = _plan(client, h, risk, people, responsible_id=people["rm"].id)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["rm"], {"evidence": "Zrobione przeze mnie"})
    assert _do(client, "GET", f"/{plan_id}", h["rm"]).json()["can"]["verify"] is False
    assert _do(client, "POST", f"/{plan_id}/verify", h["rm"], {}).status_code == 403
    assert _do(client, "POST", f"/{plan_id}/verify", h["rm2"], {}).json()["verification_exception"] is None


def test_only_rm_verifies_own_task_as_flagged_exception(client, db, h, people, risk):
    people["rm2"].is_active = False
    db.commit()
    plan_id = _plan(client, h, risk, people, responsible_id=people["rm"].id)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["rm"], {"evidence": "Zrobione przeze mnie"})
    r = _do(client, "POST", f"/{plan_id}/verify", h["rm"], {})
    assert r.status_code == 200 and r.json()["verification_exception"] == "no_independent_review"
    history = _do(client, "GET", f"/{plan_id}/submissions", h["auditor"]).json()
    assert history[0]["exception"] == "no_independent_review"


# ───────────────────────────── Widoczność, filtry, termin ─────────────────────────────
def test_visibility(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    for who in ("rm", "board", "auditor", "doer", "risk_owner"):
        assert _do(client, "GET", f"/{plan_id}", h[who]).status_code == 200, who
    assert _do(client, "GET", f"/{plan_id}", h["stranger"]).status_code == 404
    assert client.get(PLANS, headers=h["stranger"]).json() == []
    rel = lambda who: _do(client, "GET", f"/{plan_id}", h[who]).json()["my_relation"]  # noqa: E731
    assert rel("doer") == ["assignee"]
    assert rel("risk_owner") == ["risk_owner", "asset_owner"]


def test_overdue_and_filters(client, h, people, risk):
    late = _plan(client, h, risk, people, title="Spóźnione", due_date=(date.today() - timedelta(days=1)).isoformat())
    _plan(client, h, risk, people, title="W terminie", due_date=(date.today() + timedelta(days=5)).isoformat())
    assert late["overdue"] is True
    titles = lambda **p: [x["title"] for x in client.get(PLANS, params=p, headers=h["rm"]).json()]  # noqa: E731
    assert titles(overdue=True) == ["Spóźnione"]
    assert titles(overdue=False) == ["W terminie"]
    assert titles(risk_id=risk.id, status="assigned") == ["Spóźnione", "W terminie"]
    assert titles(responsible_id=people["doer"].id) == ["Spóźnione", "W terminie"]


def test_annex_a_reference_list(client, h):
    controls = client.get(f"{PLANS}/annex-a-controls", headers=h["doer"]).json()
    assert len(controls) == 93 and controls[0] == {"code": "A.5.1", "title": "Policies for information security",
                                                   "theme": "Organizational"}


def test_assignee_blocks_deactivation(client, make_user, h, people, risk):
    _plan(client, h, risk, people)
    admin = headers_for(make_user(Role.ADMIN))
    r = client.patch(f"/api/v1/users/{people['doer'].id}", json={"is_active": False}, headers=admin)
    assert r.status_code == 409


def test_response_after_assignee_change_shows_new_assignee(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    r = _do(client, "PATCH", f"/{plan_id}", h["rm"], {"responsible_id": people["rm2"].id})
    assert r.json()["responsible_name"] == people["rm2"].full_name


# ───────────────────────────── Anulowanie ─────────────────────────────
CANCEL = {"reason": "System wycofany – zadanie bezprzedmiotowe"}


def test_rm_cancels_open_task(client, db, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Częściowo zrobione"})
    assert _do(client, "GET", f"/{plan_id}", h["rm"]).json()["can"]["cancel"] is True

    r = _do(client, "POST", f"/{plan_id}/cancel", h["rm"], CANCEL)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "cancelled" and body["cancel_reason"] == CANCEL["reason"]
    assert body["cancelled_by_name"] == people["rm"].full_name and body["cancelled_at"]
    assert all(v is False for v in body["can"].values())
    # Zakończone: ani edycji, ani zgłoszeń, ani ponownego anulowania.
    assert _do(client, "PATCH", f"/{plan_id}", h["rm"], {"title": "Inne"}).status_code == 409
    assert _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Jednak zrobione"}).status_code == 409
    assert _do(client, "POST", f"/{plan_id}/cancel", h["rm"], CANCEL).status_code == 409


def test_verified_task_cannot_be_cancelled(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/submissions", h["doer"], {"evidence": "Zrobione"})
    _do(client, "POST", f"/{plan_id}/verify", h["rm"], {})
    assert _do(client, "POST", f"/{plan_id}/cancel", h["rm"], CANCEL).status_code == 409


def test_only_rm_cancels(client, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    for who in ("doer", "risk_owner", "board", "auditor"):
        assert _do(client, "POST", f"/{plan_id}/cancel", h[who], CANCEL).status_code == 403, who
    assert _do(client, "POST", f"/{plan_id}/cancel", h["rm"], {"reason": "krótko"}).status_code == 422


def test_cancelling_unblocks_closing_risk_that_no_longer_exists(client, db, h, people, risk):
    plan_id = _plan(client, h, risk, people, due_date=(date.today() - timedelta(days=3)).isoformat())["id"]
    risk.asset.archived_at = datetime.now(timezone.utc)   # typowy przypadek: aktywo wycofane
    db.commit()
    close = {"reason": "no_longer_exists", "justification": "Serwer wycofany z eksploatacji"}
    assert client.post(f"/api/v1/risks/{risk.id}/close", json=close, headers=h["rm"]).status_code == 409

    cancelled = _do(client, "POST", f"/{plan_id}/cancel", h["rm"], CANCEL).json()
    assert cancelled["status"] == "cancelled" and cancelled["overdue"] is False
    assert client.post(f"/api/v1/risks/{risk.id}/close", json=close, headers=h["rm"]).status_code == 200


def test_cancelled_task_is_not_a_responsibility(client, make_user, h, people, risk):
    plan_id = _plan(client, h, risk, people)["id"]
    _do(client, "POST", f"/{plan_id}/cancel", h["rm"], CANCEL)
    admin = headers_for(make_user(Role.ADMIN))
    r = client.patch(f"/api/v1/users/{people['doer'].id}", json={"is_active": False}, headers=admin)
    assert r.status_code == 200, r.text


# ───────────────────────────── Lista: filtry, sortowanie, strony ─────────────────────────────
def test_list_filters_sort_and_pages(client, h, people, risk):
    soon = _plan(client, h, risk, people, title="Kopie offline",
                 due_date=(date.today() + timedelta(days=5)).isoformat())
    later = _plan(client, h, risk, people, title="Szkolenie phishing", annex_a_control="A.6.3",
                  responsible_id=people["risk_owner"].id, due_date=(date.today() + timedelta(days=40)).isoformat())
    undated = _plan(client, h, risk, people, title="Segmentacja sieci", annex_a_control="A.8.22")
    r = _do(client, "POST", f"/{undated['id']}/cancel", h["rm"], {"reason": "Zastąpione innym zadaniem"})
    assert r.status_code == 200, r.text

    def get(headers=h["rm"], **params):
        r = client.get(PLANS, params=params, headers=headers)
        assert r.status_code == 200, r.text
        return [p["id"] for p in r.json()], int(r.headers["x-total-count"])

    assert get() == ([soon["id"], later["id"], undated["id"]], 3)      # po terminie, bez terminu na końcu
    assert get(open_only=True) == ([soon["id"], later["id"]], 2)
    assert get(q="a.6.3") == ([later["id"]], 1)
    assert get(q="ransom") == ([soon["id"], later["id"], undated["id"]], 3)   # nazwa zagrożenia
    assert get(sort="-title", limit=1) == ([later["id"]], 3)
    assert get(h["doer"], mine=True) == ([soon["id"], undated["id"]], 2)
    assert client.get(PLANS, params={"sort": "created_at"}, headers=h["rm"]).status_code == 422
