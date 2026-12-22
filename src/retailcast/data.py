"""Read the ABS retail turnover workbook into a month by series panel."""

import hashlib
import io
import urllib.request
from pathlib import Path

import pandas as pd

# The ABS site only keeps the latest issue at a fixed address, so this points at the
# April 2019 copy kept in the tsibbledata project.
URL = (
    "https://raw.githubusercontent.com/tidyverts/tsibbledata/"
    "b0aac10158b87a317dbf31288a74651d5190a9d4/data-raw/aus_retail/8501011.xls"
)
SHA256 = "10010e56a3f3e15fec8893e199eef5a1c2a4f408ef92eb6f134439dd5a651356"
TABLE = Path("data/retail_turnover.csv")
KEYS = ["state", "category"]

# The six main groups. Finer groups in the workbook add up to these.
CATEGORIES = {
    "Food retailing": "Food",
    "Household goods retailing": "Household goods",
    "Clothing, footwear and personal accessory retailing": "Clothing and accessories",
    "Department stores": "Department stores",
    "Other retailing": "Other retail",
    "Cafes, restaurants and takeaway food services": "Cafes and takeaway",
}
FIRST_DATA_ROW, SERIES_ID_ROW = 10, 9


def fetch() -> None:
    """Rebuild the table in data/ from the original workbook."""
    with urllib.request.urlopen(URL, timeout=60) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise ValueError("Downloaded workbook does not match the expected checksum")
    TABLE.parent.mkdir(exist_ok=True)
    tidy(content).to_csv(TABLE, index=False)
    print(f"Saved {TABLE}")


def tidy(workbook: bytes) -> pd.DataFrame:
    """One row per month, state and category."""
    sheets = pd.read_excel(
        io.BytesIO(workbook), sheet_name=["Index", "Data1"], header=None, engine="calamine"
    )
    index = sheets["Index"].loc[lambda d: d[3] == "Original"]
    label = index[0].str.split(";", expand=True).apply(lambda column: column.str.strip())
    series = pd.DataFrame(
        {"id": index[4], "state": label[1], "category": label[2].map(CATEGORIES)}
    ).dropna()
    series = series[series["state"] != "Total (State)"]

    values = sheets["Data1"].iloc[FIRST_DATA_ROW:].set_index(0)
    values.columns = sheets["Data1"].iloc[SERIES_ID_ROW, 1:]
    return (
        values[series["id"]]
        .rename_axis(index="month", columns="id")
        .stack()
        .rename("turnover_m_aud")
        .pipe(pd.to_numeric, errors="coerce")
        .dropna()
        .reset_index()
        .merge(series, on="id")
        .assign(month=lambda d: pd.to_datetime(d["month"]))
        .sort_values([*KEYS, "month"])[["month", *KEYS, "turnover_m_aud"]]
    )


def load_panel() -> pd.DataFrame:
    """Months down, one (state, category) column per series."""
    table = pd.read_csv(TABLE, parse_dates=["month"])
    return table.pivot(index="month", columns=KEYS, values="turnover_m_aud").asfreq("MS")
