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


# ───────────────────────────── Eksport CSV i rejestr aktywów ─────────────────────────────
def _csv_rows(content: bytes) -> list[list[str]]:
    import csv
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


def test_risk_register_csv(client, db, h, risk):
    r = client.get("/api/v1/reports/risk-register.csv", headers=h[Role.BOARD])
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"].startswith('attachment; filename="rejestr-ryzyk-')
    header, row = _csv_rows(r.content)
    assert header[:4] == ["ID", "Aktywo", "Kod zagrożenia", "Zagrożenie"]
    values = dict(zip(header, row, strict=True))
    assert (values["Aktywo"], values["Wynik"], values["Poziom"], values["Ponad apetytem"]) == (
        "Baza klientów", "20", "Krytyczne", "tak")
    assert values["Następny przegląd"] == risk["next_review_on"]
    entry = db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED))
    assert entry.changes["report"]["new"] == "risk_register_csv"
    assert entry.changes["sha256"]["new"] == hashlib.sha256(r.content).hexdigest()


def test_csv_neutralises_formulas_from_user_text(client, h):
    rm = h[Role.RISK_MANAGER]
    client.post("/api/v1/assets", json={"name": "=HYPERLINK(\"http://x\")", "asset_type": "hardware",
                                        "confidentiality": 1, "integrity": 1, "availability": 1}, headers=rm)
    header, row = _csv_rows(client.get("/api/v1/reports/asset-register.csv", headers=rm).content)
    assert dict(zip(header, row, strict=True))["Nazwa"] == "'=HYPERLINK(\"http://x\")"


def test_asset_register_pdf_and_csv(client, db, h, risk):
    rm = h[Role.RISK_MANAGER]
    server = client.post("/api/v1/assets", json={"name": "Serwer bazy", "asset_type": "hardware",
                                                 "confidentiality": 1, "integrity": 1, "availability": 1},
                         headers=rm).json()
    client.post(f"/api/v1/assets/{server['id']}/dependencies", json={"primary_asset_id": risk["asset_id"]}, headers=rm)

    pdf = client.get("/api/v1/reports/asset-register.pdf", headers=h[Role.AUDITOR])
    assert pdf.status_code == 200 and pdf.headers["content-disposition"].startswith(
        'attachment; filename="rejestr-aktywow-')
    text = text_of(pdf.content)
    assert "Rejestr aktywów" in text and "Baza klientów" in text and "Serwer bazy" in text
    assert "dziedziczona" in text and "wspiera: Baza klientów" in text

    header, *rows = _csv_rows(client.get("/api/v1/reports/asset-register.csv", headers=rm).content)
    by_name = {row[1]: dict(zip(header, row, strict=True)) for row in rows}
    assert [row[1] for row in rows][0] in ("Baza klientów", "Serwer bazy")       # od najwyższej krytyczności
    assert by_name["Serwer bazy"]["Krytyczność"] == "3" and by_name["Serwer bazy"]["Krytyczność dziedziczona"] == "tak"
    assert by_name["Serwer bazy"]["Poufność"] == "1" and by_name["Serwer bazy"]["Poufność efektywna"] == "3"
    assert by_name["Baza klientów"]["Otwarte ryzyka"] == "1"
    assert by_name["Baza klientów"]["Najwyższy poziom ryzyka"] == "Krytyczne"
    reports = [e.changes["report"]["new"] for e in db.scalars(
        select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED)).all()]
    assert reports == ["asset_register", "asset_register_csv"]


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.ADMIN])
def test_exports_are_for_rm_board_and_auditor(client, h, role):
    for url in ("/api/v1/reports/risk-register.csv", "/api/v1/reports/asset-register.pdf",
                "/api/v1/reports/asset-register.csv"):
        assert client.get(url, headers=h[role]).status_code == 403
