"""Operacje na aktywach: fakty z bazy → silnik uprawnień → zmiana + wpis w audit logu w jednej transakcji."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.assets.models import Asset, AssetType, Classification
from app.assets.schemas import AssetCreate, AssetRead, AssetUpdate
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
}


def browse_assets(
    db: Session, user: User, *, include_archived: bool, asset_type: AssetType | None,
    classification: Classification | None, q: str | None, mine: bool, sort: str, skip: int, limit: int,
) -> Page[AssetRead]:
    """Lista do ewidencji: filtry, sortowanie i strona liczone po filtrze uprawnień."""
    assets = list_assets(db, user, include_archived=include_archived, asset_type=asset_type,
                         classification=classification)
    found = [a for a in assets if listing.matches(q, a.name, a.location) and (not mine or a.owner_id == user.id)]
    page = listing.paginate(found, sort=sort, keys=SORT_KEYS, skip=skip, limit=limit)
    return Page(items=[present(a, user) for a in page.items], total=page.total)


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


def present(asset: Asset, user: User) -> AssetRead:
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
    }
    relation = ["asset_owner"] if asset.owner_id == user.id else []
    return AssetRead.model_validate(asset).model_copy(update={"can": can, "my_relation": relation})
