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


# ───────────────────────────── Weryfikacja i API ─────────────────────────────
VERIFY = "/api/v1/audit-log/verify"
CHECKPOINTS = "/api/v1/audit-log/checkpoints"


@pytest.fixture
def auditor(make_user):
    return headers_for(make_user(Role.AUDITOR))


def _recompute_chain(db):
    """Fałszerz ZNAJĄCY klucz K przelicza cały łańcuch po zmianie wpisu – łańcuch jest wtedy spójny."""
    from app.audit.chain import GENESIS_HASH, entry_hash
    from app.audit.service import content_of
    prev = GENESIS_HASH
    for e in db.scalars(select(AuditLog).order_by(AuditLog.id)).all():
        e.prev_hash, e.hash = prev, entry_hash(content_of(e), prev, e.hash_version, settings.audit_key)
        db.flush()
        prev = e.hash
    db.commit()


def test_untouched_log_and_checkpoint_verify(client, db, tsa, entries, auditor):
    checkpoints.create(db, client_for(tsa))
    body = client.get(VERIFY, headers=auditor).json()
    assert body["valid"] and body["chain_valid"] and body["checkpoints_valid"] and body["first_problem"] is None
    [check] = body["checkpoints"]
    assert check["source"] == "database" and check["ok"] and check["chain_matches"]
    assert check["token_valid"] is True and check["logged"] is True and check["file_present"] is True
    assert body["last_hash_version"] == 2
    entry = db.scalars(select(AuditLog).where(AuditLog.action == AuditAction.INTEGRITY_VERIFIED)).first()
    assert entry.changes["checkpoints_checked"]["new"] == 1 and entry.changes["checkpoints_valid"]["new"] is True


def test_changed_entry_before_checkpoint_is_detected_even_with_recomputed_chain(client, db, tsa, entries, auditor):
    checkpoints.create(db, client_for(tsa))
    first = db.scalars(select(AuditLog).order_by(AuditLog.id)).first()
    first.changes = {"name": {"old": None, "new": "Podmienione"}}
    _recompute_chain(db)
    body = client.get(VERIFY, headers=auditor).json()
    assert body["chain_valid"] is True                         # łańcuch przeliczony kluczem – sam w sobie spójny
    assert body["valid"] is False and body["checkpoints_valid"] is False
    assert "inny hash" in body["first_problem"] and body["checkpoints"][0]["chain_matches"] is False


def test_deleted_entries_after_checkpoint_are_detected(client, db, tsa, entries, auditor):
    checkpoint, _ = checkpoints.create(db, client_for(tsa))
    db.execute(AuditLog.__table__.delete().where(AuditLog.id > checkpoint.last_entry_id))   # wpis o utworzeniu też
    db.commit()
    body = client.get(VERIFY, headers=auditor).json()
    assert body["chain_valid"] is True and body["checkpoints_valid"] is False
    assert "usunięto wpisy po punkcie" in body["first_problem"]


def test_deleted_checkpoint_table_is_detected_from_files(client, db, tsa, entries, auditor):
    checkpoints.create(db, client_for(tsa))
    db.execute(AuditCheckpoint.__table__.delete())
    db.commit()
    body = client.get(VERIFY, headers=auditor).json()
    [orphan] = body["checkpoints"]
    assert orphan["source"] == "file" and orphan["ok"] is False and orphan["token_valid"] is True
    assert "nie istnieje w bazie" in orphan["problem"] and body["valid"] is False


def test_replaced_tsa_token_is_detected(client, db, tsa, entries, auditor):
    first, _ = checkpoints.create(db, client_for(tsa))
    second, _ = checkpoints.create(db, client_for(tsa))
    db.execute(AuditCheckpoint.__table__.update().where(AuditCheckpoint.id == first.id)
               .values(tsa_response=second.tsa_response))
    db.commit()
    db.expire_all()   # zmiana „z zewnątrz” (bezpośrednio w bazie) – sesja testu nie może trzymać starej wartości
    body = client.get(VERIFY, headers=auditor).json()
    bad = next(c for c in body["checkpoints"] if c["id"] == first.id)
    assert bad["token_valid"] is False and "innego skrótu" in bad["problem"]


def test_tsa_failed_checkpoint_and_missing_certificate_are_not_violations(client, db, tsa, entries, auditor,
                                                                          monkeypatch):
    checkpoints.create(db, client_for(tsa, status="rejection"))
    checkpoints.create(db, client_for(tsa))
    monkeypatch.setattr(settings, "tsa_cert_file", None)
    body = client.get(VERIFY, headers=auditor).json()
    assert body["valid"] is True
    failed, timestamped = body["checkpoints"]
    assert failed["status"] == "tsa_failed" and failed["token_valid"] is None and failed["ok"]
    assert timestamped["token_valid"] is None and "TSA_CERT_FILE" in timestamped["note"]


def test_list_and_download_checkpoint_files(client, db, tsa, entries, auditor):
    timestamped, files = checkpoints.create(db, client_for(tsa))
    failed, _ = checkpoints.create(db, client_for(tsa, status="rejection"))
    listed = client.get(CHECKPOINTS, headers=auditor).json()
    assert [c["id"] for c in listed] == [failed.id, timestamped.id]           # najnowsze pierwsze
    assert listed[1]["can"] == {"download_statement": True, "download_token": True}
    assert listed[0]["can"]["download_token"] is False and listed[0]["error"]

    statement = client.get(f"{CHECKPOINTS}/{timestamped.id}/json", headers=auditor)
    assert statement.status_code == 200 and statement.content == files.statement.read_bytes()
    assert statement.headers["content-disposition"].endswith('.json"')
    token = client.get(f"{CHECKPOINTS}/{timestamped.id}/tsr", headers=auditor)
    assert token.content == files.response.read_bytes()
    assert token.headers["content-type"] == "application/timestamp-reply"
    assert client.get(f"{CHECKPOINTS}/{failed.id}/tsr", headers=auditor).status_code == 404
    assert client.get(f"{CHECKPOINTS}/9999/json", headers=auditor).status_code == 404
    assert client.get(f"{CHECKPOINTS}/{timestamped.id}/pdf", headers=auditor).status_code == 422


def test_auditor_report_shows_last_timestamped_checkpoint(client, db, tsa, entries, auditor):
    from tests.api.test_reports import text_of
    checkpoint, _ = checkpoints.create(db, client_for(tsa))
    text = text_of(client.get("/api/v1/reports/risk-register.pdf", headers=auditor).content)
    assert "Ostatni punkt kontrolny ze znacznikiem czasu" in text
    assert f"#{checkpoint.id}" in text and "Testowy TSA" in text and checkpoint.chain_hash[:16] in text


def _as_v1(db, after_id: int = 0):
    """Przelicza wpisy o id > after_id zwykłym SHA-256 jako wersję 1 (dziennik sprzed HMAC albo napastnik bez K)."""
    from app.audit.chain import GENESIS_HASH, entry_hash
    from app.audit.service import content_of
    entries = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    prev = next((e.hash for e in reversed(entries) if e.id <= after_id), GENESIS_HASH)
    for e in (e for e in entries if e.id > after_id):
        e.hash_version, e.prev_hash = 1, prev
        e.hash = entry_hash(content_of(e), prev, 1)
        db.flush()
        prev = e.hash
    db.commit()


def test_v1_relabelling_after_the_first_checkpoint_past_hmac_is_detected(client, db, tsa, entries, auditor,
                                                                        make_user):
    """Scenariusz z testu ręcznego: dziennik sprzed HMAC (v1), punkt, nowe wpisy już w v2 – napastnik bez klucza
    przelicza wpisy po punkcie jako v1. Łańcuch i hash punktu się zgadzają; wykrywa to granica writer_version."""
    _as_v1(db)                                            # stary dziennik w wersji 1
    checkpoint, _ = checkpoints.create(db, client_for(tsa))
    assert (checkpoint.hash_version, checkpoint.writer_version) == (1, 2)
    client.post("/api/v1/assets", json={**ASSET, "name": "Serwer C"}, headers=headers_for(make_user(Role.RISK_MANAGER)))
    assert {e.hash_version for e in db.scalars(select(AuditLog).where(AuditLog.id > checkpoint.last_entry_id))} == {2}

    _as_v1(db, after_id=checkpoint.last_entry_id)          # napastnik bez klucza K
    body = client.get(VERIFY, headers=auditor).json()
    assert body["chain_valid"] is True and body["checkpoints"][0]["chain_matches"] is True
    assert body["valid"] is False and "niższą wersję algorytmu" in body["first_problem"]


def test_checkpoint_without_writer_version_keeps_its_old_statement(db, tsa, entries):
    """Punkty sprzed kolumny writer_version: treść bez tego pola, więc ich tokeny TSA nadal się zgadzają."""
    from app.audit.chain import checkpoint_statement
    checkpoint, _ = checkpoints.create(db, client_for(tsa))
    old = checkpoint_statement(created_at=checkpoint.created_at, last_entry_id=checkpoint.last_entry_id,
                               chain_hash=checkpoint.chain_hash, entries=checkpoint.entries,
                               hash_version=checkpoint.hash_version)
    assert b"writer_version" not in old and b"writer_version" in checkpoints.statement_of(checkpoint)
