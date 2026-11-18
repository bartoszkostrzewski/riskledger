"""Rejestr ustaleń audytowych: audytor zgłasza, Risk Manager wyznacza działanie korygujące, odpowiedzialny
je wykonuje, a audytor INNY niż zgłaszający zamyka ustalenie albo odrzuca wykonanie (bez wyjątku).

Kolejność sprawdzeń: odczyt (cudze = 404) → uprawnienie (403) → stan (409).
"""
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.assets.models import Asset
from app.audit import finding_rules
from app.audit import service as audit
from app.audit.models import AuditAction, AuditFinding, AuditLog, FindingStatus
from app.audit.schemas import FindingClose, FindingCreate, FindingPlan, FindingRead, FindingReject, FindingReport
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.identity.dependencies import subject_of
from app.identity.models import Role, User
from app.identity.roles import ROLE_LABEL
from app.permissions import Action, FindingFacts
from app.permissions.responsibilities import RESPONSIBILITY_LABEL, Responsibility, can_hold
from app.risks import annex_a
from app.risks.models import Risk

NOT_FOUND = "Nie znaleziono ustalenia"


def facts_of(f: AuditFinding) -> FindingFacts:
    return FindingFacts(reported_by_id=f.reported_by_id, action_owner_id=f.action_owner_id)


def _options():
    return (selectinload(AuditFinding.asset), selectinload(AuditFinding.risk).selectinload(Risk.asset),
            selectinload(AuditFinding.risk).selectinload(Risk.threat), selectinload(AuditFinding.reported_by),
            selectinload(AuditFinding.action_owner), selectinload(AuditFinding.response_by),
            selectinload(AuditFinding.response_on_behalf_of), selectinload(AuditFinding.closed_by))


def _get(db: Session, finding_id: int, *, lock: bool = False) -> AuditFinding:
    query = (select(AuditFinding).where(AuditFinding.id == finding_id).options(*_options())
             .execution_options(populate_existing=True))
    if lock:
        query = query.with_for_update(of=AuditFinding)
    found = db.scalar(query)
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def _readable(db: Session, user: User, finding_id: int, *, lock: bool = False) -> AuditFinding:
    finding = _get(db, finding_id, lock=lock)
    ensure(subject_of(user), Action.FINDING_READ, facts_of(finding), not_found=NOT_FOUND)
    return finding


def _move(finding: AuditFinding, target: FindingStatus) -> None:
    try:
        finding_rules.check_transition(finding.status.value, target.value, finding.classification.value)
    except finding_rules.FindingTransitionError as exc:
        raise Conflict(str(exc)) from None
    finding.status = target


# ───────────────────────────── Odczyt ─────────────────────────────
def list_findings(db: Session, user: User) -> list[AuditFinding]:
    subject = subject_of(user)
    ensure(subject, Action.FINDING_LIST)
    found = db.scalars(select(AuditFinding).options(*_options()).order_by(AuditFinding.id.desc())).all()
    return [f for f in found if permissions.authorize(subject, Action.FINDING_READ, facts_of(f))]


def get_finding(db: Session, user: User, finding_id: int) -> AuditFinding:
    return _readable(db, user, finding_id)


# ───────────────────────────── Zapis ─────────────────────────────
def create(db: Session, user: User, payload: FindingCreate) -> AuditFinding:
    ensure(subject_of(user), Action.FINDING_CREATE)
    if payload.asset_id is not None and db.get(Asset, payload.asset_id) is None:
        raise NotFound("Nie znaleziono aktywa")
    if payload.risk_id is not None and db.get(Risk, payload.risk_id) is None:
        raise NotFound("Nie znaleziono ryzyka")
    finding = AuditFinding(**payload.model_dump(), reported_by_id=user.id, status=FindingStatus.OPEN)
    db.add(finding)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=finding)
    db.commit()
    return _get(db, finding.id)


def plan(db: Session, user: User, finding_id: int, payload: FindingPlan) -> AuditFinding:
    finding = _readable(db, user, finding_id, lock=True)
    ensure(subject_of(user), Action.FINDING_PLAN, facts_of(finding))
    owner = db.get(User, payload.action_owner_id)
    if owner is None:
        raise NotFound("Odpowiedzialny (user) nie istnieje")
    if not owner.is_active:
        raise Unprocessable("Odpowiedzialny: konto jest nieaktywne", field="action_owner_id")
    if not can_hold(owner.role, Responsibility.ASSIGNEE):
        raise Unprocessable(
            f"Rola „{ROLE_LABEL[owner.role]}” nie może być odpowiedzialna za działanie "
            f"({RESPONSIBILITY_LABEL[Responsibility.ASSIGNEE]})",
            field="action_owner_id",
        )

    before = audit.snapshot(finding)
    _move(finding, FindingStatus.ACTION_PLANNED)
    finding.corrective_action = payload.corrective_action
    finding.action_owner_id = owner.id
    finding.action_due_date = payload.action_due_date
    finding.action_planned_by_id = user.id
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=finding, before=before)
    db.commit()
    return _get(db, finding.id)


def report(db: Session, user: User, finding_id: int, payload: FindingReport) -> AuditFinding:
    finding = _readable(db, user, finding_id, lock=True)
    granted = ensure(subject_of(user), Action.FINDING_REPORT, facts_of(finding))
    before = audit.snapshot(finding)
    _move(finding, FindingStatus.ACTION_DONE)
    finding.response = payload.response
    finding.response_by_id = user.id
    finding.response_on_behalf_of_id = granted.on_behalf_of
    finding.response_at = datetime.now(timezone.utc)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=finding, before=before)
    db.commit()
    return _get(db, finding.id)


def close(db: Session, user: User, finding_id: int, payload: FindingClose) -> AuditFinding:
    finding = _readable(db, user, finding_id, lock=True)
    ensure(subject_of(user), Action.FINDING_CLOSE, facts_of(finding))
    before = audit.snapshot(finding)
    _move(finding, FindingStatus.CLOSED)
    finding.closed_by_id = user.id
    finding.closed_at = datetime.now(timezone.utc)
    finding.close_note = payload.note
    audit.record(db, actor=user, action=AuditAction.APPROVE, entity=finding, before=before)
    db.commit()
    return _get(db, finding.id)


def reject(db: Session, user: User, finding_id: int, payload: FindingReject) -> AuditFinding:
    finding = _readable(db, user, finding_id, lock=True)
    ensure(subject_of(user), Action.FINDING_REJECT, facts_of(finding))
    before = audit.snapshot(finding)
    if finding.status != FindingStatus.ACTION_DONE:
        raise Conflict("Odrzucić można tylko zgłoszone wykonanie działania")
    _move(finding, FindingStatus.ACTION_PLANNED)
    finding.review_note = payload.note
    audit.record(db, actor=user, action=AuditAction.REJECT, entity=finding, before=before)
    db.commit()
    return _get(db, finding.id)


# ───────────────────────────── Konflikt interesów ─────────────────────────────
def _was_owner(db: Session, entity_type: str, entity_id: int, field: str, user_id: int) -> bool:
    """Czy osoba była kiedykolwiek wpisana w polu (np. owner_id) obiektu – według historii w audit logu."""
    entries = db.scalars(select(AuditLog).where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id))
    return any((e.changes or {}).get(field, {}).get("new") == user_id for e in entries)


def conflict_of_interest(db: Session, finding: AuditFinding, user: User) -> str | None:
    """Audytor odpowiadał za obszar ustalenia (był właścicielem aktywa albo ryzyka) – system to pokazuje."""
    if user.role != Role.AUDITOR:
        return None
    reasons = []
    if finding.asset_id is not None and (
        finding.asset.owner_id == user.id or _was_owner(db, "assets", finding.asset_id, "owner_id", user.id)
    ):
        reasons.append("byłeś właścicielem powiązanego aktywa")
    if finding.risk_id is not None and (
        finding.risk.risk_owner_id == user.id or _was_owner(db, "risks", finding.risk_id, "risk_owner_id", user.id)
    ):
        reasons.append("byłeś właścicielem powiązanego ryzyka")
    return "Konflikt interesów: " + ", ".join(reasons) if reasons else None


# ───────────────────────────── Odpowiedź ─────────────────────────────
def present(db: Session, f: AuditFinding, user: User) -> FindingRead:
    subject = subject_of(user)
    facts = facts_of(f)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    status = f.status
    can = {
        "plan": ok(Action.FINDING_PLAN) and status in (FindingStatus.OPEN, FindingStatus.ACTION_PLANNED),
        "report": ok(Action.FINDING_REPORT) and status == FindingStatus.ACTION_PLANNED,
        "close": ok(Action.FINDING_CLOSE) and (
            status == FindingStatus.ACTION_DONE
            or (status == FindingStatus.OPEN and not finding_rules.requires_action(f.classification.value))
        ),
        "reject": ok(Action.FINDING_REJECT) and status == FindingStatus.ACTION_DONE,
    }
    relation = [name for name, who in (("reporter", f.reported_by_id), ("action_owner", f.action_owner_id))
                if who == user.id]
    if f.action_owner_id is not None and ("assignee", f.action_owner_id) in subject.substitutes:
        relation.append("delegate")
    control = annex_a.get(f.annex_a_control) if f.annex_a_control else None
    return FindingRead(
        id=f.id, title=f.title, description=f.description, classification=f.classification,
        requires_action=finding_rules.requires_action(f.classification.value), status=status,
        asset_id=f.asset_id, asset_name=f.asset.name if f.asset else None, risk_id=f.risk_id,
        risk_label=f"{f.risk.asset.name} – {f.risk.threat.name}" if f.risk else None,
        annex_a_control=f.annex_a_control, annex_a_title=control.title if control else None,
        reported_by_id=f.reported_by_id, reported_by_name=f.reported_by.full_name, reported_at=f.reported_at,
        corrective_action=f.corrective_action, action_owner_id=f.action_owner_id,
        action_owner_name=f.action_owner.full_name if f.action_owner else None, action_due_date=f.action_due_date,
        overdue=f.action_due_date is not None and f.action_due_date < date.today()
        and status in (FindingStatus.OPEN, FindingStatus.ACTION_PLANNED),
        action_planned_by_name=None if f.action_planned_by_id is None else _name(db, f.action_planned_by_id),
        response=f.response, response_by_name=f.response_by.full_name if f.response_by else None,
        response_on_behalf_of_name=f.response_on_behalf_of.full_name if f.response_on_behalf_of else None,
        response_at=f.response_at, review_note=f.review_note,
        closed_by_name=f.closed_by.full_name if f.closed_by else None, closed_at=f.closed_at, close_note=f.close_note,
        conflict_of_interest=conflict_of_interest(db, f, user), my_relation=relation, can=can,
    )


def _name(db: Session, user_id: int) -> str:
    person = db.get(User, user_id)
    return person.full_name if person else f"#{user_id}"
