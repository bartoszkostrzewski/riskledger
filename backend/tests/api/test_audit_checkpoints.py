"""Punkty kontrolne audit logu ze znacznikiem czasu RFC 3161 – testowy TSA przez httpx.MockTransport, bez sieci."""
import hashlib
import json

import httpx
import pytest
from sqlalchemy import select, update

from app.audit import checkpoints, timestamp
from app.audit.models import AuditAction, AuditCheckpoint, AuditLog, CheckpointStatus
from app.audit.service import verify_chain
from app.audit.tsa_client import RESPONSE_TYPE, TsaClient
from app.cli import __main__ as cli
from app.core.config import settings
from app.jobs import audit_checkpoint as job
from app.models import Role
from tests.conftest import headers_for
from tests.tsa_fake import FakeTsa

ASSET = {"name": "Serwer plików", "asset_type": "hardware", "confidentiality": 2, "integrity": 3, "availability": 1}


@pytest.fixture
def tsa(tmp_path, monkeypatch):
    fake = FakeTsa()
    cert = tmp_path / "tsa-ca.pem"
    cert.write_bytes(fake.trusted_pem)
    monkeypatch.setattr(settings, "tsa_cert_file", str(cert))
    monkeypatch.setattr(settings, "audit_checkpoint_dir", str(tmp_path / "checkpoints"))
    return fake


@pytest.fixture
def entries(client, make_user):
    rm = headers_for(make_user(Role.RISK_MANAGER))
    for name in ("Serwer A", "Serwer B"):
        assert client.post("/api/v1/assets", json={**ASSET, "name": name}, headers=rm).status_code == 201


def client_for(fake: FakeTsa, **changes):
    """Klient TSA, którego odpowiedzi wydaje testowy urząd (opcjonalnie zepsute: inny skrót, nonce, odmowa)."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["content-type"] == "application/timestamp-query"
        return httpx.Response(200, content=fake.respond(request.content, **changes),
                              headers={"Content-Type": RESPONSE_TYPE})
    return lambda: TsaClient("https://tsa.test/tsr", transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_checkpoint_is_timestamped_stored_and_copied_outside_the_database(db, tsa, entries):
    checkpoint, files = checkpoints.create(db, client_for(tsa))
    last = db.scalars(select(AuditLog).where(AuditLog.entity_type == "assets").order_by(AuditLog.id.desc())).first()
    assert checkpoint.status == CheckpointStatus.TIMESTAMPED and checkpoint.error is None
    assert (checkpoint.last_entry_id, checkpoint.chain_hash, checkpoint.entries) == (last.id, last.hash, 2)
    assert checkpoint.hash_version == 2 and "Testowy TSA" in checkpoint.tsa_name and checkpoint.gen_time is not None

    # Pliki poza bazą: treść punktu i odpowiedź TSA; token potwierdza skrót właśnie tej treści.
    statement = files.statement.read_bytes()
    assert statement == checkpoints.statement_of(checkpoint)
    assert json.loads(statement)["chain_hash"] == last.hash
    assert files.response.read_bytes() == checkpoint.tsa_response
    timestamp.verify(files.response.read_bytes(), hashlib.sha256(statement).digest(), tsa.trusted_pem)

    entry = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert entry.action == AuditAction.AUDIT_CHECKPOINT_CREATED and entry.actor_id is None
    assert entry.actor_email == "system" and entry.entity_id == checkpoint.id
    assert entry.changes["status"]["new"] == "timestamped"
    assert verify_chain(db).valid                     # wpis o punkcie sam jest w łańcuchu


def test_only_the_digest_goes_to_the_tsa(db, tsa, entries):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content)
        return httpx.Response(200, content=tsa.respond(request.content), headers={"Content-Type": RESPONSE_TYPE})
    checkpoint, _ = checkpoints.create(db, lambda: TsaClient("https://tsa.test/tsr",
                                                             transport=httpx.MockTransport(handler)))
    digest = hashlib.sha256(checkpoints.statement_of(checkpoint)).digest()
    from asn1crypto import tsp
    request = tsp.TimeStampReq.load(seen[0])
    assert request["message_imprint"]["hashed_message"].native == digest
    assert checkpoint.chain_hash.encode() not in seen[0] and b"Serwer" not in seen[0]


@pytest.mark.parametrize(("changes", "fragment"), [
    ({"digest": hashlib.sha256(b"inny stan").digest()}, "innego skrótu"),
    ({"nonce": 1}, "nonce"),
    ({"status": "rejection"}, "odmówił"),
    ({"break_signature": True}, "Podpis"),
])
def test_bad_tsa_response_gives_tsa_failed(db, tsa, entries, changes, fragment):
    checkpoint, files = checkpoints.create(db, client_for(tsa, **changes))
    assert checkpoint.status == CheckpointStatus.TSA_FAILED and fragment in checkpoint.error
    assert checkpoint.tsa_response is None and checkpoint.gen_time is None
    assert files.statement.exists() and files.response is None
    entry = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert entry.action == AuditAction.AUDIT_CHECKPOINT_CREATED and entry.changes["status"]["new"] == "tsa_failed"


def test_unavailable_tsa_gives_tsa_failed_and_next_run_retries(db, tsa, entries):
    def down(_request):
        raise httpx.ConnectError("brak sieci")
    unavailable = lambda: TsaClient("https://tsa.test/tsr", transport=httpx.MockTransport(down),  # noqa: E731
                                    sleep=lambda _s: None)
    failed, _ = checkpoints.create(db, unavailable)
    assert failed.status == CheckpointStatus.TSA_FAILED and "brak połączenia" in failed.error
    retried, _ = checkpoints.create(db, client_for(tsa))                # następny przebieg zadania
    assert retried.status == CheckpointStatus.TIMESTAMPED and retried.id > failed.id


def test_missing_certificate_file_gives_tsa_failed(db, tsa, entries, monkeypatch):
    monkeypatch.setattr(settings, "tsa_cert_file", None)
    checkpoint, _ = checkpoints.create(db, client_for(tsa))
    assert checkpoint.status == CheckpointStatus.TSA_FAILED and "TSA_CERT_FILE" in checkpoint.error


def test_broken_chain_gets_no_checkpoint(db, tsa, entries):
    first = db.scalars(select(AuditLog).order_by(AuditLog.id)).first()
    db.execute(update(AuditLog).where(AuditLog.id == first.id).values(entity_id=999))
    db.commit()
    with pytest.raises(checkpoints.ChainBroken):
        checkpoints.create(db, client_for(tsa))
    assert db.scalar(select(AuditCheckpoint.id)) is None


def test_file_write_failure_keeps_the_checkpoint(db, tsa, entries, tmp_path, monkeypatch):
    blocker = tmp_path / "plik-zamiast-katalogu"
    blocker.write_text("x")
    monkeypatch.setattr(settings, "audit_checkpoint_dir", str(blocker))
    checkpoint, files = checkpoints.create(db, client_for(tsa))
    assert files is None and db.get(AuditCheckpoint, checkpoint.id).status == CheckpointStatus.TIMESTAMPED


def test_job_and_cli(db, tsa, entries, monkeypatch, capsys):
    monkeypatch.setattr(checkpoints, "make_client", client_for(tsa))
    monkeypatch.setattr(job, "SessionLocal", lambda: db)
    assert job.run_once() == CheckpointStatus.TIMESTAMPED
    monkeypatch.setattr(settings, "audit_checkpoint_enabled", False)
    assert job.run_once() is None

    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    assert cli.main(["audit-checkpoint", "--timestamp"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "timestamped" and len(out["files"]) == 2
    monkeypatch.setattr(checkpoints, "make_client", client_for(tsa, status="rejection"))
    assert cli.main(["audit-checkpoint", "--timestamp"]) == 2
