"""Wynik bazowy CVSS v3.x z wektora i poziom ważności (czyste: tekst → liczba).

OSV.dev podaje ważność jako wektor (np. "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"), a nie liczbę,
więc liczymy wynik według wzoru ze specyfikacji FIRST CVSS v3.1 (rozdział 7). Wektory v2 i v4 pomijamy –
wtedy poziom bierzemy z opisu w bazie podatności, jeśli jest.
"""
import math

_WEIGHTS = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
# Uprawnienia ważą więcej, gdy podatność wychodzi poza komponent (Scope: Changed).
_PRIVILEGES = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}
_REQUIRED = ("AV", "AC", "PR", "UI", "S", "C", "I", "A")

# Poziomy jak w specyfikacji CVSS v3.1 (tabela 14) i słowne poziomy z baz podatności (np. GitHub Advisory).
LEVELS = ("low", "medium", "high", "critical")
_WORDS = {"LOW": "low", "MODERATE": "medium", "MEDIUM": "medium", "HIGH": "high", "CRITICAL": "critical"}


def _roundup(value: float) -> float:
    """Zaokrąglenie w górę do 0,1 odporne na błędy zmiennoprzecinkowe (Załącznik A specyfikacji v3.1)."""
    scaled = round(value * 100_000)
    return scaled / 100_000 if scaled % 10_000 == 0 else (math.floor(scaled / 10_000) + 1) / 10


def base_score(vector: str) -> float | None:
    """Wynik bazowy 0.0–10.0 albo None, gdy to nie jest poprawny wektor CVSS v3.x."""
    parts = vector.strip().split("/")
    if not parts or parts[0] not in ("CVSS:3.0", "CVSS:3.1"):
        return None
    metrics = dict(p.split(":", 1) for p in parts[1:] if ":" in p)
    if any(m not in metrics for m in _REQUIRED) or metrics["S"] not in _PRIVILEGES:
        return None
    try:
        av, ac, ui = (_WEIGHTS[m][metrics[m]] for m in ("AV", "AC", "UI"))
        c, i, a = (_WEIGHTS[m][metrics[m]] for m in ("C", "I", "A"))
        pr = _PRIVILEGES[metrics["S"]][metrics["PR"]]
    except KeyError:
        return None

    changed = metrics["S"] == "C"
    iss = 1 - (1 - c) * (1 - i) * (1 - a)
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if changed else 6.42 * iss
    if impact <= 0:
        return 0.0
    exploitability = 8.22 * av * ac * pr * ui
    total = 1.08 * (impact + exploitability) if changed else impact + exploitability
    return _roundup(min(total, 10))


def level_for_score(score: float | None) -> str | None:
    if score is None or score == 0:
        return None
    return "low" if score < 4 else "medium" if score < 7 else "high" if score < 9 else "critical"


def level_for_word(word: str | None) -> str | None:
    return _WORDS.get((word or "").strip().upper())
