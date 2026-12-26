from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from app.audit.chain import (
    GENESIS_HASH, ChainEntry, Checkpoint, canonical_time, entry_content, entry_hash, verify,
)

T0 = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)


def _chain(n: int) -> list[ChainEntry]:
    entries, prev = [], GENESIS_HASH
    for i in range(1, n + 1):
        content = entry_content(occurred_at=T0 + timedelta(minutes=i), actor_id=1, actor_email="a@x.pl",
                                action="update", entity_type="assets", entity_id=i,
                                changes={"name": {"old": f"A{i}", "new": f"B{i}"}})
        h = entry_hash(content, prev, 1)
        entries.append(ChainEntry(i, content, prev, h, 1))
        prev = h
    return entries


def test_valid_chain():
    result = verify(_chain(5))
    assert result.valid and result.entries_checked == 5 and result.last_entry_id == 5
    assert result.chain_hash == _chain(5)[-1].hash


def test_empty_log_is_valid():
    result = verify([])
    assert result.valid and result.entries_checked == 0 and result.chain_hash == GENESIS_HASH


def test_changed_content_is_detected():
    entries = _chain(5)
    forged = {**entries[2].content, "actor_email": "ktos-inny@x.pl"}
    entries[2] = replace(entries[2], content=forged)
    result = verify(entries)
    assert not result.valid and result.first_broken_id == 3 and "zmieniona" in result.reason


def test_recomputed_hash_of_changed_entry_breaks_the_next_link():
    # Fałszerz przelicza hash zmienionego wpisu – wtedy nie zgadza się prev_hash następnego.
    entries = _chain(5)
    forged = {**entries[2].content, "changes": {}}
    entries[2] = replace(entries[2], content=forged, hash=entry_hash(forged, entries[2].prev_hash, 1))
    result = verify(entries)
    assert not result.valid and result.first_broken_id == 4 and "przerwany" in result.reason


def test_deleted_entry_is_detected():
    entries = _chain(5)
    del entries[1]
    result = verify(entries)
    assert not result.valid and result.first_broken_id == 3


def test_reordered_entries_are_detected():
    entries = _chain(5)
    entries[1], entries[2] = entries[2], entries[1]
    assert not verify(entries).valid


def test_deleting_last_entries_needs_a_checkpoint():
    entries = _chain(5)
    checkpoint = Checkpoint(last_entry_id=5, chain_hash=entries[-1].hash)
    truncated = entries[:3]
    assert verify(truncated).valid                       # sam łańcuch tego nie widzi
    result = verify(truncated, checkpoint)               # checkpoint widzi
    assert not result.valid and result.checkpoint_matches is False


def test_checkpoint_matches_on_untouched_log():
    entries = _chain(5)
    result = verify(entries + _chain(0), Checkpoint(3, entries[2].hash))
    assert result.valid and result.checkpoint_matches is True


def test_unknown_hash_version_is_reported():
    entries = _chain(2)
    entries[1] = replace(entries[1], hash_version=99)
    result = verify(entries)
    assert not result.valid and "wersja" in result.reason


@pytest.mark.parametrize("value", [
    datetime(2026, 11, 10, 13, 0, tzinfo=timezone(timedelta(hours=1))),   # ta sama chwila w innej strefie
    datetime(2026, 11, 10, 12, 0),                                          # bez strefy (SQLite) = UTC
])
def test_canonical_time_is_independent_of_timezone(value):
    assert canonical_time(value) == "2026-11-10T12:00:00.000000+00:00"


# ───────────────────────────── Wersja 2: HMAC-SHA-256 kluczem spoza bazy ─────────────────────────────
KEY = b"klucz-testowy-co-najmniej-32-bajty-dlugi"


def _append(entries: list[ChainEntry], n: int, version: int, key: bytes | None = KEY) -> list[ChainEntry]:
    """Dopisuje n wpisów w danej wersji na koniec łańcucha (tak jak serwis: po kolei, z poprzednim hashem)."""
    entries = list(entries)
    prev = entries[-1].hash if entries else GENESIS_HASH
    for _ in range(n):
        i = len(entries) + 1
        content = entry_content(occurred_at=T0 + timedelta(minutes=i), actor_id=1, actor_email="a@x.pl",
                                action="update", entity_type="risks", entity_id=i, changes={"n": {"old": i, "new": i + 1}})
        h = entry_hash(content, prev, version, key)
        entries.append(ChainEntry(i, content, prev, h, version))
        prev = h
    return entries


def test_v1_entries_followed_by_v2_entries_are_valid():
    entries = _append(_chain(3), 3, version=2)
    result = verify(entries, key=KEY)
    assert result.valid and result.entries_checked == 6 and result.chain_hash == entries[-1].hash


def test_v2_hash_is_hmac_not_plain_sha256():
    content = _chain(1)[0].content
    assert entry_hash(content, GENESIS_HASH, 2, KEY) != entry_hash(content, GENESIS_HASH, 1)
    assert entry_hash(content, GENESIS_HASH, 2, KEY) != entry_hash(content, GENESIS_HASH, 2, b"x" * 40)


def test_changed_v2_entry_is_detected():
    entries = _append([], 4, version=2)
    entries[1] = replace(entries[1], content={**entries[1].content, "actor_email": "falszerz@x.pl"})
    result = verify(entries, key=KEY)
    assert not result.valid and result.first_broken_id == 2 and "klucza" in result.reason


@pytest.mark.parametrize("forger_key", [None, b"inny-klucz-tez-ma-co-najmniej-32-bajty"],
                         ids=["zwykly-sha256", "inny-klucz"])
def test_rehashing_the_chain_without_the_key_is_detected(forger_key):
    """Fałszerz z dostępem do bazy zmienia wpis i przelicza cały dalszy łańcuch – bez klucza K."""
    entries = _append([], 4, version=2)
    forged, prev = entries[:1], entries[0].hash
    for e in entries[1:]:
        content = {**e.content, "changes": {}} if e.id == 2 else e.content
        h = entry_hash(content, prev, 1) if forger_key is None else entry_hash(content, prev, 2, forger_key)
        forged.append(ChainEntry(e.id, content, prev, h, 2))
        prev = h
    result = verify(forged, key=KEY)
    assert not result.valid and result.first_broken_id == 2


def test_downgrade_to_v1_after_v2_is_detected():
    """Wpis „w wersji 1” po wpisie v2 dałoby się policzyć bez klucza – dlatego jest błędem."""
    entries = _append(_append([], 2, version=2), 1, version=1)
    assert entries[-1].hash == entry_hash(entries[-1].content, entries[-1].prev_hash, 1)   # sam w sobie poprawny
    result = verify(entries, key=KEY)
    assert not result.valid and result.first_broken_id == 3 and "Obniżenie wersji" in result.reason


def test_wrong_or_missing_key_fails_verification():
    entries = _append([], 2, version=2)
    wrong = verify(entries, key=b"zly-klucz-o-dlugosci-co-najmniej-32-b")
    assert not wrong.valid and wrong.first_broken_id == 1
    missing = verify(entries)
    assert not missing.valid and "AUDIT_HMAC_KEY" in missing.reason
    with pytest.raises(ValueError):
        entry_hash(entries[0].content, GENESIS_HASH, 2)


def test_v1_only_log_verifies_without_key():
    assert verify(_chain(3)).valid


def test_checkpoint_on_v2_chain():
    entries = _append(_chain(2), 3, version=2)
    result = verify(entries[:4], Checkpoint(5, entries[-1].hash), key=KEY)
    assert not result.valid and result.checkpoint_matches is False
