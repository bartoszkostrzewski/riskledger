"""Operacje na aktywach: fakty z bazy → silnik uprawnień → zmiana + wpis w audit logu w jednej transakcji."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.assets import inheritance, links
from app.assets.models import Asset, AssetDependency, AssetType, Classification
from app.assets.schemas import AssetCreate, AssetRead, AssetRef, AssetUpdate
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core import listing
from app.core.errors import ensure
from app.core.errors import Conflict, NotFound, Unprocessable
from app.core.listing import Page
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.identity.roles import ROLE_LABEL
from app.permissions import Action, AssetFacts, RiskFacts
from app.permissions.responsibilities import Responsibility, can_hold, eligible_label

NOT_FOUND = "Nie znaleziono aktywa"


def facts_of(asset: Asset) -> AssetFacts:
    return AssetFacts(owner_id=asset.owner_id, archived=asset.archived_at is not None)


def _get(db: Session, asset_id: int) -> Asset:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise NotFound(NOT_FOUND)
    return asset


def _ensure_owner_assignable(db: Session, owner_id: int | None) -> None:
    if owner_id is None:
        return
    owner = db.get(User, owner_id)
    if owner is None:
        raise NotFound("Właściciel (user) nie istnieje")
    if not owner.is_active:
        raise Unprocessable("Właścicielem aktywa nie może być nieaktywne konto", field="owner_id")
    if not can_hold(owner.role, Responsibility.ASSET_OWNER):
        raise Unprocessable(
            f"Właścicielem aktywa może być: {eligible_label(Responsibility.ASSET_OWNER)}. "
            f"Rola „{ROLE_LABEL[owner.role]}” nie może mieć odpowiedzialności za aktywa",
            field="owner_id",
        )


def list_assets(
    db: Session, user: User, *, include_archived: bool,
    asset_type: AssetType | None = None, classification: Classification | None = None,
) -> list[Asset]:
    subject = subject_of(user)
    if include_archived:
        ensure(subject, Action.ASSET_LIST_ARCHIVED)
    query = select(Asset).order_by(Asset.id)
    if not include_archived:
        query = query.where(Asset.archived_at.is_(None))
    if asset_type is not None:
        query = query.where(Asset.asset_type == asset_type)
    if classification is not None:
        query = query.where(Asset.classification == classification)
    # Filtr rekord po rekordzie: lista nie może pokazać więcej niż GET /{id}.
    return [a for a in db.scalars(query).all() if permissions.authorize(subject, Action.ASSET_READ, facts_of(a))]


CLASSIFICATION_RANK = {c: i for i, c in enumerate(Classification)}
SORT_KEYS = {
    "name": lambda a: a.name.casefold(),
    "asset_type": lambda a: a.asset_type.value,
    "classification": lambda a: CLASSIFICATION_RANK[a.classification],
    "criticality": lambda a: a.criticality,
    # Przy tej samej chwili decyduje id – kolejność dodania.
    "created_at": lambda a: (a.created_at, a.id),
}


def browse_assets(
    db: Session, user: User, *, include_archived: bool, asset_type: AssetType | None,
    classification: Classification | None, q: str | None, mine: bool, sort: str, skip: int, limit: int,
) -> Page[AssetRead]:
    """Lista do ewidencji: filtry, sortowanie i strona liczone po filtrze uprawnień.

    Sortowanie po odpowiedziach API, bo krytyczność zależy od dziedziczenia (graf zależności).
    """
    assets = list_assets(db, user, include_archived=include_archived, asset_type=asset_type,
                         classification=classification)
    found = [a for a in assets if listing.matches(q, a.name, a.location) and (not mine or a.owner_id == user.id)]
    return listing.paginate(present_many(db, found, user), sort=sort, keys=SORT_KEYS, skip=skip, limit=limit)


def get_asset(db: Session, user: User, asset_id: int) -> Asset:
    asset = _get(db, asset_id)
    ensure(subject_of(user), Action.ASSET_READ, facts_of(asset), not_found=NOT_FOUND)
    return asset


def create_asset(db: Session, user: User, payload: AssetCreate) -> Asset:
    subject = subject_of(user)
    data = payload.model_dump()
    if data["owner_id"] is None and not permissions.authorize(subject, Action.ASSET_CREATE, AssetFacts(owner_id=None)):
        # Kto nie może zarejestrować aktywa bez właściciela, rejestruje je na siebie.
        data["owner_id"] = user.id
    ensure(subject, Action.ASSET_CREATE, AssetFacts(owner_id=data["owner_id"]))
    _ensure_owner_assignable(db, data["owner_id"])

    asset = Asset(**data)
    db.add(asset)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=asset)
    db.commit()
    db.refresh(asset)
    return asset


def update_asset(db: Session, user: User, asset_id: int, payload: AssetUpdate) -> Asset:
    subject = subject_of(user)
    asset = _get(db, asset_id)
    facts = facts_of(asset)
    ensure(subject, Action.ASSET_READ, facts, not_found=NOT_FOUND)
    ensure(subject, Action.ASSET_UPDATE, facts)

    changes = payload.model_dump(exclude_unset=True)
    owner_changes = "owner_id" in changes and changes["owner_id"] != asset.owner_id
    if owner_changes:
        ensure(subject, Action.ASSET_CHANGE_OWNER, facts)
    if asset.archived_at is not None:
        raise Conflict("Aktywo jest zarchiwizowane. Przywróć je, aby edytować")
    if owner_changes:
        _ensure_owner_assignable(db, changes["owner_id"])

    before = audit.snapshot(asset)
    for field, value in changes.items():
        setattr(asset, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=asset, before=before)
    db.commit()
    db.refresh(asset)
    return asset


def set_archived(db: Session, user: User, asset_id: int, *, archived: bool) -> Asset:
    subject = subject_of(user)
    asset = _get(db, asset_id)
    facts = facts_of(asset)
    ensure(subject, Action.ASSET_READ, facts, not_found=NOT_FOUND)
    ensure(subject, Action.ASSET_ARCHIVE if archived else Action.ASSET_RESTORE, facts)
    if archived and asset.archived_at is not None:
        raise Conflict("Aktywo jest już zarchiwizowane")
    if not archived and asset.archived_at is None:
        raise Conflict("Aktywo nie jest zarchiwizowane")

    before = audit.snapshot(asset)
    asset.archived_at = datetime.now(timezone.utc) if archived else None
    audit.record(db, actor=user, action=AuditAction.ARCHIVE if archived else AuditAction.RESTORE,
                 entity=asset, before=before)
    db.commit()
    db.refresh(asset)
    return asset


# ───────────────────────────── Zależności (aktywa podstawowe i wspierające) ─────────────────────────────
DEPENDENCY_NOT_FOUND = "To aktywo nie wspiera wskazanego aktywa"


def add_dependency(db: Session, user: User, asset_id: int, primary_asset_id: int) -> Asset:
    """Aktywo `asset_id` (wspierające) wspiera aktywo podstawowe i od teraz dziedziczy jego oceny CIA."""
    subject = subject_of(user)
    asset = _get(db, asset_id)
    facts = facts_of(asset)
    ensure(subject, Action.ASSET_READ, facts, not_found=NOT_FOUND)
    ensure(subject, Action.ASSET_LINK, facts)
    primary = db.get(Asset, primary_asset_id)
    if primary is None or not permissions.authorize(subject, Action.ASSET_READ, facts_of(primary)):
        raise NotFound("Nie znaleziono aktywa podstawowego")
    if primary.id == asset.id:
        raise Unprocessable("Aktywo nie może wspierać samego siebie", field="primary_asset_id")
    if asset.archived_at is not None or primary.archived_at is not None:
        raise Conflict("Zależności tworzy się tylko między aktywami w ewidencji (niezarchiwizowanymi)")
    graph = links.load_graph(db)
    if primary.id in graph.supports.get(asset.id, set()):
        raise Conflict("To aktywo już wspiera wskazane aktywo")
    if inheritance.creates_cycle(graph.supports, asset.id, primary.id):
        raise Conflict(f"„{primary.name}” już (pośrednio) wspiera „{asset.name}” – zależność tworzyłaby cykl")

    link = AssetDependency(supporting_asset_id=asset.id, primary_asset_id=primary.id, created_by_id=user.id)
    db.add(link)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=link)
    db.commit()
    db.refresh(asset)
    return asset


def remove_dependency(db: Session, user: User, asset_id: int, primary_asset_id: int) -> Asset:
    subject = subject_of(user)
    asset = _get(db, asset_id)
    facts = facts_of(asset)
    ensure(subject, Action.ASSET_READ, facts, not_found=NOT_FOUND)
    ensure(subject, Action.ASSET_UNLINK, facts)
    link = db.scalar(select(AssetDependency).where(AssetDependency.supporting_asset_id == asset.id,
                                                   AssetDependency.primary_asset_id == primary_asset_id))
    if link is None:
        raise NotFound(DEPENDENCY_NOT_FOUND)
    if asset.archived_at is not None:
        raise Conflict("Aktywo jest zarchiwizowane. Przywróć je, aby zmieniać zależności")
    audit.record(db, actor=user, action=AuditAction.DELETE, entity=link, changes={
        "supporting_asset_id": {"old": link.supporting_asset_id, "new": None},
        "primary_asset_id": {"old": link.primary_asset_id, "new": None},
    })
    db.delete(link)
    db.commit()
    db.refresh(asset)
    return asset


def present_one(db: Session, asset: Asset, user: User) -> AssetRead:
    return present(asset, user, links.load_graph(db))


def present_many(db: Session, assets: list[Asset], user: User) -> list[AssetRead]:
    graph = links.load_graph(db)
    return [present(a, user, graph) for a in assets]


# Pola zapisane w aktywie (reszta odpowiedzi jest liczona).
STORED_FIELDS = ("id", "name", "description", "asset_type", "classification", "location", "confidentiality",
                 "integrity", "availability", "owner_id", "created_at", "archived_at")


def present(asset: Asset, user: User, graph: links.Graph) -> AssetRead:
    """Odpowiedź API z polami `my_relation` i `can` liczonymi przez silnik uprawnień.

    `can` łączy uprawnienie ze stanem obiektu (np. zarchiwizowanego nie da się edytować), żeby UI
    nie pokazywało aktywnego przycisku, który i tak skończy się błędem 409.
    """
    subject, facts = subject_of(user), facts_of(asset)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    archived = facts.archived
    software = asset.asset_type == AssetType.SOFTWARE and not archived
    can = {
        "edit": ok(Action.ASSET_UPDATE) and not archived,
        "change_owner": ok(Action.ASSET_UPDATE) and ok(Action.ASSET_CHANGE_OWNER) and not archived,
        "archive": ok(Action.ASSET_ARCHIVE) and not archived,
        "restore": ok(Action.ASSET_RESTORE) and archived,
        # Zgłoszenie ryzyka na tym aktywie (właściciel aktywa albo RM); archiwum nie przyjmuje nowych ryzyk.
        "report_risk": not archived and permissions.authorize(
            subject, Action.RISK_CREATE, RiskFacts(asset_owner_id=asset.owner_id),
        ).allowed,
        # Pakiety i podatności (OSV.dev) – tylko aktywa typu oprogramowanie w ewidencji.
        "manage_components": software and ok(Action.COMPONENT_ADD),
        "scan_vulnerabilities": software and ok(Action.VULN_SCAN),
        "manage_dependencies": ok(Action.ASSET_LINK) and not archived,
    }
    relation = ["asset_owner"] if asset.owner_id == user.id else []
    effective = links.effective_of(graph, asset)

    def refs(ids: set[int]) -> list[AssetRef]:
        return sorted((AssetRef(id=i, name=graph.names[i]) for i in ids), key=lambda r: r.name.casefold())

    stored = {name: getattr(asset, name) for name in STORED_FIELDS}
    return AssetRead(
        **stored, can=can, my_relation=relation,
        effective_confidentiality=effective.confidentiality, effective_integrity=effective.integrity,
        effective_availability=effective.availability, criticality=effective.criticality,
        criticality_inherited=effective.criticality > asset.criticality,
        supports=refs(graph.supports.get(asset.id, set())), supported_by=refs(graph.supported_by.get(asset.id, set())),
    )
