"""Raport na prawdziwym PostgreSQL: wpis report_generated przechodzi przez trigger append-only i łańcuch hashy."""
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.audit.models import AuditAction, AuditLog
from app.audit.service import verify_chain
from app.identity.models import Role, User
from app.reports import service

pytestmark = pytest.mark.postgres


@pytest.fixture
def session_factory(migrate, pg_engine):
    migrate("head")
    return sessionmaker(bind=pg_engine, expire_on_commit=False)


def test_report_is_logged_in_the_hash_chain(session_factory):
    with session_factory() as s:
        auditor = User(email="audytor@firma.pl", full_name="Anna Audytor", role=Role.AUDITOR, hashed_password="x")
        s.add(auditor)
        s.commit()
        first = service.risk_register(s, auditor)
        second = service.risk_register(s, auditor)

    with session_factory() as s:
        entries = s.scalars(select(AuditLog).where(AuditLog.action == AuditAction.REPORT_GENERATED)
                            .order_by(AuditLog.id)).all()
        assert [e.changes["sha256"]["new"] for e in entries] == [first.sha256, second.sha256]
        # Drugi raport audytora wskazuje w punkcie kontrolnym wpis o pierwszym raporcie.
        assert entries[1].changes["audit_checkpoint_entry_id"]["new"] == entries[0].id
        assert verify_chain(s).valid
