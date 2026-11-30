"""Sprawdzanie pakietów w OSV.dev: identyfikatory podatności → cache opisów → powiązania z komponentami.

Przy każdym sprawdzeniu lista podatności komponentu jest odtwarzana (aktualizacja do wersji z poprawką ją czyści).
Opis podatności pobieramy tylko, gdy go nie mamy albo OSV zmienił go od ostatniego razu (`modified`).
Błąd OSV zapisujemy przy komponentach (`scan_error`), zamiast udawać, że podatności nie ma.
"""
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.assets.models import Asset, AssetComponent, AssetType, ComponentVulnerability, Vulnerability
from app.assets.osv import OsvClient, OsvError, Package, VulnRef, parse_details
from app.core.config import settings


@dataclass(frozen=True)
class ScanSummary:
    components: int
    vulnerabilities: int     # powiązania pakiet–podatność po sprawdzeniu
    fetched: int             # opisy pobrane z OSV (nowe albo zmienione)
    error: str | None = None


def make_client() -> OsvClient:
    """Fabryka klienta – w testach podmieniana na wersję bez sieci."""
    return OsvClient(settings.osv_url)


def _utc(moment: datetime) -> datetime:
    """SQLite (testy) zwraca daty bez strefy; zapisujemy zawsze UTC, więc brak strefy oznacza UTC."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _cached(db: Session, refs: list[VulnRef], client: OsvClient) -> tuple[dict[str, Vulnerability], int]:
    by_id = {v.osv_id: v for v in db.scalars(select(Vulnerability).where(
        Vulnerability.osv_id.in_({r.osv_id for r in refs})))}
    fetched = 0
    for ref in {r.osv_id: r for r in refs}.values():
        known = by_id.get(ref.osv_id)
        fresh = known is not None and known.modified_at is not None and ref.modified is not None \
            and _utc(known.modified_at) >= _utc(ref.modified)
        if fresh:
            continue
        details = parse_details(client.details(ref.osv_id))
        vuln = known or Vulnerability(osv_id=details.osv_id)
        vuln.aliases, vuln.summary = details.aliases, details.summary
        vuln.severity_level, vuln.cvss_score, vuln.cvss_vector = details.severity_level, details.cvss_score, details.cvss_vector
        vuln.fixed_versions, vuln.published_at, vuln.modified_at = details.fixed_versions, details.published_at, details.modified_at
        vuln.fetched_at = datetime.now(timezone.utc)
        db.add(vuln)
        by_id[ref.osv_id] = vuln
        fetched += 1
    db.flush()
    return by_id, fetched


def scan(db: Session, components: list[AssetComponent], client: OsvClient) -> ScanSummary:
    """Sprawdza pakiety i zapisuje wynik (bez commit – decyduje wywołujący)."""
    if not components:
        return ScanSummary(0, 0, 0)
    now = datetime.now(timezone.utc)
    try:
        results = client.query([Package(c.ecosystem, c.name, c.version) for c in components])
        vulns, fetched = _cached(db, [ref for refs in results for ref in refs], client)
    except OsvError as exc:
        for component in components:
            component.last_scanned_at, component.scan_error = now, str(exc)[:500]
        return ScanSummary(len(components), 0, 0, error=str(exc))

    links = 0
    for component, refs in zip(components, results, strict=True):
        found = {vulns[r.osv_id].id: vulns[r.osv_id] for r in refs}
        component.findings = [f for f in component.findings if f.vulnerability_id in found]   # naprawione znikają
        known = {f.vulnerability_id for f in component.findings}
        component.findings += [ComponentVulnerability(vulnerability=v) for vid, v in found.items() if vid not in known]
        component.last_scanned_at, component.scan_error = now, None
        links += len(found)
    db.flush()
    return ScanSummary(len(components), links, fetched)


def _components(db: Session, asset_id: int | None = None) -> list[AssetComponent]:
    query = (select(AssetComponent).join(Asset)
             .where(Asset.archived_at.is_(None), Asset.asset_type == AssetType.SOFTWARE)
             .options(selectinload(AssetComponent.findings)).order_by(AssetComponent.id))
    if asset_id is not None:
        query = query.where(AssetComponent.asset_id == asset_id)
    return list(db.scalars(query))


def scan_all(db: Session, client: OsvClient | None = None) -> ScanSummary:
    """Zadanie w tle: wszystkie pakiety aktywów w ewidencji (zarchiwizowanych nie sprawdzamy)."""
    owned = client is None
    client = client or make_client()
    try:
        summary = scan(db, _components(db), client)
        db.commit()
        return summary
    finally:
        if owned:
            client.close()


def scan_asset(db: Session, asset_id: int) -> ScanSummary:
    client = make_client()
    try:
        summary = scan(db, _components(db, asset_id), client)
        db.commit()
        return summary
    finally:
        client.close()
