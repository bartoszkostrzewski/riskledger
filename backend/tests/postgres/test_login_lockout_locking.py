"""Równoległe nieudane logowania: blokada wiersza (FOR UPDATE) sprawia, że żadna próba nie ginie z licznika."""
import threading

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.identity import security, service
from app.identity.models import Role, User

pytestmark = pytest.mark.postgres

PARALLEL = 5


def test_parallel_failures_are_all_counted(migrate, pg_engine, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "login_max_failed_attempts", 50)   # bez blokady: liczymy same próby

    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        user = User(email="p@x.pl", full_name="Pracownik", role=Role.EMPLOYEE,
                    hashed_password=security.hash_password("dlugie-haslo-123"))
        s.add(user)
        s.commit()
        user_id = user.id

    barrier = threading.Barrier(PARALLEL)

    def attempt():
        with Session() as s:
            barrier.wait()
            assert service.authenticate(s, "p@x.pl", "zle-haslo-123456") is None

    threads = [threading.Thread(target=attempt) for _ in range(PARALLEL)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with Session() as s:
        assert s.get(User, user_id).failed_login_attempts == PARALLEL


def test_negative_counter_is_rejected_by_database(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine)
    with Session() as s:
        s.add(User(email="n@x.pl", full_name="Ujemny", role=Role.EMPLOYEE, hashed_password="x",
                   failed_login_attempts=-1))
        with pytest.raises(IntegrityError):
            s.commit()
