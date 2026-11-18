"""Zastępstwa: przekazanie wybranych odpowiedzialności na czas nieobecności (nie ról).

Ustawia osoba zastępowana albo Risk Manager. Zastępca musi móc pełnić daną odpowiedzialność; zastępstwo nie
zmienia właścicieli obiektów i nie przechodzi dalej. Aktywność liczona z dat – wygasa samo.
"""
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.identity.dependencies import subject_of
from app.identity.models import Delegation, User
from app.identity.roles import ROLE_LABEL
from app.identity.schemas import DelegationCreate, DelegationRead
from app.permissions import Action, DelegationFacts
from app.permissions.responsibilities import RESPONSIBILITY_LABEL, Responsibility, can_hold

NOT_FOUND = "Nie znaleziono zastępstwa"


def facts_of(d: Delegation) -> DelegationFacts:
    return DelegationFacts(delegator_id=d.delegator_id, delegate_id=d.delegate_id, created_by_id=d.created_by_id)


def status_of(d: Delegation, today: date | None = None) -> str:
    day = today or date.today()
    if d.revoked_at is not None:
        return "revoked"
    if day < d.starts_on:
        return "planned"
    return "active" if day <= d.ends_on else "expired"


def _options():
    return (selectinload(Delegation.delegator), selectinload(Delegation.delegate),
            selectinload(Delegation.created_by), selectinload(Delegation.revoked_by))


def _get(db: Session, delegation_id: int, *, lock: bool = False) -> Delegation:
    query = (select(Delegation).where(Delegation.id == delegation_id).options(*_options())
             .execution_options(populate_existing=True))
    if lock:
        query = query.with_for_update(of=Delegation)
    found = db.scalar(query)
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _active_user(db: Session, user_id: int, who: str, field: str) -> User:
    person = db.get(User, user_id)
    if person is None:
        raise NotFound(f"{who} (user) nie istnieje")
    if not person.is_active:
        raise Unprocessable(f"{who}: konto jest nieaktywne", field=field)
    return person


def list_delegations(db: Session, user: User) -> list[Delegation]:
    subject = subject_of(user)
    ensure(subject, Action.DELEGATION_LIST)
    found = db.scalars(select(Delegation).options(*_options()).order_by(Delegation.id.desc())).all()
    return [d for d in found if permissions.authorize(subject, Action.DELEGATION_LIST, facts_of(d))]


def create(db: Session, user: User, payload: DelegationCreate) -> Delegation:
    delegator_id = payload.delegator_id or user.id
    ensure(subject_of(user), Action.DELEGATION_CREATE,
           DelegationFacts(delegator_id=delegator_id, delegate_id=payload.delegate_id, created_by_id=user.id))
    if payload.delegate_id == delegator_id:
        raise Unprocessable("Nie możesz zastępować samego siebie", field="delegate_id")
    if payload.starts_on < date.today():
        raise Unprocessable("Zastępstwo nie może zaczynać się w przeszłości", field="starts_on")
    _active_user(db, delegator_id, "Osoba zastępowana", "delegator_id")
    delegate = _active_user(db, payload.delegate_id, "Zastępca", "delegate_id")

    delegation = Delegation(
        delegator_id=delegator_id, delegate_id=delegate.id, covers_assets=payload.covers_assets,
        covers_risks=payload.covers_risks, covers_tasks=payload.covers_tasks, starts_on=payload.starts_on,
        ends_on=payload.ends_on, reason=payload.reason, created_by_id=user.id,
    )
    # Zastępca musi móc pełnić każdą przejmowaną odpowiedzialność (np. RM nie zastąpi właściciela ryzyka).
    for scope in delegation.scopes():
        responsibility = Responsibility(scope)
        if not can_hold(delegate.role, responsibility):
            raise Unprocessable(
                f"Rola „{ROLE_LABEL[delegate.role]}” nie może przejąć odpowiedzialności: "
                f"{RESPONSIBILITY_LABEL[responsibility]}",
                field="delegate_id",
            )
    db.add(delegation)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=delegation)
    db.commit()
    return _get(db, delegation.id)


def revoke(db: Session, user: User, delegation_id: int) -> Delegation:
    delegation = _get(db, delegation_id, lock=True)
    subject = subject_of(user)
    ensure(subject, Action.DELEGATION_LIST, facts_of(delegation), not_found=NOT_FOUND)
    ensure(subject, Action.DELEGATION_REVOKE, facts_of(delegation))
    if status_of(delegation) in ("revoked", "expired"):
        raise Conflict("Zastępstwo już nie obowiązuje")

    before = audit.snapshot(delegation)
    delegation.revoked_at = datetime.now(timezone.utc)
    delegation.revoked_by_id = user.id
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=delegation, before=before)
    db.commit()
    return _get(db, delegation.id)


def present(d: Delegation, user: User) -> DelegationRead:
    status = status_of(d)
    allowed = permissions.authorize(subject_of(user), Action.DELEGATION_REVOKE, facts_of(d)).allowed
    relation = [name for name, who in (("delegator", d.delegator_id), ("delegate", d.delegate_id)) if who == user.id]
    return DelegationRead(
        id=d.id, delegator_id=d.delegator_id, delegator_name=d.delegator.full_name, delegate_id=d.delegate_id,
        delegate_name=d.delegate.full_name, covers_assets=d.covers_assets, covers_risks=d.covers_risks,
        covers_tasks=d.covers_tasks, starts_on=d.starts_on, ends_on=d.ends_on, reason=d.reason, status=status,
        created_by_name=d.created_by.full_name, created_at=d.created_at,
        revoked_by_name=d.revoked_by.full_name if d.revoked_by else None, revoked_at=d.revoked_at,
        my_relation=relation, can={"revoke": allowed and status in ("planned", "active")},
    )
