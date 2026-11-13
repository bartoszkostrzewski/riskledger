"""Ustalenia audytowe na prawdziwym PostgreSQL: ograniczenia, w tym niezależność zamknięcia."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.audit.models import AuditFinding, FindingClassification, FindingStatus
from app.identity.models import Role, User

pytestmark = pytest.mark.postgres


@pytest.fixture
def auditor(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        user = User(email="a@x.pl", full_name="Audytor", role=Role.AUDITOR, hashed_password="x")
        s.add(user)
        s.commit()
        return Session, user.id


@pytest.mark.parametrize("values", [
    # Zamknięte przez zgłaszającego – zabronione bez wyjątku, także w bazie.
    {"status": FindingStatus.CLOSED, "closed_at": datetime.now(timezone.utc), "closed_by_id": "REPORTER"},
    {"status": FindingStatus.CLOSED},                                   # zamknięte bez kto i kiedy
    {"status": FindingStatus.ACTION_PLANNED},                           # zaplanowane bez działania i odpowiedzialnego
])
def test_check_constraints(auditor, values):
    Session, auditor_id = auditor
    values = {k: (auditor_id if v == "REPORTER" else v) for k, v in values.items()}
    with Session() as s:
        s.add(AuditFinding(title="T", description="Opis ustalenia", classification=FindingClassification.OBSERVATION,
                           reported_by_id=auditor_id, **values))
        with pytest.raises(IntegrityError):
            s.commit()
