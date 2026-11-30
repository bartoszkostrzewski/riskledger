"""Analiza FAIR ryzyka: uprawnienie → symulacja (risks/fair.py) → zapis z ziarnem + audit log.

Każde przeliczenie to nowy wpis; obowiązuje najnowszy. Łączna ekspozycja w panelu to suma średnich rocznych
strat (ALE) – średnie wolno sumować, percentyli już nie (ryzyka mogą być skorelowane), więc ich nie sumujemy.
"""
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.errors import Conflict, ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action
from app.risks import fair
from app.risks import service as risks
from app.risks.models import FairAssessment, Risk, RiskStatus
from app.risks.schemas import FairCreate, FairRead, FairRiskItem, FairSummary, LecPoint

TOP_RISKS = 5


def _risk(db: Session, user: User, risk_id: int, action: Action) -> Risk:
    risk = risks._readable(db, user, risk_id)
    ensure(subject_of(user), action, risks.facts_of(risk), not_found=risks.NOT_FOUND)
    return risk


def history(db: Session, user: User, risk_id: int) -> list[FairAssessment]:
    risk = _risk(db, user, risk_id, Action.FAIR_READ)
    return list(db.scalars(select(FairAssessment).where(FairAssessment.risk_id == risk.id)
                           .options(selectinload(FairAssessment.created_by)).order_by(FairAssessment.id.desc())))


def run(db: Session, user: User, risk_id: int, payload: FairCreate) -> FairAssessment:
    risk = _risk(db, user, risk_id, Action.FAIR_RUN)
    risks._ensure_open(risk)
    frequency = fair.Estimate(payload.frequency_min, payload.frequency_most_likely, payload.frequency_max)
    loss = fair.Estimate(payload.loss_min, payload.loss_most_likely, payload.loss_max)
    # Losowe ziarno zapisane razem z wynikiem: każdy (np. audytor) może odtworzyć dokładnie ten sam wynik.
    seed = secrets.randbits(63)
    result = fair.simulate(frequency, loss, iterations=fair.DEFAULT_ITERATIONS, seed=seed)
    entry = FairAssessment(
        risk_id=risk.id, **payload.model_dump(), iterations=fair.DEFAULT_ITERATIONS, seed=seed,
        ale=result.ale, p10=result.p10, p50=result.p50, p90=result.p90, p95=result.p95,
        probability_of_loss=result.probability_of_loss, lec=[list(point) for point in result.lec],
        created_by_id=user.id,
    )
    db.add(entry)
    audit.record(db, actor=user, action=AuditAction.CREATE, entity=entry)
    db.commit()
    return db.scalar(select(FairAssessment).where(FairAssessment.id == entry.id)
                     .options(selectinload(FairAssessment.created_by)))


def present(entry: FairAssessment) -> FairRead:
    return FairRead(
        id=entry.id, risk_id=entry.risk_id,
        frequency_min=entry.frequency_min, frequency_most_likely=entry.frequency_most_likely,
        frequency_max=entry.frequency_max, loss_min=entry.loss_min, loss_most_likely=entry.loss_most_likely,
        loss_max=entry.loss_max, rationale=entry.rationale, iterations=entry.iterations, seed=entry.seed,
        ale=entry.ale, p10=entry.p10, p50=entry.p50, p90=entry.p90, p95=entry.p95,
        probability_of_loss=entry.probability_of_loss,
        lec=[LecPoint(loss=loss, probability=probability) for loss, probability in entry.lec],
        created_by_name=entry.created_by.full_name, created_at=entry.created_at,
    )


def summary(db: Session, user: User) -> FairSummary:
    """Łączna ekspozycja (suma ALE) i największe ryzyka – z otwartych ryzyk widocznych dla pytającego."""
    ensure(subject_of(user), Action.FAIR_SUMMARY)
    visible = {r.id: r for r in risks.list_risks(db, user, asset_id=None, threat_id=None, status=None, level=None,
                                                  risk_owner_id=None) if r.status != RiskStatus.CLOSED}
    latest_ids = select(func.max(FairAssessment.id)).where(FairAssessment.risk_id.in_(visible)) \
        .group_by(FairAssessment.risk_id)
    latest = db.scalars(select(FairAssessment).where(FairAssessment.id.in_(latest_ids))).all()
    ranked = sorted(latest, key=lambda e: (-e.ale, e.risk_id))
    return FairSummary(
        total_ale=sum(e.ale for e in latest), risks_with_fair=len(latest), open_risks=len(visible),
        top=[FairRiskItem(risk_id=e.risk_id, asset_name=visible[e.risk_id].asset.name,
                          threat_name=visible[e.risk_id].threat.name, ale=e.ale, p90=e.p90, assessed_at=e.created_at)
             for e in ranked[:TOP_RISKS]],
    )
