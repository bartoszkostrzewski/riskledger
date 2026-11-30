"""Dziedziczenie ocen CIA przez aktywa wspierające i blokada cykli zależności."""
import pytest

from app.assets.inheritance import Cia, creates_cycle, effective_cia

INFO = Cia(3, 2, 1)        # baza klientów: poufność wysoka
APP = Cia(1, 1, 3)         # aplikacja: dostępność wysoka
SERVER = Cia(1, 1, 1)


def test_supporting_asset_takes_max_per_attribute():
    effective = effective_cia({1: INFO, 2: APP}, {2: [1]})       # aplikacja wspiera bazę
    assert effective[2] == Cia(3, 2, 3) and effective[2].criticality == 3
    assert effective[1] == INFO                                   # aktywo podstawowe bez zmian


def test_inheritance_is_transitive_and_takes_all_supported():
    other = Cia(1, 3, 1)
    # serwer → aplikacja → baza klientów, serwer → dane kadrowe
    effective = effective_cia({1: INFO, 2: APP, 3: SERVER, 4: other}, {3: [2, 4], 2: [1]})
    assert effective[3] == Cia(3, 3, 3)


def test_edges_to_assets_outside_graph_are_ignored():
    # Zarchiwizowane aktywo podstawowe (spoza `own`) nie przekazuje ocen.
    assert effective_cia({3: SERVER}, {3: [99]}) == {3: SERVER}


def test_cycle_in_data_is_an_error():
    with pytest.raises(ValueError):
        effective_cia({1: INFO, 2: APP}, {1: [2], 2: [1]})


@pytest.mark.parametrize(("supporting", "primary", "expected"), [
    (1, 1, True),     # samo siebie
    (1, 3, True),     # 3 → 2 → 1 już istnieje, 1 → 3 zamknęłoby cykl
    (3, 1, False),    # skrót w tym samym kierunku
    (4, 1, False),
])
def test_creates_cycle(supporting, primary, expected):
    supports = {3: {2}, 2: {1}}
    assert creates_cycle(supports, supporting, primary) is expected
