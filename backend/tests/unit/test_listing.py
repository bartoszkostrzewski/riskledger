"""Sortowanie i stronicowanie list widocznych rekordów."""
from types import SimpleNamespace as Row

import pytest

from app.core.listing import matches, paginate

ROWS = [Row(id=1, score=6), Row(id=2, score=None), Row(id=3, score=20), Row(id=4, score=6)]
KEYS = {"score": lambda r: r.score, "id": lambda r: r.id}


def ids(page):
    return [r.id for r in page.items]


def test_ascending_puts_missing_last_and_keeps_input_order_for_ties():
    assert ids(paginate(ROWS, sort="score", keys=KEYS, skip=0, limit=10)) == [1, 4, 3, 2]


def test_descending_puts_missing_first_like_postgres():
    # Malejąco równe klucze nadal w kolejności wejścia (stabilnie), brak wartości na początku.
    assert ids(paginate(ROWS, sort="-score", keys=KEYS, skip=0, limit=10)) == [2, 3, 1, 4]


def test_page_slices_after_sorting_and_total_counts_everything():
    page = paginate(ROWS, sort="-id", keys=KEYS, skip=1, limit=2)
    assert ids(page) == [3, 2] and page.total == 4
    assert paginate(ROWS, sort="id", keys=KEYS, skip=10, limit=2).items == []


def test_unknown_sort_key_is_a_programming_error():
    # API przyjmuje tylko wartości z Literal, więc nieznany klucz to błąd w kodzie, nie w danych wejściowych.
    with pytest.raises(KeyError):
        paginate(ROWS, sort="name", keys=KEYS, skip=0, limit=10)


@pytest.mark.parametrize("query, expected", [
    (None, True), ("", True), ("   ", True), ("crm", True), ("  CRM ", True), ("serwer", True),
    ("baza", False),
])
def test_matches(query, expected):
    assert matches(query, "System CRM", None, "Serwerownia") is expected
