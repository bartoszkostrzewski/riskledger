from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core import listing
from app.core.errors import ensure
from app.core.listing import Page
from app.core.errors import Conflict, NotFound
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action, ThreatFacts
from app.threats.models import Threat, ThreatSource
from app import permissions
from app.threats.schemas import ThreatCreate, ThreatRead, ThreatUpdate

NOT_FOUND = "Nie znaleziono zagrożenia"


def facts_of(threat: Threat) -> ThreatFacts:
    return ThreatFacts(archived=threat.archived_at is not None)


def _get(db: Session, threat_id: int) -> Threat:
    threat = db.get(Threat, threat_id)
    if threat is None:
        raise NotFound(NOT_FOUND)
    return threat


def _ensure_unique(db: Session, *, code: str | None, name: str | None, exclude_id: int | None = None) -> None:
    """Czytelny błąd 409 zamiast IntegrityError z bazy (UNIQUE na code i name)."""
    for column, value, label in ((Threat.code, code, "tym kodzie"), (Threat.name, name, "tej nazwie")):
        if value is None:
            continue
        query = select(Threat.id).where(column == value)
        if exclude_id is not None:
            query = query.where(Threat.id != exclude_id)
        if db.scalar(query) is not None:
            raise Conflict(f"Zagrożenie o {label} już istnieje", field=column.key)


def list_threats(db: Session, user: User, *, source: ThreatSource | None, include_archived: bool) -> list[Threat]:
    if include_archived:
        ensure(subject_of(user), Action.THREAT_LIST_ARCHIVED)
    query = select(Threat).order_by(Threat.code.is_(None), Threat.code, Threat.id)
    if source is not None:
        query = query.where(Threat.source == source)
    if not include_archived:
        query = query.where(Threat.archived_at.is_(None))
    return list(db.scalars(query).all())


SORT_KEYS = {
    "code": lambda t: t.code.casefold() if t.code else None,
    "name": lambda t: t.name.casefold(),
    "source": lambda t: t.source.value,
}


def browse_threats(
    db: Session, user: User, *, source: ThreatSource | None, include_archived: bool, q: str | None, sort: str,
    skip: int, limit: int,
) -> Page[ThreatRead]:
    threats = list_threats(db, user, source=source, include_archived=include_archived)
    found = [t for t in threats if listing.matches(q, t.code, t.name, t.description)]
    page = listing.paginate(found, sort=sort, keys=SORT_KEYS, skip=skip, limit=limit)
    return Page(items=[present(t, user) for t in page.items], total=page.total)


def get_threat(db: Session, user: User, threat_id: int) -> Threat:
    threat = _get(db, threat_id)
    ensure(subject_of(user), Action.THREAT_READ, facts_of(threat), not_found=NOT_FOUND)
    return threat


def create_threat(db: Session, user: User, payload: ThreatCreate) -> Threat:
    ensure(subject_of(user), Action.THREAT_CREATE)
    _ensure_unique(db, code=payload.code, name=payload.name)
    threat = Threat(**payload.model_dump())
    db.add(threat)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=threat)
    db.commit()
    db.refresh(threat)
    return threat


def update_threat(db: Session, user: User, threat_id: int, payload: ThreatUpdate) -> Threat:
    threat = _get(db, threat_id)
    ensure(subject_of(user), Action.THREAT_READ, facts_of(threat), not_found=NOT_FOUND)
    ensure(subject_of(user), Action.THREAT_UPDATE, facts_of(threat))
    if threat.archived_at is not None:
        raise Conflict("Zagrożenie jest zarchiwizowane. Przywróć je, aby edytować")
    changes = payload.model_dump(exclude_unset=True)
    _ensure_unique(db, code=changes.get("code"), name=changes.get("name"), exclude_id=threat.id)

    before = audit.snapshot(threat)
    for field, value in changes.items():
        setattr(threat, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=threat, before=before)
    db.commit()
    db.refresh(threat)
    return threat


def set_archived(db: Session, user: User, threat_id: int, *, archived: bool) -> Threat:
    threat = _get(db, threat_id)
    ensure(subject_of(user), Action.THREAT_READ, facts_of(threat), not_found=NOT_FOUND)
    ensure(subject_of(user), Action.THREAT_ARCHIVE if archived else Action.THREAT_RESTORE, facts_of(threat))
    if archived and threat.archived_at is not None:
        raise Conflict("Zagrożenie jest już zarchiwizowane")
    if not archived and threat.archived_at is None:
        raise Conflict("Zagrożenie nie jest zarchiwizowane")

    before = audit.snapshot(threat)
    threat.archived_at = datetime.now(timezone.utc) if archived else None
    audit.record(db, actor=user, action=AuditAction.ARCHIVE if archived else AuditAction.RESTORE,
                 entity=threat, before=before)
    db.commit()
    db.refresh(threat)
    return threat


def present(threat: Threat, user: User) -> ThreatRead:
    """Odpowiedź API z polem `can` (uprawnienie silnika ∧ stan obiektu), jak w aktywach."""
    subject, facts = subject_of(user), facts_of(threat)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    can = {
        "edit": ok(Action.THREAT_UPDATE) and not facts.archived,
        "archive": ok(Action.THREAT_ARCHIVE) and not facts.archived,
        "restore": ok(Action.THREAT_RESTORE) and facts.archived,
    }
    return ThreatRead.model_validate(threat).model_copy(update={"can": can, "my_relation": []})
