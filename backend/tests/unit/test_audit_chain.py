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
        h = entry_hash(content, prev)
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
    entries[2] = replace(entries[2], content=forged, hash=entry_hash(forged, entries[2].prev_hash))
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
