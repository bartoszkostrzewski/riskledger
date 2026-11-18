"""Plany mitygacji: tworzy i weryfikuje Risk Manager, realizuje wykonawca.

Cykl: assigned → in_progress → submitted → verified; odrzucenie: submitted → rejected → (in_progress) → submitted.
Kolejność sprawdzeń: odczyt (cudzy plan = 404) → uprawnienie (403) → stan obiektu (409).
"""
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core import listing
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.core.listing import Page
from app.identity.dependencies import subject_of
from app.identity.models import Role, User
from app.identity.roles import ROLE_LABEL
from app.permissions import Action, PlanFacts
from app.permissions.responsibilities import Responsibility, can_hold, eligible_label
from app.risks import annex_a
from app.risks.models import (
    MitigationPlan, PlanStatus, PlanSubmission, Risk, RiskStatus, SubmissionDecision,
)
from app.risks.schemas import (
    PlanCancel, PlanCreate, PlanRead, PlanUpdate, ReviewApprove, ReviewReject, SubmissionCreate, SubmissionRead,
)
from app.risks.service import NOT_FOUND as RISK_NOT_FOUND, facts_of as risk_facts

NOT_FOUND = "Nie znaleziono planu"
STARTABLE = frozenset({PlanStatus.ASSIGNED, PlanStatus.REJECTED})
SUBMITTABLE = frozenset({PlanStatus.ASSIGNED, PlanStatus.IN_PROGRESS, PlanStatus.REJECTED})
# Zakończone: zweryfikowane albo anulowane. Takich zadań nie da się już zmieniać.
FINISHED = frozenset({PlanStatus.VERIFIED, PlanStatus.CANCELLED})


def other_risk_managers(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count()).select_from(User)
        .where(User.role == Role.RISK_MANAGER, User.is_active.is_(True), User.id != user.id)
    ) or 0


def facts_of(plan: MitigationPlan, other_rms: int = 1) -> PlanFacts:
    return PlanFacts(
        responsible_id=plan.responsible_id, risk_owner_id=plan.risk.risk_owner_id,
        asset_owner_id=plan.risk.asset.owner_id, other_risk_managers=other_rms,
    )


def _load_options():
    return (selectinload(MitigationPlan.risk).selectinload(Risk.asset),
            selectinload(MitigationPlan.risk).selectinload(Risk.threat),
            selectinload(MitigationPlan.responsible), selectinload(MitigationPlan.created_by),
            selectinload(MitigationPlan.cancelled_by),
            selectinload(MitigationPlan.submissions))


def _get(db: Session, plan_id: int, *, lock: bool = False) -> MitigationPlan:
    # populate_existing: odpowiedź po zapisie ma świeże relacje (np. nowego wykonawcę), patrz risks/service._get.
    query = (select(MitigationPlan).where(MitigationPlan.id == plan_id).options(*_load_options())
             .execution_options(populate_existing=True))
    if lock:
        # Zmiany statusu idą po kolei: dwóch RM nie rozpatrzy tego samego zgłoszenia.
        query = query.with_for_update(of=MitigationPlan)
    plan = db.scalar(query)
    if plan is None:
        raise NotFound(NOT_FOUND)
    return plan


def _readable(db: Session, user: User, plan_id: int, *, lock: bool = False) -> MitigationPlan:
    plan = _get(db, plan_id, lock=lock)
    ensure(subject_of(user), Action.PLAN_READ, facts_of(plan), not_found=NOT_FOUND)
    return plan


def _risk_open(risk: Risk) -> bool:
    return risk.status != RiskStatus.CLOSED and risk.asset.archived_at is None


def _ensure_risk_open(risk: Risk) -> None:
    if not _risk_open(risk):
        raise Conflict("Ryzyko jest zamknięte albo jego aktywo zarchiwizowane – planu nie można zmieniać")


def _ensure_assignable(db: Session, user_id: int | None) -> None:
    if user_id is None:
        return
    person = db.get(User, user_id)
    if person is None:
        raise NotFound("Wykonawca (user) nie istnieje")
    if not person.is_active:
        raise Unprocessable("Wykonawcą nie może być nieaktywne konto", field="responsible_id")
    if not can_hold(person.role, Responsibility.ASSIGNEE):
        raise Unprocessable(
            f"Wykonawcą zadania może być: {eligible_label(Responsibility.ASSIGNEE)}. "
            f"Rola „{ROLE_LABEL[person.role]}” nie może realizować zadań",
            field="responsible_id",
        )


def _pending_submission(plan: MitigationPlan) -> PlanSubmission | None:
    return next((s for s in reversed(plan.submissions) if s.decision is None), None)


# ───────────────────────────── Odczyt ─────────────────────────────
def list_plans(
    db: Session, user: User, *, risk_id: int | None, responsible_id: int | None, status: PlanStatus | None,
    overdue: bool | None,
) -> list[MitigationPlan]:
    subject = subject_of(user)
    ensure(subject, Action.PLAN_LIST)
    query = select(MitigationPlan).options(*_load_options()).order_by(MitigationPlan.id)
    if risk_id is not None:
        query = query.where(MitigationPlan.risk_id == risk_id)
    if responsible_id is not None:
        query = query.where(MitigationPlan.responsible_id == responsible_id)
    if status is not None:
        query = query.where(MitigationPlan.status == status)
    today = date.today()
    return [
        p for p in db.scalars(query).all()
        if permissions.authorize(subject, Action.PLAN_READ, facts_of(p))
        and (overdue is None or is_overdue(p, today) is overdue)
    ]


STATUS_RANK = {s: i for i, s in enumerate(PlanStatus)}
SORT_KEYS = {
    "title": lambda p: p.title.casefold(),
    "asset": lambda p: (p.asset_name.casefold(), p.threat_name.casefold()),
    "due_date": lambda p: p.due_date,
    "status": lambda p: STATUS_RANK[p.status],
    "responsible": lambda p: p.responsible_name.casefold() if p.responsible_name else None,
}


def browse_plans(
    db: Session, user: User, *, risk_id: int | None, responsible_id: int | None, status: PlanStatus | None,
    overdue: bool | None, open_only: bool, q: str | None, mine: bool, sort: str, skip: int, limit: int,
) -> Page[PlanRead]:
    """Lista zadań: filtry, sortowanie i strona liczone po filtrze uprawnień. `mine` = jestem wykonawcą."""
    found = [
        p for p in list_plans(db, user, risk_id=risk_id, responsible_id=responsible_id, status=status, overdue=overdue)
        if (not open_only or p.status not in FINISHED)
        and listing.matches(q, p.title, p.risk.asset.name, p.risk.threat.name, p.annex_a_control)
    ]
    presented = [p for p in present_many(db, found, user) if not mine or "assignee" in p.my_relation]
    return listing.paginate(presented, sort=sort, keys=SORT_KEYS, skip=skip, limit=limit)


def get_plan(db: Session, user: User, plan_id: int) -> MitigationPlan:
    return _readable(db, user, plan_id)


def list_submissions(db: Session, user: User, plan_id: int) -> list[SubmissionRead]:
    plan = _get(db, plan_id)
    ensure(subject_of(user), Action.PLAN_HISTORY, facts_of(plan), not_found=NOT_FOUND)
    entries = db.scalars(
        select(PlanSubmission).where(PlanSubmission.plan_id == plan.id)
        .options(selectinload(PlanSubmission.submitted_by), selectinload(PlanSubmission.decided_by),
                 selectinload(PlanSubmission.on_behalf_of))
        .order_by(PlanSubmission.id.desc())
    ).all()
    return [_present_submission(s) for s in entries]


# ───────────────────────────── Zapis (Risk Manager) ─────────────────────────────
def create_plan(db: Session, user: User, risk_id: int, payload: PlanCreate) -> MitigationPlan:
    subject = subject_of(user)
    risk = db.scalar(select(Risk).where(Risk.id == risk_id)
                     .options(selectinload(Risk.asset), selectinload(Risk.threat)))
    if risk is None:
        raise NotFound(RISK_NOT_FOUND)
    ensure(subject, Action.RISK_READ, risk_facts(risk), not_found=RISK_NOT_FOUND)
    ensure(subject, Action.PLAN_CREATE)
    _ensure_risk_open(risk)
    _ensure_assignable(db, payload.responsible_id)

    plan = MitigationPlan(risk_id=risk.id, created_by_id=user.id, status=PlanStatus.ASSIGNED, **payload.model_dump())
    db.add(plan)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=plan)
    db.commit()
    return _get(db, plan.id)


def update_plan(db: Session, user: User, plan_id: int, payload: PlanUpdate) -> MitigationPlan:
    plan = _readable(db, user, plan_id, lock=True)
    ensure(subject_of(user), Action.PLAN_UPDATE, facts_of(plan))
    _ensure_risk_open(plan.risk)
    if plan.status in FINISHED:
        raise Conflict("Zadanie jest zakończone (zweryfikowane albo anulowane) – nie można go zmieniać")
    changes = payload.model_dump(exclude_unset=True)
    if "responsible_id" in changes and changes["responsible_id"] != plan.responsible_id:
        if plan.status == PlanStatus.SUBMITTED:
            raise Conflict("Zgłoszenie czeka na weryfikację. Rozpatrz je przed zmianą wykonawcy")
        _ensure_assignable(db, changes["responsible_id"])

    before = audit.snapshot(plan)
    for field, value in changes.items():
        setattr(plan, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=plan, before=before)
    db.commit()
    return _get(db, plan.id)


# ───────────────────────────── Zapis (wykonawca) ─────────────────────────────
def start_plan(db: Session, user: User, plan_id: int) -> MitigationPlan:
    plan = _readable(db, user, plan_id, lock=True)
    ensure(subject_of(user), Action.PLAN_START, facts_of(plan))
    _ensure_risk_open(plan.risk)
    if plan.status not in STARTABLE:
        raise Conflict("Zadanie można rozpocząć tylko, gdy jest przypisane albo odrzucone do poprawy")

    before = audit.snapshot(plan)
    plan.status = PlanStatus.IN_PROGRESS
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=plan, before=before)
    db.commit()
    return _get(db, plan.id)


def submit_plan(db: Session, user: User, plan_id: int, payload: SubmissionCreate) -> MitigationPlan:
    plan = _readable(db, user, plan_id, lock=True)
    granted = ensure(subject_of(user), Action.PLAN_SUBMIT, facts_of(plan))
    _ensure_risk_open(plan.risk)
    if plan.status not in SUBMITTABLE:
        raise Conflict("Zgłoszenie już czeka na weryfikację albo zadanie jest zweryfikowane")

    submission = PlanSubmission(plan_id=plan.id, evidence=payload.evidence, submitted_by_id=user.id,
                                on_behalf_of_id=granted.on_behalf_of)
    db.add(submission)
    before = audit.snapshot(plan)
    plan.status = PlanStatus.SUBMITTED
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=submission)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=plan, before=before)
    db.commit()
    return _get(db, plan.id)


# ───────────────────────────── Weryfikacja (Risk Manager) ─────────────────────────────
def _review(db: Session, user: User, plan_id: int, action: Action, decision: SubmissionDecision,
            note: str | None) -> MitigationPlan:
    plan = _readable(db, user, plan_id, lock=True)
    granted = ensure(subject_of(user), action, facts_of(plan, other_risk_managers(db, user)))
    _ensure_risk_open(plan.risk)
    submission = _pending_submission(plan)
    if plan.status != PlanStatus.SUBMITTED or submission is None:
        raise Conflict("Brak zgłoszenia wykonania do rozpatrzenia")

    submission_before, plan_before = audit.snapshot(submission), audit.snapshot(plan)
    now = datetime.now(timezone.utc)
    submission.decision = decision
    submission.decided_by_id = user.id
    submission.decided_at = now
    submission.decision_note = note
    submission.decision_basis = granted.basis
    submission.exception = granted.exception
    if decision == SubmissionDecision.VERIFIED:
        plan.status = PlanStatus.VERIFIED
        plan.completed_at = now.date()
    else:
        plan.status = PlanStatus.REJECTED
    audit.record(db, actor=user, action=AuditAction.APPROVE if decision == SubmissionDecision.VERIFIED
                 else AuditAction.REJECT, entity=submission, before=submission_before)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=plan, before=plan_before)
    db.commit()
    return _get(db, plan.id)


def verify_plan(db: Session, user: User, plan_id: int, payload: ReviewApprove) -> MitigationPlan:
    return _review(db, user, plan_id, Action.PLAN_VERIFY, SubmissionDecision.VERIFIED, payload.note)


def reject_plan(db: Session, user: User, plan_id: int, payload: ReviewReject) -> MitigationPlan:
    return _review(db, user, plan_id, Action.PLAN_REJECT, SubmissionDecision.REJECTED, payload.note)


def cancel_plan(db: Session, user: User, plan_id: int, payload: PlanCancel) -> MitigationPlan:
    """Risk Manager anuluje niezakończone zadanie z uzasadnieniem; zadanie zostaje w historii.

    Zarchiwizowane aktywo nie blokuje anulowania (zamknięte ryzyko – tak, ono jest tylko do odczytu).
    """
    plan = _readable(db, user, plan_id, lock=True)
    ensure(subject_of(user), Action.PLAN_CANCEL, facts_of(plan))
    if plan.risk.status == RiskStatus.CLOSED:
        raise Conflict("Ryzyko jest zamknięte – jego zadań nie można zmieniać")
    if plan.status in FINISHED:
        raise Conflict("Zadanie jest już zakończone (zweryfikowane albo anulowane)")

    before = audit.snapshot(plan)
    plan.status = PlanStatus.CANCELLED
    plan.cancelled_at = datetime.now(timezone.utc)
    plan.cancelled_by_id = user.id
    plan.cancel_reason = payload.reason
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=plan, before=before)
    db.commit()
    return _get(db, plan.id)


# ───────────────────────────── Odpowiedź ─────────────────────────────
def is_overdue(plan: MitigationPlan, today: date) -> bool:
    return plan.due_date is not None and plan.due_date < today and plan.status not in FINISHED


def present(plan: MitigationPlan, user: User, other_rms: int) -> PlanRead:
    """Odpowiedź z `my_relation` i `can` (uprawnienie silnika ∧ stan zadania)."""
    subject, facts = subject_of(user), facts_of(plan, other_rms)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    open_ = _risk_open(plan.risk)
    can = {
        "edit": ok(Action.PLAN_UPDATE) and open_ and plan.status not in FINISHED,
        "start": ok(Action.PLAN_START) and open_ and plan.status in STARTABLE,
        "submit": ok(Action.PLAN_SUBMIT) and open_ and plan.status in SUBMITTABLE,
        "verify": ok(Action.PLAN_VERIFY) and open_ and plan.status == PlanStatus.SUBMITTED,
        "reject": ok(Action.PLAN_REJECT) and open_ and plan.status == PlanStatus.SUBMITTED,
        # Anulowanie także przy zarchiwizowanym aktywie – to droga do zamknięcia ryzyka „przestało istnieć”.
        "cancel": ok(Action.PLAN_CANCEL) and plan.risk.status != RiskStatus.CLOSED and plan.status not in FINISHED,
    }
    pairs = (("assignee", plan.responsible_id), ("risk_owner", plan.risk.risk_owner_id),
             ("asset_owner", plan.risk.asset.owner_id))
    relation = [name for name, who in pairs if who == user.id]
    if any((name, who) in subject.substitutes for name, who in pairs):
        relation.append("delegate")
    control = annex_a.get(plan.annex_a_control) if plan.annex_a_control else None
    verified = next((s for s in reversed(plan.submissions) if s.decision == SubmissionDecision.VERIFIED), None)
    return PlanRead(
        id=plan.id, risk_id=plan.risk_id, asset_name=plan.risk.asset.name, threat_name=plan.risk.threat.name,
        title=plan.title, description=plan.description, annex_a_control=plan.annex_a_control,
        annex_a_title=control.title if control else None, status=plan.status,
        responsible_id=plan.responsible_id, responsible_name=plan.responsible.full_name if plan.responsible else None,
        due_date=plan.due_date, overdue=is_overdue(plan, date.today()), completed_at=plan.completed_at,
        created_by_name=plan.created_by.full_name if plan.created_by else None, created_at=plan.created_at,
        verification_exception=verified.exception if verified else None,
        cancelled_at=plan.cancelled_at, cancelled_by_name=plan.cancelled_by.full_name if plan.cancelled_by else None,
        cancel_reason=plan.cancel_reason, my_relation=relation, can=can,
    )


def present_many(db: Session, plans: list[MitigationPlan], user: User) -> list[PlanRead]:
    others = other_risk_managers(db, user)
    return [present(p, user, others) for p in plans]


def present_one(db: Session, plan: MitigationPlan, user: User) -> PlanRead:
    return present(plan, user, other_risk_managers(db, user))


def _present_submission(s: PlanSubmission) -> SubmissionRead:
    return SubmissionRead(
        id=s.id, evidence=s.evidence, submitted_by_id=s.submitted_by_id, submitted_by_name=s.submitted_by.full_name,
        submitted_at=s.submitted_at, decision=s.decision, decided_by_id=s.decided_by_id,
        decided_by_name=s.decided_by.full_name if s.decided_by else None, decided_at=s.decided_at,
        decision_note=s.decision_note, exception=s.exception,
        on_behalf_of_name=s.on_behalf_of.full_name if s.on_behalf_of else None,
    )
