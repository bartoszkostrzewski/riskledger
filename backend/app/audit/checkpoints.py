"""Punkty kontrolne audit logu ze znacznikiem czasu RFC 3161: stan łańcucha → TSA → baza, pliki i wpis w dzienniku.

Punkt kontrolny utrwala stan łańcucha (ostatni wpis i jego hash) w trzech miejscach: w tabeli audit_checkpoints
(tylko do dopisywania), w plikach poza bazą (AUDIT_CHECKPOINT_DIR, osobny wolumen) i – przez znacznik czasu –
u zewnętrznego urzędu. Późniejsza zmiana albo usunięcie wpisów sprzed punktu, a nawet całej tabeli punktów,
wychodzi przy weryfikacji, bo pliki i podpisany token zostają.

Niedostępny TSA nie blokuje aplikacji: punkt zapisuje się ze statusem `tsa_failed` i przyczyną, a następny
przebieg zadania próbuje znowu.
"""
import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.audit import chain, timestamp
from app.audit import service as audit
from app.audit.models import AuditAction, AuditCheckpoint, AuditLog, CheckpointStatus
from app.audit.tsa_client import TsaClient, TsaUnavailable
from app.audit.schemas import CheckpointRead
from app.core.config import settings
from app.core.errors import NotFound, ensure
from app.core.logging import log_event
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action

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
        entries=checkpoint.entries, hash_version=checkpoint.hash_version, writer_version=checkpoint.writer_version,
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
        writer_version=chain.HASH_VERSION, tsa_url=settings.tsa_url,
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


# ───────────────────────────── Weryfikacja ─────────────────────────────
@dataclass(frozen=True)
class CheckpointCheck:
    """Wynik sprawdzenia jednego punktu: z bazy albo z pliku poza bazą, któremu brak odpowiednika w bazie."""
    source: str                    # "database" | "file"
    id: int | None
    created_at: datetime | None
    last_entry_id: int | None
    chain_hash: str
    status: str
    gen_time: datetime | None
    tsa_name: str | None
    chain_matches: bool            # wpis z punktu istnieje i ma ten sam hash co wtedy
    token_valid: bool | None       # None: punkt bez znacznika (tsa_failed) albo nie da się go sprawdzić
    logged: bool | None            # w dzienniku jest wpis o utworzeniu punktu (None dla punktu z pliku)
    file_present: bool | None      # plik .json leży w AUDIT_CHECKPOINT_DIR (None: katalogu brak)
    problem: str | None = None     # naruszenie integralności – pierwsze wykryte
    note: str | None = None        # informacja, która nie jest naruszeniem (np. brak TSA_CERT_FILE)

    @property
    def ok(self) -> bool:
        return self.problem is None


def _token_check(response: bytes | None, statement: bytes, trusted: bytes | None) -> tuple[bool | None, str | None]:
    if response is None:
        return None, None
    if trusted is None:
        return None, "Nie sprawdzono znacznika czasu: brak TSA_CERT_FILE"
    try:
        timestamp.verify(response, hashlib.sha256(statement).digest(), trusted)
    except timestamp.TimestampError as exc:
        return False, str(exc)
    return True, None


def _chain_check(last_entry_id: int | None, chain_hash: str, hashes: dict[int, str]) -> str | None:
    if last_entry_id is None:
        return None if chain_hash == chain.GENESIS_HASH else "Punkt pustego dziennika ma niezerowy hash"
    if last_entry_id not in hashes:
        return f"Wpis #{last_entry_id} z punktu kontrolnego usunięto z dziennika"
    if hashes[last_entry_id] != chain_hash:
        return (f"Wpis #{last_entry_id} ma inny hash niż w chwili punktu kontrolnego – "
                "dziennik zmieniono albo przeliczono łańcuch")
    return None


def _downgrade_after(db: Session, last_entry_id: int | None, version: int) -> str | None:
    """Dolna granica wersji: punkt potwierdzony tokenem TSA zapisał, że od tej chwili wpisy powstają w wersji
    `version` (`writer_version`, a dla starszych punktów – wersja ostatniego wpisu).

    Każdy późniejszy wpis musi być co najmniej w tej wersji. Bez tego napastnik z samym dostępem do bazy
    przeliczyłby wpisy po punkcie, którego ostatni wpis był jeszcze w wersji 1, zwykłym SHA-256 i oznaczył je
    jako wersję 1 – sam łańcuch (bez żadnego wpisu v2) nie miałby jak wykryć obniżenia wersji.
    """
    if version < 2 or last_entry_id is None:
        return None
    downgraded = db.scalar(select(AuditLog.id).where(AuditLog.id > last_entry_id, AuditLog.hash_version < version)
                           .order_by(AuditLog.id).limit(1))
    if downgraded is None:
        return None
    return (f"Wpis #{downgraded} po punkcie kontrolnym ma niższą wersję algorytmu niż potwierdzona w punkcie "
            f"(v{version}) – łańcuch przeliczono bez klucza")


def _files(directory: Path) -> dict[str, Path]:
    try:
        return {p.name: p for p in directory.glob("checkpoint-*.json")}
    except OSError:
        return {}


def verify_all(db: Session) -> list[CheckpointCheck]:
    """Sprawdza każdy punkt z bazy i każdy plik punktu poza bazą względem bieżącego dziennika.

    Wykrywa: zmianę albo przeliczenie wpisów sprzed punktu (inny hash), usunięcie wpisu z punktu, usunięcie
    wpisów po punkcie (brak wpisu o jego utworzeniu), podmieniony token TSA oraz usunięcie wierszy albo całej
    tabeli punktów – wtedy zostają pliki .json/.tsr, których w bazie już nie ma.
    """
    stored = db.scalars(select(AuditCheckpoint).order_by(AuditCheckpoint.id)).all()
    directory = Path(settings.audit_checkpoint_dir)
    files = _files(directory) if directory.is_dir() else None
    try:
        trusted = trusted_certificates()
    except timestamp.TimestampError:
        trusted = None

    file_statements: dict[str, bytes] = {}
    for name, path in (files or {}).items():
        try:
            file_statements[name] = path.read_bytes()
        except OSError:
            continue
    parsed_files = {}
    for name, content in file_statements.items():
        try:
            parsed_files[name] = json.loads(content)
        except ValueError:
            parsed_files[name] = None

    wanted = {c.last_entry_id for c in stored if c.last_entry_id is not None}
    wanted |= {p["last_entry_id"] for p in parsed_files.values() if p and isinstance(p.get("last_entry_id"), int)}
    hashes = dict(db.execute(select(AuditLog.id, AuditLog.hash).where(AuditLog.id.in_(wanted))).all()) if wanted else {}
    logged = set(db.scalars(select(AuditLog.entity_id).where(
        AuditLog.action == AuditAction.AUDIT_CHECKPOINT_CREATED, AuditLog.entity_type == AuditCheckpoint.__tablename__,
    )))

    results: list[CheckpointCheck] = []
    matched_files: set[str] = set()
    for c in stored:
        statement = statement_of(c)
        name = next((n for n, content in file_statements.items() if content == statement), None)
        if name:
            matched_files.add(name)
        token_valid, token_note = _token_check(c.tsa_response, statement, trusted)
        problem = _chain_check(c.last_entry_id, c.chain_hash, hashes)
        if problem is None and token_valid is False:
            problem = f"Znacznik czasu TSA nie potwierdza tego punktu: {token_note}"
        if problem is None and c.id not in logged:
            problem = "Brak wpisu w dzienniku o utworzeniu tego punktu – usunięto wpisy po punkcie kontrolnym"
        if problem is None and token_valid:
            problem = _downgrade_after(db, c.last_entry_id, max(c.hash_version, c.writer_version or 0))
        results.append(CheckpointCheck(
            "database", c.id, c.created_at, c.last_entry_id, c.chain_hash, c.status.value, c.gen_time, c.tsa_name,
            chain_matches=_chain_check(c.last_entry_id, c.chain_hash, hashes) is None, token_valid=token_valid,
            logged=c.id in logged, file_present=None if files is None else name is not None, problem=problem,
            note=token_note if token_valid is None else None,
        ))

    for name in sorted(set(file_statements) - matched_files):
        data = parsed_files.get(name) or {}
        last_entry_id = data.get("last_entry_id") if isinstance(data.get("last_entry_id"), int) else None
        chain_hash = str(data.get("chain_hash", ""))
        response_path = directory / name.replace(".json", ".tsr")
        response = response_path.read_bytes() if response_path.is_file() else None
        token_valid, token_note = _token_check(response, file_statements[name], trusted)
        chain_problem = _chain_check(last_entry_id, chain_hash, hashes) if data else "Plik punktu jest nieczytelny"
        floor = max(v for v in (data.get("hash_version"), data.get("writer_version"), 0) if isinstance(v, int))
        if chain_problem is None and token_valid:
            chain_problem = _downgrade_after(db, last_entry_id, floor)
        results.append(CheckpointCheck(
            "file", None, None, last_entry_id, chain_hash, "timestamped" if response else "tsa_failed",
            None, None, chain_matches=chain_problem is None, token_valid=token_valid, logged=None, file_present=True,
            problem=(f"Punkt kontrolny z pliku {name} nie istnieje w bazie – usunięto wiersze albo tabelę punktów"
                     + (f"; {chain_problem}" if chain_problem else "")),
            note=token_note if token_valid is None else None,
        ))
    return results


# ───────────────────────────── Odczyt (audytor) ─────────────────────────────
def list_for(db: Session, user: User) -> list[CheckpointRead]:
    subject = subject_of(user)
    ensure(subject, Action.AUDIT_CHECKPOINT_LIST)
    can_download = permissions.authorize(subject, Action.AUDIT_CHECKPOINT_DOWNLOAD).allowed
    return [CheckpointRead(
        id=c.id, created_at=c.created_at, last_entry_id=c.last_entry_id, chain_hash=c.chain_hash, entries=c.entries,
        hash_version=c.hash_version, status=c.status.value, gen_time=c.gen_time, tsa_name=c.tsa_name,
        tsa_url=c.tsa_url, error=c.error,
        can={"download_statement": can_download, "download_token": can_download and c.tsa_response is not None},
    ) for c in db.scalars(select(AuditCheckpoint).order_by(AuditCheckpoint.id.desc())).all()]


def download(db: Session, user: User, checkpoint_id: int, kind: str) -> tuple[bytes, str, str]:
    """Plik punktu: treść (.json, liczona z wiersza – ta sama co w kopii poza bazą) albo odpowiedź TSA (.tsr)."""
    ensure(subject_of(user), Action.AUDIT_CHECKPOINT_DOWNLOAD)
    checkpoint = db.get(AuditCheckpoint, checkpoint_id)
    if checkpoint is None:
        raise NotFound("Nie znaleziono punktu kontrolnego")
    stem = f"checkpoint-{checkpoint.created_at.astimezone(timezone.utc):%Y%m%d-%H%M%S}-{checkpoint.id}"
    if kind == "json":
        return statement_of(checkpoint), "application/json", f"{stem}.json"
    if checkpoint.tsa_response is None:
        raise NotFound("Ten punkt nie ma znacznika czasu TSA (status tsa_failed)")
    return checkpoint.tsa_response, "application/timestamp-reply", f"{stem}.tsr"
