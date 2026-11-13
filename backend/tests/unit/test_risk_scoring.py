import pytest

from app.risks import scoring as risk


@pytest.mark.parametrize(("c", "i", "a", "expected"), [(1, 1, 1, 1), (1, 2, 1, 2), (3, 1, 2, 3)])
def test_asset_criticality_is_max_of_cia(c, i, a, expected):
    assert risk.asset_criticality(c, i, a) == expected


@pytest.mark.parametrize("bad", [0, 4])
def test_asset_criticality_rejects_out_of_scale(bad):
    with pytest.raises(ValueError):
        risk.asset_criticality(bad, 1, 1)


def test_risk_score_is_product():
    assert risk.risk_score(3, 4) == 12
    assert risk.risk_score(5, 5) == 25


@pytest.mark.parametrize(("l", "i"), [(0, 1), (1, 6)])
def test_risk_score_rejects_out_of_scale(l, i):
    with pytest.raises(ValueError):
        risk.risk_score(l, i)


@pytest.mark.parametrize(
    ("score", "level"),
    [(1, "low"), (4, "low"), (5, "medium"), (9, "medium"), (10, "high"), (16, "high"), (17, "critical"), (25, "critical")],
)
def test_risk_level_thresholds(score, level):
    assert risk.risk_level(score) == level


@pytest.mark.parametrize(("criticality", "impact"), [(1, 1), (2, 3), (3, 5)])
def test_suggested_impact(criticality, impact):
    assert risk.suggested_impact(criticality) == impact


@pytest.mark.parametrize(("score", "level"), [(2, "low"), (3, "medium"), (12, "medium"), (13, "high"), (20, "high"), (21, "critical")])
def test_risk_level_with_custom_thresholds(score, level):
    assert risk.risk_level(score, risk.Thresholds(2, 12, 20)) == level


@pytest.mark.parametrize(("score", "above"), [(9, False), (10, True)])
def test_appetite_is_the_highest_acceptable_score(score, above):
    assert risk.is_above_appetite(score, 9) is above


def test_default_settings_are_valid():
    risk.validate_settings(risk.DEFAULT_APPETITE, risk.DEFAULT_THRESHOLDS)


@pytest.mark.parametrize(("appetite", "thresholds"), [
    (9, risk.Thresholds(9, 4, 16)),     # nie rosną
    (9, risk.Thresholds(4, 4, 16)),     # pusty poziom medium
    (9, risk.Thresholds(0, 9, 16)),     # poza skalą
    (9, risk.Thresholds(4, 9, 25)),     # critical byłby pusty
    (0, risk.DEFAULT_THRESHOLDS),
    (26, risk.DEFAULT_THRESHOLDS),
])
def test_invalid_settings(appetite, thresholds):
    with pytest.raises(ValueError):
        risk.validate_settings(appetite, thresholds)


@pytest.mark.parametrize(("rl", "ri"), [(3, 4), (2, 4), (1, 1), (3, 3)])
def test_residual_within_inherent(rl, ri):
    risk.validate_residual(3, 4, rl, ri)


@pytest.mark.parametrize(("rl", "ri"), [(4, 1), (1, 5), (3, 4 + 1)])
def test_residual_above_inherent(rl, ri):
    with pytest.raises(ValueError, match="nie może przekraczać"):
        risk.validate_residual(3, 4, rl, ri)


def test_risk_matrix():
    cells = risk.risk_matrix([(4, 5), (4, 5), (1, 1)], risk.DEFAULT_THRESHOLDS, appetite=9)
    assert len(cells) == 25
    assert (cells[0].likelihood, cells[0].impact) == (5, 1)          # pierwszy wiersz: P = 5
    by_pair = {(c.likelihood, c.impact): c for c in cells}
    assert by_pair[(4, 5)] == risk.MatrixCell(4, 5, 20, "critical", True, 2)
    assert by_pair[(1, 1)] == risk.MatrixCell(1, 1, 1, "low", False, 1)
    assert by_pair[(3, 3)].count == 0 and by_pair[(3, 3)].above_appetite is False   # 9 = apetyt
    assert sum(c.count for c in cells) == 3


def test_risk_matrix_rejects_out_of_scale():
    with pytest.raises(ValueError):
        risk.risk_matrix([(6, 1)], risk.DEFAULT_THRESHOLDS, appetite=9)
