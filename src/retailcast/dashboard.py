"""Build docs/index.html: one page with every state and category view inside it."""

import json
from itertools import product
from pathlib import Path

import pandas as pd
from jinja2 import Environment, PackageLoader, select_autoescape

from retailcast.backtest import likely_range, score
from retailcast.data import KEYS
from retailcast.methods import BASELINE

ALL = "All"
HISTORY_MONTHS = 72


def _view(panel, forecast, results, best, state, category) -> dict | None:
    """Everything the page shows for one choice of state and category."""

    def chosen(columns: pd.MultiIndex) -> list[bool]:
        return [state in (ALL, s) and category in (ALL, c) for s, c in columns]

    wanted = chosen(panel.columns)
    if not any(wanted):
        return None
    history = panel.loc[:, wanted].sum(axis=1).iloc[-HISTORY_MONTHS:]
    ahead = forecast.loc[:, chosen(forecast.columns)].sum(axis=1)

    # Add up first and measure misses second, because misses in different series cancel out.
    pairs = pd.MultiIndex.from_frame(results[KEYS])
    past = (
        results[chosen(pairs)]
        .groupby(["method", "year_ending", "month"], as_index=False)[["forecast", "actual"]]
        .sum()
    )
    error = score(past, ["method", "year_ending"])["error"].unstack("method")
    chosen_past = past[past["method"] == best]
    low, high = likely_range(chosen_past)
    totals = chosen_past.groupby("year_ending")[["forecast", "actual"]].sum()
    yearly_miss = (totals["forecast"] / totals["actual"] - 1).abs()
    return {
        "history": history.round(1).tolist(),
        "forecast": ahead.round(1).tolist(),
        "low": (ahead * low).round(1).tolist(),
        "high": (ahead * high).round(1).tolist(),
        "growth": ahead.sum() / history.iloc[-12:].sum() - 1,
        "yearly_miss": {"typical": yearly_miss.mean(), "worst": yearly_miss.max()},
        "error": (error[best] * 100).round(2).tolist(),
        "baseline": (error[BASELINE] * 100).round(2).tolist(),
    }


def _headline(panel: pd.DataFrame, forecast: pd.DataFrame) -> dict:
    """The one finding the page opens with: which category adds the most sales."""
    before = panel.iloc[-12:].sum().groupby("category").sum()
    after = forecast.sum().groupby("category").sum()
    added = after - before
    return {
        "category": added.idxmax(),
        "share": added.max() / added.sum(),
        "total_bn": after.sum() / 1000,
        "growth": after.sum() / before.sum() - 1,
    }


def build(panel, forecast, results, best: str, methods: pd.DataFrame, out: Path) -> dict:
    states = [ALL, *panel.columns.unique("state")]
    categories = [ALL, *panel.columns.unique("category")]
    views = {
        f"{s}|{c}": view
        for s, c in product(states, categories)
        if (view := _view(panel, forecast, results, best, s, c))
    }
    payload = {
        "states": states,
        "categories": categories,
        "months": panel.index[-HISTORY_MONTHS:].strftime("%Y-%m-%d").tolist(),
        "ahead": forecast.index.strftime("%Y-%m-%d").tolist(),
        "years": [int(y.year) for y in sorted(results["year_ending"].unique())],
        "views": views,
    }
    env = Environment(loader=PackageLoader("retailcast"), autoescape=select_autoescape())
    page = env.get_template("dashboard.html").render(
        payload=json.dumps(payload, separators=(",", ":")),
        last_month=f"{panel.index[-1]:%B %Y}",
        end_month=f"{forecast.index[-1]:%B %Y}",
        headline=_headline(panel, forecast),
        methods=methods.reset_index().to_dict("records"),
        best=best,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return payload
