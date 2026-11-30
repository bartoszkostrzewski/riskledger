"""Analiza FAIR przez API: zapis z ziarnem, odtwarzalność, uprawnienia i łączna ekspozycja w panelu."""
import pytest
from sqlalchemy import select

from app.audit.models import AuditAction, AuditLog
from app.models import Role
from app.risks.fair import Estimate, simulate
from tests.conftest import headers_for

RISKS = "/api/v1/risks"
PAYLOAD = {"frequency_min": 0.5, "frequency_most_likely": 2, "frequency_max": 6,
           "loss_min": 10_000, "loss_most_likely": 50_000, "loss_max": 400_000,
           "rationale": "Trzy incydenty ransomware w branży w ostatnim roku; koszt odtworzenia z faktur"}


@pytest.fixture
def people(make_user):
    return {"rm": make_user(Role.RISK_MANAGER), "owner": make_user(Role.EMPLOYEE), "other": make_user(Role.EMPLOYEE),
            "board": make_user(Role.BOARD), "auditor": make_user(Role.AUDITOR)}


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


def new_risk(client, h, people, name="Baza klientów", threat="Ransomware"):
    asset = client.post("/api/v1/assets", json={"name": name, "asset_type": "information", "confidentiality": 3,
                                                "integrity": 2, "availability": 2}, headers=h["rm"]).json()
    threat_id = client.post("/api/v1/threats", json={"name": threat, "source": "human_deliberate"}, headers=h["rm"]).json()["id"]
    r = client.post(RISKS, json={"asset_id": asset["id"], "threat_id": threat_id, "risk_owner_id": people["owner"].id,
                                 "assessment": {"likelihood": 4, "impact": 5}}, headers=h["rm"])
    assert r.status_code == 201, r.text
    return r.json()


def test_run_is_stored_reproducible_and_logged(client, db, h, people):
    risk = new_risk(client, h, people)
    assert risk["can"]["run_fair"] is True
    r = client.post(f"{RISKS}/{risk['id']}/fair", json=PAYLOAD, headers=h["rm"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["iterations"] == 10_000 and body["created_by_name"] == people["rm"].full_name
    assert 200_000 < body["ale"] < 300_000          # ≈ 2,42 zdarzenia × 101 667 zł
    assert body["p10"] <= body["p50"] <= body["p90"] <= body["p95"]
    assert body["lec"][0] == {"loss": 0.0, "probability": body["probability_of_loss"]}

    # To samo ziarno daje ten sam wynik – każdy może go odtworzyć.
    again = simulate(Estimate(0.5, 2, 6), Estimate(10_000, 50_000, 400_000), iterations=10_000, seed=body["seed"])
    assert again.ale == pytest.approx(body["ale"]) and again.p95 == pytest.approx(body["p95"])

    entry = db.scalar(select(AuditLog).where(AuditLog.entity_type == "fair_assessments"))
    assert entry.action == AuditAction.CREATE and entry.actor_id == people["rm"].id


def test_history_newest_first_and_who_can_read(client, h, people):
    risk = new_risk(client, h, people)
    client.post(f"{RISKS}/{risk['id']}/fair", json=PAYLOAD, headers=h["rm"])
    client.post(f"{RISKS}/{risk['id']}/fair", json={**PAYLOAD, "loss_max": 900_000}, headers=h["rm"])
    history = client.get(f"{RISKS}/{risk['id']}/fair", headers=h["owner"]).json()   # właściciel ryzyka czyta
    assert [e["loss_max"] for e in history] == [900_000, 400_000]
    assert client.get(f"{RISKS}/{risk['id']}/fair", headers=h["other"]).status_code == 404   # nie widzi ryzyka
    assert client.post(f"{RISKS}/{risk['id']}/fair", json=PAYLOAD, headers=h["owner"]).status_code == 403
    assert client.post(f"{RISKS}/{risk['id']}/fair", json=PAYLOAD, headers=h["board"]).status_code == 403


@pytest.mark.parametrize("change", [
    {"frequency_min": 3},                                   # min > najbardziej prawdopodobna
    {"loss_max": 20_000},                                   # max < najbardziej prawdopodobna
    {"frequency_min": 0, "frequency_most_likely": 0, "frequency_max": 0},
    {"loss_min": -1},
    {"rationale": "brak"},
])
def test_validation(client, h, people, change):
    risk = new_risk(client, h, people)
    assert client.post(f"{RISKS}/{risk['id']}/fair", json={**PAYLOAD, **change}, headers=h["rm"]).status_code == 422


def test_closed_risk_cannot_be_analysed(client, h, people):
    risk = new_risk(client, h, people)
    client.post(f"{RISKS}/{risk['id']}/close", json={"reason": "no_longer_exists",
                                                     "justification": "System wycofany z użytku w całej firmie"},
                headers=h["rm"])
    assert client.post(f"{RISKS}/{risk['id']}/fair", json=PAYLOAD, headers=h["rm"]).status_code == 409


def test_dashboard_sums_latest_ale_of_open_risks(client, h, people):
    small = new_risk(client, h, people, "Strona WWW", "Deface")
    big = new_risk(client, h, people, "Baza klientów", "Ransomware")
    new_risk(client, h, people, "Laptop", "Kradzież")                         # bez analizy FAIR
    client.post(f"{RISKS}/{small['id']}/fair", json={**PAYLOAD, "loss_max": 60_000}, headers=h["rm"])
    first = client.post(f"{RISKS}/{big['id']}/fair", json=PAYLOAD, headers=h["rm"]).json()
    latest = client.post(f"{RISKS}/{big['id']}/fair", json={**PAYLOAD, "loss_max": 2_000_000}, headers=h["rm"]).json()

    summary = client.get("/api/v1/dashboard/fair", headers=h["board"]).json()
    small_ale = client.get(f"{RISKS}/{small['id']}/fair", headers=h["board"]).json()[0]["ale"]
    assert summary["open_risks"] == 3 and summary["risks_with_fair"] == 2
    assert summary["total_ale"] == pytest.approx(small_ale + latest["ale"])     # tylko najnowsza analiza
    assert latest["ale"] != first["ale"]
    assert [item["risk_id"] for item in summary["top"]] == [big["id"], small["id"]]
    # Pracownik bez odpowiedzialności nie widzi tych ryzyk – i nie widzi ich ekspozycji.
    assert client.get("/api/v1/dashboard/fair", headers=h["other"]).json()["total_ale"] == 0
