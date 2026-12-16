"""Łańcuch hashy audit logu – czysta logika, bez bazy.

Każdy wpis zawiera hash poprzedniego (`prev_hash`) i własny hash liczony z treści i `prev_hash`.
Zmiana treści wpisu psuje jego hash, a usunięcie albo przestawienie wpisu przerywa powiązanie
z następnym. Usunięcia OSTATNICH wpisów łańcuch sam nie wykryje – do tego służy checkpoint
(zapisany poza bazą hash ostatniego wpisu, z którym audytor porównuje późniejszy stan).

Algorytm ma wersję (`hash_version`), a każdy wpis weryfikuje się wersją, którą go policzono:
- wersja 1: SHA-256 bez sekretu. Kto ma dostęp do bazy, może zmienić wpis i przeliczyć wszystkie następne;
  wykryje to dopiero porównanie z checkpointem zapisanym poza bazą.
- wersja 2: HMAC-SHA-256 kluczem K spoza bazy (`AUDIT_HMAC_KEY`). Bez klucza nie da się policzyć poprawnego
  hasha, więc samo przeliczenie łańcucha w bazie już nie wystarczy do fałszerstwa.
Starszych wpisów nie przelicza się na nową wersję – przepisanie historii dziennika przeczyłoby jego celowi.
Po pierwszym wpisie w wersji 2 każdy następny też musi być w wersji 2: inaczej fałszerz dopisałby wpis
„w wersji 1”, liczony bez klucza (obniżenie wersji algorytmu).
"""
import hashlib
import hmac
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

HASH_VERSION = 2   # wersja nowych wpisów
ALGORITHMS = {1: "sha256", 2: "hmac-sha256"}
ALGORITHM = ALGORITHMS[HASH_VERSION]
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


def _canonical(version: int, content: Mapping[str, Any], prev_hash: str) -> bytes:
    payload = {"v": version, "prev": prev_hash, **content}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def entry_hash_v1(content: Mapping[str, Any], prev_hash: str) -> str:
    return hashlib.sha256(_canonical(1, content, prev_hash)).hexdigest()


def entry_hash_v2(content: Mapping[str, Any], prev_hash: str, key: bytes) -> str:
    """Ten sam kanoniczny JSON co w wersji 1 (z `"v": 2`), podpisany HMAC-SHA-256 kluczem K."""
    if not key:
        raise ValueError("Brak klucza AUDIT_HMAC_KEY: wpisów w wersji 2 nie da się policzyć ani sprawdzić")
    return hmac.new(key, _canonical(2, content, prev_hash), hashlib.sha256).hexdigest()


def entry_hash(content: Mapping[str, Any], prev_hash: str, version: int = HASH_VERSION,
               key: bytes | None = None) -> str:
    if version == 1:
        return entry_hash_v1(content, prev_hash)
    if version == 2:
        return entry_hash_v2(content, prev_hash, key or b"")
    raise ValueError(f"Nieznana wersja algorytmu hashowania audit logu: {version}")


def checkpoint_statement(*, created_at: datetime, last_entry_id: int | None, chain_hash: str, entries: int,
                         hash_version: int, writer_version: int | None = None) -> bytes:
    """Treść punktu kontrolnego (plik checkpoint-….json). Jej skrót SHA-256 podpisuje TSA (RFC 3161).

    Kanoniczny JSON (posortowane klucze, bez spacji): z wiersza w bazie zawsze powstaje ten sam plik, więc
    token da się sprawdzić zarówno z bazy, jak i z samego pliku (`openssl ts -verify -data checkpoint.json`).
    """
    payload = {
        "type": "riskledger-audit-checkpoint", "v": 1, "created_at": canonical_time(created_at),
        "last_entry_id": last_entry_id, "chain_hash": chain_hash, "entries": entries,
        "hash_version": hash_version, "algorithm": ALGORITHMS.get(hash_version, "unknown"),
    }
    if writer_version is not None:
        # Wersja nowych wpisów: po punkcie żaden wpis nie może mieć niższej (obniżenie = przeliczenie bez klucza).
        # Pole tylko w nowszych punktach – treść starszych (i ich tokenów TSA) się nie zmienia.
        payload["writer_version"] = writer_version
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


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


def verify(entries: Iterable[ChainEntry], checkpoint: Checkpoint | None = None, key: bytes | None = None) -> VerifyResult:
    """Sprawdza łańcuch wpisów podanych w kolejności rosnącego id. `key` – klucz K wpisów w wersji 2."""
    expected_prev, checked, last_id = GENESIS_HASH, 0, None
    checkpoint_seen = False
    newest_version = 0
    for entry in entries:
        if entry.prev_hash != expected_prev:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id,
                                "Łańcuch przerwany: wcześniejszy wpis usunięto, zmieniono albo przestawiono")
        if entry.hash_version < newest_version:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id,
                                f"Obniżenie wersji algorytmu: wpis w wersji {entry.hash_version} po wpisie "
                                f"w wersji {newest_version}")
        try:
            ok = hmac.compare_digest(entry_hash(entry.content, entry.prev_hash, entry.hash_version, key), entry.hash)
        except ValueError as exc:
            return VerifyResult(False, checked, last_id, expected_prev, entry.id, str(exc))
        if not ok:
            reason = ("Treść wpisu została zmieniona albo hash policzono bez właściwego klucza"
                      if entry.hash_version >= 2 else "Treść wpisu została zmieniona")
            return VerifyResult(False, checked, last_id, expected_prev, entry.id, reason)
        newest_version = max(newest_version, entry.hash_version)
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
