"""Deklaracja stosowania na prawdziwym PostgreSQL: ograniczenia statusów i równoległe wersje robocze."""
import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.errors import Conflict
from app.identity.models import Role, User
from app.soa import service
from app.soa.models import Implementation, SoaEntry, SoaStatus, SoaVersion

pytestmark = pytest.mark.postgres
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def session_factory(migrate, pg_engine):
    migrate("head")
    return sessionmaker(bind=pg_engine, expire_on_commit=False)


@pytest.fixture
def rm_id(session_factory):
    with session_factory() as s:
        rm = User(email="rm@firma.pl", full_name="Rita Manager", role=Role.RISK_MANAGER, hashed_password="x")
        s.add(rm)
        s.commit()
        return rm.id


@pytest.mark.parametrize("values", [
    {"status": SoaStatus.APPROVED},                                           # bez numeru i decyzji
    {"status": SoaStatus.DRAFT, "version": 1},                                # numer bez zatwierdzenia
    {"status": SoaStatus.PENDING},                                            # wysłana bez autora i opisu zmian
    {"status": SoaStatus.REJECTED, "submitted_at": NOW, "change_summary": "Zmiany",
     "decided_at": NOW},                                                      # odrzucona bez uzasadnienia i decydenta
])
def test_version_check_constraints(session_factory, rm_id, values):
    with session_factory() as s:
        extra = {"submitted_by_id": rm_id} if values.get("submitted_at") else {}
        s.add(SoaVersion(created_by_id=rm_id, **values, **extra))
        with pytest.raises(IntegrityError):
            s.commit()


def test_excluded_control_cannot_have_implementation(session_factory, rm_id):
    with session_factory() as s:
        version = SoaVersion(status=SoaStatus.DRAFT, created_by_id=rm_id)
        s.add(version)
        s.flush()
        s.add(SoaEntry(version_id=version.id, control_code="A.5.1", applicable=False,
                       implementation=Implementation.IMPLEMENTED))
        with pytest.raises(IntegrityError):
            s.commit()


def test_only_one_draft_in_database(session_factory, rm_id):
    with session_factory() as s:
        s.add_all([SoaVersion(status=SoaStatus.DRAFT, created_by_id=rm_id) for _ in range(2)])
        with pytest.raises(IntegrityError):
            s.commit()


def test_concurrent_drafts(session_factory, rm_id):
    """Dwa kliknięcia „Nowa wersja” naraz: częściowy indeks unikalny przepuszcza jedną, druga dostaje 409."""
    barrier = threading.Barrier(2)
    results: list[str] = []

    def run():
        with session_factory() as s:
            user = s.get(User, rm_id)
            barrier.wait()
            try:
                service.create_draft(s, user)
                results.append("ok")
            except Conflict:
                results.append("conflict")

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["conflict", "ok"]
    with session_factory() as s:
        assert s.query(SoaEntry).count() == 93   # przegrana transakcja nie zostawiła pozycji
