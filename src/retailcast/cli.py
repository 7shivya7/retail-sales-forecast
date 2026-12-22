"""Command line: `retailcast fetch` rebuilds the table, `retailcast run` does the rest."""

import argparse
import logging
from pathlib import Path

import pandas as pd

from retailcast import dashboard
from retailcast.backtest import backtest, coverage_last_year, likely_range, pick_method, score
from retailcast.data import KEYS, TABLE, download, load_panel, tidy
from retailcast.methods import BASELINE, forecast_all

log = logging.getLogger("retailcast")


def fetch() -> None:
    table = tidy(download())
    TABLE.parent.mkdir(exist_ok=True)
    table.to_csv(TABLE, index=False)
    log.info("Saved %s rows to %s", f"{len(table):,}", TABLE)


def run(years: int, output: Path, page: Path) -> None:
    panel = load_panel()
    log.info("Backtesting %d series over %d years", panel.shape[1], years)
    results = backtest(panel, years)
    best, methods = pick_method(results)
    log.info("Method scores, %%\n%s", (methods * 100).round(2).to_string())

    chosen = results[results["method"] == best]
    log.info("Chosen: %s", best)
    log.info("Last year inside the 80%% range: %.1f%%", coverage_last_year(chosen) * 100)

    forecast = forecast_all(panel)[best]
    ranges = {key: likely_range(group) for key, group in chosen.groupby(KEYS)}
    table = forecast.stack(KEYS).rename("forecast_m_aud").reset_index()
    bounds = [ranges[key] for key in zip(table["state"], table["category"], strict=True)]
    table["low_m_aud"] = table["forecast_m_aud"] * [low for low, _ in bounds]
    table["high_m_aud"] = table["forecast_m_aud"] * [high for _, high in bounds]

    last = results[results["year_ending"] == results["year_ending"].max()]
    by_series = score(last, [*KEYS, "method"])["error"].unstack("method")[[best, BASELINE]]

    output.mkdir(exist_ok=True)
    numbers = table.select_dtypes("number").columns
    table.assign(**table[numbers].round(1)).to_csv(output / "forecast.csv", index=False)
    methods.round(4).to_csv(output / "method_scores.csv")
    by_series.sort_values(best).round(4).to_csv(output / "error_by_series.csv")
    dashboard.build(panel, forecast, results, best, methods, page)

    change = pd.DataFrame({"last": panel.iloc[-12:].sum(), "next": forecast.sum()})
    log.info("Total: %s", (change.sum() / 1000).round(1).to_dict())
    log.info("Saved %s and %s", output / "forecast.csv", page)


def main() -> None:
    parser = argparse.ArgumentParser(prog="retailcast", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download the ABS workbook and rebuild the table")
    runner = commands.add_parser("run", help="backtest, forecast and build the dashboard")
    runner.add_argument("--years", type=int, default=8, help="past years to test on")
    runner.add_argument("--output", type=Path, default=Path("output"))
    runner.add_argument("--page", type=Path, default=Path("docs/index.html"))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.command == "fetch":
        fetch()
    else:
        run(args.years, args.output, args.page)


if __name__ == "__main__":
    main()
