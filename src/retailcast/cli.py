"""Command line: `retailcast run` does everything, `retailcast fetch` rebuilds the data."""

import argparse
from pathlib import Path

from retailcast import dashboard
from retailcast.backtest import (
    add_ranges,
    backtest,
    coverage_last_year,
    errors_by_series,
    pick_method,
)
from retailcast.data import KEYS, fetch, load_panel
from retailcast.methods import forecast_all

OUTPUT = Path("output")


def run() -> None:
    panel = load_panel()
    print(f"Testing on {panel.shape[1]} series, about a minute")
    results = backtest(panel)
    best, methods = pick_method(results)
    chosen = results[results["method"] == best]
    print((methods * 100).round(2).to_string())
    print(f"Chosen: {best}")
    print(f"Last year inside the 80% range: {coverage_last_year(chosen):.1%}")

    forecast = forecast_all(panel)[best]
    table = add_ranges(forecast.stack(KEYS).rename("forecast_m_aud").reset_index(), chosen)
    OUTPUT.mkdir(exist_ok=True)
    table.to_csv(OUTPUT / "forecast.csv", index=False, float_format="%.1f")
    methods.round(4).to_csv(OUTPUT / "method_scores.csv")
    errors_by_series(results, best).round(4).to_csv(OUTPUT / "error_by_series.csv")
    dashboard.build(panel, forecast, results, best, methods)

    before, after = panel.iloc[-12:].sum().sum(), forecast.sum().sum()
    print(f"Total: ${before / 1000:.1f}bn to ${after / 1000:.1f}bn")
    print(f"Saved {OUTPUT}/ and {dashboard.PAGE}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="retailcast", description=__doc__)
    parser.add_argument("command", choices=["run", "fetch"])
    if parser.parse_args().command == "fetch":
        fetch()
    else:
        run()
