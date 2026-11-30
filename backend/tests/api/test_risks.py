"""Rejestr ryzyk: zgłoszenie, ocena z historią, właściciel ryzyka i wybór strategii."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.assets.models import Asset, AssetType
from app.audit.models import AuditLog
from app.models import Role
from app.risks import scoring
from app.risks.models import Risk, RiskAssessment
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for

RISKS = "/api/v1/risks"


@pytest.fixture
def people(make_user):
    """Risk Manager, właściciel aktywa, przyszły właściciel ryzyka i ktoś bez odpowiedzialności."""
    return {
        "rm": make_user(Role.RISK_MANAGER),
        "asset_owner": make_user(Role.EMPLOYEE),
        "risk_owner": make_user(Role.EMPLOYEE),
        "stranger": make_user(Role.EMPLOYEE),
        "board": make_user(Role.BOARD),
        "auditor": make_user(Role.AUDITOR),
        "admin": make_user(Role.ADMIN),
    }


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def asset(db, people):
    # C=3 → krytyczność 3 → sugerowany skutek 5.
    a = Asset(name="Baza klientów", asset_type=AssetType.INFORMATION, confidentiality=3, integrity=2,
              availability=1, owner_id=people["asset_owner"].id)
    db.add(a)
    db.commit()
    return a


@pytest.fixture
def threats(db):
    items = [Threat(code=f"TH-{i}", name=name, source=ThreatSource.HUMAN_DELIBERATE)
             for i, name in enumerate(["Ransomware", "Phishing", "Wyciek danych"], start=1)]
    db.add_all(items)
    db.commit()
    return items


def _report(client, headers, asset, threat, **extra):
    return client.post(RISKS, json={"asset_id": asset.id, "threat_id": threat.id, **extra}, headers=headers)


def _assessed(client, h, asset, threat, likelihood=4, impact=5, **extra):
    r = _report(client, h["rm"], asset, threat, assessment={"likelihood": likelihood, "impact": impact}, **extra)
    assert r.status_code == 201, r.text
    return r.json()


# ───────────────────────────── Zgłoszenie ─────────────────────────────
def test_asset_owner_reports_risk_without_assessment(client, h, people, asset, threats):
    r = _report(client, h["asset_owner"], asset, threats[0], description="Zaszyfrowanie bazy")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "identified"
    assert body["score"] is None and body["level"] is None and body["likelihood"] is None
    assert body["reported_by_id"] == people["asset_owner"].id
    assert body["my_relation"] == ["asset_owner"]
    assert body["suggested_impact"] == 5 and body["asset_criticality"] == 3
    assert body["can"] == {"assess": False, "edit": False, "assign_owner": False, "choose_treatment": False,
                           "add_plan": False, "close_no_longer_exists": False, "close_reduced": False,
                           "close_accepted": False, "request_acceptance": False, "run_fair": False}


@pytest.mark.parametrize("extra", [
    {"assessment": {"likelihood": 2, "impact": 2}},   # oceny pracownik nie podaje
    {"risk_owner_id": None},                          # null = brak zmiany, dozwolone
])
def test_employee_report_limits(client, h, people, asset, threats, extra):
    r = _report(client, h["asset_owner"], asset, threats[0], **extra)
    assert r.status_code == (403 if "assessment" in extra else 201), r.text


def test_employee_cannot_choose_risk_owner_when_reporting(client, h, people, asset, threats):
    r = _report(client, h["asset_owner"], asset, threats[0], risk_owner_id=people["risk_owner"].id)
    assert r.status_code == 403


def test_employee_cannot_report_on_someone_elses_asset(client, h, asset, threats):
    assert _report(client, h["stranger"], asset, threats[0]).status_code == 403


def test_duplicate_pair_is_rejected(client, h, asset, threats):
    assert _report(client, h["rm"], asset, threats[0]).status_code == 201
    r = _report(client, h["asset_owner"], asset, threats[0])
    assert r.status_code == 409 and "już w rejestrze" in r.json()["detail"]


def test_archived_asset_or_threat_is_rejected(client, db, h, asset, threats):
    threats[1].archived_at = datetime.now(timezone.utc)
    db.commit()
    assert _report(client, h["rm"], asset, threats[1]).status_code == 409
    asset.archived_at = datetime.now(timezone.utc)
    db.commit()
    assert _report(client, h["rm"], asset, threats[0]).status_code == 409


def test_unknown_asset_or_threat(client, h, asset, threats):
    assert client.post(RISKS, json={"asset_id": 999, "threat_id": threats[0].id}, headers=h["rm"]).status_code == 404
    assert client.post(RISKS, json={"asset_id": asset.id, "threat_id": 999}, headers=h["rm"]).status_code == 404


# ───────────────────────────── Ocena i historia ─────────────────────────────
def test_rm_registers_with_assessment(client, db, h, asset, threats):
    body = _assessed(client, h, asset, threats[0], likelihood=4, impact=5)
    assert body["status"] == "assessed"
    assert body["score"] == 20 and body["level"] == "critical"
    assert body["assessed_at"] is not None
    assert db.scalar(select(RiskAssessment).where(RiskAssessment.risk_id == body["id"])) is not None
    entity_types = {e.entity_type for e in db.scalars(select(AuditLog)).all()}
    assert {"risks", "risk_assessments"} <= entity_types


def test_assessment_appends_history_and_sets_current(client, h, people, asset, threats):
    risk_id = _report(client, h["asset_owner"], asset, threats[0]).json()["id"]
    first = client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 2, "impact": 3}, headers=h["rm"])
    assert first.status_code == 201 and first.json()["status"] == "assessed"
    # Ocena szczątkowa dopiero po wyborze strategii przez właściciela ryzyka.
    client.patch(f"{RISKS}/{risk_id}", json={"risk_owner_id": people["risk_owner"].id}, headers=h["rm"])
    client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    second = client.post(f"{RISKS}/{risk_id}/assessments", json={
        "likelihood": 4, "impact": 4, "residual_likelihood": 2, "residual_impact": 3, "rationale": "Brak kopii offline",
    }, headers=h["rm"])
    body = second.json()
    assert (body["score"], body["level"], body["residual_score"], body["residual_level"]) == (16, "high", 6, "medium")

    history = client.get(f"{RISKS}/{risk_id}/assessments", headers=h["asset_owner"]).json()
    assert [(e["likelihood"], e["impact"]) for e in history] == [(4, 4), (2, 3)]   # najnowsza pierwsza
    assert history[0]["assessed_by_name"] == people["rm"].full_name and history[0]["rationale"] == "Brak kopii offline"


@pytest.mark.parametrize("payload", [
    {"likelihood": 6, "impact": 3},
    {"likelihood": 0, "impact": 3},
    {"likelihood": 3},
    {"likelihood": 3, "impact": 3, "residual_likelihood": 2},   # szczątkowa tylko parą
])
def test_invalid_assessment(client, h, asset, threats, payload):
    risk_id = _report(client, h["rm"], asset, threats[0]).json()["id"]
    assert client.post(f"{RISKS}/{risk_id}/assessments", json=payload, headers=h["rm"]).status_code == 422


def test_assessment_blocked_on_archived_asset(client, db, h, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    asset.archived_at = datetime.now(timezone.utc)
    db.commit()
    assert client.get(f"{RISKS}/{risk_id}", headers=h["rm"]).json()["can"]["assess"] is False
    r = client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 1, "impact": 1}, headers=h["rm"])
    assert r.status_code == 409


# ───────────────────────────── Właściciel ryzyka i strategia ─────────────────────────────
@pytest.mark.parametrize("who, status", [
    ("risk_owner", 200),
    ("board", 200),
    ("rm", 422),        # RM nie może być właścicielem ryzyka (rozdział ról)
    ("auditor", 422),
    ("admin", 422),
])
def test_assign_risk_owner(client, h, people, asset, threats, who, status):
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    r = client.patch(f"{RISKS}/{risk_id}", json={"risk_owner_id": people[who].id}, headers=h["rm"])
    assert r.status_code == status, r.text


def test_inactive_user_cannot_become_risk_owner(client, db, h, people, asset, threats):
    people["risk_owner"].is_active = False
    db.commit()
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    assert client.patch(f"{RISKS}/{risk_id}", json={"risk_owner_id": people["risk_owner"].id},
                        headers=h["rm"]).status_code == 422


@pytest.mark.parametrize("treatment, status", [("mitigate", "treating"), ("accept", "assessed"), ("avoid", "treating")])
def test_risk_owner_chooses_treatment(client, db, h, people, asset, threats, treatment, status):
    risk_id = _assessed(client, h, asset, threats[0], risk_owner_id=people["risk_owner"].id)["id"]
    _plan(db, risk_id, "assigned")   # ryzyko 20 jest ponad apetytem: redukcja wymaga planu
    client.patch(f"{RISKS}/{risk_id}", json={"proposed_treatment": "mitigate"}, headers=h["rm"])

    seen = client.get(f"{RISKS}/{risk_id}", headers=h["risk_owner"]).json()
    assert seen["my_relation"] == ["risk_owner"] and seen["can"]["choose_treatment"] is True
    assert seen["proposed_treatment"] == "mitigate"

    r = client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": treatment}, headers=h["risk_owner"])
    assert r.status_code == 200, r.text
    assert (r.json()["treatment"], r.json()["status"]) == (treatment, status)


def test_treatment_requires_assessment(client, h, people, asset, threats):
    risk_id = _report(client, h["rm"], asset, threats[0], risk_owner_id=people["risk_owner"].id).json()["id"]
    assert client.get(f"{RISKS}/{risk_id}", headers=h["risk_owner"]).json()["can"]["choose_treatment"] is False
    r = client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    assert r.status_code == 409


def test_rm_and_asset_owner_cannot_choose_treatment(client, h, people, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0], risk_owner_id=people["risk_owner"].id)["id"]
    for who in ("rm", "asset_owner"):
        r = client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "accept"}, headers=h[who])
        assert r.status_code == 403, who


# ───────────────────────────── Widoczność i filtry ─────────────────────────────
def test_employee_sees_only_own_risks(client, db, h, people, asset, threats):
    other_asset = Asset(name="Laptop", asset_type=AssetType.HARDWARE, confidentiality=1, integrity=1,
                        availability=1, owner_id=people["stranger"].id)
    db.add(other_asset)
    db.commit()
    on_my_asset = _assessed(client, h, asset, threats[0])["id"]
    owned = _assessed(client, h, other_asset, threats[1], risk_owner_id=people["risk_owner"].id)["id"]
    foreign = _assessed(client, h, other_asset, threats[2])["id"]

    ids = lambda who: [r["id"] for r in client.get(RISKS, headers=h[who]).json()]  # noqa: E731
    assert ids("asset_owner") == [on_my_asset]
    assert ids("risk_owner") == [owned]
    assert ids("rm") == ids("board") == ids("auditor") == [on_my_asset, owned, foreign]
    assert client.get(f"{RISKS}/{foreign}", headers=h["asset_owner"]).status_code == 404
    assert client.get(f"{RISKS}/{foreign}/assessments", headers=h["asset_owner"]).status_code == 404
    assert client.get(RISKS, headers=h["admin"]).status_code == 403


def test_filters(client, h, asset, threats):
    low = _assessed(client, h, asset, threats[0], likelihood=1, impact=2)["id"]
    high = _assessed(client, h, asset, threats[1], likelihood=3, impact=5)["id"]
    reported = _report(client, h["rm"], asset, threats[2]).json()["id"]

    get = lambda **params: [r["id"] for r in client.get(RISKS, params=params, headers=h["rm"]).json()]  # noqa: E731
    assert get(level="low") == [low]
    assert get(level="high") == [high]
    assert get(status="identified") == [reported]
    assert get(threat_id=threats[1].id) == [high]
    assert get(asset_id=asset.id) == [reported, high, low]   # domyślnie -score: najpierw nieocenione
    assert client.get(RISKS, params={"level": "extreme"}, headers=h["rm"]).status_code == 422


def test_asset_exposes_suggested_impact(client, h, asset):
    assert client.get(f"/api/v1/assets/{asset.id}", headers=h["rm"]).json()["suggested_impact"] == 5


def test_risk_owner_blocks_deactivation(client, h, people, asset, threats):
    """Odpowiedzialność za ryzyko trzeba przepisać przed dezaktywacją konta (409 z listą)."""
    _assessed(client, h, asset, threats[0], risk_owner_id=people["risk_owner"].id)
    r = client.patch(f"/api/v1/users/{people['risk_owner'].id}", json={"is_active": False}, headers=h["admin"])
    assert r.status_code == 409


# ───────────────────────────── Cykl życia i zamknięcie ─────────────────────────────
def _plan(db, risk_id, status):
    from app.risks.models import MitigationPlan, PlanStatus
    db.add(MitigationPlan(risk_id=risk_id, title="Kopie offline", status=PlanStatus(status)))
    db.commit()


def _reduced(client, db, h, people, asset, threats, residual=(1, 2), plan="verified"):
    """Ryzyko w postępowaniu, z właścicielem, oceną szczątkową i zadaniem w podanym stanie."""
    risk_id = _assessed(client, h, asset, threats[0], risk_owner_id=people["risk_owner"].id)["id"]
    if plan:
        _plan(db, risk_id, plan)   # przed wyborem strategii: ryzyko ponad apetytem wymaga planu
    client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    if residual:
        client.post(f"{RISKS}/{risk_id}/assessments", json={
            "likelihood": 4, "impact": 5, "residual_likelihood": residual[0], "residual_impact": residual[1],
        }, headers=h["rm"])
    return risk_id


CLOSE_REDUCED = {"reason": "reduced", "justification": "Kopie offline wdrożone i przetestowane"}
CLOSE_GONE = {"reason": "no_longer_exists", "justification": "System wycofany z użytku 31.10"}


def test_risk_owner_closes_reduced_risk(client, db, h, people, asset, threats):
    risk_id = _reduced(client, db, h, people, asset, threats)
    seen = client.get(f"{RISKS}/{risk_id}", headers=h["risk_owner"]).json()
    assert seen["can"]["close_reduced"] is True and seen["close_blockers"]["reduced"] == []

    r = client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_REDUCED, headers=h["risk_owner"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "closed" and body["close_reason"] == "reduced"
    assert body["closed_by_name"] == people["risk_owner"].full_name and body["closed_at"]
    # Zamknięte jest tylko do odczytu.
    assert all(v is False for v in body["can"].values())
    assert client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 1, "impact": 1},
                       headers=h["rm"]).status_code == 409
    assert client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_GONE, headers=h["rm"]).status_code == 409


def test_rm_cannot_close_as_reduced(client, db, h, people, asset, threats):
    risk_id = _reduced(client, db, h, people, asset, threats)
    assert client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_REDUCED, headers=h["rm"]).status_code == 403


@pytest.mark.parametrize("kwargs, fragment", [
    ({"residual": None}, "Brak oceny szczątkowej"),
    ({"residual": (4, 3)}, "ponad apetytem"),        # 12 > apetyt 9
    ({"plan": None}, "Brak zweryfikowanych zadań"),
    ({"plan": "submitted"}, "Brak zweryfikowanych zadań"),
])
def test_reduced_closure_requirements(client, db, h, people, asset, threats, kwargs, fragment):
    risk_id = _reduced(client, db, h, people, asset, threats, **kwargs)
    seen = client.get(f"{RISKS}/{risk_id}", headers=h["risk_owner"]).json()
    assert seen["can"]["close_reduced"] is False and fragment in " ".join(seen["close_blockers"]["reduced"])
    r = client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_REDUCED, headers=h["risk_owner"])
    assert r.status_code == 409 and fragment in r.json()["detail"]


def test_rm_closes_risk_that_no_longer_exists(client, db, h, people, asset, threats):
    risk_id = _report(client, h["asset_owner"], asset, threats[0]).json()["id"]   # nawet bez oceny
    for who in ("asset_owner", "board", "risk_owner"):
        assert client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_GONE, headers=h[who]).status_code in (403, 404), who
    r = client.post(f"{RISKS}/{risk_id}/close", json={**CLOSE_GONE, "evidence": "https://intranet/decyzja-12"},
                    headers=h["rm"])
    assert r.status_code == 200 and r.json()["close_evidence"] == "https://intranet/decyzja-12"


def test_open_tasks_block_closure(client, db, h, people, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    _plan(db, risk_id, "in_progress")
    r = client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_GONE, headers=h["rm"])
    assert r.status_code == 409 and "niezakończone zadania" in r.json()["detail"]


def test_close_requires_justification(client, h, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    r = client.post(f"{RISKS}/{risk_id}/close", json={"reason": "no_longer_exists", "justification": "bo"},
                    headers=h["rm"])
    assert r.status_code == 422


def test_closing_risk_on_archived_asset(client, db, h, asset, threats):
    """Zarchiwizowane aktywo to typowy powód zamknięcia „przestało istnieć” – nie blokuje go."""
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    asset.archived_at = datetime.now(timezone.utc)
    db.commit()
    assert client.post(f"{RISKS}/{risk_id}/close", json=CLOSE_GONE, headers=h["rm"]).status_code == 200


def test_closed_risks_filter(client, h, asset, threats):
    open_id = _assessed(client, h, asset, threats[0])["id"]
    closed_id = _assessed(client, h, asset, threats[1])["id"]
    client.post(f"{RISKS}/{closed_id}/close", json=CLOSE_GONE, headers=h["rm"])
    ids = lambda s: [r["id"] for r in client.get(RISKS, params={"status": s}, headers=h["rm"]).json()]  # noqa: E731
    assert ids("closed") == [closed_id] and ids("assessed") == [open_id]


def test_response_after_owner_change_shows_new_owner(client, h, people, asset, threats):
    """Odpowiedź PATCH zawiera nazwisko nowego właściciela, a nie wartość z poprzedniego odczytu."""
    risk_id = _assessed(client, h, asset, threats[0], risk_owner_id=people["risk_owner"].id)["id"]
    r = client.patch(f"{RISKS}/{risk_id}", json={"risk_owner_id": people["board"].id}, headers=h["rm"])
    assert r.json()["risk_owner_name"] == people["board"].full_name


# ───────────────────────────── Ocena szczątkowa ─────────────────────────────
def test_residual_needs_a_chosen_treatment(client, h, people, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0], likelihood=2, impact=3, risk_owner_id=people["risk_owner"].id)["id"]
    residual = {"likelihood": 2, "impact": 3, "residual_likelihood": 1, "residual_impact": 2}
    r = client.post(f"{RISKS}/{risk_id}/assessments", json=residual, headers=h["rm"])
    assert r.status_code == 409 and "po wyborze strategii" in r.json()["detail"]
    client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    assert client.post(f"{RISKS}/{risk_id}/assessments", json=residual, headers=h["rm"]).status_code == 201


def test_residual_on_registration_is_rejected(client, h, asset, threats):
    """Przy rejestracji strategii jeszcze nie ma, więc i oceny szczątkowej."""
    r = client.post(RISKS, json={"asset_id": asset.id, "threat_id": threats[0].id, "assessment": {
        "likelihood": 3, "impact": 3, "residual_likelihood": 1, "residual_impact": 1}}, headers=h["rm"])
    assert r.status_code == 409


@pytest.mark.parametrize("residual", [(3, 4), (2, 5), (4, 1)])
def test_residual_cannot_exceed_inherent(client, h, people, asset, threats, residual):
    risk_id = _assessed(client, h, asset, threats[0], likelihood=3, impact=3, risk_owner_id=people["risk_owner"].id)["id"]
    client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    r = client.post(f"{RISKS}/{risk_id}/assessments", json={
        "likelihood": 3, "impact": 3, "residual_likelihood": residual[0], "residual_impact": residual[1],
    }, headers=h["rm"])
    assert r.status_code == 422 and "nie może przekraczać" in r.text


# ───────────────────────────── Lista: filtry, sortowanie, strony ─────────────────────────────
def test_list_filters_sort_and_pages(client, h, people, asset, threats):
    low = _assessed(client, h, asset, threats[0], likelihood=1, impact=2)["id"]          # TH-1 Ransomware
    high = _assessed(client, h, asset, threats[1], likelihood=3, impact=5,              # TH-2 Phishing
                     risk_owner_id=people["risk_owner"].id)["id"]
    reported = _report(client, h["rm"], asset, threats[2]).json()["id"]                 # TH-3 Wyciek danych

    def get(headers=h["rm"], **params):
        r = client.get(RISKS, params=params, headers=headers)
        assert r.status_code == 200, r.text
        return [x["id"] for x in r.json()], int(r.headers["x-total-count"])

    assert get(assessed=False) == ([reported], 1)
    assert get(assessed=True, sort="score") == ([low, high], 2)
    assert get(q="phish") == ([high], 1)
    assert get(q="th-3") == ([reported], 1)
    assert get(likelihood=3, impact=5) == ([high], 1)
    assert get(likelihood=3, impact=5, residual=True) == ([], 0)
    assert get(sort="-score", skip=1, limit=1) == ([high], 3)
    assert get(sort="risk_owner")[0][0] == high                        # bez właściciela na końcu
    assert get(sort="asset")[0] == [high, low, reported]               # to samo aktywo → po nazwie zagrożenia
    assert get(h["risk_owner"], mine=True) == ([high], 1)
    assert client.get(RISKS, params={"likelihood": 3}, headers=h["rm"]).status_code == 422
    assert client.get(RISKS, params={"sort": "level"}, headers=h["rm"]).status_code == 422


def test_matrix_cell_skips_closed_risks(client, h, asset, threats):
    risk = _assessed(client, h, asset, threats[0], likelihood=2, impact=2)
    r = client.post(f"{RISKS}/{risk['id']}/close", json={
        "reason": "no_longer_exists", "justification": "Aktywo wycofane z użytku w całej firmie",
    }, headers=h["rm"])
    assert r.status_code == 200, r.text
    assert client.get(RISKS, params={"likelihood": 2, "impact": 2}, headers=h["rm"]).json() == []
    assert [x["id"] for x in client.get(RISKS, params={"status": "closed"}, headers=h["rm"]).json()] == [risk["id"]]


def test_total_counts_only_visible_risks(client, h, asset, threats):
    """Pracownik bez odpowiedzialności nie widzi ryzyk – liczba wyników ich nie zdradza."""
    _assessed(client, h, asset, threats[0])
    r = client.get(RISKS, headers=h["stranger"])
    assert r.json() == [] and r.headers["x-total-count"] == "0"


# ───────────────────────────── Przegląd okresowy ─────────────────────────────
@pytest.mark.parametrize(("likelihood", "impact", "months"), [(4, 5, 3), (3, 4, 6), (2, 4, 12), (1, 1, 12)])
def test_assessment_sets_review_date_by_level(client, h, asset, threats, likelihood, impact, months):
    body = _assessed(client, h, asset, threats[0], likelihood=likelihood, impact=impact)
    assert body["next_review_on"] == scoring.add_months(date.today(), months).isoformat()
    assert body["review_due"] is False


def test_review_date_follows_residual_level(client, h, people, asset, threats):
    # Strategię wybiera się dla ryzyka w apetycie; potem nowa ocena: nieodłączne wysokie, szczątkowe niskie.
    risk_id = _assessed(client, h, asset, threats[0], likelihood=2, impact=3)["id"]
    client.patch(f"{RISKS}/{risk_id}", json={"risk_owner_id": people["risk_owner"].id}, headers=h["rm"])
    client.post(f"{RISKS}/{risk_id}/treatment", json={"treatment": "mitigate"}, headers=h["risk_owner"])
    r = client.post(f"{RISKS}/{risk_id}/assessments", json={
        "likelihood": 4, "impact": 4, "residual_likelihood": 1, "residual_impact": 2}, headers=h["rm"])
    assert r.status_code == 201, r.text
    # Wysokie nieodłączne dałoby 6 miesięcy; liczy się poziom, który zostaje (szczątkowe niskie): 12.
    assert r.json()["next_review_on"] == scoring.add_months(date.today(), 12).isoformat()


def test_rm_sets_own_review_date(client, h, asset, threats):
    risk_id = _report(client, h["rm"], asset, threats[0]).json()["id"]
    own = (date.today() + timedelta(days=30)).isoformat()
    r = client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 4, "impact": 5, "next_review_on": own},
                    headers=h["rm"])
    assert r.status_code == 201 and r.json()["next_review_on"] == own
    history = client.get(f"{RISKS}/{risk_id}/assessments", headers=h["rm"]).json()
    assert history[0]["next_review_on"] == own


@pytest.mark.parametrize("days", [0, -1])
def test_review_date_must_be_in_future(client, h, asset, threats, days):
    risk_id = _report(client, h["rm"], asset, threats[0]).json()["id"]
    past = (date.today() + timedelta(days=days)).isoformat()
    r = client.post(f"{RISKS}/{risk_id}/assessments", json={"likelihood": 2, "impact": 2, "next_review_on": past},
                    headers=h["rm"])
    assert r.status_code == 422


def test_unassessed_risk_has_no_review(client, h, asset, threats):
    body = _report(client, h["asset_owner"], asset, threats[0]).json()
    assert body["next_review_on"] is None and body["review_due"] is False


def test_review_due_list_and_new_assessment_clears_it(client, db, h, asset, threats):
    due_id = _assessed(client, h, asset, threats[0])["id"]
    later_id = _assessed(client, h, asset, threats[1])["id"]
    db.get(Risk, due_id).next_review_on = date.today() - timedelta(days=1)
    db.commit()

    due = client.get(RISKS, params={"review_due": True}, headers=h["rm"]).json()
    assert [r["id"] for r in due] == [due_id] and due[0]["review_due"] is True
    assert [r["id"] for r in client.get(RISKS, params={"review_due": False}, headers=h["rm"]).json()] == [later_id]
    # Najbliższy termin na początku.
    assert [r["id"] for r in client.get(RISKS, params={"sort": "next_review"}, headers=h["rm"]).json()][0] == due_id

    client.post(f"{RISKS}/{due_id}/assessments", json={"likelihood": 3, "impact": 3}, headers=h["rm"])
    assert client.get(RISKS, params={"review_due": True}, headers=h["rm"]).json() == []


def test_closed_risk_is_not_due_for_review(client, db, h, asset, threats):
    risk_id = _assessed(client, h, asset, threats[0])["id"]
    db.get(Risk, risk_id).next_review_on = date.today() - timedelta(days=10)
    db.commit()
    r = client.post(f"{RISKS}/{risk_id}/close", json={"reason": "no_longer_exists",
                                                       "justification": "System wycofany z użycia"}, headers=h["rm"])
    assert r.status_code == 200, r.text
    assert r.json()["review_due"] is False
