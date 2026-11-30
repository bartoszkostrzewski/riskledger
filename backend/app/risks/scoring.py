"""Czysta logika szacowania ryzyka (bez zależności od ORM/FastAPI), żeby dało się ją testować jednostkowo."""
import calendar
from collections.abc import Iterable
from datetime import date
from typing import Literal, NamedTuple

CIA_MIN, CIA_MAX = 1, 3
RISK_MIN, RISK_MAX = 1, 5

RiskLevel = Literal["low", "medium", "high", "critical"]

# Wynik P × S: 1–25.
SCORE_MIN, SCORE_MAX = RISK_MIN * RISK_MIN, RISK_MAX * RISK_MAX


class Thresholds(NamedTuple):
    """Górne granice (włącznie) poziomów low, medium i high; powyżej high_max – critical."""
    low_max: int
    medium_max: int
    high_max: int


# Wartości początkowe (wersja 1 w bazie). Obowiązujące progi i apetyt zatwierdza zarząd (tabela risk_settings).
DEFAULT_THRESHOLDS = Thresholds(4, 9, 16)
DEFAULT_APPETITE = 9

# Sugerowany skutek (1–5) na podstawie krytyczności aktywa (1–3). Tylko podpowiedź.
SUGGESTED_IMPACT: dict[int, int] = {1: 1, 2: 3, 3: 5}

# Przegląd okresowy: po ilu miesiącach od oceny ryzyko wraca do ponownej oceny. Pilniejsze – częściej.
# To wartość domyślna; Risk Manager może przy ocenie podać własny termin.
REVIEW_INTERVAL_MONTHS: dict[RiskLevel, int] = {"critical": 3, "high": 6, "medium": 12, "low": 12}


def _check_range(name: str, value: int, lo: int, hi: int) -> None:
    if not lo <= value <= hi:
        raise ValueError(f"{name} musi być w zakresie {lo}–{hi}, otrzymano {value}")


def asset_criticality(confidentiality: int, integrity: int, availability: int) -> int:
    """Krytyczność aktywa = max(C, I, A), czyli podejście konserwatywne."""
    for name, v in (("confidentiality", confidentiality), ("integrity", integrity), ("availability", availability)):
        _check_range(name, v, CIA_MIN, CIA_MAX)
    return max(confidentiality, integrity, availability)


def risk_score(likelihood: int, impact: int) -> int:
    _check_range("likelihood", likelihood, RISK_MIN, RISK_MAX)
    _check_range("impact", impact, RISK_MIN, RISK_MAX)
    return likelihood * impact


def risk_level(score: int, thresholds: Thresholds = DEFAULT_THRESHOLDS) -> RiskLevel:
    _check_range("score", score, SCORE_MIN, SCORE_MAX)
    for upper, level in zip(thresholds, ("low", "medium", "high"), strict=True):
        if score <= upper:
            return level
    return "critical"


def is_above_appetite(score: int, appetite: int) -> bool:
    """Apetyt to najwyższy akceptowalny wynik: ryzyko ponad apetytem ma wynik większy od niego."""
    return score > appetite


def validate_settings(appetite: int, thresholds: Thresholds) -> None:
    """Progi rosnące w skali 1–25 (każdy poziom niepusty), apetyt w skali wyniku. ValueError z opisem."""
    low, medium, high = thresholds
    if not SCORE_MIN <= low < medium < high < SCORE_MAX:
        raise ValueError(
            f"Progi muszą rosnąć w skali {SCORE_MIN}–{SCORE_MAX}: {SCORE_MIN} ≤ low < medium < high < {SCORE_MAX}"
        )
    _check_range("appetite", appetite, SCORE_MIN, SCORE_MAX)


def suggested_impact(criticality: int) -> int:
    _check_range("criticality", criticality, CIA_MIN, CIA_MAX)
    return SUGGESTED_IMPACT[criticality]


def validate_residual(likelihood: int, impact: int, residual_likelihood: int, residual_impact: int) -> None:
    """Ryzyko szczątkowe to ryzyko po zabezpieczeniach: żadna składowa nie może być wyższa od nieodłącznej.

    Porównujemy składowe, a nie sam wynik – zabezpieczenie obniża prawdopodobieństwo albo skutek, nie podnosi ich.
    """
    if residual_likelihood > likelihood or residual_impact > impact:
        raise ValueError(
            f"Ocena szczątkowa ({residual_likelihood}×{residual_impact}) nie może przekraczać nieodłącznej "
            f"({likelihood}×{impact}) w żadnej składowej"
        )


def add_months(day: date, months: int) -> date:
    """Ta sama data za `months` miesięcy; 31 stycznia + 1 miesiąc = ostatni dzień lutego."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def next_review_date(assessed_on: date, level: RiskLevel) -> date:
    """Domyślny termin następnego przeglądu dla ryzyka na danym poziomie."""
    return add_months(assessed_on, REVIEW_INTERVAL_MONTHS[level])


def is_review_due(next_review_on: date | None, today: date) -> bool:
    """Przegląd jest wymagany w dniu terminu i później. Bez terminu (ryzyko nieocenione) – nie."""
    return next_review_on is not None and next_review_on <= today


class MatrixCell(NamedTuple):
    likelihood: int
    impact: int
    score: int
    level: RiskLevel
    above_appetite: bool
    count: int


def risk_matrix(
    pairs: Iterable[tuple[int, int]], thresholds: Thresholds, appetite: int,
) -> list[MatrixCell]:
    """Macierz 5×5: każda komórka (P, S) z poziomem wg progów i liczbą ryzyk. Pary spoza skali to błąd danych."""
    counts: dict[tuple[int, int], int] = {}
    for likelihood, impact in pairs:
        _check_range("likelihood", likelihood, RISK_MIN, RISK_MAX)
        _check_range("impact", impact, RISK_MIN, RISK_MAX)
        counts[(likelihood, impact)] = counts.get((likelihood, impact), 0) + 1
    return [
        MatrixCell(l, i, l * i, risk_level(l * i, thresholds), is_above_appetite(l * i, appetite), counts.get((l, i), 0))
        for l in range(RISK_MAX, RISK_MIN - 1, -1)       # wiersze od najwyższego prawdopodobieństwa, jak na wykresie
        for i in range(RISK_MIN, RISK_MAX + 1)
    ]
