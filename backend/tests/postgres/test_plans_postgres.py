"""Plany mitygacji na prawdziwym PostgreSQL: równoległe decyzje, ograniczenia i migracja statusów."""
import threading
from datetime import datetime, timezone

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.assets.models import Asset, AssetType
from app.core.errors import Conflict
from app.identity.models import Role, User
from app.risks import plans
from app.risks.models import MitigationPlan, PlanStatus, PlanSubmission, Risk, SubmissionDecision
from app.risks.schemas import ReviewApprove, ReviewReject
from app.threats.models import Threat, ThreatSource

pytestmark = pytest.mark.postgres

PLANS_REVISION = "c610d5d3b792"


@pytest.fixture
def submitted(migrate, pg_engine):
    """Zadanie wykonawcy ze zgłoszeniem czekającym na weryfikację i dwóch Risk Managerów."""
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        rm1, rm2, doer = (User(email=f"{n}@x.pl", full_name=n, role=role, hashed_password="x")
                          for n, role in (("rm1", Role.RISK_MANAGER), ("rm2", Role.RISK_MANAGER), ("doer", Role.EMPLOYEE)))
        s.add_all([rm1, rm2, doer])
        s.flush()
        asset = Asset(name="Serwer", asset_type=AssetType.HARDWARE, confidentiality=2, integrity=2, availability=2)
        threat = Threat(name="Awaria", source=ThreatSource.TECHNICAL)
        s.add_all([asset, threat])
        s.flush()
        risk = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=3, impact=3)
        s.add(risk)
        s.flush()
        plan = MitigationPlan(risk_id=risk.id, title="Kopie", status=PlanStatus.SUBMITTED, responsible_id=doer.id)
        s.add(plan)
        s.flush()
        s.add(PlanSubmission(plan_id=plan.id, evidence="Raport", submitted_by_id=doer.id))
        s.commit()
        return Session, (rm1.id, rm2.id, doer.id), plan.id


def test_concurrent_verify_and_reject(submitted):
    """Dwóch RM rozpatruje to samo zgłoszenie naraz: blokada wiersza przepuszcza jedną decyzję."""
    Session, (rm1, rm2, _), plan_id = submitted
    barrier = threading.Barrier(2)
    results: dict[str, str] = {}

    def run(name, rm_id, fn):
        with Session() as s:
            user = s.get(User, rm_id)
            barrier.wait()
            try:
                fn(s, user)
                results[name] = "ok"
            except Conflict:
                results[name] = "conflict"

    threads = [
        threading.Thread(target=run, args=("verify", rm1, lambda s, u: plans.verify_plan(s, u, plan_id, ReviewApprove()))),
        threading.Thread(target=run, args=("reject", rm2, lambda s, u: plans.reject_plan(
            s, u, plan_id, ReviewReject(note="Brak dowodu")))),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results.values()) == ["conflict", "ok"]
    with Session() as s:
        decided = s.query(PlanSubmission).filter(PlanSubmission.decision.is_not(None)).all()
        status = s.get(MitigationPlan, plan_id).status
    assert len(decided) == 1
    expected = PlanStatus.VERIFIED if results["verify"] == "ok" else PlanStatus.REJECTED
    assert status == expected


@pytest.mark.parametrize("values", [
    {"decision": SubmissionDecision.VERIFIED},                              # decyzja bez decydującego i daty
    {"decision": SubmissionDecision.REJECTED, "decided_at": datetime.now(timezone.utc)},  # odrzucenie bez uzasadnienia
])
def test_submission_check_constraints(submitted, values):
    Session, (rm1, _, doer), plan_id = submitted
    with Session() as s:
        extra = {"decided_by_id": rm1} if "decided_at" in values else {}
        s.add(PlanSubmission(plan_id=plan_id, evidence="x", submitted_by_id=doer, **values, **extra))
        with pytest.raises(IntegrityError):
            s.commit()


def test_migration_maps_old_statuses(migrate, pg_engine, alembic_cfg):
    """Stare statusy (planned/in_progress/done/overdue) przechodzą na nowy cykl i wracają przy downgrade."""
    migrate(f"{PLANS_REVISION}-1")
    with pg_engine.begin() as conn:
        conn.execute(text("INSERT INTO users (email, full_name, role, hashed_password, is_active, must_change_password,"
                          " failed_login_attempts) VALUES ('u@x.pl', 'U', 'RISK_MANAGER', 'x', true, false, 0)"))
        conn.execute(text("INSERT INTO assets (name, asset_type, classification, confidentiality, integrity, availability)"
                          " VALUES ('A', 'HARDWARE', 'INTERNAL', 1, 1, 1)"))
        conn.execute(text("INSERT INTO threats (name, source) VALUES ('T', 'TECHNICAL')"))
        conn.execute(text("INSERT INTO risks (asset_id, threat_id, likelihood, impact, status)"
                          " SELECT a.id, t.id, 2, 2, 'ASSESSED' FROM assets a, threats t"))
        for title, status in (("p", "PLANNED"), ("i", "IN_PROGRESS"), ("d", "DONE"), ("o", "OVERDUE")):
            conn.execute(text(f"INSERT INTO mitigation_plans (risk_id, title, status) "
                              f"SELECT id, '{title}', '{status}' FROM risks"))
    migrate("head")
    with pg_engine.connect() as conn:
        rows = dict(conn.execute(text("SELECT title, status::text FROM mitigation_plans")).all())
    assert rows == {"p": "ASSIGNED", "i": "IN_PROGRESS", "d": "VERIFIED", "o": "IN_PROGRESS"}

    # Cofamy do rewizji sprzed planów (a nie „o jedną”), bo nad nią mogą być nowsze migracje.
    command.downgrade(alembic_cfg, f"{PLANS_REVISION}-1")
    with pg_engine.connect() as conn:
        rows = dict(conn.execute(text("SELECT title, status::text FROM mitigation_plans")).all())
    assert rows == {"p": "PLANNED", "i": "IN_PROGRESS", "d": "DONE", "o": "IN_PROGRESS"}


@pytest.mark.parametrize("values", [
    {"status": PlanStatus.CANCELLED},                       # anulowane bez zapisu kto, kiedy, dlaczego
    {"cancel_reason": "Bez statusu i autora anulowania"},   # zapis anulowania przy zadaniu w toku
])
def test_cancellation_check_constraint(submitted, values):
    Session, _, plan_id = submitted
    with Session() as s:
        plan = s.get(MitigationPlan, plan_id)
        for field, value in values.items():
            setattr(plan, field, value)
        with pytest.raises(IntegrityError):
            s.commit()
