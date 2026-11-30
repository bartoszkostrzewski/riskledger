"""Ryzyka na prawdziwym PostgreSQL: ograniczenia CHECK, unikalna para i równoległe oceny."""
import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.assets.models import Asset, AssetType
from app.core.errors import Conflict
from app.identity.models import Role, User
from app.risks import service
from app.risks.models import CloseReason, Risk, RiskAssessment, RiskStatus, TreatmentStrategy
from app.risks.schemas import AssessmentCreate, RiskCreate
from app.threats.models import Threat, ThreatSource

pytestmark = pytest.mark.postgres


@pytest.fixture
def setup(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        rms = [User(email=f"rm{i}@x.pl", full_name=f"RM {i}", role=Role.RISK_MANAGER, hashed_password="x")
               for i in (1, 2)]
        s.add_all(rms)
        s.flush()
        asset = Asset(name="Serwer", asset_type=AssetType.HARDWARE, confidentiality=2, integrity=2,
                      availability=2, owner_id=rms[0].id)
        threat = Threat(name="Awaria", source=ThreatSource.TECHNICAL)
        s.add_all([asset, threat])
        s.commit()
        return Session, [u.id for u in rms], asset.id, threat.id


@pytest.mark.parametrize("values", [
    {"likelihood": 3},                                                   # P bez S
    {"likelihood": 6, "impact": 3},                                      # poza skalą
    {"residual_likelihood": 2, "residual_impact": 2},                    # szczątkowa bez nieodłącznej
    {"likelihood": 3, "impact": 3, "residual_likelihood": 2},            # szczątkowa bez pary
])
def test_risk_check_constraints(setup, values):
    Session, _, asset_id, threat_id = setup
    with Session() as s:
        s.add(Risk(asset_id=asset_id, threat_id=threat_id, **values))
        with pytest.raises(IntegrityError):
            s.commit()


def test_assessment_check_constraint(setup):
    Session, (rm_id, _), asset_id, threat_id = setup
    with Session() as s:
        risk = Risk(asset_id=asset_id, threat_id=threat_id)
        s.add(risk)
        s.flush()
        s.add(RiskAssessment(risk_id=risk.id, likelihood=3, impact=0, assessed_by_id=rm_id))
        with pytest.raises(IntegrityError):
            s.commit()


def test_concurrent_reports_of_the_same_pair(setup):
    """Dwa równoległe zgłoszenia tej samej pary: jedno przechodzi, drugie dostaje 409 (UNIQUE)."""
    Session, rm_ids, asset_id, threat_id = setup
    barrier = threading.Barrier(2)
    results: list[str] = []

    def run(rm_id):
        with Session() as s:
            user = s.get(User, rm_id)
            barrier.wait()
            try:
                service.create_risk(s, user, RiskCreate(asset_id=asset_id, threat_id=threat_id))
                results.append("ok")
            except Conflict:
                results.append("conflict")

    threads = [threading.Thread(target=run, args=(i,)) for i in rm_ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["conflict", "ok"]


def test_concurrent_assessments_keep_current_value_in_sync_with_history(setup):
    """Bieżąca ocena ryzyka zawsze odpowiada ostatniemu wpisowi historii, także przy równoległych ocenach.

    Kolejność zapewnia blokada wiersza przy UPDATE ryzyka (ORM aktualizuje ryzyko przed INSERT-em do historii)
    i kolejka zapisów do audit logu. Jawne FOR UPDATE w serwisie chroni dodatkowo decyzje oparte na odczytanym
    stanie (np. status przed wyborem strategii); ten test go nie izoluje – to test regresji niezmiennika.
    """
    Session, rm_ids, asset_id, threat_id = setup
    with Session() as s:
        risk = service.create_risk(s, s.get(User, rm_ids[0]), RiskCreate(asset_id=asset_id, threat_id=threat_id))
        risk_id = risk.id

    for round_ in range(10):
        barrier = threading.Barrier(2)

        def run(rm_id, likelihood):
            with Session() as s:
                user = s.get(User, rm_id)
                barrier.wait()  # noqa: B023 – wątki kończą się w tej samej iteracji
                service.assess_risk(s, user, risk_id, AssessmentCreate(likelihood=likelihood, impact=likelihood))

        threads = [threading.Thread(target=run, args=(rm_ids[0], 2)), threading.Thread(target=run, args=(rm_ids[1], 4))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        with Session() as s:
            latest = s.scalars(select(RiskAssessment).where(RiskAssessment.risk_id == risk_id)
                               .order_by(RiskAssessment.id.desc())).first()
            current = s.get(Risk, risk_id)
            assert (current.likelihood, current.impact) == (latest.likelihood, latest.impact), f"runda {round_}"


def test_downgrade_keeps_assessed_risks(setup, migrate, pg_engine):
    """Downgrade działa, gdy wszystkie ryzyka mają ocenę (stary schemat wymagał P i S)."""
    Session, rm_ids, asset_id, threat_id = setup
    with Session() as s:
        service.create_risk(s, s.get(User, rm_ids[0]), RiskCreate(
            asset_id=asset_id, threat_id=threat_id, assessment=AssessmentCreate(likelihood=2, impact=3)))
    migrate("-1")
    with pg_engine.connect() as conn:
        assert conn.scalar(text("SELECT likelihood * impact FROM risks")) == 6
    migrate("head")


@pytest.mark.parametrize("values", [
    {"status": RiskStatus.CLOSED},                                      # zamknięte bez zapisu zamknięcia
    {"closed_at": datetime.now(timezone.utc), "close_reason": CloseReason.REDUCED,
     "close_justification": "x"},                                       # zapis zamknięcia bez statusu i autora
])
def test_closure_check_constraint(setup, values):
    Session, (rm_id, _), asset_id, threat_id = setup
    with Session() as s:
        s.add(Risk(asset_id=asset_id, threat_id=threat_id, likelihood=2, impact=2, **values))
        with pytest.raises(IntegrityError):
            s.commit()


RESIDUAL_REVISION = "e25587c4a274"


def test_residual_above_inherent_is_rejected(setup):
    Session, (rm_id, _), asset_id, threat_id = setup
    with Session() as s:
        s.add(Risk(asset_id=asset_id, threat_id=threat_id, likelihood=2, impact=2, residual_likelihood=3,
                   residual_impact=1, treatment=TreatmentStrategy.MITIGATE))
        with pytest.raises(IntegrityError):
            s.commit()


def test_migration_clears_invalid_current_residual_and_keeps_history(migrate, pg_engine, alembic_cfg):
    from alembic import command

    migrate(f"{RESIDUAL_REVISION}-1")
    with pg_engine.begin() as conn:
        conn.execute(text("INSERT INTO users (email, full_name, role, hashed_password, is_active, must_change_password,"
                          " failed_login_attempts) VALUES ('rm@x.pl', 'RM', 'RISK_MANAGER', 'x', true, false, 0)"))
        conn.execute(text("INSERT INTO assets (name, asset_type, classification, confidentiality, integrity, availability)"
                          " VALUES ('A', 'HARDWARE', 'INTERNAL', 1, 1, 1)"))
        conn.execute(text("INSERT INTO threats (name, source) VALUES ('T', 'TECHNICAL')"))
        conn.execute(text("INSERT INTO risks (asset_id, threat_id, likelihood, impact, residual_likelihood, residual_impact,"
                          " status) SELECT a.id, t.id, 1, 3, 3, 4, 'TREATING' FROM assets a, threats t"))
        conn.execute(text("INSERT INTO risk_assessments (risk_id, likelihood, impact, residual_likelihood, residual_impact,"
                          " assessed_by_id) SELECT r.id, 1, 3, 3, 4, u.id FROM risks r, users u"))
    command.upgrade(alembic_cfg, RESIDUAL_REVISION)
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT residual_likelihood, residual_impact FROM risks")).one() == (None, None)
        assert conn.execute(text("SELECT residual_likelihood, residual_impact FROM risk_assessments")).one() == (3, 4)
