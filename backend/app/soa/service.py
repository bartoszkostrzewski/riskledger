"""Deklaracja stosowania: wersja robocza (RM) → wniosek → decyzja zarządu. Fakty → silnik → zmiana + audit log.

Nowa wersja robocza to kopia ostatniej wersji (także odrzuconej – praca nie przepada), a pierwsza
w historii zawiera 93 kontrole Annex A z domyślnym „ma zastosowanie” i pustym uzasadnieniem.
"""
from collections import defaultdict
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
from app.permissions import Action, SoaFacts
from app.risks import annex_a
from app.risks.models import MitigationPlan, PlanStatus, Risk
from app.soa.models import Implementation, SoaEntry, SoaStatus, SoaVersion
from app.soa.schemas import (
    EntryRead, EntryUpdate, LinkedRisk, SoaCounts, SoaDecision, SoaRejection, SoaSubmit, SoaVersionDetail,
    SoaVersionRead,
)

NOT_FOUND = "Nie znaleziono wersji deklaracji stosowania"
OPEN_EXISTS = "Jest już wersja robocza albo wniosek czekający na decyzję zarządu"
CONTROL_ORDER = {c.code: i for i, c in enumerate(annex_a.CONTROLS)}


def facts_of(version: SoaVersion) -> SoaFacts:
    return SoaFacts(created_by_id=version.created_by_id, submitted_by_id=version.submitted_by_id)


def _options():
    return (selectinload(SoaVersion.created_by), selectinload(SoaVersion.submitted_by),
            selectinload(SoaVersion.decided_by), selectinload(SoaVersion.entries))


def _get(db: Session, version_id: int, *, lock: bool = False) -> SoaVersion:
    query = select(SoaVersion).where(SoaVersion.id == version_id).options(*_options())
    if lock:
        query = query.with_for_update(of=SoaVersion)
    found = db.scalar(query.execution_options(populate_existing=True))
    if found is None:
        raise NotFound(NOT_FOUND)
    return found


def current(db: Session) -> SoaVersion | None:
    """Obowiązująca deklaracja: zatwierdzona wersja o najwyższym numerze (None przed pierwszym zatwierdzeniem)."""
    return db.scalar(select(SoaVersion).where(SoaVersion.status == SoaStatus.APPROVED)
                     .order_by(SoaVersion.version.desc()).limit(1).options(*_options()))


def is_complete(entry: SoaEntry) -> bool:
    return bool(entry.justification and entry.justification.strip()) and (
        not entry.applicable or entry.implementation is not None
    )


# ───────────────────────────── Odczyt ─────────────────────────────
def list_versions(db: Session, user: User) -> list[SoaVersion]:
    ensure(subject_of(user), Action.SOA_LIST)
    return db.scalars(select(SoaVersion).options(*_options()).order_by(SoaVersion.id.desc())).all()


def get_version(db: Session, user: User, version_id: int) -> SoaVersion:
    ensure(subject_of(user), Action.SOA_READ)
    return _get(db, version_id)


def linked_risks(db: Session) -> dict[str, list[LinkedRisk]]:
    """Ryzyka, których plany wskazują kontrolę (bez anulowanych zadań) – dowiązanie SoA do szacowania ryzyka."""
    found = db.scalars(
        select(MitigationPlan).where(MitigationPlan.annex_a_control.is_not(None),
                                     MitigationPlan.status != PlanStatus.CANCELLED)
        .options(selectinload(MitigationPlan.risk).selectinload(Risk.asset),
                 selectinload(MitigationPlan.risk).selectinload(Risk.threat))
        .order_by(MitigationPlan.risk_id, MitigationPlan.id)
    ).all()
    by_control: dict[str, list[LinkedRisk]] = defaultdict(list)
    for plan in found:
        by_control[plan.annex_a_control].append(LinkedRisk(
            risk_id=plan.risk_id, asset_name=plan.risk.asset.name, threat_name=plan.risk.threat.name,
            plan_id=plan.id, plan_title=plan.title, plan_status=plan.status.value,
        ))
    return by_control


# ───────────────────────────── Wersja robocza (Risk Manager) ─────────────────────────────
def create_draft(db: Session, user: User) -> SoaVersion:
    ensure(subject_of(user), Action.SOA_CREATE_DRAFT)
    if db.scalar(select(SoaVersion.id).where(SoaVersion.status.in_([SoaStatus.DRAFT, SoaStatus.PENDING]))):
        raise Conflict(OPEN_EXISTS)
    previous = db.scalar(select(SoaVersion).order_by(SoaVersion.id.desc()).limit(1).options(*_options()))
    source = {e.control_code: e for e in previous.entries} if previous else {}

    draft = SoaVersion(status=SoaStatus.DRAFT, created_by_id=user.id)
    db.add(draft)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()   # równoległe utworzenie: częściowy indeks unikalny przepuszcza jedną wersję roboczą
        raise Conflict(OPEN_EXISTS) from None
    for control in annex_a.CONTROLS:
        old = source.get(control.code)
        db.add(SoaEntry(
            version_id=draft.id, control_code=control.code,
            applicable=old.applicable if old else True,
            implementation=old.implementation if old else None,
            justification=old.justification if old else None,
        ))
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=draft)
    db.commit()
    return _get(db, draft.id)


def _draft(db: Session, version_id: int) -> SoaVersion:
    version = _get(db, version_id, lock=True)
    if version.status != SoaStatus.DRAFT:
        raise Conflict("Zmieniać można tylko wersję roboczą – zatwierdzonej deklaracji się nie edytuje")
    return version


def update_entry(db: Session, user: User, version_id: int, code: str, payload: EntryUpdate) -> SoaVersion:
    ensure(subject_of(user), Action.SOA_UPDATE_ENTRY)
    version = _draft(db, version_id)
    control = annex_a.get(annex_a.normalize(code))
    if control is None:
        raise NotFound(f"Nie ma kontroli {code} w ISO/IEC 27001:2022 Annex A")
    entry = next(e for e in version.entries if e.control_code == control.code)

    before = audit.snapshot(entry)
    changes = payload.model_dump(exclude_unset=True)
    if "justification" in changes:
        changes["justification"] = (changes["justification"] or "").strip() or None
    for key, value in changes.items():
        setattr(entry, key, value)
    if not entry.applicable:
        if changes.get("implementation") is not None:
            raise Unprocessable("Kontrola wyłączona nie ma stanu wdrożenia", field="implementation")
        entry.implementation = None   # wyłączenie kontroli zeruje stan wdrożenia
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=entry, before=before)
    db.commit()
    return _get(db, version.id)


def submit(db: Session, user: User, version_id: int, payload: SoaSubmit) -> SoaVersion:
    ensure(subject_of(user), Action.SOA_SUBMIT)
    version = _draft(db, version_id)
    missing = [e.control_code for e in sorted(version.entries, key=_order) if not is_complete(e)]
    if missing:
        raise Conflict(f"Uzupełnij {len(missing)} pozycji: uzasadnienie, a dla kontroli stosowanych także "
                       "stan wdrożenia", incomplete=missing)
    before = audit.snapshot(version)
    version.status = SoaStatus.PENDING
    version.change_summary = payload.change_summary
    version.submitted_by_id = user.id
    version.submitted_at = datetime.now(timezone.utc)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=version, before=before)
    db.commit()
    return _get(db, version.id)


# ───────────────────────────── Decyzja zarządu ─────────────────────────────
def _decide(db: Session, user: User, version_id: int, approve: bool, note: str | None) -> SoaVersion:
    version = _get(db, version_id, lock=True)
    ensure(subject_of(user), Action.SOA_APPROVE if approve else Action.SOA_REJECT, facts_of(version))
    if version.status != SoaStatus.PENDING:
        raise Conflict("Ta wersja nie czeka na decyzję zarządu")
    before = audit.snapshot(version)
    version.decided_by_id = user.id
    version.decided_at = datetime.now(timezone.utc)
    version.decision_note = note
    if approve:
        # Numer przy zatwierdzeniu; UNIQUE na version chroni przed dwoma takimi samymi numerami.
        version.version = (db.scalar(select(func.max(SoaVersion.version))) or 0) + 1
        version.status = SoaStatus.APPROVED
    else:
        version.status = SoaStatus.REJECTED
    audit.record(db, actor=user, action=AuditAction.APPROVE if approve else AuditAction.REJECT,
                 entity=version, before=before)
    db.commit()
    return _get(db, version.id)


def approve(db: Session, user: User, version_id: int, payload: SoaDecision) -> SoaVersion:
    return _decide(db, user, version_id, True, payload.note)


def reject(db: Session, user: User, version_id: int, payload: SoaRejection) -> SoaVersion:
    return _decide(db, user, version_id, False, payload.note)


# ───────────────────────────── Odpowiedzi ─────────────────────────────
def _order(entry: SoaEntry) -> int:
    return CONTROL_ORDER.get(entry.control_code, len(CONTROL_ORDER))


def counts(version: SoaVersion) -> SoaCounts:
    applicable = [e for e in version.entries if e.applicable]
    by_state = {state: sum(e.implementation == state for e in applicable) for state in Implementation}
    return SoaCounts(
        applicable=len(applicable), excluded=len(version.entries) - len(applicable),
        implemented=by_state[Implementation.IMPLEMENTED],
        partially_implemented=by_state[Implementation.PARTIALLY_IMPLEMENTED],
        planned=by_state[Implementation.PLANNED], not_implemented=by_state[Implementation.NOT_IMPLEMENTED],
        incomplete=sum(not is_complete(e) for e in version.entries),
    )


def present(db: Session, version: SoaVersion, user: User, current_id: int | None = None) -> SoaVersionRead:
    subject, facts = subject_of(user), facts_of(version)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    draft, pending = version.status == SoaStatus.DRAFT, version.status == SoaStatus.PENDING
    return SoaVersionRead(
        id=version.id, version=version.version, status=version.status,
        current=version.id == current_id, change_summary=version.change_summary,
        created_by_name=version.created_by.full_name, created_at=version.created_at,
        submitted_by_name=version.submitted_by.full_name if version.submitted_by else None,
        submitted_at=version.submitted_at,
        decided_by_name=version.decided_by.full_name if version.decided_by else None,
        decided_at=version.decided_at, decision_note=version.decision_note, counts=counts(version),
        can={
            "edit": draft and ok(Action.SOA_UPDATE_ENTRY),
            "submit": draft and ok(Action.SOA_SUBMIT),
            "approve": pending and ok(Action.SOA_APPROVE),
            "reject": pending and ok(Action.SOA_REJECT),
        },
    )


def present_many(db: Session, versions: list[SoaVersion], user: User) -> list[SoaVersionRead]:
    active = current(db)
    return [present(db, v, user, active.id if active else None) for v in versions]


def present_detail(db: Session, version: SoaVersion, user: User) -> SoaVersionDetail:
    active = current(db)
    summary = present(db, version, user, active.id if active else None)
    links = linked_risks(db)
    entries = []
    for entry in sorted(version.entries, key=_order):
        control = annex_a.get(entry.control_code)
        entries.append(EntryRead(
            control_code=entry.control_code, title=control.title if control else "", theme=control.theme if control else "",
            applicable=entry.applicable, implementation=entry.implementation, justification=entry.justification,
            complete=is_complete(entry), linked_risks=links.get(entry.control_code, []),
        ))
    return SoaVersionDetail(**summary.model_dump(), entries=entries)
