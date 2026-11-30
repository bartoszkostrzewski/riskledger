"""Eksport do CSV (czysty moduł): format pod polskiego Excela i ochrona przed wstrzykiwaniem formuł.

- średnik jako separator i BOM UTF-8 – Excel w polskich ustawieniach otwiera plik od razu w kolumnach i z polskimi
  znakami;
- komórka zaczynająca się od =, +, -, @, tabulacji lub CR byłaby w arkuszu wykonana jako formuła (CSV injection,
  OWASP). Takiej wartości tekstowej dopisujemy na początku apostrof, więc arkusz pokazuje ją jako zwykły tekst.
  Liczby zostają liczbami (ujemnych w eksportach i tak nie ma).
"""
import csv
import io
from collections.abc import Iterable, Sequence
from datetime import date, datetime

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def cell(value: object) -> str:
    """Wartość komórki jako tekst: daty ISO, logiczne „tak/nie”, brak wartości – pusta komórka."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "tak" if value else "nie"
    if isinstance(value, datetime):
        return value.isoformat(timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)):
        return str(value)
    text = str(getattr(value, "value", value))
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def to_csv(header: Sequence[str], rows: Iterable[Sequence[object]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(header)
    for row in rows:
        writer.writerow([cell(v) for v in row])
    return ("﻿" + buffer.getvalue()).encode("utf-8")
