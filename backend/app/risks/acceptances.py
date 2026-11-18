"""Akceptacja ryzyka: właściciel w granicach apetytu, zarząd ponad apetytem; przegląd, wygaśnięcie, cofnięcie.

Każda decyzja to rekord z wynikiem i apetytem z chwili wniosku. Status ważności zmienia się (przegląd,
wygaśnięcie, cofnięcie, zastąpienie), ale treść decyzji – nie.
"""
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.identity.dependencies import subject_of
from app.identity.models import Role, User
from app.permissions import AcceptanceFacts, Action
from app.risks import scoring, service, workflow
from app.risks import settings as risk_settings
from app.risks.models import AcceptanceStatus, Risk, RiskAcceptance, RiskStatus, TreatmentStrategy
from app.risks.schemas import (
    AcceptanceApprove, AcceptanceRead, AcceptanceReject, AcceptanceRequest, AcceptanceRevoke,
)

NOT_FOUND = "Nie znaleziono akceptacji"


def _other_board_members(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count()).select_from(User)
        .where(User.role == Role.BOARD, User.is_active.is_(True), User.id != user.id)
    ) or 0


def _facts(acceptance: RiskAcceptance, *, other_board: int = 1, governance: bool = False) -> AcceptanceFacts:
    # Oczekujący wniosek „wydał” jego autor (właściciel ryzyka) – może go wycofać.
    issuer = acceptance.decided_by_id if acceptance.status != AcceptanceStatus.PENDING else acceptance.requested_by_id
    return AcceptanceFacts(risk_owner_id=acceptance.risk.risk_owner_id, decided_by_id=issuer,
                           other_board_members=other_board, governance_confirmed=governance)


def _load_options():
    return (selectinload(RiskAcceptance.risk).selectinload(Risk.asset),
            selectinload(RiskAcceptance.risk).selectinload(Risk.threat),
            selectinload(RiskAcceptance.risk).selectinload(Risk.acceptances),
            selectinload(RiskAcceptance.settings), selectinload(RiskAcceptance.requested_by),
            selectinload(RiskAcceptance.decided_by), selectinload(RiskAcceptance.revoked_by),
            selectinload(RiskAcceptance.on_behalf_of))


def _get(db: Session, acceptance_id: int, *, lock: bool = False) -> RiskAcceptance:
    query = (select(RiskAcceptance).where(RiskAcceptance.id == acceptance_id).options(*_load_options())
             .execution_options(populate_existing=True))
    if lock:
        query = query.with_for_update(of=RiskAcceptance)
    found = db.scalar(query)
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _readable(db: Session, user: User, acceptance_id: int, *, lock: bool = False) -> RiskAcceptance:
    acceptance = _get(db, acceptance_id, lock=lock)
    ensure(subject_of(user), Action.ACCEPTANCE_HISTORY, service.facts_of(acceptance.risk), not_found=NOT_FOUND)
    return acceptance


def _lock_with_risk(db: Session, user: User, acceptance_id: int) -> tuple[RiskAcceptance, Risk]:
    """Blokady zawsze w tej samej kolejności: najpierw ryzyko, potem akceptacja (jak przy wniosku) – bez zakleszczeń."""
    risk_id = _readable(db, user, acceptance_id).risk_id
    risk = service._readable(db, user, risk_id, lock=True)
    return _get(db, acceptance_id, lock=True), risk


def _persist_expiry(db: Session, user: User, risk: Risk) -> None:
    """Wygasłą (po terminie) ważną akceptację zapisujemy jako wygasłą, zanim powstanie nowa (UNIQUE na aktywnych)."""
    for acceptance in risk.acceptances:
        if acceptance.status == AcceptanceStatus.VALID and service.acceptance_status(acceptance) == AcceptanceStatus.EXPIRED:
            before = audit.snapshot(acceptance)
            acceptance.status = AcceptanceStatus.EXPIRED
            audit.record(db, actor=user, action=AuditAction.UPDATE, entity=acceptance, before=before)


def _supersede_previous(db: Session, user: User, risk: Risk, keep: RiskAcceptance) -> None:
    """Nowa ważna akceptacja zastępuje poprzednią, która czekała na przegląd."""
    for acceptance in risk.acceptances:
        if acceptance.id != keep.id and acceptance.status == AcceptanceStatus.REVIEW_REQUIRED:
            before = audit.snapshot(acceptance)
            acceptance.status = AcceptanceStatus.SUPERSEDED
            audit.record(db, actor=user, action=AuditAction.UPDATE, entity=acceptance, before=before)


def _accept_risk(risk: Risk) -> None:
    if risk.status != RiskStatus.ACCEPTED:
        service._move(risk, RiskStatus.ACCEPTED)


# ───────────────────────────── Wniosek właściciela ─────────────────────────────
def request(db: Session, user: User, risk_id: int, payload: AcceptanceRequest) -> RiskAcceptance:
    risk = service._readable(db, user, risk_id, lock=True)
    granted = ensure(subject_of(user), Action.ACCEPTANCE_REQUEST, service.facts_of(risk))
    service._ensure_open(risk)
    if not risk.assessed:
        raise Conflict("Najpierw Risk Manager musi ocenić ryzyko")
    if risk.treatment != TreatmentStrategy.ACCEPT:
        raise Conflict("Akceptację składa się po wyborze strategii „akceptacja”")
    if payload.valid_until <= date.today():
        raise Unprocessable("Termin ważności akceptacji musi być w przyszłości", field="valid_until")
    _persist_expiry(db, user, risk)
    current = service.acceptance_status(service.current_acceptance(risk))
    if current in (AcceptanceStatus.PENDING, AcceptanceStatus.VALID):
        raise Conflict("Ryzyko ma już oczekującą albo ważną akceptację")

    cfg = risk_settings.current(db)
    score = workflow.accepted_score(risk.score, risk.residual_score)
    within = not scoring.is_above_appetite(score, cfg.appetite)
    acceptance = RiskAcceptance(
        risk_id=risk.id, accepted_score=score, settings_id=cfg.id, appetite=cfg.appetite, within_appetite=within,
        justification=payload.justification, controls=payload.controls, valid_until=payload.valid_until,
        requested_by_id=user.id, status=AcceptanceStatus.PENDING,
        on_behalf_of_id=granted.on_behalf_of,   # zastępca właściciela ryzyka działa w jego imieniu
    )
    if within:
        # W granicach apetytu właściciel ryzyka decyduje sam.
        acceptance.status = AcceptanceStatus.VALID
        acceptance.decided_by_id = user.id
        acceptance.decided_at = datetime.now(timezone.utc)
        acceptance.decision_basis = granted.basis
    db.add(acceptance)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict("Ryzyko ma już oczekującą albo ważną akceptację") from None
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=acceptance)
    if within:
        db.refresh(risk, ["acceptances"])
        _supersede_previous(db, user, risk, acceptance)
        before = audit.snapshot(risk)
        _accept_risk(risk)
        audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=before)
    db.commit()
    return _get(db, acceptance.id)


# ───────────────────────────── Decyzja zarządu ─────────────────────────────
def _decide(db: Session, user: User, acceptance_id: int, action: Action, approve: bool,
            note: str | None, governance: bool) -> RiskAcceptance:
    acceptance, risk = _lock_with_risk(db, user, acceptance_id)
    granted = ensure(subject_of(user), action,
                     _facts(acceptance, other_board=_other_board_members(db, user), governance=governance))
    if acceptance.status != AcceptanceStatus.PENDING:
        raise Conflict("Wniosek o akceptację został już rozpatrzony")
    if approve:
        service._ensure_open(risk)
        if risk.treatment != TreatmentStrategy.ACCEPT:
            raise Conflict("Właściciel ryzyka zmienił strategię – wniosek jest nieaktualny")

    before = audit.snapshot(acceptance)
    acceptance.decided_by_id = user.id
    acceptance.decided_at = datetime.now(timezone.utc)
    acceptance.decision_note = note
    acceptance.decision_basis = granted.basis
    acceptance.exception = granted.exception
    acceptance.status = AcceptanceStatus.VALID if approve else AcceptanceStatus.REJECTED
    audit.record(db, actor=user, action=AuditAction.APPROVE if approve else AuditAction.REJECT,
                 entity=acceptance, before=before)
    if approve:
        _supersede_previous(db, user, risk, acceptance)
        risk_before = audit.snapshot(risk)
        _accept_risk(risk)
        audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=risk_before)
    db.commit()
    return _get(db, acceptance.id)


def approve(db: Session, user: User, acceptance_id: int, payload: AcceptanceApprove) -> RiskAcceptance:
    return _decide(db, user, acceptance_id, Action.ACCEPTANCE_APPROVE, True, payload.note, payload.governance_exception)


def reject(db: Session, user: User, acceptance_id: int, payload: AcceptanceReject) -> RiskAcceptance:
    return _decide(db, user, acceptance_id, Action.ACCEPTANCE_REJECT, False, payload.note, payload.governance_exception)


# ───────────────────────────── Cofnięcie ─────────────────────────────
def revoke(db: Session, user: User, acceptance_id: int, payload: AcceptanceRevoke) -> RiskAcceptance:
    acceptance, risk = _lock_with_risk(db, user, acceptance_id)
    ensure(subject_of(user), Action.ACCEPTANCE_REVOKE, _facts(acceptance))
    if acceptance.status not in service.CURRENT_ACCEPTANCE:
        raise Conflict("Akceptacja nie obowiązuje – nie ma czego cofać")
    if risk.status == RiskStatus.CLOSED:
        raise Conflict("Ryzyko jest zamknięte")

    before = audit.snapshot(acceptance)
    acceptance.status = AcceptanceStatus.REVOKED
    acceptance.revoked_by_id = user.id
    acceptance.revoked_at = datetime.now(timezone.utc)
    acceptance.revoke_reason = payload.reason
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=acceptance, before=before)
    if risk.status == RiskStatus.ACCEPTED:
        # Bez akceptacji ryzyko wraca do decyzji o postępowaniu.
        risk_before = audit.snapshot(risk)
        service._move(risk, RiskStatus.ASSESSED)
        audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=risk_before)
    db.commit()
    return _get(db, acceptance.id)


# ───────────────────────────── Zmiana apetytu ─────────────────────────────
def review_after_new_appetite(db: Session, user: User, appetite: int) -> int:
    """Nowa wersja apetytu: akceptacje w granicach starego apetytu, które go teraz przekraczają, do przeglądu."""
    changed = 0
    for acceptance in db.scalars(select(RiskAcceptance).where(RiskAcceptance.status == AcceptanceStatus.VALID)).all():
        reason = workflow.review_after_appetite(acceptance.accepted_score, acceptance.within_appetite, appetite)
        if reason:
            before = audit.snapshot(acceptance)
            acceptance.status = AcceptanceStatus.REVIEW_REQUIRED
            acceptance.review_reason = reason
            audit.record(db, actor=user, action=AuditAction.UPDATE, entity=acceptance, before=before)
            changed += 1
    return changed


# ───────────────────────────── Odczyt ─────────────────────────────
def list_for_risk(db: Session, user: User, risk_id: int) -> list[AcceptanceRead]:
    risk = service._get(db, risk_id)
    ensure(subject_of(user), Action.ACCEPTANCE_HISTORY, service.facts_of(risk), not_found=service.NOT_FOUND)
    found = db.scalars(select(RiskAcceptance).where(RiskAcceptance.risk_id == risk.id)
                       .options(*_load_options()).order_by(RiskAcceptance.id.desc())).all()
    return present_many(db, found, user)


def list_all(db: Session, user: User, *, status: AcceptanceStatus | None, exception_only: bool) -> list[AcceptanceRead]:
    """Kolejki: wnioski do zarządu (pending), przeglądy (review_required, expired), wyjątki governance (audytor)."""
    subject = subject_of(user)
    ensure(subject, Action.ACCEPTANCE_LIST)
    query = select(RiskAcceptance).options(*_load_options()).order_by(RiskAcceptance.id.desc())
    if exception_only:
        query = query.where(RiskAcceptance.exception.is_not(None))
    visible = [a for a in db.scalars(query).all()
               if permissions.authorize(subject, Action.ACCEPTANCE_HISTORY, service.facts_of(a.risk))]
    if status is not None:
        visible = [a for a in visible if service.acceptance_status(a) == status]
    return present_many(db, visible, user)


def present(acceptance: RiskAcceptance, user: User, other_board: int) -> AcceptanceRead:
    subject = subject_of(user)
    status = service.acceptance_status(acceptance)
    pending = acceptance.status == AcceptanceStatus.PENDING
    risk_open = acceptance.risk.status != RiskStatus.CLOSED

    def ok(action: Action, governance: bool = False) -> bool:
        facts = _facts(acceptance, other_board=other_board, governance=governance)
        return permissions.authorize(subject, action, facts).allowed

    can = {
        "approve": pending and risk_open and ok(Action.ACCEPTANCE_APPROVE),
        "reject": pending and ok(Action.ACCEPTANCE_REJECT),
        # Jedyny członek zarządu przy własnym ryzyku: decyzja możliwa tylko z jawnym wyjątkiem governance.
        "approve_governance": pending and risk_open and not ok(Action.ACCEPTANCE_APPROVE)
        and ok(Action.ACCEPTANCE_APPROVE, governance=True),
        "revoke": acceptance.status in service.CURRENT_ACCEPTANCE and risk_open and ok(Action.ACCEPTANCE_REVOKE),
    }
    return AcceptanceRead(
        id=acceptance.id, risk_id=acceptance.risk_id, asset_name=acceptance.risk.asset.name,
        threat_name=acceptance.risk.threat.name, status=status, accepted_score=acceptance.accepted_score,
        appetite=acceptance.appetite, settings_version=acceptance.settings.version,
        within_appetite=acceptance.within_appetite, justification=acceptance.justification,
        controls=acceptance.controls, valid_until=acceptance.valid_until,
        requested_by_name=acceptance.requested_by.full_name, requested_at=acceptance.requested_at,
        decided_by_name=acceptance.decided_by.full_name if acceptance.decided_by else None,
        decided_at=acceptance.decided_at, decision_note=acceptance.decision_note, exception=acceptance.exception,
        review_reason=acceptance.review_reason,
        on_behalf_of_name=acceptance.on_behalf_of.full_name if acceptance.on_behalf_of else None,
        revoked_by_name=acceptance.revoked_by.full_name if acceptance.revoked_by else None,
        revoked_at=acceptance.revoked_at, revoke_reason=acceptance.revoke_reason, can=can,
    )


def present_many(db: Session, items: list[RiskAcceptance], user: User) -> list[AcceptanceRead]:
    other_board = _other_board_members(db, user)
    return [present(a, user, other_board) for a in items]


def present_one(db: Session, acceptance: RiskAcceptance, user: User) -> AcceptanceRead:
    return present(acceptance, user, _other_board_members(db, user))
