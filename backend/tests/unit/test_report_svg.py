"""Macierz 5×5 w SVG: położenie komórek, liczby i oznaczenie ponad apetytem."""
import xml.etree.ElementTree as ET

from app.reports.svg import ABOVE_APPETITE_STROKE, CELL, LEFT, Cell, risk_matrix_svg

NS = {"s": "http://www.w3.org/2000/svg"}


def cells(counts: dict[tuple[int, int], int]) -> list[Cell]:
    return [Cell(likelihood=l, impact=i, score=l * i, level="critical" if l * i > 16 else "low",
                 above_appetite=l * i > 9, count=counts.get((l, i), 0))
            for l in range(5, 0, -1) for i in range(1, 6)]


def test_svg_is_valid_xml_with_25_cells():
    root = ET.fromstring(risk_matrix_svg(cells({}), "Macierz <test>"))
    assert len(root.findall("s:rect", NS)) == 25
    assert root.get("aria-label") == "Macierz <test>"   # tytuł escapowany, a po parsowaniu wraca w całości


def test_cell_position_count_and_appetite_border():
    root = ET.fromstring(risk_matrix_svg(cells({(5, 5): 3}), "M"))
    rect = next(r for r in root.findall("s:rect", NS)
                if r.get("x") == str(LEFT + 4 * CELL + 1) and r.get("y") == "1")   # P=5 (góra), S=5 (prawo)
    assert rect.get("stroke") == ABOVE_APPETITE_STROKE and rect.get("fill-opacity") == "1"
    assert "3" in [t.text for t in root.findall("s:text", NS)]
    low = next(r for r in root.findall("s:rect", NS) if r.get("y") == str(4 * CELL + 1) and r.get("x") == str(LEFT + 1))
    assert low.get("stroke") == "#ffffff" and low.get("fill-opacity") == "0.45"   # P=1, S=1: puste, w apetycie
