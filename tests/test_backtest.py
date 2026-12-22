import numpy as np
import pandas as pd
import pytest

from retailcast.backtest import backtest, likely_range, pick_method, score
from retailcast.methods import SINGLE, last_year_plus_growth, next_months, same_as_last_year


@pytest.fixture
def panel():
    """Three series, 14 years, a December peak and steady yearly growth."""
    months = pd.date_range("2004-01-01", periods=168, freq="MS", name="month")
    season = np.where(months.month == 12, 1.5, 1.0)
    growth = np.arange(168) // 12
    columns = pd.MultiIndex.from_product(
        [["NSW"], ["Food", "Cafes", "Other"]], names=["state", "category"]
    )
    values = [size * season * rate**growth for size, rate in [(1000, 1.02), (50, 1.05), (200, 1.0)]]
    return pd.DataFrame(np.column_stack(values), index=months, columns=columns)


def test_forecasts_start_the_month_after_the_data_ends(panel):
    assert next_months(panel)[0] == pd.Timestamp("2018-01-01")
    assert len(next_months(panel)) == 12


def test_growth_method_repeats_last_years_growth(panel):
    ratio = last_year_plus_growth(panel).sum() / same_as_last_year(panel).sum()
    assert ratio.to_numpy() == pytest.approx([1.02, 1.05, 1.0])


@pytest.mark.parametrize("name", SINGLE)
def test_every_method_forecasts_12_months_for_every_series(panel, name):
    forecast = SINGLE[name](panel)
    assert forecast.shape == (12, 3)
    assert np.isfinite(forecast.to_numpy()).all()


def test_backtest_hides_the_year_it_forecasts(panel):
    """Tripling the hidden year has to change the actuals and leave every forecast alone."""
    changed = panel.copy()
    changed.iloc[-12:] *= 3
    before, after = backtest(panel, years=1), backtest(changed, years=1)
    pd.testing.assert_series_equal(before["forecast"], after["forecast"])
    assert (after["actual"] > before["actual"]).all()


def test_backtest_lines_forecasts_up_with_the_right_actuals(panel):
    results = backtest(panel, years=2)
    assert results["year_ending"].nunique() == 2
    row = results.iloc[0]
    assert row["actual"] == panel.loc[row["month"], (row["state"], row["category"])]


def test_score_and_range():
    r = pd.DataFrame({"method": "m", "forecast": [90.0, 120.0], "actual": [100.0, 100.0]})
    assert score(r, "method").loc["m"].tolist() == pytest.approx([0.15, 0.05])
    low, high = likely_range(r)
    assert low < 1 < high


def test_pick_method_ignores_the_last_year():
    r = pd.DataFrame(
        {
            "method": ["a", "b", "a", "b"],
            "year_ending": [2018, 2018, 2019, 2019],
            "forecast": [101.0, 150.0, 200.0, 100.0],
            "actual": 100.0,
        }
    )
    assert pick_method(r)[0] == "a"
