"""Czysta logika szacowania ryzyka (bez zależności od ORM/FastAPI), żeby dało się ją testować jednostkowo."""
from typing import Literal

CIA_MIN, CIA_MAX = 1, 3
RISK_MIN, RISK_MAX = 1, 5

RiskLevel = Literal["low", "medium", "high", "critical"]

# Górne granice (włącznie) poziomów ryzyka dla wyniku P × I. Docelowo konfigurowalne.
LEVEL_THRESHOLDS: tuple[tuple[int, RiskLevel], ...] = (
    (4, "low"),
    (9, "medium"),
    (16, "high"),
)

# Sugerowany skutek (1–5) na podstawie krytyczności aktywa (1–3). Tylko podpowiedź.
SUGGESTED_IMPACT: dict[int, int] = {1: 1, 2: 3, 3: 5}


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


def risk_level(score: int) -> RiskLevel:
    _check_range("score", score, RISK_MIN * RISK_MIN, RISK_MAX * RISK_MAX)
    for upper, level in LEVEL_THRESHOLDS:
        if score <= upper:
            return level
    return "critical"


def suggested_impact(criticality: int) -> int:
    _check_range("criticality", criticality, CIA_MIN, CIA_MAX)
    return SUGGESTED_IMPACT[criticality]
