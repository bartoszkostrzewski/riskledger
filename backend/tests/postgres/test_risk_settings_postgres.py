"""Apetyt i progi na prawdziwym PostgreSQL: wersja z migracji, ograniczenia i równoległe wnioski."""
import threading

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.errors import Conflict
from app.identity.models import Role, User
from app.risks import settings
from app.risks.models import RiskSettings, SettingsStatus
from app.risks.schemas import SettingsProposal

pytestmark = pytest.mark.postgres


@pytest.fixture
def session_factory(migrate, pg_engine):
    migrate("head")
    return sessionmaker(bind=pg_engine, expire_on_commit=False)


def test_migration_creates_initial_version(session_factory):
    with session_factory() as s:
        current = settings.current(s)
    assert (current.version, current.appetite, tuple(current.thresholds)) == (1, 9, (4, 9, 16))


@pytest.mark.parametrize("values", [
    {"low_max": 9, "medium_max": 4, "high_max": 16, "appetite": 9, "status": SettingsStatus.PENDING},
    {"low_max": 4, "medium_max": 9, "high_max": 25, "appetite": 9, "status": SettingsStatus.PENDING},
    {"low_max": 4, "medium_max": 9, "high_max": 16, "appetite": 30, "status": SettingsStatus.PENDING},
    # Zatwierdzona bez numeru wersji i bez daty decyzji.
    {"low_max": 4, "medium_max": 9, "high_max": 16, "appetite": 9, "status": SettingsStatus.APPROVED},
    # Odrzucona bez uzasadnienia.
    {"low_max": 4, "medium_max": 9, "high_max": 16, "appetite": 9, "status": SettingsStatus.REJECTED},
])
def test_check_constraints(session_factory, values):
    with session_factory() as s:
        s.add(RiskSettings(justification="Test ograniczeń", **values))
        with pytest.raises(IntegrityError):
            s.commit()


def test_concurrent_proposals(session_factory):
    """Dwóch RM składa wniosek naraz: częściowy indeks unikalny przepuszcza jeden, drugi dostaje 409."""
    with session_factory() as s:
        rms = [User(email=f"rm{i}@x.pl", full_name=f"RM {i}", role=Role.RISK_MANAGER, hashed_password="x")
               for i in (1, 2)]
        s.add_all(rms)
        s.commit()
        ids = [u.id for u in rms]

    barrier = threading.Barrier(2)
    results: list[str] = []

    def run(rm_id, appetite):
        with session_factory() as s:
            user = s.get(User, rm_id)
            barrier.wait()
            try:
                settings.propose(s, user, SettingsProposal(appetite=appetite, low_max=4, medium_max=9, high_max=16,
                                                           justification="Równoległy wniosek RM"))
                results.append("ok")
            except Conflict:
                results.append("conflict")

    threads = [threading.Thread(target=run, args=(ids[0], 10)), threading.Thread(target=run, args=(ids[1], 11))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["conflict", "ok"]
