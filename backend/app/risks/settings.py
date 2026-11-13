"""Apetyt na ryzyko i progi poziomów: wersje proponuje Risk Manager, zatwierdza zarząd.

Obowiązuje zatwierdzona wersja o najwyższym numerze. Zatwierdzonych wersji się nie zmienia –
każda zmiana to nowa wersja, więc zawsze wiadomo, jakie kryteria obowiązywały w chwili decyzji.
"""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action
from app.risks.models import RiskSettings, SettingsStatus
from app.risks.schemas import SettingsDecision, SettingsProposal, SettingsRead, SettingsRejection

NOT_FOUND = "Nie znaleziono wersji apetytu"
PENDING_EXISTS = "Wniosek o zmianę apetytu już czeka na decyzję zarządu"


def current(db: Session) -> RiskSettings:
    """Obowiązująca wersja. Jej brak to błąd wdrożenia (wersja 1 powstaje w migracji)."""
    settings = db.scalar(
        select(RiskSettings).where(RiskSettings.status == SettingsStatus.APPROVED)
        .order_by(RiskSettings.version.desc()).limit(1)
    )
    if settings is None:
        raise RuntimeError("Brak zatwierdzonej wersji apetytu na ryzyko (risk_settings) – uruchom migracje")
    return settings


def get_current(db: Session, user: User) -> RiskSettings:
    ensure(subject_of(user), Action.RISK_SETTINGS_READ)
    return current(db)


def list_versions(db: Session, user: User) -> list[RiskSettings]:
    ensure(subject_of(user), Action.RISK_SETTINGS_HISTORY)
    return db.scalars(
        select(RiskSettings).options(selectinload(RiskSettings.requested_by), selectinload(RiskSettings.decided_by))
        .order_by(RiskSettings.id.desc())
    ).all()


def propose(db: Session, user: User, payload: SettingsProposal) -> RiskSettings:
    ensure(subject_of(user), Action.RISK_SETTINGS_PROPOSE)
    active = current(db)
    values = payload.model_dump(exclude={"justification"})
    if all(getattr(active, k) == v for k, v in values.items()):
        raise Unprocessable("Wniosek nie zmienia ani apetytu, ani progów")
    if db.scalar(select(RiskSettings.id).where(RiskSettings.status == SettingsStatus.PENDING)) is not None:
        raise Conflict(PENDING_EXISTS)

    proposal = RiskSettings(**payload.model_dump(), status=SettingsStatus.PENDING, requested_by_id=user.id)
    db.add(proposal)
    try:
        db.flush()
    except IntegrityError:
        # Dwa równoległe wnioski: częściowy indeks unikalny przepuszcza jeden.
        db.rollback()
        raise Conflict(PENDING_EXISTS) from None
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=proposal)
    db.commit()
    return _get(db, proposal.id)


def _get(db: Session, settings_id: int, *, lock: bool = False) -> RiskSettings:
    query = (select(RiskSettings).where(RiskSettings.id == settings_id)
             .options(selectinload(RiskSettings.requested_by), selectinload(RiskSettings.decided_by)))
    if lock:
        query = query.with_for_update(of=RiskSettings)
    found = db.scalar(query)
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _decide(db: Session, user: User, settings_id: int, action: Action, approve: bool, note: str | None) -> RiskSettings:
    ensure(subject_of(user), action)
    proposal = _get(db, settings_id, lock=True)
    if proposal.status != SettingsStatus.PENDING:
        raise Conflict("Wniosek został już rozpatrzony")

    before = audit.snapshot(proposal)
    proposal.decided_by_id = user.id
    proposal.decided_at = datetime.now(timezone.utc)
    proposal.decision_note = note
    if approve:
        # Numer nadawany przy zatwierdzeniu; UNIQUE na version chroni przed dwoma takimi samymi numerami.
        proposal.version = (db.scalar(select(func.max(RiskSettings.version))) or 0) + 1
        proposal.status = SettingsStatus.APPROVED
        # Import lokalny: acceptances korzysta z serwisu ryzyk, który importuje ten moduł.
        from app.risks.acceptances import review_after_new_appetite
        db.flush()
        review_after_new_appetite(db, user, proposal.appetite)
    else:
        proposal.status = SettingsStatus.REJECTED
    audit.record(db, actor=user, action=AuditAction.APPROVE if approve else AuditAction.REJECT,
                 entity=proposal, before=before)
    db.commit()
    return _get(db, proposal.id)


def approve(db: Session, user: User, settings_id: int, payload: SettingsDecision) -> RiskSettings:
    return _decide(db, user, settings_id, Action.RISK_SETTINGS_APPROVE, True, payload.note)


def reject(db: Session, user: User, settings_id: int, payload: SettingsRejection) -> RiskSettings:
    return _decide(db, user, settings_id, Action.RISK_SETTINGS_REJECT, False, payload.note)


def present(item: RiskSettings, user: User, current_id: int) -> SettingsRead:
    subject = subject_of(user)
    pending = item.status == SettingsStatus.PENDING
    can = {
        "approve": pending and permissions.authorize(subject, Action.RISK_SETTINGS_APPROVE).allowed,
        "reject": pending and permissions.authorize(subject, Action.RISK_SETTINGS_REJECT).allowed,
    }
    return SettingsRead(
        id=item.id, version=item.version, appetite=item.appetite, low_max=item.low_max, medium_max=item.medium_max,
        high_max=item.high_max, justification=item.justification, status=item.status, current=item.id == current_id,
        requested_by_name=item.requested_by.full_name if item.requested_by else None, requested_at=item.requested_at,
        decided_by_name=item.decided_by.full_name if item.decided_by else None, decided_at=item.decided_at,
        decision_note=item.decision_note, can=can,
    )


def present_one(db: Session, item: RiskSettings, user: User) -> SettingsRead:
    return present(item, user, current(db).id)
