"""The main numbers in the README have to match the saved outputs."""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text("utf-8")


def test_growth_matches_the_forecast():
    forecast = pd.read_csv(ROOT / "output" / "forecast.csv")
    sales = pd.read_csv(ROOT / "data" / "retail_turnover.csv")
    last_year = sales[sales["month"].isin(sorted(sales["month"].unique())[-12:])]
    after = forecast.groupby("category")["forecast_m_aud"].sum() / 1000
    before = last_year.groupby("category")["turnover_m_aud"].sum() / 1000
    added = after - before
    assert added.idxmax() == "Food"
    assert f"${added.max():.1f} billion of the ${added.sum():.1f} billion" in README
    assert f"Budget ${after.sum():.0f} billion" in README
    assert f"up {after.sum() / before.sum() - 1:.1%}" in README


def test_method_table_matches_the_scores():
    scores = pd.read_csv(ROOT / "output" / "method_scores.csv", index_col="method")
    best = scores["earlier_error"].idxmin()
    assert f"**{best}** (chosen)" in README
    rows = [line for line in README.splitlines() if line.count("%") == 2 and line.startswith("|")]
    quoted = [[float(n) for n in re.findall(r"([\d.]+)%", row)] for row in rows]
    # Rounding can differ by 0.01 points between operating systems.
    actual = scores[["earlier_error", "last_error"]].to_numpy() * 100
    assert np.array(quoted) == pytest.approx(actual, abs=0.015)


def test_series_where_last_year_wins():
    errors = pd.read_csv(ROOT / "output" / "error_by_series.csv", index_col=["state", "category"])
    chosen, baseline = errors.columns
    wins = (errors[baseline] < errors[chosen]).sum()
    assert f"still wins in {wins} of the {len(errors)} series" in README
