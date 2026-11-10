"""Łańcuch hashy audit logu – czysta logika, bez bazy.

Każdy wpis zawiera hash poprzedniego (`prev_hash`) i własny hash liczony z treści i `prev_hash`.
Zmiana treści wpisu psuje jego hash, a usunięcie albo przestawienie wpisu przerywa powiązanie
z następnym. Usunięcia OSTATNICH wpisów łańcuch sam nie wykryje – do tego służy checkpoint
(zapisany poza bazą hash ostatniego wpisu, z którym audytor porównuje późniejszy stan).

Algorytm ma wersję (`hash_version`): wpisy policzone wersją 1 weryfikuje się zawsze wersją 1,
nawet jeśli kiedyś dojdzie wersja 2.
"""
import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

HASH_VERSION = 1
ALGORITHM = "sha256"
GENESIS_HASH = "0" * 64   # „poprzedni hash” pierwszego wpisu


def canonical_time(value: datetime) -> str:
    """Ten sam zapis czasu niezależnie od strefy zwróconej przez bazę (SQLite zwraca daty bez strefy)."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def entry_content(
    *, occurred_at: datetime, actor_id: int | None, actor_email: str, action: str,
    entity_type: str, entity_id: int, changes: Mapping[str, Any],
) -> dict[str, Any]:
    """Pola wpisu objęte hashem. Kolejność i format są częścią algorytmu – nie zmieniać w wersji 1."""
    return {
        "occurred_at": canonical_time(occurred_at),
        "actor_id": actor_id,
        "actor_email": actor_email,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "changes": changes,
    }


def entry_hash_v1(content: Mapping[str, Any], prev_hash: str) -> str:
    payload = {"v": 1, "prev": prev_hash, **content}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_HASHERS = {1: entry_hash_v1}


def entry_hash(content: Mapping[str, Any], prev_hash: str, version: int = HASH_VERSION) -> str:
    try:
        return _HASHERS[version](content, prev_hash)
    except KeyError:
        raise ValueError(f"Nieznana wersja algorytmu hashowania audit logu: {version}") from None


@dataclass(frozen=True)
class ChainEntry:
    id: int
    content: Mapping[str, Any]
    prev_hash: str
    hash: str
    hash_version: int


@dataclass(frozen=True)
class Checkpoint:
    """Zapisany wcześniej stan: wpis `last_entry_id` miał wtedy hash `chain_hash`."""
    last_entry_id: int
    chain_hash: str


@dataclass(frozen=True)
class VerifyResult:
    valid: bool
    entries_checked: int
    last_entry_id: int | None
    chain_hash: str            # hash ostatniego wpisu (GENESIS_HASH dla pustego dziennika)
    first_broken_id: int | None = None
    reason: str | None = None
    checkpoint_matches: bool | None = None   # None: nie podano checkpointu


def verify(entries: Iterable[ChainEntry], checkpoint: Checkpoint | None = None) -> VerifyResult:
    """Sprawdza łańcuch wpisów podanych w kolejności rosnącego id."""
    expected_prev, checked, last_id = GENESIS_HASH, 0, None
    checkpoint_seen = False
    for entry in entries:
        if entry.prev_hash != expected_prev:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id,
                                "Łańcuch przerwany: wcześniejszy wpis usunięto, zmieniono albo przestawiono")
        try:
            ok = entry_hash(entry.content, entry.prev_hash, entry.hash_version) == entry.hash
        except ValueError as exc:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id, str(exc))
        if not ok:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id, "Treść wpisu została zmieniona")
        if checkpoint is not None and entry.id == checkpoint.last_entry_id:
            checkpoint_seen = True
            if entry.hash != checkpoint.chain_hash:
                return VerifyResult(False, checked + 1, entry.id, entry.hash, entry.id,
                                    "Wpis z checkpointu ma inny hash niż w chwili zapisania checkpointu",
                                    checkpoint_matches=False)
        expected_prev, checked, last_id = entry.hash, checked + 1, entry.id

    if checkpoint is not None and not checkpoint_seen:
        return VerifyResult(False, checked, last_id, expected_prev, None,
                            f"Brak wpisu {checkpoint.last_entry_id} z checkpointu: wpisy usunięto",
                            checkpoint_matches=False)
    return VerifyResult(True, checked, last_id, expected_prev,
                        checkpoint_matches=None if checkpoint is None else True)
