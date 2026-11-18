"""Sortowanie i stronicowanie list (czyste).

Uprawnienia sprawdza silnik rekord po rekordzie, dlatego stronicujemy dopiero rekordy widoczne:
inaczej strona mogłaby być niepełna, a liczba wyników zdradzałaby istnienie rekordów niewidocznych.
Rejestry GRC liczą się w setkach, więc sortowanie w pamięci wystarcza.
"""
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

T = TypeVar("T")

TOTAL_HEADER = "X-Total-Count"

# Opis nagłówka w OpenAPI dla endpointów list ze stronicowaniem.
PAGED_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"headers": {TOTAL_HEADER: {
        "description": "Liczba wszystkich pasujących rekordów (przed `skip` / `limit`)",
        "schema": {"type": "integer"},
    }}},
}


@dataclass(frozen=True)
class Page(Generic[T]):
    items: list[T]
    total: int


def paginate(
    items: Sequence[T], *, sort: str, keys: Mapping[str, Callable[[T], Any]], skip: int, limit: int,
) -> Page[T]:
    """`sort` to nazwa klucza, z `-` na początku malejąco. Brak wartości (None) jak w Postgresie:
    na końcu przy rosnącym, na początku przy malejącym (np. `-score` pokazuje najpierw nieocenione).
    Sortowanie jest stabilne, więc przy równych kluczach zostaje kolejność wejścia (po id).
    """
    descending = sort.startswith("-")
    key = keys[sort.removeprefix("-")]
    known = [x for x in items if key(x) is not None]
    missing = [x for x in items if key(x) is None]
    known.sort(key=key, reverse=descending)
    ordered = missing + known if descending else known + missing
    return Page(items=ordered[skip:skip + limit], total=len(items))


def matches(query: str | None, *fields: str | None) -> bool:
    """Wyszukiwanie „zawiera” bez rozróżniania wielkości liter w dowolnym z pól."""
    needle = (query or "").strip().casefold()
    return not needle or any(needle in field.casefold() for field in fields if field)
