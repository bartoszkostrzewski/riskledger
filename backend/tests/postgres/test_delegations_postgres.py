"""Zastępstwa na prawdziwym PostgreSQL: ograniczenia tabeli."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.identity.models import Delegation, Role, User

pytestmark = pytest.mark.postgres
TODAY = date.today()


@pytest.fixture
def users(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        a, b = (User(email=f"{n}@x.pl", full_name=n, role=Role.EMPLOYEE, hashed_password="x") for n in ("a", "b"))
        s.add_all([a, b])
        s.commit()
        return Session, a.id, b.id


@pytest.mark.parametrize("override", [
    {"delegate_id": None},                                          # sam siebie (uzupełniane niżej)
    {"ends_on": TODAY - timedelta(days=1)},                         # koniec przed początkiem
    {"covers_tasks": False},                                        # brak zakresu
    {"revoked_at": datetime.now(timezone.utc)},                     # odwołane bez autora odwołania
])
def test_check_constraints(users, override):
    Session, a, b = users
    values = {"delegator_id": a, "delegate_id": b, "covers_tasks": True, "starts_on": TODAY,
              "ends_on": TODAY + timedelta(days=3), "reason": "Urlop", "created_by_id": a, **override}
    if values["delegate_id"] is None:
        values["delegate_id"] = a
    with Session() as s:
        s.add(Delegation(**values))
        with pytest.raises(IntegrityError):
            s.commit()
