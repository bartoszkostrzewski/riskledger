"""Pakiety aktywów i podatności z OSV.dev (podmieniony klient – bez sieci)."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.assets import vulnerabilities
from app.assets.models import Vulnerability
from app.assets.osv import OsvError, VulnRef
from app.audit.models import AuditAction, AuditLog
from app.core.config import settings
from app.models import Role
from tests.conftest import headers_for

ASSETS = "/api/v1/assets"
MODIFIED = datetime(2026, 10, 1, tzinfo=timezone.utc)


def advisory(osv_id, cve, vector=None, word=None, fixed=None):
    return {
        "id": osv_id, "aliases": [cve, "PYSEC-2026-1"], "summary": f"Opis {osv_id}", "modified": MODIFIED.isoformat(),
        "severity": [{"type": "CVSS_V3", "score": vector}] if vector else [],
        "database_specific": {"severity": word} if word else {},
        "affected": [
            {"package": {"ecosystem": "PyPI", "name": "django"}, "ranges": [{"events": [{"introduced": "0"}, {"fixed": fixed or "4.2.8"}]}]},
            {"package": {"ecosystem": "PyPI", "name": "inny-pakiet"}, "ranges": [{"events": [{"fixed": "9.9.9"}]}]},
        ],
    }


class FakeOsv:
    """Odpowiedzi OSV według (nazwa, wersja) pakietu; liczy pobrania opisów (cache)."""

    def __init__(self, found=None, error=None):
        self.found, self.error, self.details_calls = found or {}, error, []

    def query(self, packages):
        if self.error:
            raise OsvError(self.error)
        return [[VulnRef(a["id"], MODIFIED) for a in self.found.get((p.name, p.version), [])] for p in packages]

    def details(self, osv_id):
        self.details_calls.append(osv_id)
        return next(a for advisories in self.found.values() for a in advisories if a["id"] == osv_id)

    def close(self):
        pass


@pytest.fixture
def people(make_user):
    return {"rm": make_user(Role.RISK_MANAGER), "owner": make_user(Role.EMPLOYEE), "other": make_user(Role.EMPLOYEE),
            "auditor": make_user(Role.AUDITOR)}


@pytest.fixture
def h(people):
    return {name: headers_for(user) for name, user in people.items()}


@pytest.fixture
def software(client, h, people):
    body = {"name": "Portal klienta", "asset_type": "software", "confidentiality": 3, "integrity": 2,
            "availability": 2, "owner_id": people["owner"].id}
    asset = client.post(ASSETS, json=body, headers=h["rm"]).json()
    assert asset["can"]["manage_components"] and asset["can"]["scan_vulnerabilities"]
    return asset


def add(client, h, asset_id, who="rm", **package):
    return client.post(f"{ASSETS}/{asset_id}/components",
                       json={"ecosystem": "PyPI", "name": "django", "version": "4.2.1", **package}, headers=h[who])


def use(monkeypatch, fake):
    monkeypatch.setattr(vulnerabilities, "make_client", lambda: fake)
    return fake


def test_add_list_and_scan(client, db, h, software, monkeypatch):
    assert add(client, h, software["id"]).status_code == 201
    fake = use(monkeypatch, FakeOsv({("django", "4.2.1"): [
        advisory("GHSA-low", "CVE-2026-0001", word="LOW"),
        advisory("GHSA-crit", "CVE-2026-0002", vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", fixed="4.2.9"),
    ]}))
    r = client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"])
    assert r.status_code == 200, r.text
    [component] = r.json()
    assert component["scan_error"] is None and component["last_scanned_at"]
    first, second = component["vulnerabilities"]
    assert first["osv_id"] == "GHSA-crit" and first["severity_level"] == "critical" and first["cvss_score"] == 9.8
    assert first["cve_ids"] == ["CVE-2026-0002"] and first["fixed_versions"] == ["4.2.9"]   # tylko dla django
    assert first["url"] == "https://osv.dev/vulnerability/GHSA-crit"
    assert second["severity_level"] == "low"

    # Ponowny skan: opis z cache (bez pobierania), a podatność naprawiona w nowej wersji znika.
    fake.details_calls.clear()
    client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"])
    assert fake.details_calls == []
    fake.found[("django", "4.2.1")] = fake.found[("django", "4.2.1")][1:]
    after = client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"]).json()
    assert [v["osv_id"] for v in after[0]["vulnerabilities"]] == ["GHSA-crit"]
    assert db.scalar(select(Vulnerability).where(Vulnerability.osv_id == "GHSA-low")) is not None   # cache zostaje


def test_new_version_clears_findings_until_next_scan(client, h, software, monkeypatch):
    component = add(client, h, software["id"]).json()
    use(monkeypatch, FakeOsv({("django", "4.2.1"): [advisory("GHSA-x", "CVE-2026-0003", word="HIGH")]}))
    client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"])
    r = client.patch(f"{ASSETS}/{software['id']}/components/{component['id']}", json={"version": "4.2.9"},
                     headers=h["owner"])
    assert r.status_code == 200 and r.json()["vulnerabilities"] == [] and r.json()["last_scanned_at"] is None


def test_osv_failure_is_visible_not_silent(client, h, software, monkeypatch):
    add(client, h, software["id"])
    use(monkeypatch, FakeOsv(error="brak połączenia z OSV.dev (ConnectError)"))
    [component] = client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"]).json()
    assert component["scan_error"] == "brak połączenia z OSV.dev (ConnectError)"


def test_validation_and_state(client, db, h, software, people):
    assert add(client, h, software["id"], ecosystem="Cargo").status_code == 422
    assert add(client, h, software["id"]).status_code == 201
    r = add(client, h, software["id"])
    assert r.status_code == 409 and r.json()["field"] == "version"
    hardware = client.post(ASSETS, json={"name": "Serwer", "asset_type": "hardware", "confidentiality": 1,
                                         "integrity": 1, "availability": 1}, headers=h["rm"]).json()
    assert add(client, h, hardware["id"]).status_code == 409
    client.post(f"{ASSETS}/{software['id']}/archive", headers=h["rm"])
    assert add(client, h, software["id"], version="5.0").status_code == 409


def test_who_may_do_what(client, h, software):
    assert add(client, h, software["id"], who="owner").status_code == 201        # właściciel aktywa
    assert add(client, h, software["id"], who="other", version="1.0").status_code == 403
    assert add(client, h, software["id"], who="auditor", version="1.0").status_code == 403
    assert client.get(f"{ASSETS}/{software['id']}/components", headers=h["auditor"]).status_code == 200
    assert client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["owner"]).status_code == 403


def test_remove_is_logged(client, db, h, software):
    component = add(client, h, software["id"]).json()
    r = client.delete(f"{ASSETS}/{software['id']}/components/{component['id']}", headers=h["rm"])
    assert r.status_code == 204
    assert client.get(f"{ASSETS}/{software['id']}/components", headers=h["rm"]).json() == []
    entry = db.scalar(select(AuditLog).where(AuditLog.action == AuditAction.DELETE))
    assert entry.entity_type == "asset_components" and entry.changes["name"]["old"] == "django"
    # Pakiet z innego aktywa (podmiana id w URL) – 404.
    other = client.post(ASSETS, json={"name": "Inny", "asset_type": "software", "confidentiality": 1,
                                      "integrity": 1, "availability": 1}, headers=h["rm"]).json()
    mine = add(client, h, software["id"], version="5.0").json()
    assert client.delete(f"{ASSETS}/{other['id']}/components/{mine['id']}", headers=h["rm"]).status_code == 404


def test_scan_can_be_switched_off(client, h, software, monkeypatch):
    monkeypatch.setattr(settings, "osv_enabled", False)
    assert client.post(f"{ASSETS}/{software['id']}/components/scan", headers=h["rm"]).status_code == 409
