"""Analiza FAIR na prawdziwym PostgreSQL: duże ziarno (BIGINT), krzywa w JSONB i ograniczenia szacunków."""
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.assets.models import Asset, AssetType
from app.identity.models import Role, User
from app.risks import fair_service
from app.risks.models import FairAssessment, Risk, RiskStatus
from app.risks.schemas import FairCreate
from app.threats.models import Threat, ThreatSource

pytestmark = pytest.mark.postgres
PAYLOAD = FairCreate(frequency_min=0.5, frequency_most_likely=2, frequency_max=6, loss_min=10_000,
                     loss_most_likely=50_000, loss_max=400_000, rationale="Dane o incydentach z ostatnich lat")


@pytest.fixture
def session_factory(migrate, pg_engine):
    migrate("head")
    return sessionmaker(bind=pg_engine, expire_on_commit=False)


@pytest.fixture
def ids(session_factory):
    with session_factory() as s:
        rm = User(email="rm@firma.pl", full_name="Rita Manager", role=Role.RISK_MANAGER, hashed_password="x")
        asset = Asset(name="Baza", asset_type=AssetType.INFORMATION, confidentiality=3, integrity=2, availability=2)
        threat = Threat(name="Ransomware", source=ThreatSource.HUMAN_DELIBERATE)
        s.add_all([rm, asset, threat])
        s.flush()
        risk = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=4, impact=5, status=RiskStatus.ASSESSED)
        s.add(risk)
        s.commit()
        return rm.id, risk.id


def test_run_stores_bigint_seed_and_jsonb_curve(session_factory, ids):
    rm_id, risk_id = ids
    with session_factory() as s:
        entry = fair_service.run(s, s.get(User, rm_id), risk_id, PAYLOAD)
        seed, lec = entry.seed, entry.lec
    with session_factory() as s:
        stored = s.get(FairAssessment, entry.id)
        assert stored.seed == seed and seed.bit_length() <= 63
        assert stored.lec == lec and stored.lec[0][0] == 0


@pytest.mark.parametrize("values", [
    {"frequency_min": 3, "frequency_most_likely": 2, "frequency_max": 6},
    {"loss_min": -5, "loss_most_likely": 50_000, "loss_max": 400_000},
    {"probability_of_loss": 1.5},
    {"iterations": 0},
])
def test_check_constraints(session_factory, ids, values):
    rm_id, risk_id = ids
    base = dict(risk_id=risk_id, frequency_min=0.5, frequency_most_likely=2, frequency_max=6, loss_min=10_000,
                loss_most_likely=50_000, loss_max=400_000, rationale="Test", iterations=10_000, seed=1, ale=1, p10=0,
                p50=0, p90=1, p95=1, probability_of_loss=0.5, lec=[], created_by_id=rm_id)
    with session_factory() as s:
        s.add(FairAssessment(**{**base, **values}))
        with pytest.raises(IntegrityError):
            s.commit()
