"""Forecast methods. Each takes a panel of past sales and returns the next 12 months."""

from collections.abc import Callable
from functools import reduce

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON = 12
Method = Callable[[pd.DataFrame], pd.DataFrame]


def next_months(panel: pd.DataFrame) -> pd.DatetimeIndex:
    return pd.date_range(panel.index[-1], periods=HORIZON + 1, freq="MS", name="month")[1:]


def same_as_last_year(panel: pd.DataFrame) -> pd.DataFrame:
    return panel.iloc[-HORIZON:].set_axis(next_months(panel))


def last_year_plus_growth(panel: pd.DataFrame) -> pd.DataFrame:
    last, before = panel.iloc[-12:], panel.iloc[-24:-12]
    return same_as_last_year(panel) * (last.sum() / before.sum())


def _smooth(y: pd.Series, years: int = 15) -> np.ndarray:
    # Logs make the December swing grow with sales instead of staying a fixed size.
    model = ExponentialSmoothing(
        np.log(y.dropna().iloc[-12 * years :]),
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=12,
    )
    return np.exp(model.fit().forecast(HORIZON).to_numpy())


def smoothing(panel: pd.DataFrame) -> pd.DataFrame:
    """Exponential smoothing, one model per series."""
    paths = Parallel(n_jobs=-1)(delayed(_smooth)(panel[c]) for c in panel.columns)
    return pd.DataFrame(np.column_stack(paths), index=next_months(panel), columns=panel.columns)


def _growth_features(logs: np.ndarray, start: int) -> np.ndarray:
    """What was known at `start` for each series and each of the 12 months ahead.

    Everything is a year on year change, so large and small series can share one model.
    """

    def change(months: int) -> np.ndarray:
        recent = logs[start - months : start].mean(axis=0)
        return recent - logs[start - months - 12 : start - 12].mean(axis=0)

    previous = logs[start - 24 : start - 12].mean(axis=0) - logs[start - 36 : start - 24].mean(
        axis=0
    )
    known = np.column_stack([change(1), change(3), change(6), change(12), previous])
    blocks = []
    for h in range(HORIZON):
        month = start + h
        same_month_growth = logs[month - 12] - logs[month - 24]
        blocks.append(np.column_stack([np.full(len(known), h), known, same_month_growth]))
    return np.concatenate(blocks)


def boosting(panel: pd.DataFrame, years: int = 10) -> pd.DataFrame:
    """One model for all series together. It predicts growth over the same month last year."""
    logs = np.log(panel.to_numpy())
    end = len(logs)
    starts = [s for s in range(end - 12 * (years + 1), end - HORIZON + 1) if s >= 36]
    x = np.concatenate([_growth_features(logs, s) for s in starts])
    y = np.concatenate([(logs[s : s + 12] - logs[s - 12 : s]).ravel() for s in starts])
    known = np.isfinite(x).all(axis=1) & np.isfinite(y)
    model = HistGradientBoostingRegressor(
        loss="absolute_error",
        learning_rate=0.05,
        max_iter=200,
        max_leaf_nodes=8,
        min_samples_leaf=300,
        random_state=0,
    ).fit(x[known], y[known])
    growth = model.predict(_growth_features(logs, end)).reshape(HORIZON, -1)
    return same_as_last_year(panel) * np.exp(growth)


SINGLE: dict[str, Method] = {
    "Same as last year": same_as_last_year,
    "Last year plus growth": last_year_plus_growth,
    "Smoothing": smoothing,
    "Boosting": boosting,
}
BLENDS = {
    "Growth + smoothing": ["Last year plus growth", "Smoothing"],
    "Smoothing + boosting": ["Smoothing", "Boosting"],
    "All three": ["Last year plus growth", "Smoothing", "Boosting"],
}
BASELINE = "Same as last year"


def forecast_all(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Every single method once, then the blends as plain averages of them."""
    out = {name: method(panel) for name, method in SINGLE.items()}
    for name, parts in BLENDS.items():
        out[name] = reduce(pd.DataFrame.add, [out[p] for p in parts]) / len(parts)
    return out
