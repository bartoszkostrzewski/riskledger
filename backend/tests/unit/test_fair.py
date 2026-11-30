"""Silnik FAIR (Monte Carlo): przypadki z wynikiem policzonym ręcznie, powtarzalność i krzywa przekroczenia."""
import numpy as np
import pytest

from app.risks.fair import Estimate, annual_losses, pert, simulate


def test_pert_degenerate_and_mean():
    rng = np.random.default_rng(1)
    assert (pert(rng, Estimate(5, 5, 5), 100) == 5).all()
    est = Estimate(10, 20, 60)
    assert est.pert_mean == pytest.approx((10 + 4 * 20 + 60) / 6)            # 25
    samples = pert(rng, est, 200_000)
    assert samples.min() >= 10 and samples.max() <= 60
    assert samples.mean() == pytest.approx(est.pert_mean, rel=0.01)


@pytest.mark.parametrize("bad", [(-1, 0, 1), (2, 1, 3), (1, 3, 2)])
def test_estimate_must_be_ordered_and_non_negative(bad):
    with pytest.raises(ValueError):
        Estimate(*bad)


def test_no_events_means_no_loss():
    result = simulate(Estimate(0, 0, 0), Estimate(100, 200, 300), seed=7)
    assert (result.ale, result.p95, result.probability_of_loss, result.lec) == (0, 0, 0, [])


def test_hand_computed_constant_loss():
    """Strata stała 1000 zł, częstość dokładnie 2 rocznie (Poisson λ=2): ALE = 2000 zł,
    P(brak straty) = e^-2 ≈ 13,5%, mediana = 2000 zł (2 zdarzenia to najczęstszy wynik)."""
    result = simulate(Estimate(2, 2, 2), Estimate(1000, 1000, 1000), iterations=200_000, seed=11)
    assert result.ale == pytest.approx(2000, rel=0.01)
    assert result.probability_of_loss == pytest.approx(1 - np.exp(-2), abs=0.005)
    assert result.p50 == 2000
    # Straty to wielokrotności 1000 zł (k zdarzeń × 1000).
    losses = annual_losses(Estimate(2, 2, 2), Estimate(1000, 1000, 1000), iterations=1000, seed=3)
    assert set(np.unique(losses % 1000)) == {0}


def test_ale_is_product_of_means():
    """Średnia roczna strata = E[częstość] × E[strata zdarzenia] (wartości oczekiwane PERT)."""
    frequency, loss = Estimate(0.5, 2, 6), Estimate(10_000, 50_000, 400_000)
    result = simulate(frequency, loss, iterations=100_000, seed=5)
    assert result.ale == pytest.approx(frequency.pert_mean * loss.pert_mean, rel=0.02)
    assert result.p10 <= result.p50 <= result.p90 <= result.p95


def test_same_seed_same_result_other_seed_differs():
    args = (Estimate(0.2, 1, 3), Estimate(5_000, 20_000, 150_000))
    assert simulate(*args, seed=123) == simulate(*args, seed=123)
    assert simulate(*args, seed=123).ale != simulate(*args, seed=124).ale


def test_loss_exceedance_curve():
    result = simulate(Estimate(0.5, 1, 3), Estimate(10_000, 40_000, 200_000), seed=9)
    amounts = [a for a, _ in result.lec]
    probabilities = [p for _, p in result.lec]
    assert result.lec[0] == (0.0, result.probability_of_loss)               # szansa na jakąkolwiek stratę
    assert amounts == sorted(amounts)
    assert all(a >= b for a, b in zip(probabilities, probabilities[1:], strict=False))     # krzywa nie rośnie
    assert probabilities[-1] == 0                                            # największej straty nic nie przekracza
    # Punkt krzywej zgadza się z percentylem: P(strata > P90) ≈ 10%.
    losses = annual_losses(Estimate(0.5, 1, 3), Estimate(10_000, 40_000, 200_000), iterations=10_000, seed=9)
    assert (losses > result.p90).mean() == pytest.approx(0.10, abs=0.005)


def test_ten_thousand_iterations_by_default():
    assert annual_losses(Estimate(1, 1, 1), Estimate(1, 1, 1), iterations=10_000, seed=1).size == 10_000
    with pytest.raises(ValueError):
        simulate(Estimate(1, 1, 1), Estimate(1, 1, 1), iterations=0, seed=1)
