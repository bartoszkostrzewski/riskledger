"""Punkty kontrolne na prawdziwym PostgreSQL: tabela tylko do dopisywania i zapis punktu ze znacznikiem czasu."""
import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.audit import checkpoints
from app.audit import service as audit
from app.audit.models import AuditAction, AuditLog, CheckpointStatus
from app.audit.tsa_client import RESPONSE_TYPE, TsaClient
from app.core.config import settings
from app.identity.models import Role, User
from tests.tsa_fake import FakeTsa

pytestmark = pytest.mark.postgres

REVISION = "5118389761cc"


def _checkpoint(pg_engine, tmp_path, monkeypatch):
    fake = FakeTsa()
    cert = tmp_path / "tsa-ca.pem"
    cert.write_bytes(fake.trusted_pem)
    monkeypatch.setattr(settings, "tsa_cert_file", str(cert))
    monkeypatch.setattr(settings, "audit_checkpoint_dir", str(tmp_path / "checkpoints"))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=fake.respond(request.content), headers={"Content-Type": RESPONSE_TYPE})
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        user = User(email="a@x.pl", full_name="Anna", role=Role.EMPLOYEE, hashed_password="x")
        s.add(user)
        s.flush()
        audit.record(s, actor=None, action=AuditAction.CREATE, entity=user)
        s.commit()
        checkpoint, _ = checkpoints.create(s, lambda: TsaClient("https://tsa.test/tsr",
                                                                transport=httpx.MockTransport(handler)))
        return Session, checkpoint


def test_checkpoint_and_its_long_action_name_are_stored(migrate, pg_engine, tmp_path, monkeypatch):
    migrate("head")
    Session, checkpoint = _checkpoint(pg_engine, tmp_path, monkeypatch)
    assert checkpoint.status == CheckpointStatus.TIMESTAMPED
    with Session() as s:
        entry = s.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
        assert entry.action == AuditAction.AUDIT_CHECKPOINT_CREATED     # 24 znaki – kolumna ma 30
        assert audit.verify_chain(s).valid


@pytest.mark.parametrize("statement", [
    "UPDATE audit_checkpoints SET chain_hash = repeat('0', 64)",
    "DELETE FROM audit_checkpoints",
    "TRUNCATE audit_checkpoints",
])
def test_checkpoints_cannot_be_changed_or_removed(migrate, pg_engine, tmp_path, monkeypatch, statement):
    migrate("head")
    _checkpoint(pg_engine, tmp_path, monkeypatch)
    with pg_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="tylko do dopisywania"):
            conn.execute(text(statement))
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM audit_checkpoints")).scalar() == 1


def test_status_constraint(migrate, pg_engine):
    migrate("head")
    with pg_engine.connect() as conn:
        # „Potwierdzony” punkt bez odpowiedzi TSA to sprzeczność – baza go nie przyjmie.
        with pytest.raises(DBAPIError, match="ck_audit_checkpoint_status"):
            conn.execute(text(
                "INSERT INTO audit_checkpoints (created_at, chain_hash, entries, hash_version, status, tsa_url) "
                "VALUES (now(), repeat('0', 64), 0, 2, 'TIMESTAMPED', 'https://tsa.test')"
            ))


def test_downgrade_removes_table_and_upgrade_restores_protection(migrate, pg_engine):
    migrate(REVISION)
    migrate("-1")
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('audit_checkpoints')")).scalar() is None
    migrate(REVISION)
    with pg_engine.connect() as conn:
        triggers = conn.execute(text(
            "SELECT tgname FROM pg_trigger WHERE tgrelid = 'audit_checkpoints'::regclass AND NOT tgisinternal"
        )).scalars().all()
    assert set(triggers) == {"audit_checkpoints_append_only", "audit_checkpoints_no_truncate"}


def test_superuser_tampering_is_detected_by_checkpoints(migrate, pg_engine, tmp_path, monkeypatch):
    """Napastnik z uprawnieniami superużytkownika bazy wyłącza triggery: zmienia wpis sprzed punktu, usuwa wpisy
    po punkcie i całą tabelę punktów. Zostają pliki poza bazą – weryfikacja wskazuje każdy z tych śladów."""
    migrate("head")
    Session, checkpoint = _checkpoint(pg_engine, tmp_path, monkeypatch)
    with pg_engine.begin() as conn:
        conn.execute(text("ALTER TABLE audit_log DISABLE TRIGGER audit_log_append_only"))
        conn.execute(text("UPDATE audit_log SET hash = repeat('f', 64) WHERE id = :id"), {"id": checkpoint.last_entry_id})
        conn.execute(text("DELETE FROM audit_log WHERE id > :id"), {"id": checkpoint.last_entry_id})
        conn.execute(text("ALTER TABLE audit_log ENABLE TRIGGER audit_log_append_only"))
    with Session() as s:
        [check] = checkpoints.verify_all(s)
        assert check.source == "database" and not check.chain_matches and "inny hash" in check.problem

    with pg_engine.begin() as conn:
        conn.execute(text("ALTER TABLE audit_checkpoints DISABLE TRIGGER audit_checkpoints_append_only"))
        conn.execute(text("DELETE FROM audit_checkpoints"))
        conn.execute(text("ALTER TABLE audit_checkpoints ENABLE TRIGGER audit_checkpoints_append_only"))
    with Session() as s:
        [orphan] = checkpoints.verify_all(s)
        assert orphan.source == "file" and "nie istnieje w bazie" in orphan.problem and orphan.token_valid is True
