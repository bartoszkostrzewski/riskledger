"""Eksport CSV: format pod polskiego Excela i neutralizacja formuł (CSV injection)."""
from datetime import date, datetime, timezone

import pytest

from app.reports.csv_export import cell, to_csv


@pytest.mark.parametrize("dangerous", ["=SUM(A1:A9)", "+48 600", "-2+3", "@cmd", "\tx", "\rx"])
def test_formula_like_text_is_neutralised(dangerous):
    assert cell(dangerous) == "'" + dangerous


@pytest.mark.parametrize(("value", "expected"), [
    (None, ""), (True, "tak"), (False, "nie"), (12, "12"), (2.5, "2.5"),
    (date(2027, 1, 31), "2027-01-31"),
    (datetime(2026, 11, 30, 14, 5, tzinfo=timezone.utc), "2026-11-30T14:05+00:00"),
    ("Baza klientów", "Baza klientów"),
])
def test_cell_values(value, expected):
    assert cell(value) == expected


def test_semicolon_bom_and_quoting():
    content = to_csv(("Nazwa", "Opis"), [("Serwer; główny", 'cytat "x"')])
    assert content.startswith("﻿".encode())
    text = content.decode("utf-8-sig")
    assert text == 'Nazwa;Opis\r\n"Serwer; główny";"cytat ""x"""\r\n'
