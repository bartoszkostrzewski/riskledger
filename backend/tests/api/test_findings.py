"""Ustalenia audytowe: cykl, niezależność zamknięcia, widoczność, zastępstwo i konflikt interesów."""
from datetime import date, timedelta

import pytest

from app.models import Role
from tests.conftest import headers_for

FINDINGS = "/api/v1/findings"
FINDING = {"title": "Brak przeglądu uprawnień", "description": "Uprawnienia do CRM nie były przeglądane od roku",
           "classification": "minor_nonconformity", "annex_a_control": "a.5.18"}


@pytest.fixture
def people(make_user):
    return {
        "auditor": make_user(Role.AUDITOR), "auditor2": make_user(Role.AUDITOR), "rm": make_user(Role.RISK_MANAGER),
        "owner": make_user(Role.EMPLOYEE), "deputy": make_user(Role.EMPLOYEE), "other": make_user(Role.EMPLOYEE),
        "board": make_user(Role.BOARD), "admin": make_user(Role.ADMIN),
    }


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


def _create(client, h, **extra):
    r = client.post(FINDINGS, json={**FINDING, **extra}, headers=h["auditor"])
    assert r.status_code == 201, r.text
    return r.json()


def _plan(client, h, people, finding_id, owner="owner"):
    return client.post(f"{FINDINGS}/{finding_id}/action", json={
        "corrective_action": "Kwartalny przegląd uprawnień w CRM", "action_owner_id": people[owner].id,
        "action_due_date": (date.today() + timedelta(days=30)).isoformat(),
    }, headers=h["rm"])


def test_full_cycle_with_rejection(client, h, people):
    f = _create(client, h)
    assert f["status"] == "open" and f["requires_action"] is True
    assert f["annex_a_control"] == "A.5.18" and f["annex_a_title"] == "Access rights"
    # Niezgodności nie zamyka się bez działania korygującego.
    assert client.post(f"{FINDINGS}/{f['id']}/close", json={}, headers=h["auditor2"]).status_code == 409

    planned = _plan(client, h, people, f["id"]).json()
    assert planned["status"] == "action_planned" and planned["action_owner_name"] == people["owner"].full_name
    done = client.post(f"{FINDINGS}/{f['id']}/done", json={"response": "Przegląd wykonany, protokół w SharePoint"},
                       headers=h["owner"]).json()
    assert done["status"] == "action_done"

    rejected = client.post(f"{FINDINGS}/{f['id']}/reject", json={"note": "Brak protokołu"}, headers=h["auditor2"]).json()
    assert rejected["status"] == "action_planned" and rejected["review_note"] == "Brak protokołu"
    client.post(f"{FINDINGS}/{f['id']}/done", json={"response": "Protokół dołączony"}, headers=h["owner"])
    closed = client.post(f"{FINDINGS}/{f['id']}/close", json={"note": "Potwierdzone"}, headers=h["auditor2"]).json()
    assert closed["status"] == "closed" and closed["closed_by_name"] == people["auditor2"].full_name
    assert all(v is False for v in closed["can"].values())


def test_reporter_never_closes_own_finding(client, db, h, people):
    """Bez wyjątku – także gdy jest jedynym audytorem."""
    people["auditor2"].is_active = False
    db.commit()
    f = _create(client, h, classification="observation")
    seen = client.get(f"{FINDINGS}/{f['id']}", headers=h["auditor"]).json()
    assert seen["can"]["close"] is False and seen["my_relation"] == ["reporter"]
    r = client.post(f"{FINDINGS}/{f['id']}/close", json={}, headers=h["auditor"])
    assert r.status_code == 403 and "bez wyjątku" in r.json()["detail"]


def test_observation_closes_without_action(client, h):
    f = _create(client, h, classification="good_practice")
    assert f["requires_action"] is False
    assert client.post(f"{FINDINGS}/{f['id']}/close", json={}, headers=h["auditor2"]).json()["status"] == "closed"


@pytest.mark.parametrize("who, status", [("board", 422), ("auditor2", 422), ("admin", 422), ("rm", 200)])
def test_action_owner_must_be_eligible(client, h, people, who, status):
    f = _create(client, h)
    assert _plan(client, h, people, f["id"], owner=who).status_code == status


def test_roles(client, h, people):
    for who in ("rm", "owner", "board", "admin"):
        assert client.post(FINDINGS, json=FINDING, headers=h[who]).status_code == 403, who
    f = _create(client, h)
    for who in ("auditor", "owner", "board"):
        r = client.post(f"{FINDINGS}/{f['id']}/action", json={
            "corrective_action": "Przegląd uprawnień", "action_owner_id": people["owner"].id,
        }, headers=h[who])
        assert r.status_code in (403, 404), who


def test_visibility(client, h, people):
    f = _create(client, h)
    _plan(client, h, people, f["id"])
    assert [x["id"] for x in client.get(FINDINGS, headers=h["owner"]).json()] == [f["id"]]
    assert client.get(FINDINGS, headers=h["other"]).json() == []
    assert client.get(f"{FINDINGS}/{f['id']}", headers=h["other"]).status_code == 404
    assert client.post(f"{FINDINGS}/{f['id']}/done", json={"response": "Zrobione"}, headers=h["other"]).status_code == 404
    for who in ("rm", "board", "auditor2"):
        assert len(client.get(FINDINGS, headers=h[who]).json()) == 1, who
    assert client.get(FINDINGS, headers=h["admin"]).status_code == 403


def test_deputy_reports_on_behalf(client, h, people):
    f = _create(client, h)
    _plan(client, h, people, f["id"])
    client.post("/api/v1/delegations", json={
        "delegate_id": people["deputy"].id, "covers_tasks": True, "starts_on": date.today().isoformat(),
        "ends_on": (date.today() + timedelta(days=7)).isoformat(), "reason": "Urlop",
    }, headers=h["owner"])
    r = client.post(f"{FINDINGS}/{f['id']}/done", json={"response": "Przegląd wykonany"}, headers=h["deputy"])
    assert r.status_code == 200 and r.json()["response_on_behalf_of_name"] == people["owner"].full_name


def test_conflict_of_interest_is_shown(client, db, h, people):
    """Audytor był wcześniej (jako pracownik) właścicielem aktywa – ustalenie o nim pokazuje konflikt."""
    former_owner = people["other"]
    asset = client.post("/api/v1/assets", json={
        "name": "CRM", "asset_type": "software", "confidentiality": 2, "integrity": 2, "availability": 2,
    }, headers=h["other"]).json()
    client.patch(f"/api/v1/assets/{asset['id']}", json={"owner_id": people["owner"].id}, headers=h["rm"])
    former_owner.role = Role.AUDITOR
    db.commit()

    f = _create(client, h, asset_id=asset["id"])
    assert f["conflict_of_interest"] is None   # zgłaszający audytor nie był właścicielem
    seen = client.get(f"{FINDINGS}/{f['id']}", headers=headers_for(former_owner)).json()
    assert "byłeś właścicielem powiązanego aktywa" in seen["conflict_of_interest"]


@pytest.mark.parametrize("extra, status", [
    ({"annex_a_control": "A.12.1"}, 422), ({"asset_id": 9999}, 404), ({"risk_id": 9999}, 404),
    ({"description": "krótko"}, 422), ({"classification": "critical"}, 422),
])
def test_validation(client, h, extra, status):
    assert client.post(FINDINGS, json={**FINDING, **extra}, headers=h["auditor"]).status_code == status
