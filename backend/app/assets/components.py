"""Pakiety aktywów typu oprogramowanie: fakty z bazy → silnik uprawnień → zmiana + audit log."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.assets import osv, vulnerabilities
from app.assets.models import Asset, AssetComponent, AssetType, ComponentVulnerability
from app.assets.schemas import ComponentCreate, ComponentRead, ComponentUpdate, VulnerabilityRead
from app.assets.service import NOT_FOUND, facts_of
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.config import settings
from app.core.errors import Conflict, NotFound, ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action

COMPONENT_NOT_FOUND = "Nie znaleziono pakietu w tym aktywie"
DUPLICATE = "Ten pakiet w tej wersji jest już w aktywie"
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, None: 4}


def _asset(db: Session, user: User, asset_id: int, action: Action) -> Asset:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise NotFound(NOT_FOUND)
    # Kto nie widzi aktywa, dostaje 404 także przy pakietach (silnik oznacza to jako „hide”).
    ensure(subject_of(user), Action.ASSET_READ, facts_of(asset), not_found=NOT_FOUND)
    ensure(subject_of(user), action, facts_of(asset), not_found=NOT_FOUND)
    return asset


def _editable(asset: Asset) -> None:
    if asset.archived_at is not None:
        raise Conflict("Aktywo jest zarchiwizowane – jego opisu się nie zmienia")
    if asset.asset_type != AssetType.SOFTWARE:
        raise Conflict("Pakiety (komponenty) dodaje się tylko do aktywów typu oprogramowanie")


def _component(db: Session, asset: Asset, component_id: int) -> AssetComponent:
    component = db.scalar(select(AssetComponent).where(AssetComponent.id == component_id,
                                                       AssetComponent.asset_id == asset.id)
                          .options(selectinload(AssetComponent.findings)))
    if component is None:
        raise NotFound(COMPONENT_NOT_FOUND)
    return component


def list_components(db: Session, user: User, asset_id: int) -> tuple[Asset, list[AssetComponent]]:
    asset = _asset(db, user, asset_id, Action.COMPONENT_LIST)
    found = db.scalars(
        select(AssetComponent).where(AssetComponent.asset_id == asset.id)
        .options(selectinload(AssetComponent.findings).selectinload(ComponentVulnerability.vulnerability))
        .order_by(AssetComponent.ecosystem, AssetComponent.name, AssetComponent.id)
    ).all()
    return asset, list(found)


def add(db: Session, user: User, asset_id: int, payload: ComponentCreate) -> AssetComponent:
    asset = _asset(db, user, asset_id, Action.COMPONENT_ADD)
    _editable(asset)
    component = AssetComponent(asset_id=asset.id, **payload.model_dump())
    db.add(component)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict(DUPLICATE, field="version") from None
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=component)
    db.commit()
    return component


def update(db: Session, user: User, asset_id: int, component_id: int, payload: ComponentUpdate) -> AssetComponent:
    asset = _asset(db, user, asset_id, Action.COMPONENT_UPDATE)
    _editable(asset)
    component = _component(db, asset, component_id)
    if payload.version == component.version:
        return component
    before = audit.snapshot(component)
    component.version = payload.version
    # Inna wersja = inne podatności: stary wynik nie obowiązuje do najbliższego sprawdzenia.
    component.findings, component.last_scanned_at, component.scan_error = [], None, None
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict(DUPLICATE, field="version") from None
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=component, before=before)
    db.commit()
    return component


def remove(db: Session, user: User, asset_id: int, component_id: int) -> None:
    asset = _asset(db, user, asset_id, Action.COMPONENT_REMOVE)
    _editable(asset)
    component = _component(db, asset, component_id)
    # Usunięcie: w logu zostają wartości sprzed (old), a nowych nie ma (new = None).
    removed = {key: {"old": value, "new": None} for key, value in audit.snapshot(component).items()}
    audit.record(db, actor=user, action=AuditAction.DELETE, entity=component, changes=removed)
    db.delete(component)
    db.commit()


def scan_now(db: Session, user: User, asset_id: int) -> vulnerabilities.ScanSummary:
    asset = _asset(db, user, asset_id, Action.VULN_SCAN)
    _editable(asset)
    if not settings.osv_enabled:
        raise Conflict("Sprawdzanie podatności w OSV.dev jest wyłączone (OSV_ENABLED=false)")
    return vulnerabilities.scan_asset(db, asset.id)


def present(component: AssetComponent, user: User, asset: Asset) -> ComponentRead:
    subject, facts = subject_of(user), facts_of(asset)
    editable = asset.archived_at is None and asset.asset_type == AssetType.SOFTWARE
    found = sorted(component.findings,
                   key=lambda f: (SEVERITY_ORDER.get(f.vulnerability.severity_level, 4), f.vulnerability.osv_id))
    return ComponentRead(
        id=component.id, asset_id=component.asset_id, ecosystem=component.ecosystem, name=component.name,
        version=component.version, last_scanned_at=component.last_scanned_at, scan_error=component.scan_error,
        vulnerabilities=[VulnerabilityRead(
            osv_id=f.vulnerability.osv_id,
            cve_ids=[a for a in f.vulnerability.aliases or [] if a.startswith("CVE-")],
            summary=f.vulnerability.summary, severity_level=f.vulnerability.severity_level,
            cvss_score=f.vulnerability.cvss_score,
            fixed_versions=osv.fixed_for(f.vulnerability.fixed_versions, component.ecosystem, component.name),
            url=f"https://osv.dev/vulnerability/{f.vulnerability.osv_id}", detected_at=f.detected_at,
        ) for f in found],
        can={
            "edit": editable and permissions.authorize(subject, Action.COMPONENT_UPDATE, facts).allowed,
            "remove": editable and permissions.authorize(subject, Action.COMPONENT_REMOVE, facts).allowed,
        },
    )
