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
    entry.hash = chain.entry_hash(content_of(entry), entry.prev_hash, entry.hash_version)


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
    return chain.verify(_chain_entries(db), checkpoint)


def verify_for(db: Session, user: User, checkpoint: chain.Checkpoint | None = None) -> chain.VerifyResult:
    ensure(subject_of(user), Action.AUDIT_VERIFY)
    return verify_chain(db, checkpoint)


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
