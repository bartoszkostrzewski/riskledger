"""Deklaracja stosowania: wersja robocza RM, kompletność, decyzja zarządu, kopie wersji, ryzyka i raport PDF."""
import io
from unittest.mock import ANY

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.audit.models import AuditAction, AuditLog
from app.models import Role
from app.soa.models import Implementation, SoaEntry
from tests.conftest import headers_for

SOA = "/api/v1/soa/versions"
REPORT = "/api/v1/reports/soa.pdf"


@pytest.fixture
def people(make_user):
    return {"rm": make_user(Role.RISK_MANAGER), "board": make_user(Role.BOARD), "board2": make_user(Role.BOARD),
            "auditor": make_user(Role.AUDITOR), "emp": make_user(Role.EMPLOYEE), "admin": make_user(Role.ADMIN)}


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


def _draft(client, h):
    r = client.post(SOA, headers=h["rm"])
    assert r.status_code == 201, r.text
    return r.json()


def _complete(db, version_id, justification="Kontrola wymagana przez ocenę ryzyka"):
    """Wszystkie pozycje uzupełnione (szybciej niż 93 wywołania API)."""
    for entry in db.scalars(select(SoaEntry).where(SoaEntry.version_id == version_id)):
        entry.justification = justification
        entry.implementation = Implementation.IMPLEMENTED if entry.applicable else None
    db.commit()


def _entry(version, code):
    return next(e for e in version["entries"] if e["control_code"] == code)


def _approved(client, db, h):
    draft = _draft(client, h)
    _complete(db, draft["id"])
    assert client.post(f"{SOA}/{draft['id']}/submit", json={"change_summary": "Pierwsza wersja deklaracji"},
                       headers=h["rm"]).status_code == 200
    r = client.post(f"{SOA}/{draft['id']}/approve", json={"note": "Zatwierdzone na posiedzeniu"}, headers=h["board"])
    assert r.status_code == 200, r.text
    return r.json()


def test_first_draft_has_all_93_controls(client, h):
    draft = _draft(client, h)
    assert draft["status"] == "draft" and draft["version"] is None and draft["current"] is False
    assert len(draft["entries"]) == 93
    assert [e["control_code"] for e in draft["entries"][:2]] == ["A.5.1", "A.5.2"]
    assert draft["entries"][-1]["control_code"] == "A.8.34"
    assert draft["counts"]["applicable"] == 93 and draft["counts"]["incomplete"] == 93
    assert draft["can"] == {"edit": True, "submit": True, "approve": False, "reject": False}
    # Druga wersja robocza naraz – nie.
    assert client.post(SOA, headers=h["rm"]).status_code == 409


def test_edit_entry(client, db, h):
    draft = _draft(client, h)
    url = f"{SOA}/{draft['id']}/entries/a.8.13"   # numer bez względu na wielkość liter
    r = client.patch(url, json={"implementation": "partially_implemented",
                                "justification": "  Kopie zapasowe wymagane dla baz klientów  "}, headers=h["rm"])
    assert r.status_code == 200, r.text
    entry = _entry(r.json(), "A.8.13")
    assert entry["title"] == "Information backup" and entry["complete"] is True
    assert entry["justification"] == "Kopie zapasowe wymagane dla baz klientów"

    # Wyłączenie kontroli zeruje stan wdrożenia; stan przy wyłączonej – 422 przy polu.
    excluded = client.patch(url, json={"applicable": False}, headers=h["rm"]).json()
    assert _entry(excluded, "A.8.13")["implementation"] is None and excluded["counts"]["excluded"] == 1
    r = client.patch(url, json={"implementation": "implemented"}, headers=h["rm"])
    assert r.status_code == 422 and r.json()["field"] == "implementation"

    assert client.patch(f"{SOA}/{draft['id']}/entries/A.12.1", json={}, headers=h["rm"]).status_code == 404
    log = db.scalars(select(AuditLog).where(AuditLog.entity_type == "soa_entries")).all()
    assert len(log) == 2 and all(e.action == AuditAction.UPDATE for e in log)


def test_submit_requires_complete_entries(client, db, h):
    draft = _draft(client, h)
    client.patch(f"{SOA}/{draft['id']}/entries/A.5.1", json={"implementation": "implemented",
                                                               "justification": "Polityka bezpieczeństwa"}, headers=h["rm"])
    r = client.post(f"{SOA}/{draft['id']}/submit", json={"change_summary": "Pierwsza wersja"}, headers=h["rm"])
    assert r.status_code == 409
    assert len(r.json()["incomplete"]) == 92 and "A.5.1" not in r.json()["incomplete"]


def test_full_cycle_and_next_version_copies_previous(client, db, h, people):
    approved = _approved(client, db, h)
    assert approved["status"] == "approved" and approved["version"] == 1 and approved["current"] is True
    assert approved["decided_by_name"] == people["board"].full_name
    assert all(v is False for v in approved["can"].values())
    # Zatwierdzonej wersji się nie edytuje.
    assert client.patch(f"{SOA}/{approved['id']}/entries/A.5.1", json={"applicable": False},
                        headers=h["rm"]).status_code == 409

    second = _draft(client, h)
    assert second["counts"]["incomplete"] == 0   # kopia zatwierdzonej
    assert _entry(second, "A.5.1")["justification"] == "Kontrola wymagana przez ocenę ryzyka"
    versions = client.get(SOA, headers=h["auditor"]).json()
    assert [(v["status"], v["current"]) for v in versions] == [("draft", False), ("approved", True)]


def test_rejection_keeps_the_work(client, db, h):
    draft = _draft(client, h)
    _complete(db, draft["id"], "Pierwsze podejście")
    client.post(f"{SOA}/{draft['id']}/submit", json={"change_summary": "Pierwsza wersja"}, headers=h["rm"])
    assert client.post(f"{SOA}/{draft['id']}/reject", json={}, headers=h["board"]).status_code == 422   # bez uzasadnienia
    rejected = client.post(f"{SOA}/{draft['id']}/reject", json={"note": "Uzasadnić wyłączenia A.7"},
                           headers=h["board"]).json()
    assert rejected["status"] == "rejected" and rejected["decision_note"] == "Uzasadnić wyłączenia A.7"
    again = _draft(client, h)
    assert _entry(again, "A.7.1")["justification"] == "Pierwsze podejście"


def test_author_cannot_approve_after_role_change(client, db, h, people):
    draft = _draft(client, h)
    _complete(db, draft["id"])
    client.post(f"{SOA}/{draft['id']}/submit", json={"change_summary": "Pierwsza wersja"}, headers=h["rm"])
    people["rm"].role = Role.BOARD
    db.commit()
    r = client.post(f"{SOA}/{draft['id']}/approve", json={}, headers=h["rm"])
    assert r.status_code == 403 and "sam przygotował" in r.json()["detail"]
    assert client.post(f"{SOA}/{draft['id']}/approve", json={}, headers=h["board2"]).status_code == 200


def test_linked_risks_come_from_plans(client, db, h):
    rm = h["rm"]
    asset = client.post("/api/v1/assets", json={"name": "Baza klientów", "asset_type": "information",
                                                "confidentiality": 3, "integrity": 2, "availability": 2}, headers=rm).json()
    threat = client.post("/api/v1/threats", json={"name": "Ransomware", "source": "human_deliberate"}, headers=rm).json()
    risk = client.post("/api/v1/risks", json={"asset_id": asset["id"], "threat_id": threat["id"]}, headers=rm).json()
    plan = client.post(f"/api/v1/risks/{risk['id']}/plans", json={"title": "Kopie offline", "annex_a_control": "A.8.13"},
                       headers=rm).json()
    cancelled = client.post(f"/api/v1/risks/{risk['id']}/plans", json={"title": "Stary pomysł", "annex_a_control": "A.8.7"},
                            headers=rm).json()
    client.post(f"/api/v1/plans/{cancelled['id']}/cancel", json={"reason": "Zastąpione kopiami offline"}, headers=rm)

    draft = _draft(client, h)
    links = _entry(draft, "A.8.13")["linked_risks"]
    assert [(link["risk_id"], link["plan_id"], link["asset_name"]) for link in links] == [(risk["id"], plan["id"], "Baza klientów")]
    assert _entry(draft, "A.8.7")["linked_risks"] == []   # anulowane zadanie się nie liczy


@pytest.mark.parametrize("who", ["emp", "admin"])
def test_employee_and_admin_have_no_access(client, h, who):
    assert client.get(SOA, headers=h[who]).status_code == 403
    assert client.get(REPORT, headers=h[who]).status_code == 403


def text_of(pdf: bytes) -> str:
    return " ".join(" ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages).split())


def test_report_of_current_version(client, db, h):
    assert client.get(REPORT, headers=h["auditor"]).status_code == 404   # nic jeszcze nie zatwierdzono
    approved = _approved(client, db, h)
    r = client.get(REPORT, headers=h["auditor"])
    assert r.status_code == 200, r.text
    assert 'filename="deklaracja-stosowania-v1-' in r.headers["content-disposition"]
    text = text_of(r.content)
    assert "Deklaracja stosowania" in text and "PROJEKT" not in text
    assert "A.8.13 Information backup" in text and "Kontrola wymagana przez ocenę ryzyka" in text
    assert PdfReader(io.BytesIO(r.content)).metadata.title == "Deklaracja stosowania – wersja 1"
    entry = db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED))
    assert entry.changes["report"]["new"] == "soa" and entry.changes["soa_version_id"]["new"] == approved["id"]


def test_report_of_draft_is_marked_as_project(client, h):
    draft = _draft(client, h)
    r = client.get(REPORT, params={"version_id": draft["id"]}, headers=h["board"])
    assert r.status_code == 200
    assert "PROJEKT – wersja niezatwierdzona" in text_of(r.content)
    assert "brak uzasadnienia" in text_of(r.content)


def test_zatwierdzona_druga_wersja_zastepuje_pierwsza(client, db, h, people):
    first = _approved(client, db, h)

    # Wersja 2: kopia pierwszej z jedną zmienioną pozycją, zatwierdza ją inny członek zarządu.
    draft = _draft(client, h)
    change = {"applicable": False, "justification": "Biuro zlikwidowane, praca zdalna"}
    assert client.patch(f"{SOA}/{draft['id']}/entries/A.7.4", json=change, headers=h["rm"]).status_code == 200
    r = client.post(f"{SOA}/{draft['id']}/submit", json={"change_summary": "Likwidacja biura"}, headers=h["rm"])
    assert r.status_code == 200, r.text
    # Dopóki zarząd nie zdecyduje, obowiązuje wersja 1.
    assert client.get(f"{SOA}/{first['id']}", headers=h["auditor"]).json()["current"] is True
    r = client.post(f"{SOA}/{draft['id']}/approve", json={}, headers=h["board2"])
    assert r.status_code == 200, r.text
    second = r.json()
    assert (second["version"], second["status"], second["current"]) == (2, "approved", True)
    assert second["decided_by_name"] == people["board2"].full_name

    # Różni się tylko zmieniona pozycja.
    changed = [new for old, new in zip(first["entries"], second["entries"], strict=True) if old != new]
    assert [e["control_code"] for e in changed] == ["A.7.4"]
    assert changed[0]["applicable"] is False and changed[0]["justification"] == change["justification"]

    # Wersja 1 zostaje w historii bez zmian, tylko już nie obowiązuje.
    assert client.get(f"{SOA}/{first['id']}", headers=h["auditor"]).json() == {**first, "current": False, "can": ANY}
    versions = client.get(SOA, headers=h["auditor"]).json()
    assert [(v["version"], v["status"], v["current"]) for v in versions] == [(2, "approved", True), (1, "approved", False)]

    # Raport bez wskazania wersji dotyczy obowiązującej, a wersję 1 nadal można pobrać.
    r = client.get(REPORT, headers=h["auditor"])
    assert r.status_code == 200, r.text
    assert 'filename="deklaracja-stosowania-v2-' in r.headers["content-disposition"]
    assert PdfReader(io.BytesIO(r.content)).metadata.title == "Deklaracja stosowania – wersja 2"
    assert change["justification"] in text_of(r.content)
    old = client.get(REPORT, params={"version_id": first["id"]}, headers=h["auditor"])
    assert 'filename="deklaracja-stosowania-v1-' in old.headers["content-disposition"]
    assert change["justification"] not in text_of(old.content)
