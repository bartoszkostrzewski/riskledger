"""Audit log: zapis wpisów z serwisów (łącznik ORM ↔ audit/diff.py) i odczyt dziennika.

Wpis trafia do tej samej sesji co zmiana, więc zapisuje się w tym samym commicie:
albo jest i zmiana, i wpis, albo nie ma żadnego z nich.
"""
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app import permissions
from app.audit import chain
from app.audit import diff as audit_diff
from app.audit.models import AuditAction, AuditLog
from app.core.config import settings
from app.core.database import Base
from app.core.errors import Forbidden, ensure
from app.identity.dependencies import subject_of
from app.identity.models import User
from app.permissions import Action

# Pola techniczne, które tylko zaśmiecałyby diff (id jest i tak w entity_id).
IGNORED_FIELDS = frozenset({"id", "created_at", "updated_at"})
SYSTEM_ACTOR = "system"
# Klucz blokady doradczej Postgresa, która ustawia zapisy do dziennika w kolejce (dowolna stała liczba).
CHAIN_LOCK_KEY = 0x61756469   # "audi"


# ───────────────────────────── Zapis ─────────────────────────────
def snapshot(entity: Base) -> dict[str, Any]:
    """Stan kolumn encji jako słownik JSON. Przy edycji wywołaj PRZED zmianą pól."""
    return {
        attr.key: audit_diff.to_jsonable(getattr(entity, attr.key))
        for attr in inspect(entity).mapper.column_attrs
        if attr.key not in IGNORED_FIELDS
    }


def record(
    db: Session,
    *,
    actor: User | None,
    action: AuditAction,
    entity: Base,
    before: dict[str, Any] | None = None,
    changes: dict[str, Any] | None = None,
    actor_label: str = SYSTEM_ACTOR,
) -> AuditLog | None:
    """Dodaje wpis do sesji (bez commita). Edycja bez faktycznych zmian nie jest logowana.

    actor=None oznacza operację bez zalogowanej osoby: z CLI na serwerze („system”) albo nieudane
    logowanie (`actor_label`). `changes` podaje się wprost dla zdarzeń, które nie są edycją encji.
    """
    db.flush()   # nadaje id nowym encjom, zanim je zapiszemy w logu
    if changes is None:
        changes = audit_diff.diff(before or {}, snapshot(entity))
        if action == AuditAction.UPDATE and not changes:
            return None
    entry = AuditLog(
        occurred_at=datetime.now(timezone.utc),   # jawnie, a nie z bazy: czas jest częścią hasha
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else actor_label,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        changes=changes,
    )
    return _append(db, entry)


def _append(db: Session, entry: AuditLog) -> AuditLog:
    _link(db, entry)
    db.add(entry)
    # Flush od razu: kolejny wpis w tej samej transakcji musi zobaczyć ten jako poprzednika.
    db.flush()
    return entry


def _link(db: Session, entry: AuditLog) -> None:
    """Dołącza wpis na koniec łańcucha hashy."""
    if db.get_bind().dialect.name == "postgresql":
        # Zapisy do dziennika idą po kolei do końca transakcji. Bez tego dwie równoległe transakcje
        # wzięłyby ten sam „ostatni” wpis i łańcuch by się rozwidlił (odrzuciłby to UNIQUE na prev_hash).
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": CHAIN_LOCK_KEY})
    entry.prev_hash = db.scalar(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1)) or chain.GENESIS_HASH
    entry.hash_version = chain.HASH_VERSION
    entry.hash = chain.entry_hash(content_of(entry), entry.prev_hash, entry.hash_version, settings.audit_key)


def content_of(entry: AuditLog) -> dict[str, Any]:
    return chain.entry_content(
        occurred_at=entry.occurred_at, actor_id=entry.actor_id, actor_email=entry.actor_email,
        action=AuditAction(entry.action).value, entity_type=entry.entity_type, entity_id=entry.entity_id,
        changes=entry.changes,
    )


# ───────────────────────────── Integralność ─────────────────────────────
def _chain_entries(db: Session) -> Iterator[chain.ChainEntry]:
    for entry in db.scalars(select(AuditLog).order_by(AuditLog.id).execution_options(yield_per=500)):
        yield chain.ChainEntry(entry.id, content_of(entry), entry.prev_hash, entry.hash, entry.hash_version)


def verify_chain(db: Session, checkpoint: chain.Checkpoint | None = None) -> chain.VerifyResult:
    """Przelicza cały łańcuch od początku. Bez sprawdzania uprawnień – używa go też CLI."""
    return chain.verify(_chain_entries(db), checkpoint, settings.audit_key)


def last_hash_version(db: Session) -> int | None:
    """Wersja algorytmu ostatniego wpisu (checkpoint opisuje stan łańcucha, a nie wersję przyszłych wpisów)."""
    return db.scalar(select(AuditLog.hash_version).order_by(AuditLog.id.desc()).limit(1))


def verify_for(db: Session, user: User, checkpoint: chain.Checkpoint | None = None):
    """Weryfikacja przez audytora: łańcuch, zapisane punkty kontrolne (baza i pliki) i opcjonalny checkpoint
    audytora. Każde sprawdzenie (także nieudane) zostaje w dzienniku."""
    from app.audit import checkpoints   # lokalnie: moduł punktów importuje ten serwis
    ensure(subject_of(user), Action.AUDIT_VERIFY)
    result = verify_chain(db, checkpoint)
    checks = checkpoints.verify_all(db)
    _record_verification(db, user, result, checkpoint, checks)
    db.commit()
    return result, checks


def _record_verification(
    db: Session, user: User, result: chain.VerifyResult, checkpoint: chain.Checkpoint | None, checks: list,
) -> None:
    """Wpis wskazuje ostatni sprawdzony wpis (0 przy pustym dzienniku). Sam też trafia do łańcucha,
    więc późniejsze usunięcie śladu kontroli wyjdzie przy następnej weryfikacji."""
    outcome = {
        "valid": result.valid,
        "entries_checked": result.entries_checked,
        "chain_hash": result.chain_hash,
        "first_broken_id": result.first_broken_id,
        "checkpoint_entry_id": checkpoint.last_entry_id if checkpoint else None,
        "checkpoint_matches": result.checkpoint_matches,
        "checkpoints_checked": len(checks),
        "checkpoints_valid": all(c.ok for c in checks),
        "first_checkpoint_problem": next((c.problem for c in checks if not c.ok), None),
    }
    _append(db, AuditLog(
        occurred_at=datetime.now(timezone.utc),
        actor_id=user.id,
        actor_email=user.email,
        action=AuditAction.INTEGRITY_VERIFIED,
        entity_type=AuditLog.__tablename__,
        entity_id=result.last_entry_id or 0,
        changes={key: {"old": None, "new": value} for key, value in outcome.items()},
    ))


def record_report(db: Session, user: User, *, report: str, sha256: str, details: dict[str, Any]) -> None:
    """Wpis o wygenerowanym raporcie z hashem pliku: później da się sprawdzić, czy dokument nie był zmieniany."""
    outcome = {"report": report, "sha256": sha256, **details}
    _append(db, AuditLog(
        occurred_at=datetime.now(timezone.utc),
        actor_id=user.id,
        actor_email=user.email,
        action=AuditAction.REPORT_GENERATED,
        entity_type="reports",
        entity_id=0,
        changes={key: {"old": None, "new": value} for key, value in outcome.items()},
    ))


# ───────────────────────────── Odczyt ─────────────────────────────
def list_entries(
    db: Session, user: User, *,
    entity_type: str | None, entity_id: int | None, actor_id: int | None, skip: int, limit: int,
) -> list[AuditLog]:
    subject = subject_of(user)
    ensure(subject, Action.AUDIT_READ_OWN)
    if not permissions.authorize(subject, Action.AUDIT_READ):
        # Bez prawa do pełnego dziennika widać wyłącznie własne działania.
        if actor_id not in (None, user.id):
            raise Forbidden("Możesz przeglądać tylko historię własnych działań. Pełny audit log czyta Audytor")
        actor_id = user.id

    query = select(AuditLog).order_by(AuditLog.id.desc())
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        query = query.where(AuditLog.actor_id == actor_id)
    return db.scalars(query.offset(skip).limit(limit)).all()
