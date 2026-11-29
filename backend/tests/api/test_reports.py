"""Raport „Rejestr ryzyk” (PDF): treść, uprawnienia, wpis w audit logu z hashem pliku."""
import hashlib
import io

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.audit.models import AuditAction, AuditLog
from app.audit.service import verify_chain
from app.models import Role
from tests.conftest import headers_for

URL = "/api/v1/reports/risk-register.pdf"


@pytest.fixture
def people(make_user):
    return {role: make_user(role) for role in Role}


@pytest.fixture
def h(people):
    return {role: headers_for(user) for role, user in people.items()}


@pytest.fixture
def risk(client, h):
    rm = h[Role.RISK_MANAGER]
    asset = client.post("/api/v1/assets", json={"name": "Baza klientów", "asset_type": "information",
                                                "confidentiality": 3, "integrity": 2, "availability": 2}, headers=rm).json()
    threat = client.post("/api/v1/threats", json={"code": "TH-90", "name": "Ransomware", "source": "human_deliberate"},
                         headers=rm).json()
    r = client.post("/api/v1/risks", json={
        "asset_id": asset["id"], "threat_id": threat["id"], "vulnerability": "<b>brak kopii</b> offline",
        "assessment": {"likelihood": 4, "impact": 5},
    }, headers=rm)
    assert r.status_code == 201, r.text
    return r.json()


def text_of(pdf: bytes) -> str:
    # Zawijanie w wąskich kolumnach rozbija tekst na linie – porównujemy po złączeniu białych znaków.
    return " ".join(" ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages).split())


def test_risk_manager_downloads_register(client, db, h, people, risk):
    r = client.get(URL, headers=h[Role.RISK_MANAGER])
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith('attachment; filename="rejestr-ryzyk-')
    assert r.headers["cache-control"] == "no-store"
    sha256 = hashlib.sha256(r.content).hexdigest()
    assert r.headers["x-content-sha256"] == sha256

    text = text_of(r.content)
    assert f"R-{risk['id']}" in text and "Baza klientów" in text and "Ransomware" in text
    assert "<b>brak kopii</b> offline" in text           # tekst użytkownika jako tekst, nie HTML
    assert "Ryzyka ponad apetytem" in text and "Punkt kontrolny audit logu" not in text

    entry = db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED))
    assert entry.actor_id == people[Role.RISK_MANAGER].id and entry.entity_type == "reports"
    assert entry.changes["report"]["new"] == "risk_register"
    assert entry.changes["sha256"]["new"] == sha256
    assert entry.changes["risks"]["new"] == 1


def test_auditor_report_contains_audit_checkpoint(client, db, h, risk):
    expected = verify_chain(db)
    r = client.get(URL, headers=h[Role.AUDITOR])
    assert r.status_code == 200
    text = text_of(r.content)
    assert "Punkt kontrolny audit logu" in text and "łańcuch spójny" in text
    assert expected.chain_hash in text.replace(" ", "")   # długi hash łamie się między liniami
    # Wpis o raporcie wskazuje ten sam punkt kontrolny i sam trafia do łańcucha (łańcuch nadal spójny).
    entry = db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED))
    assert entry.changes["audit_checkpoint_hash"]["new"] == expected.chain_hash
    assert verify_chain(db).valid


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.ADMIN])
def test_only_rm_board_and_auditor(client, db, h, role):
    assert client.get(URL, headers=h[role]).status_code == 403
    assert db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED)) is None


def test_board_report_on_empty_register(client, h):
    r = client.get(URL, headers=h[Role.BOARD])
    assert r.status_code == 200
    text = text_of(r.content)
    assert "Brak ryzyk w rejestrze." in text and "Żadne otwarte ryzyko nie przekracza apetytu" in text


def test_every_download_is_logged(client, db, h, risk):
    for _ in range(2):
        client.get(URL, headers=h[Role.BOARD])
    entries = db.scalars(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED)).all()
    assert len(entries) == 2
