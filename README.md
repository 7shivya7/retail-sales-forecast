# Where will next year's retail growth come from?

**Mostly food. It brings in $4.8 billion of the $8.7 billion that Australian retail should add in a year.**

I forecast 12 months of sales for every state and category, and tested the method on eight past years to see how far off it usually is.

![Dashboard](docs/assets/dashboard.png)

## Built with

| | |
|---|---|
| Type of project | Time series forecasting and an interactive dashboard |
| Languages | Python, with HTML, CSS and JavaScript for the dashboard |
| Libraries | pandas, NumPy, statsmodels, scikit-learn, Jinja2, Plotly.js |
| Checks and platform | pytest, Ruff, Git, GitHub, GitHub Actions |

One command tests seven forecasting approaches on eight past years, picks one, forecasts the next 12 months and builds the dashboard above. Open [docs/index.html](docs/index.html) in a browser after cloning. Pick a state and category to see what to budget, which month to staff up for, and how much margin to leave.

## What it would have told a planner in April 2019

- **Budget $331 billion for all of retail,** up 2.7%. In eight tested years the full-year total was never off by more than 1.3%.
- **Put growth plans in food and in Queensland.** Queensland grows fastest at 4.4%. The Northern Territory stays flat.
- **Staff department stores for a big December.** They sell 1.8 times a normal month, while food sells 1.2 times.
- **Leave more room in small categories.** Queensland cafes should grow 5.8%, but past forecasts missed their year by up to 6.3%.

## Did it work?

Each approach had to forecast years that were hidden from it. I chose on seven of those years and kept the latest one as a final check.

| Approach | Miss, seven earlier years | Miss, final check |
|---|---:|---:|
| **Smoothing + boosting** (chosen) | **2.79%** | **2.06%** |
| Growth + smoothing + boosting | 2.84% | 2.05% |
| Growth + smoothing | 2.91% | 2.04% |
| Exponential smoothing | 2.92% | 2.21% |
| Gradient boosting | 3.10% | 2.28% |
| Last year plus growth | 3.73% | 2.37% |
| Same as last year | 4.71% | 3.78% |

Blending two different kinds of model beat either one alone. The top blends are close enough that I'd accept any of them. For all of Australia added together the final check missed by only 0.7%, because misses in different states cancel out.

The 80% ranges held up too: 86% of the months in the final check landed inside.

## Run it

```bash
pip install -r requirements.txt -e ".[dev]"
retailcast run      # test, choose, forecast, build the page
retailcast fetch    # optional, rebuild the data from the ABS workbook
pytest
```

| File | What it does |
|---|---|
| [`data.py`](src/retailcast/data.py) | Turns the ABS workbook into one tidy table |
| [`methods.py`](src/retailcast/methods.py) | The approaches, all with the same input and output |
| [`backtest.py`](src/retailcast/backtest.py) | Hides past years, scores the misses, picks an approach |
| [`dashboard.py`](src/retailcast/dashboard.py) | Writes the page |
| [`output/forecast.csv`](output/forecast.csv) | The forecast with ranges, ready for Power BI or Excel |

Smoothing fits one model per series. Boosting trains one model on all 44 series together, and predicts growth instead of dollars so that big and small states can share it. A test checks that no approach can see the year it is forecasting.

## Where it falls short

- Assuming the same as last year still wins in 10 of the 44 series. The weakest are in the Northern Territory, where cafes missed by 9%.
- The data ends in April 2019, so this forecasts a year that is already over. It knows nothing about COVID, which arrived before that year ended.
- Sales include price rises.
- Four series aren't published: department stores and other retail in Tasmania and the Northern Territory.

## Check the numbers

| Claim | Where it comes from |
|---|---|
| Growth by state and category | [`output/forecast.csv`](output/forecast.csv) against the last 12 months in [`data/`](data/retail_turnover.csv) |
| The table of approaches | [`output/method_scores.csv`](output/method_scores.csv) |
| Where last year's sales still win | [`output/error_by_series.csv`](output/error_by_series.csv) |
| Full-year misses and ranges | [`backtest.py`](src/retailcast/backtest.py) and [`dashboard.py`](src/retailcast/dashboard.py) |

The data is in the repo, so `retailcast run` rebuilds everything without a download. A [test](tests/test_readme.py) fails if the main numbers here stop matching those files.

## Data

Australian Bureau of Statistics, Retail Trade, Australia (8501.0), table 11, April 2019. I kept the six main categories and reshaped them. The copy comes from the [tsibbledata](https://github.com/tidyverts/tsibbledata) project.

## Rebuild it on your own machine

You need Python 3.12 or newer and nothing from me. [`requirements.txt`](requirements.txt) has the exact versions I used. GitHub rebuilds the results from scratch on Linux and Windows after every change, then [checks them](.github/workflows/tests.yml) against this README. The same rebuild also passed on macOS in December 2026. Different computers round a little differently, so a miss in the table can move by 0.01 points. It did on macOS.

The data is public and already in this repo, so there is nothing to request or download.

## Can this be reused?

- **The data can be,** with credit to the Australian Bureau of Statistics, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **The forecast shouldn't be used for planning.** It covers a year that has already passed. The final check shows how well the method did on the year before.
- **The code has no license,** so please ask me before reusing it. The bundled [Plotly](https://plotly.com/javascript/) file is under the MIT license.

## Credit and citation

If you use this code or refer to this work, please credit me and link to this repo:

> Shivya Kalra (2026). *Where will next year's retail growth come from?* https://github.com/7shivya7/retail-sales-forecast

This covers my code, charts and writing. The source data belongs to its owners and keeps their terms.
