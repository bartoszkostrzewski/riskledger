"""Macierz ryzyka i podsumowania paneli liczone w API (a nie w przeglądarce z pełnych list).

Źródłem są te same funkcje co rejestr ryzyk, zadania i akceptacje, więc liczby uwzględniają widoczność
pytającego – pracownik dostaje macierz i liczniki swoich ryzyk, zarząd i RM całej organizacji.
"""
from datetime import date
from typing import Literal

from sqlalchemy.orm import Session

from app.core.errors import ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action
from app.risks import acceptances, plans, scoring, service
from app.risks import settings as risk_settings
from app.risks.models import AcceptanceStatus, PlanStatus, Risk, RiskStatus
from app.risks.schemas import DashboardSummary, MatrixCellRead, MatrixRead

ALL = 10**9   # bez stronicowania: agregujemy wszystko, co pytający widzi


def _open_risks(db: Session, user: User) -> list[Risk]:
    visible = service.list_risks(db, user, asset_id=None, threat_id=None, status=None, level=None,
                                 risk_owner_id=None, skip=0, limit=ALL)
    return [r for r in visible if r.status != RiskStatus.CLOSED]


def matrix(db: Session, user: User, mode: Literal["inherent", "residual"]) -> MatrixRead:
    ensure(subject_of(user), Action.RISK_MATRIX)
    cfg = risk_settings.current(db)
    risks = _open_risks(db, user)
    pairs = [
        (r.likelihood, r.impact) if mode == "inherent" else (r.residual_likelihood, r.residual_impact)
        for r in risks
    ]
    assessed = [p for p in pairs if p[0] is not None and p[1] is not None]
    cells = scoring.risk_matrix(assessed, cfg.thresholds, cfg.appetite)
    return MatrixRead(
        mode=mode, settings_version=cfg.version, appetite=cfg.appetite,
        cells=[MatrixCellRead(**c._asdict()) for c in cells], not_assessed=len(pairs) - len(assessed),
    )


def summary(db: Session, user: User) -> DashboardSummary:
    ensure(subject_of(user), Action.DASHBOARD_READ)
    cfg = risk_settings.current(db)
    risks = _open_risks(db, user)
    assessed = [r for r in risks if r.score is not None]
    above = [r for r in assessed if scoring.is_above_appetite(r.score, cfg.appetite)]
    severe = [r for r in assessed if scoring.risk_level(r.score, cfg.thresholds) in ("high", "critical")]

    tasks = [p for p in plans.list_plans(db, user, risk_id=None, responsible_id=None, status=None, overdue=None,
                                         skip=0, limit=ALL) if p.status != PlanStatus.CANCELLED]
    verified = sum(p.status == PlanStatus.VERIFIED for p in tasks)
    accepted_items = acceptances.list_all(db, user, status=None, exception_only=False)
    return DashboardSummary(
        appetite=cfg.appetite, settings_version=cfg.version,
        risks_open=len(risks), risks_unassessed=len(risks) - len(assessed),
        risks_high_or_critical=len(severe), risks_above_appetite=len(above),
        risks_above_appetite_without_treatment=sum(r.treatment is None for r in above),
        risks_without_owner=sum(r.risk_owner_id is None for r in risks),
        risks_accepted=sum(r.status == RiskStatus.ACCEPTED for r in risks),
        plans_total=len(tasks), plans_verified=verified,
        plans_submitted=sum(p.status == PlanStatus.SUBMITTED for p in tasks),
        plans_overdue=sum(plans.is_overdue(p, date.today()) for p in tasks),
        plans_progress=round(100 * verified / len(tasks)) if tasks else 0,
        acceptances_pending=sum(a.status == AcceptanceStatus.PENDING for a in accepted_items),
        acceptances_to_review=sum(a.status in (AcceptanceStatus.REVIEW_REQUIRED, AcceptanceStatus.EXPIRED)
                                  for a in accepted_items),
    )
