"""Ilościowa analiza ryzyka FAIR metodą Monte Carlo (czyste: parametry → liczby, numpy).

Model (uproszczony FAIR, jak w typowych narzędziach):
- częstość zdarzeń straty w roku (LEF) i strata z jednego zdarzenia (LM) to szacunki trzypunktowe
  (minimum / najbardziej prawdopodobna / maksimum), losowane z rozkładu Beta-PERT;
- w każdej iteracji (rok) liczba zdarzeń pochodzi z rozkładu Poissona o średniej wylosowanej z LEF – dzięki temu
  „0,5 zdarzenia rocznie” oznacza, że mniej więcej co drugi rok nic się nie dzieje, a nie stratę połówkową;
- strata roczna to suma strat z wylosowanych zdarzeń.
Wynik: średnia roczna strata (ALE), percentyle, prawdopodobieństwo jakiejkolwiek straty i krzywa przekroczenia
strat (LEC: szansa, że strata w roku przekroczy daną kwotę). Ten sam `seed` daje ten sam wynik.
"""
from dataclasses import dataclass

import numpy as np

DEFAULT_ITERATIONS = 10_000
PERT_LAMBDA = 4.0          # klasyczny PERT: wartość najbardziej prawdopodobna waży 4 razy
LEC_POINTS = 40


@dataclass(frozen=True)
class Estimate:
    """Szacunek trzypunktowy; min ≤ najbardziej prawdopodobna ≤ max, wszystkie ≥ 0."""
    minimum: float
    most_likely: float
    maximum: float

    def __post_init__(self) -> None:
        if not 0 <= self.minimum <= self.most_likely <= self.maximum:
            raise ValueError("Szacunek musi spełniać 0 ≤ minimum ≤ najbardziej prawdopodobna ≤ maksimum")

    @property
    def pert_mean(self) -> float:
        return (self.minimum + PERT_LAMBDA * self.most_likely + self.maximum) / (PERT_LAMBDA + 2)


@dataclass(frozen=True)
class FairResult:
    ale: float                 # średnia roczna strata (annualized loss expectancy)
    p10: float
    p50: float
    p90: float
    p95: float
    probability_of_loss: float  # odsetek lat z jakąkolwiek stratą
    lec: list[tuple[float, float]]   # (kwota, prawdopodobieństwo przekroczenia w roku), malejąco wg prawdopodobieństwa


def pert(rng: np.random.Generator, estimate: Estimate, size: int) -> np.ndarray:
    span = estimate.maximum - estimate.minimum
    if span == 0:
        return np.full(size, estimate.minimum, dtype=float)
    alpha = 1 + PERT_LAMBDA * (estimate.most_likely - estimate.minimum) / span
    beta = 1 + PERT_LAMBDA * (estimate.maximum - estimate.most_likely) / span
    return estimate.minimum + rng.beta(alpha, beta, size) * span


def annual_losses(frequency: Estimate, loss: Estimate, *, iterations: int, seed: int) -> np.ndarray:
    """Strata w każdym z `iterations` symulowanych lat."""
    rng = np.random.default_rng(seed)
    events = rng.poisson(pert(rng, frequency, iterations))
    total_events = int(events.sum())
    if total_events == 0:
        return np.zeros(iterations)
    per_event = pert(rng, loss, total_events)
    year_of_event = np.repeat(np.arange(iterations), events)
    return np.bincount(year_of_event, weights=per_event, minlength=iterations)


def loss_exceedance_curve(losses: np.ndarray, points: int = LEC_POINTS) -> list[tuple[float, float]]:
    """Punkty krzywej przekroczenia: kwoty rozłożone logarytmicznie między najmniejszą dodatnią a największą stratą."""
    positive = losses[losses > 0]
    if positive.size == 0:
        return []
    low, high = float(positive.min()), float(positive.max())
    amounts = np.unique(np.geomspace(low, high, points)) if high > low else np.array([low])
    sorted_losses = np.sort(losses)
    # P(strata > x) = odsetek lat, w których strata przekracza x.
    exceed = 1 - np.searchsorted(sorted_losses, amounts, side="right") / losses.size
    # Pierwszy punkt: szansa na jakąkolwiek stratę (nie mniejsza niż przy najmniejszej kwocie).
    curve = [(0.0, float((losses > 0).mean()))] + [(float(a), float(p)) for a, p in zip(amounts, exceed, strict=True)]
    return curve


def simulate(frequency: Estimate, loss: Estimate, *, iterations: int = DEFAULT_ITERATIONS, seed: int) -> FairResult:
    if iterations < 1:
        raise ValueError("Liczba iteracji musi być dodatnia")
    losses = annual_losses(frequency, loss, iterations=iterations, seed=seed)
    p10, p50, p90, p95 = (float(v) for v in np.percentile(losses, [10, 50, 90, 95]))
    return FairResult(
        ale=float(losses.mean()), p10=p10, p50=p50, p90=p90, p95=p95,
        probability_of_loss=float((losses > 0).mean()), lec=loss_exceedance_curve(losses),
    )
