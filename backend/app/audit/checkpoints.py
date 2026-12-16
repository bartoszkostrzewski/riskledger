"""Punkty kontrolne audit logu ze znacznikiem czasu RFC 3161: stan łańcucha → TSA → baza, pliki i wpis w dzienniku.

Punkt kontrolny utrwala stan łańcucha (ostatni wpis i jego hash) w trzech miejscach: w tabeli audit_checkpoints
(tylko do dopisywania), w plikach poza bazą (AUDIT_CHECKPOINT_DIR, osobny wolumen) i – przez znacznik czasu –
u zewnętrznego urzędu. Późniejsza zmiana albo usunięcie wpisów sprzed punktu, a nawet całej tabeli punktów,
wychodzi przy weryfikacji, bo pliki i podpisany token zostają.

Niedostępny TSA nie blokuje aplikacji: punkt zapisuje się ze statusem `tsa_failed` i przyczyną, a następny
przebieg zadania próbuje znowu.
"""
import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import chain, timestamp
from app.audit import service as audit
from app.audit.models import AuditAction, AuditCheckpoint, AuditLog, CheckpointStatus
from app.audit.tsa_client import TsaClient, TsaUnavailable
from app.core.config import settings
from app.core.logging import log_event

log = logging.getLogger("app.audit.checkpoints")


class ChainBroken(Exception):
    """Łańcuch jest uszkodzony – punktu kontrolnego nie tworzymy, bo potwierdziłby stan po fałszerstwie."""


@dataclass(frozen=True)
class CheckpointFiles:
    statement: Path
    response: Path | None


def make_client() -> TsaClient:
    """Fabryka klienta – w testach podmieniana na wersję bez sieci."""
    return TsaClient(settings.tsa_url)


def statement_of(checkpoint: AuditCheckpoint) -> bytes:
    return chain.checkpoint_statement(
        created_at=checkpoint.created_at, last_entry_id=checkpoint.last_entry_id, chain_hash=checkpoint.chain_hash,
        entries=checkpoint.entries, hash_version=checkpoint.hash_version,
    )


def trusted_certificates() -> bytes:
    """Certyfikaty TSA do weryfikacji tokenu (TSA_CERT_FILE). Brak pliku to błąd konfiguracji, a nie sieci."""
    if not settings.tsa_cert_file:
        raise timestamp.TimestampError("Nie ustawiono TSA_CERT_FILE – nie da się sprawdzić podpisu tokenu TSA")
    try:
        return Path(settings.tsa_cert_file).read_bytes()
    except OSError as exc:
        raise timestamp.TimestampError(f"Nie można odczytać TSA_CERT_FILE ({exc.strerror})") from None


def create(db: Session, client_factory: Callable[[], TsaClient] | None = None,
           now: datetime | None = None) -> tuple[AuditCheckpoint, CheckpointFiles | None]:
    """Tworzy punkt kontrolny bieżącego stanu łańcucha. Zwraca punkt i zapisane pliki (None, gdy zapis się nie udał)."""
    result = audit.verify_chain(db)
    if not result.valid:
        log_event(log, logging.ERROR, "audit_checkpoint_chain_broken", first_broken_id=result.first_broken_id)
        raise ChainBroken(result.reason or "Łańcuch audit logu jest uszkodzony")
    last_version = db.scalar(select(AuditLog.hash_version).where(AuditLog.id == result.last_entry_id))
    checkpoint = AuditCheckpoint(
        created_at=(now or datetime.now(timezone.utc)), last_entry_id=result.last_entry_id,
        chain_hash=result.chain_hash, entries=result.entries_checked, hash_version=last_version or chain.HASH_VERSION,
        tsa_url=settings.tsa_url,
    )
    digest = hashlib.sha256(statement_of(checkpoint)).digest()
    try:
        trusted = trusted_certificates()
        nonce = timestamp.new_nonce()
        with (client_factory or make_client)() as client:
            response = client.timestamp(timestamp.build_request(digest, nonce))
        token = timestamp.verify(response, digest, trusted, nonce)
        checkpoint.status = CheckpointStatus.TIMESTAMPED
        checkpoint.tsa_response, checkpoint.gen_time, checkpoint.tsa_name = response, token.gen_time, token.tsa_name
    except (TsaUnavailable, timestamp.TimestampError) as exc:
        checkpoint.status, checkpoint.error = CheckpointStatus.TSA_FAILED, str(exc)

    db.add(checkpoint)
    db.flush()
    audit.record(db, actor=None, action=AuditAction.AUDIT_CHECKPOINT_CREATED, entity=checkpoint, changes={
        key: {"old": None, "new": value} for key, value in {
            "status": checkpoint.status.value, "last_entry_id": checkpoint.last_entry_id,
            "chain_hash": checkpoint.chain_hash, "entries": checkpoint.entries,
            "gen_time": checkpoint.gen_time.isoformat() if checkpoint.gen_time else None,
            "tsa_name": checkpoint.tsa_name, "error": checkpoint.error,
        }.items()
    })
    db.commit()
    log_event(log, logging.INFO if checkpoint.status == CheckpointStatus.TIMESTAMPED else logging.WARNING,
              "audit_checkpoint_created", checkpoint_id=checkpoint.id, status=checkpoint.status.value,
              last_entry_id=checkpoint.last_entry_id, error=checkpoint.error)
    return checkpoint, _write_files(checkpoint)


def _write_files(checkpoint: AuditCheckpoint) -> CheckpointFiles | None:
    """Kopia poza bazą: treść punktu (.json) i odpowiedź TSA (.tsr). Błąd zapisu nie cofa punktu w bazie."""
    directory = Path(settings.audit_checkpoint_dir)
    stem = f"checkpoint-{checkpoint.created_at.astimezone(timezone.utc):%Y%m%d-%H%M%S}-{checkpoint.id}"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        statement = directory / f"{stem}.json"
        statement.write_bytes(statement_of(checkpoint))
        response = None
        if checkpoint.tsa_response is not None:
            response = directory / f"{stem}.tsr"
            response.write_bytes(checkpoint.tsa_response)
    except OSError as exc:
        log_event(log, logging.ERROR, "audit_checkpoint_files_failed", checkpoint_id=checkpoint.id, error=exc.strerror)
        return None
    return CheckpointFiles(statement, response)
