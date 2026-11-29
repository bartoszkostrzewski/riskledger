"""Macierz ryzyka 5×5 jako SVG do raportów PDF (czyste: same liczby → tekst SVG).

Rysujemy w Pythonie zamiast w przeglądarce, bo raport powstaje na serwerze. Kolory i układ jak na
heatmapie w aplikacji: wiersze od P = 5 (góra) do P = 1, kolumny od S = 1 do S = 5.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from xml.sax.saxutils import escape

# Kolory poziomów (jak w interfejsie) i obramowanie komórek ponad apetytem.
FILL = {"low": "#bbf7d0", "medium": "#fef08a", "high": "#fdba74", "critical": "#fca5a5"}
ABOVE_APPETITE_STROKE = "#334155"

CELL = 40
LEFT = 34      # miejsce na oś „Prawdopodobieństwo”
BOTTOM = 34    # miejsce na oś „Skutek”


@dataclass(frozen=True)
class Cell:
    likelihood: int
    impact: int
    score: int
    level: str
    above_appetite: bool
    count: int


def risk_matrix_svg(cells: Iterable[Cell], title: str) -> str:
    """SVG macierzy: kolor = poziom według obowiązujących progów, ramka = ponad apetytem, liczba = ryzyka."""
    size_x, size_y = LEFT + 5 * CELL + 2, 5 * CELL + BOTTOM
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_x}" height="{size_y}" '
        f'viewBox="0 0 {size_x} {size_y}" role="img" aria-label="{escape(title)}" '
        'font-family="DejaVu Sans, sans-serif">'
    ]
    for cell in cells:
        x = LEFT + (cell.impact - 1) * CELL
        y = (5 - cell.likelihood) * CELL
        stroke = (f'stroke="{ABOVE_APPETITE_STROKE}" stroke-width="1.5"' if cell.above_appetite
                  else 'stroke="#ffffff" stroke-width="1"')
        opacity = "1" if cell.count else "0.45"
        parts.append(f'<rect x="{x + 1}" y="{y + 1}" width="{CELL - 2}" height="{CELL - 2}" rx="3" '
                     f'fill="{FILL.get(cell.level, "#e2e8f0")}" fill-opacity="{opacity}" {stroke}/>')
        if cell.count:
            parts.append(f'<text x="{x + CELL / 2}" y="{y + CELL / 2 + 5}" text-anchor="middle" font-size="14" '
                         f'font-weight="bold" fill="#0f172a">{cell.count}</text>')
        else:
            parts.append(f'<text x="{x + CELL / 2}" y="{y + CELL / 2 + 3}" text-anchor="middle" font-size="8" '
                         f'fill="#64748b">{cell.score}</text>')
    for n in range(1, 6):
        parts.append(f'<text x="{LEFT - 8}" y="{(5 - n) * CELL + CELL / 2 + 4}" text-anchor="end" font-size="10" '
                     f'fill="#475569">{n}</text>')
        parts.append(f'<text x="{LEFT + (n - 1) * CELL + CELL / 2}" y="{5 * CELL + 13}" text-anchor="middle" '
                     f'font-size="10" fill="#475569">{n}</text>')
    parts.append(f'<text x="{LEFT + 2.5 * CELL}" y="{5 * CELL + 28}" text-anchor="middle" font-size="9" '
                 'fill="#475569">Skutek</text>')
    parts.append(f'<text transform="translate(9 {2.5 * CELL}) rotate(-90)" text-anchor="middle" font-size="9" '
                 'fill="#475569">Prawdopodobieństwo</text>')
    parts.append("</svg>")
    return "".join(parts)
