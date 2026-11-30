"""Macierz ryzyka i podsumowania paneli: liczby z API, z uwzględnieniem widoczności pytającego."""
from datetime import date, timedelta

import pytest

from app.assets.models import Asset, AssetType
from app.models import Role
from app.risks.models import MitigationPlan, PlanStatus, Risk, RiskStatus, TreatmentStrategy
from app.threats.models import Threat, ThreatSource
from tests.conftest import headers_for


@pytest.fixture
def people(make_user):
    return {"rm": make_user(Role.RISK_MANAGER), "owner": make_user(Role.EMPLOYEE),
            "other": make_user(Role.EMPLOYEE), "board": make_user(Role.BOARD), "admin": make_user(Role.ADMIN)}


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def risks(db, people):
    """Cztery otwarte ryzyka (jedno na aktywie właściciela) i jedno zamknięte, które nie liczy się do paneli."""
    owner_asset = Asset(name="CRM", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2,
                        owner_id=people["owner"].id)
    other_asset = Asset(name="ERP", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2,
                        owner_id=people["other"].id)
    threats = [Threat(name=f"T{i}", source=ThreatSource.TECHNICAL) for i in range(5)]
    db.add_all([owner_asset, other_asset, *threats])
    db.flush()
    items = [
        Risk(asset_id=owner_asset.id, threat_id=threats[0].id, likelihood=4, impact=5, residual_likelihood=2,
             residual_impact=2, status=RiskStatus.TREATING, treatment=TreatmentStrategy.MITIGATE,
             risk_owner_id=people["owner"].id),
        Risk(asset_id=other_asset.id, threat_id=threats[1].id, likelihood=4, impact=5, status=RiskStatus.ASSESSED),
        Risk(asset_id=other_asset.id, threat_id=threats[2].id, likelihood=1, impact=2, status=RiskStatus.ASSESSED,
             risk_owner_id=people["other"].id),
        Risk(asset_id=other_asset.id, threat_id=threats[3].id),   # zgłoszone, bez oceny
    ]
    db.add_all(items)
    db.flush()
    db.add_all([
        MitigationPlan(risk_id=items[0].id, title="Kopie", status=PlanStatus.VERIFIED),
        MitigationPlan(risk_id=items[0].id, title="Szkolenie", status=PlanStatus.SUBMITTED,
                       due_date=date.today() - timedelta(days=1)),
    ])
    db.commit()
    return items


def _cells(client, headers, mode="inherent"):
    body = client.get("/api/v1/risks/matrix", params={"mode": mode}, headers=headers).json()
    return body, {(c["likelihood"], c["impact"]): c["count"] for c in body["cells"] if c["count"]}


def test_matrix_for_whole_organisation(client, h, risks):
    body, counts = _cells(client, h["rm"])
    assert len(body["cells"]) == 25 and body["appetite"] == 9 and body["settings_version"] == 1
    assert counts == {(4, 5): 2, (1, 2): 1} and body["not_assessed"] == 1
    cell = next(c for c in body["cells"] if (c["likelihood"], c["impact"]) == (4, 5))
    assert (cell["score"], cell["level"], cell["above_appetite"]) == (20, "critical", True)

    residual, counts = _cells(client, h["board"], "residual")
    assert counts == {(2, 2): 1} and residual["not_assessed"] == 3


def test_matrix_respects_visibility(client, h, risks):
    _, counts = _cells(client, h["owner"])
    assert counts == {(4, 5): 1}        # tylko ryzyko na własnym aktywie
    assert client.get("/api/v1/risks/matrix", headers=h["admin"]).status_code == 403
    assert client.get("/api/v1/risks/matrix", params={"mode": "x"}, headers=h["rm"]).status_code == 422


def test_closed_risks_are_not_counted(client, db, h, risks):
    closed = risks[2]
    closed.status = RiskStatus.CLOSED
    closed.closed_at, closed.closed_by_id = date.today(), closed.risk_owner_id
    closed.close_reason, closed.close_justification = "NO_LONGER_EXISTS", "System wycofany"
    db.commit()
    _, counts = _cells(client, h["rm"])
    assert (1, 2) not in counts


def test_summary(client, h, risks):
    body = client.get("/api/v1/dashboard/summary", headers=h["rm"]).json()
    assert body == {
        "appetite": 9, "settings_version": 1,
        "risks_open": 4, "risks_unassessed": 1, "risks_high_or_critical": 2,
        "risks_above_appetite": 2, "risks_above_appetite_without_treatment": 1,
        "risks_without_owner": 2, "risks_accepted": 0, "risks_review_due": 0,
        "plans_total": 2, "plans_verified": 1, "plans_submitted": 1, "plans_overdue": 1, "plans_progress": 50,
        "acceptances_pending": 0, "acceptances_to_review": 0,
    }


def test_summary_for_employee_counts_only_own(client, h, risks):
    body = client.get("/api/v1/dashboard/summary", headers=h["owner"]).json()
    assert (body["risks_open"], body["plans_total"], body["risks_above_appetite"]) == (1, 2, 1)
    assert client.get("/api/v1/dashboard/summary", headers=h["admin"]).status_code == 403


def test_summary_counts_risks_due_for_review(client, db, h, risks):
    assessed = next(r for r in risks if r.likelihood is not None)
    assessed.next_review_on = date.today()
    db.commit()
    assert client.get("/api/v1/dashboard/summary", headers=h["rm"]).json()["risks_review_due"] == 1
