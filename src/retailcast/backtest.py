"""Forecast years that already happened, and measure the misses."""

import pandas as pd

from retailcast.data import KEYS
from retailcast.methods import BASELINE, HORIZON, forecast_all


def backtest(panel: pd.DataFrame, years: int = 8) -> pd.DataFrame:
    """For each past year: hide it and everything after it, forecast it, line up the actuals."""
    results = []
    for back in range(years, 0, -1):
        cut = len(panel) - HORIZON * back
        past, hidden = panel.iloc[:cut], panel.iloc[cut : cut + HORIZON]
        for method, forecast in forecast_all(past).items():
            both = pd.concat({"forecast": forecast, "actual": hidden}, axis=1)
            long = both.stack(KEYS).reset_index()
            results.append(long.assign(method=method, year_ending=hidden.index[-1]))
    return pd.concat(results, ignore_index=True)


def score(results: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    """Misses as a share of actual sales. A negative bias means the forecasts ran low."""
    miss = results["forecast"] - results["actual"]
    sums = results.assign(miss=miss, abs_miss=miss.abs()).groupby(by).sum(numeric_only=True)
    return pd.DataFrame(
        {"error": sums["abs_miss"] / sums["actual"], "bias": sums["miss"] / sums["actual"]}
    )


def pick_method(results: pd.DataFrame) -> tuple[str, pd.DataFrame]:
    """Choose on the earlier years, then report the last year separately as a fair check."""
    is_last = results["year_ending"] == results["year_ending"].max()
    earlier = score(results[~is_last], "method").add_prefix("earlier_")
    last = score(results[is_last], "method").add_prefix("last_")
    table = earlier.join(last).sort_values("earlier_error")
    return table.index[0], table


def likely_range(past: pd.DataFrame, coverage: float = 0.8) -> tuple[float, float]:
    """How far actual sales landed from the forecast before, as a pair of ratios."""
    tail = (1 - coverage) / 2
    low, high = (past["actual"] / past["forecast"]).quantile([tail, 1 - tail])
    return low, high


def errors_by_series(results: pd.DataFrame, best: str) -> pd.DataFrame:
    """Last year's miss in each series, for the chosen method and for repeating last year."""
    last = results[results["year_ending"] == results["year_ending"].max()]
    errors = score(last, [*KEYS, "method"])["error"].unstack("method")
    return errors[[best, BASELINE]].sort_values(best)


def add_ranges(table: pd.DataFrame, past: pd.DataFrame) -> pd.DataFrame:
    """Give each series a range based on how far off its own past forecasts were."""
    ratios = pd.DataFrame(
        {key: likely_range(series) for key, series in past.groupby(KEYS)},
        index=["low_m_aud", "high_m_aud"],
    ).T.rename_axis(KEYS)
    table = table.join(ratios, on=KEYS)
    for column in ratios:
        table[column] *= table["forecast_m_aud"]
    return table


def coverage_last_year(results: pd.DataFrame) -> float:
    """Share of last year's months inside ranges built only from the years before it."""
    last = results["year_ending"].max()
    inside = []
    for _, series in results.groupby(KEYS):
        low, high = likely_range(series[series["year_ending"] < last])
        check = series[series["year_ending"] == last]
        inside.append((check["actual"] / check["forecast"]).between(low, high))
    return pd.concat(inside).mean()
