"""Operacje na ryzykach: fakty z bazy → silnik uprawnień → zmiana + wpis w audit logu w jednej transakcji.

Kolejność sprawdzeń w każdej operacji: odczyt (cudze ryzyko = 404) → uprawnienie (403) → stan obiektu (409).
"""
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.assets import links
from app.assets.models import Asset
from app.assets.service import facts_of as asset_facts
from app.audit import service as audit
from app.audit.models import AuditAction
from app.core import listing
from app.core.errors import Conflict, NotFound, Unprocessable, ensure
from app.core.listing import Page
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.identity.roles import ROLE_LABEL
from app.permissions import Action, RiskFacts, ThreatFacts
from app.permissions.responsibilities import Responsibility, can_hold, eligible_label
from app.risks import scoring, workflow
from app.risks import settings as risk_settings
from app.risks.models import (
    AcceptanceStatus, CloseReason, PlanStatus, Risk, RiskAcceptance, RiskAssessment, RiskSettings, RiskStatus,
    TreatmentStrategy,
)
from app.risks.schemas import (
    AssessmentCreate, AssessmentRead, RiskClose, RiskCreate, RiskRead, RiskUpdate, TreatmentChoice,
)
from app.threats.models import Threat

NOT_FOUND = "Nie znaleziono ryzyka"
# Ryzyko zamknięte albo na zarchiwizowanym aktywie jest tylko do odczytu.
CLOSED_STATUSES = frozenset({RiskStatus.CLOSED})


def facts_of(risk: Risk) -> RiskFacts:
    return RiskFacts(asset_owner_id=risk.asset.owner_id, risk_owner_id=risk.risk_owner_id)


def _load_options():
    return (selectinload(Risk.asset), selectinload(Risk.threat), selectinload(Risk.risk_owner),
            selectinload(Risk.reported_by), selectinload(Risk.closed_by), selectinload(Risk.closed_on_behalf_of),
            selectinload(Risk.plans),
            selectinload(Risk.acceptances))


def _get(db: Session, risk_id: int, *, lock: bool = False) -> Risk:
    # populate_existing: po zapisie odświeżamy obiekt z bazy (sesja ma expire_on_commit=False), inaczej relacje
    # w odpowiedzi (np. nazwisko nowego właściciela) zostałyby z poprzedniego odczytu.
    query = select(Risk).where(Risk.id == risk_id).options(*_load_options()).execution_options(populate_existing=True)
    if lock:
        # Ocena i decyzje zmieniają bieżący stan ryzyka: równoległe zapisy idą po kolei.
        query = query.with_for_update(of=Risk)
    risk = db.scalar(query)
    if risk is None:
        raise NotFound(NOT_FOUND)
    return risk


def _readable(db: Session, user: User, risk_id: int, *, lock: bool = False) -> Risk:
    risk = _get(db, risk_id, lock=lock)
    ensure(subject_of(user), Action.RISK_READ, facts_of(risk), not_found=NOT_FOUND)
    return risk


def _ensure_open(risk: Risk) -> None:
    if risk.status in CLOSED_STATUSES:
        raise Conflict("Ryzyko jest zamknięte")
    if risk.asset.archived_at is not None:
        raise Conflict("Aktywo tego ryzyka jest zarchiwizowane. Przywróć je, aby zmieniać ryzyko")


def _ensure_risk_owner_assignable(db: Session, owner_id: int | None) -> None:
    if owner_id is None:
        return
    owner = db.get(User, owner_id)
    if owner is None:
        raise NotFound("Właściciel ryzyka (user) nie istnieje")
    if not owner.is_active:
        raise Unprocessable("Właścicielem ryzyka nie może być nieaktywne konto", field="risk_owner_id")
    if not can_hold(owner.role, Responsibility.RISK_OWNER):
        raise Unprocessable(
            f"Właścicielem ryzyka może być: {eligible_label(Responsibility.RISK_OWNER)}. "
            f"Rola „{ROLE_LABEL[owner.role]}” nie może być właścicielem ryzyka",
            field="risk_owner_id",
        )


def _apply_assessment(db: Session, user: User, risk: Risk, payload: AssessmentCreate) -> RiskAssessment:
    """Nowy wpis w historii ocen + kopia wartości w ryzyku (bieżąca ocena = ostatni wpis)."""
    if payload.residual_likelihood is not None and risk.treatment is None:
        # Ryzyko szczątkowe to ryzyko po postępowaniu – bez wybranej strategii nie ma czego oceniać.
        raise Conflict("Ocenę szczątkową podaje się po wyborze strategii postępowania przez właściciela ryzyka")
    data = payload.model_dump()
    if data["next_review_on"] is None:
        data["next_review_on"] = default_review_date(db, payload)
    entry = RiskAssessment(risk_id=risk.id, assessed_by_id=user.id, **data)
    db.add(entry)
    for field in ("likelihood", "impact", "residual_likelihood", "residual_impact", "next_review_on"):
        setattr(risk, field, data[field])
    if risk.status == RiskStatus.IDENTIFIED:
        _move(risk, RiskStatus.ASSESSED)
    db.flush()
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=entry)
    return entry


def default_review_date(db: Session, payload: AssessmentCreate, today: date | None = None) -> date:
    """Termin przeglądu wg poziomu ryzyka, które zostaje: szczątkowego, jeśli oceniono, inaczej nieodłącznego."""
    if payload.residual_likelihood is not None and payload.residual_impact is not None:
        score = scoring.risk_score(payload.residual_likelihood, payload.residual_impact)
    else:
        score = scoring.risk_score(payload.likelihood, payload.impact)
    level = scoring.risk_level(score, risk_settings.current(db).thresholds)
    return scoring.next_review_date(today or date.today(), level)


def review_due(risk: Risk, today: date | None = None) -> bool:
    return risk.status != RiskStatus.CLOSED and scoring.is_review_due(risk.next_review_on, today or date.today())


# ───────────────────────────── Odczyt ─────────────────────────────
def list_risks(
    db: Session, user: User, *,
    asset_id: int | None, threat_id: int | None, status: RiskStatus | None, level: str | None,
    risk_owner_id: int | None,
) -> list[Risk]:
    subject = subject_of(user)
    ensure(subject, Action.RISK_LIST)
    query = select(Risk).options(*_load_options()).order_by(Risk.id)
    if asset_id is not None:
        query = query.where(Risk.asset_id == asset_id)
    if threat_id is not None:
        query = query.where(Risk.threat_id == threat_id)
    if status is not None:
        query = query.where(Risk.status == status)
    if risk_owner_id is not None:
        query = query.where(Risk.risk_owner_id == risk_owner_id)
    # Filtr rekord po rekordzie (lista nie pokaże więcej niż GET /{id}); poziom zależy od obowiązujących progów.
    thresholds = risk_settings.current(db).thresholds
    return [
        r for r in db.scalars(query).all()
        if permissions.authorize(subject, Action.RISK_READ, facts_of(r))
        and (level is None or (r.score is not None and scoring.risk_level(r.score, thresholds) == level))
    ]


STATUS_RANK = {s: i for i, s in enumerate(RiskStatus)}
SORT_KEYS = {
    "id": lambda r: r.id,
    "asset": lambda r: (r.asset_name.casefold(), r.threat_name.casefold()),
    "score": lambda r: r.score,
    "residual_score": lambda r: r.residual_score,
    "status": lambda r: STATUS_RANK[r.status],
    "risk_owner": lambda r: r.risk_owner_name.casefold() if r.risk_owner_name else None,
    "next_review": lambda r: r.next_review_on,
}


def browse_risks(
    db: Session, user: User, *,
    asset_id: int | None, threat_id: int | None, status: RiskStatus | None, level: str | None,
    risk_owner_id: int | None, assessed: bool | None, q: str | None, mine: bool,
    cell: tuple[int, int] | None, residual: bool, sort: str, skip: int, limit: int,
    review: bool | None = None,
) -> Page[RiskRead]:
    """Rejestr: filtry, sortowanie i strona liczone po filtrze uprawnień.

    `cell` (P, S) odpowiada komórce macierzy, więc – jak macierz – obejmuje tylko otwarte ryzyka.
    `review` – tylko ryzyka, których termin przeglądu minął (True) albo jeszcze nie (False).
    """
    risks = list_risks(db, user, asset_id=asset_id, threat_id=threat_id, status=status, level=level,
                       risk_owner_id=risk_owner_id)
    found = [
        r for r in risks
        if (assessed is None or (r.score is not None) is assessed)
        and (review is None or review_due(r) is review)
        and listing.matches(q, r.asset.name, r.threat.name, r.threat.code)
        and (cell is None or (r.status != RiskStatus.CLOSED and cell == (
            (r.residual_likelihood, r.residual_impact) if residual else (r.likelihood, r.impact))))
    ]
    presented = [r for r in present_many(db, found, user) if not mine or r.my_relation]
    return listing.paginate(presented, sort=sort, keys=SORT_KEYS, skip=skip, limit=limit)


def get_risk(db: Session, user: User, risk_id: int) -> Risk:
    return _readable(db, user, risk_id)


def list_assessments(db: Session, user: User, risk_id: int) -> list[AssessmentRead]:
    risk = _get(db, risk_id)
    ensure(subject_of(user), Action.RISK_HISTORY, facts_of(risk), not_found=NOT_FOUND)
    entries = db.scalars(
        select(RiskAssessment).where(RiskAssessment.risk_id == risk.id)
        .options(selectinload(RiskAssessment.assessed_by)).order_by(RiskAssessment.id.desc())
    ).all()
    thresholds = risk_settings.current(db).thresholds
    return [_present_assessment(e, thresholds) for e in entries]


# ───────────────────────────── Zapis ─────────────────────────────
def create_risk(db: Session, user: User, payload: RiskCreate) -> Risk:
    subject = subject_of(user)
    asset = db.get(Asset, payload.asset_id)
    if asset is None:
        raise NotFound("Nie znaleziono aktywa")
    ensure(subject, Action.ASSET_READ, asset_facts(asset), not_found="Nie znaleziono aktywa")
    threat = db.get(Threat, payload.threat_id)
    if threat is None:
        raise NotFound("Nie znaleziono zagrożenia")
    ensure(subject, Action.THREAT_READ, ThreatFacts(archived=threat.archived_at is not None),
           not_found="Nie znaleziono zagrożenia")

    facts = RiskFacts(asset_owner_id=asset.owner_id, risk_owner_id=payload.risk_owner_id)
    ensure(subject, Action.RISK_CREATE, facts)
    if payload.assessment is not None:
        ensure(subject, Action.RISK_ASSESS, facts)
    if payload.risk_owner_id is not None:
        ensure(subject, Action.RISK_ASSIGN_OWNER, facts)

    if asset.archived_at is not None:
        raise Conflict("Aktywo jest zarchiwizowane. Ryzyka zgłasza się dla aktywów w ewidencji")
    if threat.archived_at is not None:
        raise Conflict("Zagrożenie jest zarchiwizowane. Wybierz zagrożenie z aktualnego katalogu")
    _ensure_risk_owner_assignable(db, payload.risk_owner_id)
    duplicate = select(Risk.id).where(Risk.asset_id == asset.id, Risk.threat_id == threat.id)
    if db.scalar(duplicate) is not None:
        raise Conflict("To ryzyko jest już w rejestrze (to samo aktywo i zagrożenie)")

    risk = Risk(
        asset_id=asset.id, threat_id=threat.id, description=payload.description,
        vulnerability=payload.vulnerability, risk_owner_id=payload.risk_owner_id,
        reported_by_id=user.id, status=RiskStatus.IDENTIFIED,
    )
    db.add(risk)
    try:
        db.flush()
    except IntegrityError:
        # Równoległe zgłoszenie tej samej pary: wygrywa pierwsze, UNIQUE odrzuca drugie.
        db.rollback()
        raise Conflict("To ryzyko jest już w rejestrze (to samo aktywo i zagrożenie)") from None
    if payload.assessment is not None:
        _apply_assessment(db, user, risk, payload.assessment)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=risk)
    db.commit()
    return _get(db, risk.id)


def update_risk(db: Session, user: User, risk_id: int, payload: RiskUpdate) -> Risk:
    subject = subject_of(user)
    risk = _readable(db, user, risk_id, lock=True)
    facts = facts_of(risk)
    ensure(subject, Action.RISK_UPDATE, facts)
    changes = payload.model_dump(exclude_unset=True)
    owner_changes = "risk_owner_id" in changes and changes["risk_owner_id"] != risk.risk_owner_id
    if owner_changes:
        ensure(subject, Action.RISK_ASSIGN_OWNER, facts)
    _ensure_open(risk)
    if owner_changes:
        _ensure_risk_owner_assignable(db, changes["risk_owner_id"])

    before = audit.snapshot(risk)
    for field, value in changes.items():
        setattr(risk, field, value)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=before)
    db.commit()
    return _get(db, risk.id)


def assess_risk(db: Session, user: User, risk_id: int, payload: AssessmentCreate) -> Risk:
    risk = _readable(db, user, risk_id, lock=True)
    ensure(subject_of(user), Action.RISK_ASSESS, facts_of(risk))
    _ensure_open(risk)

    before = audit.snapshot(risk)
    _apply_assessment(db, user, risk, payload)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=before)
    _review_acceptance_after_assessment(db, user, risk)
    db.commit()
    return _get(db, risk.id)


def choose_treatment(db: Session, user: User, risk_id: int, payload: TreatmentChoice) -> Risk:
    risk = _readable(db, user, risk_id, lock=True)
    ensure(subject_of(user), Action.RISK_CHOOSE_TREATMENT, facts_of(risk))
    _ensure_open(risk)
    if not risk.assessed:
        raise Conflict("Najpierw Risk Manager musi ocenić ryzyko")
    active = current_acceptance(risk)
    if payload.treatment != TreatmentStrategy.ACCEPT and active is not None and active.status in ACTIVE_ACCEPTANCE:
        raise Conflict("Ryzyko ma oczekującą albo ważną akceptację – najpierw ją cofnij")
    if payload.treatment != TreatmentStrategy.ACCEPT:
        blocker = workflow.treating_blocker(
            scoring.is_above_appetite(risk.score, risk_settings.current(db).appetite),
            sum(p.status != PlanStatus.CANCELLED for p in risk.plans),
        )
        if blocker:
            raise Conflict(blocker)

    before = audit.snapshot(risk)
    risk.treatment = payload.treatment
    # Akceptacja to osobna decyzja (z apetytem na ryzyko), więc do tego czasu ryzyko zostaje ocenione
    # (zaakceptowane zostaje zaakceptowane – ponowny wybór akceptacji nic nie zmienia).
    if payload.treatment != TreatmentStrategy.ACCEPT:
        _move(risk, RiskStatus.TREATING)
    elif risk.status != RiskStatus.ACCEPTED:
        _move(risk, RiskStatus.ASSESSED)
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=before)
    db.commit()
    return _get(db, risk.id)


def _move(risk: Risk, target: RiskStatus) -> None:
    """Każda zmiana statusu przechodzi przez mapę dozwolonych przejść (risks/workflow.py)."""
    try:
        workflow.check_transition(risk.status.value, target.value)
    except workflow.TransitionError as exc:
        raise Conflict(str(exc)) from None
    risk.status = target


def _close_blockers(risk: Risk, reason: CloseReason, appetite: int) -> list[str]:
    return workflow.close_blockers(
        reason.value, status=risk.status.value, plan_statuses=[p.status.value for p in risk.plans],
        residual_score=risk.residual_score, appetite=appetite,
        acceptance_valid=acceptance_status(current_acceptance(risk)) == AcceptanceStatus.VALID,
    )


def close_risk(db: Session, user: User, risk_id: int, payload: RiskClose) -> Risk:
    """Zamknięcie z powodem. Zarchiwizowane aktywo nie blokuje zamknięcia – to typowy powód „przestało istnieć”."""
    risk = _readable(db, user, risk_id, lock=True)
    granted = ensure(subject_of(user), Action.RISK_CLOSE, RiskFacts(
        asset_owner_id=risk.asset.owner_id, risk_owner_id=risk.risk_owner_id, close_reason=payload.reason.value,
    ))
    blockers = _close_blockers(risk, payload.reason, risk_settings.current(db).appetite)
    if blockers:
        raise Conflict("Nie można zamknąć ryzyka: " + "; ".join(blockers))

    before = audit.snapshot(risk)
    _move(risk, RiskStatus.CLOSED)
    risk.closed_at = datetime.now(timezone.utc)
    risk.closed_by_id = user.id
    risk.closed_on_behalf_of_id = granted.on_behalf_of
    risk.close_reason = payload.reason
    risk.close_justification = payload.justification
    risk.close_evidence = payload.evidence
    audit.record(db, actor=user, action=AuditAction.UPDATE, entity=risk, before=before)
    db.commit()
    return _get(db, risk.id)


# ───────────────────────────── Odpowiedź ─────────────────────────────
def last_assessed(db: Session, risk_ids: list[int]) -> dict[int, datetime]:
    if not risk_ids:
        return {}
    rows = db.execute(
        select(RiskAssessment.risk_id, func.max(RiskAssessment.assessed_at))
        .where(RiskAssessment.risk_id.in_(risk_ids)).group_by(RiskAssessment.risk_id)
    ).all()
    return dict(rows)


def present(risk: Risk, user: User, assessed_at: datetime | None, cfg: RiskSettings, criticality: int) -> RiskRead:
    """Odpowiedź z `my_relation` i `can` liczonymi przez silnik (uprawnienie ∧ stan obiektu), jak w aktywach.

    `criticality` – efektywna krytyczność aktywa (z dziedziczeniem od wspieranych aktywów).
    """
    subject, facts = subject_of(user), facts_of(risk)

    def ok(action: Action) -> bool:
        return permissions.authorize(subject, action, facts).allowed

    open_ = risk.status not in CLOSED_STATUSES and risk.asset.archived_at is None
    can = {
        "assess": ok(Action.RISK_ASSESS) and open_,
        "edit": ok(Action.RISK_UPDATE) and open_,
        "assign_owner": ok(Action.RISK_UPDATE) and ok(Action.RISK_ASSIGN_OWNER) and open_,
        "choose_treatment": ok(Action.RISK_CHOOSE_TREATMENT) and open_ and risk.assessed,
        "add_plan": ok(Action.PLAN_CREATE) and open_,
        "run_fair": ok(Action.FAIR_RUN) and open_,
    }
    acceptance = current_acceptance(risk)
    acc_status = acceptance_status(acceptance)
    # Nowa akceptacja: strategia „akceptacja”, ryzyko ocenione, brak oczekującej i ważnej (wygasła nie blokuje).
    can["request_acceptance"] = (
        ok(Action.ACCEPTANCE_REQUEST) and open_ and risk.assessed and risk.treatment == TreatmentStrategy.ACCEPT
        and acc_status not in (AcceptanceStatus.PENDING, AcceptanceStatus.VALID)
    )
    blockers = {reason.value: _close_blockers(risk, reason, cfg.appetite) for reason in CloseReason}
    for reason in CloseReason:
        allowed = permissions.authorize(subject, Action.RISK_CLOSE, RiskFacts(
            asset_owner_id=risk.asset.owner_id, risk_owner_id=risk.risk_owner_id, close_reason=reason.value,
        )).allowed
        can[f"close_{reason.value}"] = allowed and not blockers[reason.value]
    pairs = (("risk_owner", risk.risk_owner_id), ("asset_owner", risk.asset.owner_id))
    relation = [name for name, owner in pairs if owner == user.id]
    # Zastępujesz właściciela ryzyka albo aktywa – UI pokazuje „Zastępstwo”.
    if any((name, owner) in subject.substitutes for name, owner in pairs):
        relation.append("delegate")
    return RiskRead(
        id=risk.id, asset_id=risk.asset_id, asset_name=risk.asset.name, asset_criticality=criticality,
        suggested_impact=scoring.suggested_impact(criticality),
        threat_id=risk.threat_id, threat_code=risk.threat.code, threat_name=risk.threat.name,
        description=risk.description, vulnerability=risk.vulnerability,
        likelihood=risk.likelihood, impact=risk.impact, score=risk.score, level=_level(risk.score, cfg),
        above_appetite=scoring.is_above_appetite(risk.score, cfg.appetite) if risk.score is not None else None,
        residual_likelihood=risk.residual_likelihood, residual_impact=risk.residual_impact,
        residual_score=risk.residual_score, residual_level=_level(risk.residual_score, cfg),
        assessed_at=assessed_at, next_review_on=risk.next_review_on, review_due=review_due(risk),
        proposed_treatment=risk.proposed_treatment, treatment=risk.treatment, status=risk.status,
        risk_owner_id=risk.risk_owner_id, risk_owner_name=risk.risk_owner.full_name if risk.risk_owner else None,
        reported_by_id=risk.reported_by_id, reported_by_name=risk.reported_by.full_name if risk.reported_by else None,
        created_at=risk.created_at, close_reason=risk.close_reason, closed_at=risk.closed_at,
        closed_by_name=risk.closed_by.full_name if risk.closed_by else None,
        closed_on_behalf_of_name=risk.closed_on_behalf_of.full_name if risk.closed_on_behalf_of else None,
        close_justification=risk.close_justification, close_evidence=risk.close_evidence, close_blockers=blockers,
        acceptance_id=acceptance.id if acceptance else None, acceptance_status=acc_status,
        acceptance_valid_until=acceptance.valid_until if acceptance else None,
        my_relation=relation, can=can,
    )


def present_one(db: Session, risk: Risk, user: User) -> RiskRead:
    return present_many(db, [risk], user)[0]


def present_many(db: Session, risks: list[Risk], user: User) -> list[RiskRead]:
    dates, cfg = last_assessed(db, [r.id for r in risks]), risk_settings.current(db)
    criticality = links.effective_criticality(db, [r.asset for r in risks])
    return [present(r, user, dates.get(r.id), cfg, criticality[r.asset_id]) for r in risks]


def _level(score: int | None, cfg: RiskSettings) -> str | None:
    return scoring.risk_level(score, cfg.thresholds) if score is not None else None


def _present_assessment(entry: RiskAssessment, thresholds: scoring.Thresholds) -> AssessmentRead:
    score = scoring.risk_score(entry.likelihood, entry.impact)
    residual = (scoring.risk_score(entry.residual_likelihood, entry.residual_impact)
                if entry.residual_likelihood is not None and entry.residual_impact is not None else None)
    return AssessmentRead(
        id=entry.id, likelihood=entry.likelihood, impact=entry.impact, score=score,
        level=scoring.risk_level(score, thresholds), residual_likelihood=entry.residual_likelihood,
        residual_impact=entry.residual_impact, residual_score=residual,
        residual_level=scoring.risk_level(residual, thresholds) if residual is not None else None,
        rationale=entry.rationale, next_review_on=entry.next_review_on, assessed_by_id=entry.assessed_by_id,
        assessed_by_name=entry.assessed_by.full_name, assessed_at=entry.assessed_at,
    )


# ───────────────────────────── Akceptacja (stan ryzyka) ─────────────────────────────
# Oczekująca albo ważna akceptacja blokuje kolejną (UNIQUE w bazie) i zmianę strategii.
ACTIVE_ACCEPTANCE = frozenset({AcceptanceStatus.PENDING, AcceptanceStatus.VALID})
CURRENT_ACCEPTANCE = ACTIVE_ACCEPTANCE | {AcceptanceStatus.REVIEW_REQUIRED}


def current_acceptance(risk: Risk) -> RiskAcceptance | None:
    """Najnowsza akceptacja, która jeszcze „żyje”: oczekuje, obowiązuje albo czeka na przegląd."""
    return next((a for a in reversed(risk.acceptances) if a.status in CURRENT_ACCEPTANCE), None)


def acceptance_status(acceptance: RiskAcceptance | None, today: date | None = None) -> AcceptanceStatus | None:
    """Status z uwzględnieniem terminu: po valid_until ważna albo „do przeglądu” jest wygasła."""
    if acceptance is None:
        return None
    return AcceptanceStatus(workflow.effective_acceptance_status(
        acceptance.status.value, acceptance.valid_until, today or date.today(),
    ))


def _review_acceptance_after_assessment(db: Session, user: User, risk: Risk) -> None:
    """Wzrost oceny po akceptacji: ważna akceptacja przechodzi do przeglądu i wymaga ponownej decyzji."""
    acceptance = current_acceptance(risk)
    if acceptance is None or acceptance.status != AcceptanceStatus.VALID or risk.score is None:
        return
    reason = workflow.review_after_assessment(
        acceptance.accepted_score, workflow.accepted_score(risk.score, risk.residual_score),
    )
    if reason:
        before = audit.snapshot(acceptance)
        acceptance.status = AcceptanceStatus.REVIEW_REQUIRED
        acceptance.review_reason = reason
        audit.record(db, actor=user, action=AuditAction.UPDATE, entity=acceptance, before=before)
