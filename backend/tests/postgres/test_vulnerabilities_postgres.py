"""Podatności na prawdziwym PostgreSQL: JSONB, ograniczenia i kaskady przy pakietach aktywów."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.assets import vulnerabilities
from app.assets.models import Asset, AssetComponent, AssetType, ComponentVulnerability, Vulnerability
from app.assets.osv import VulnRef

pytestmark = pytest.mark.postgres
MODIFIED = datetime(2026, 10, 1, tzinfo=timezone.utc)
ADVISORY = {
    "id": "GHSA-pg", "aliases": ["CVE-2026-9"], "summary": "Test", "modified": MODIFIED.isoformat(),
    "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}],
    "affected": [{"package": {"ecosystem": "PyPI", "name": "django"}, "ranges": [{"events": [{"fixed": "4.2.9"}]}]}],
}


class FakeOsv:
    def query(self, packages):
        return [[VulnRef("GHSA-pg", MODIFIED)] for _ in packages]

    def details(self, osv_id):
        return ADVISORY


@pytest.fixture
def session_factory(migrate, pg_engine):
    migrate("head")
    return sessionmaker(bind=pg_engine, expire_on_commit=False)


@pytest.fixture
def component_id(session_factory):
    with session_factory() as s:
        asset = Asset(name="Portal", asset_type=AssetType.SOFTWARE, confidentiality=2, integrity=2, availability=2)
        s.add(asset)
        s.flush()
        component = AssetComponent(asset_id=asset.id, ecosystem="PyPI", name="django", version="4.2.1")
        s.add(component)
        s.commit()
        return component.id


def test_scan_stores_jsonb_and_links(session_factory, component_id):
    with session_factory() as s:
        component = s.get(AssetComponent, component_id)
        summary = vulnerabilities.scan(s, [component], FakeOsv())
        s.commit()
    assert (summary.components, summary.vulnerabilities, summary.fetched) == (1, 1, 1)
    with session_factory() as s:
        vuln = s.scalar(select(Vulnerability).where(Vulnerability.osv_id == "GHSA-pg"))
        assert vuln.aliases == ["CVE-2026-9"] and vuln.severity_level == "critical" and vuln.cvss_score == 9.8
        assert vuln.fixed_versions == [{"ecosystem": "PyPI", "name": "django", "fixed": ["4.2.9"]}]
        # Usunięcie pakietu usuwa powiązania, ale opis podatności zostaje w cache.
        s.delete(s.get(AssetComponent, component_id))
        s.commit()
        assert s.scalar(select(ComponentVulnerability)) is None
        assert s.scalar(select(Vulnerability.id)) == vuln.id


def test_constraints(session_factory, component_id):
    with session_factory() as s:
        asset_id = s.get(AssetComponent, component_id).asset_id
        s.add(AssetComponent(asset_id=asset_id, ecosystem="PyPI", name="django", version="4.2.1"))
        with pytest.raises(IntegrityError):
            s.commit()
    with session_factory() as s:
        s.add(AssetComponent(asset_id=s.get(AssetComponent, component_id).asset_id, ecosystem="Cargo", name="x", version="1"))
        with pytest.raises(IntegrityError):
            s.commit()
    with session_factory() as s:
        s.add(Vulnerability(osv_id="X-1", aliases=[], fixed_versions=[], severity_level="extreme"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_linked_vulnerability_cannot_be_deleted(session_factory, component_id):
    with session_factory() as s:
        vulnerabilities.scan(s, [s.get(AssetComponent, component_id)], FakeOsv())
        s.commit()
    with session_factory() as s:
        s.delete(s.scalar(select(Vulnerability)))
        with pytest.raises(IntegrityError):
            s.commit()
