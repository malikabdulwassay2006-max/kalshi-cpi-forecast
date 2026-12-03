# Can public economic data beat prediction markets? CPI forecasts vs Kalshi

**Short answer: not with simple models.** Across 63 monthly CPI releases (2021–2026), Kalshi's prices, taken 24 hours before each release, beat three forecasting models built only from free public data. The public data does carry real signal: the best model cuts point-forecast error by about 43% against a "same as last month" baseline. The market is still sharper.

![Brier scores: Kalshi vs three models, overall and by year](results/summary_chart.png)

## Result

Each forecaster is asked the same questions Kalshi asks ("Will CPI rise more than 0.4% this month?") and graded with the Brier score (mean squared error of the probability; **lower is better**). All forecasters are scored on the same 425 contracts across 63 releases.

| Forecaster | Brier score | Gap vs Kalshi | 95% CI of gap | Point-forecast RMSE (pp) |
|---|---|---|---|---|
| **Kalshi (24h before)** | **0.095** | n/a | n/a | n/a |
| Ridge regression | 0.150 | +0.055 | 0.028 to 0.085 | 0.196 |
| AR(3) | 0.206 | +0.112 | 0.070 to 0.155 | 0.313 |
| Naive (last month) | 0.219 | +0.124 | 0.084 to 0.166 | 0.344 |

Confidence intervals come from a bootstrap that resamples whole releases, since contracts within a release are correlated.

Kalshi had the lowest Brier score in each of the six years (table below). The ridge model beat Kalshi in 12 of the 63 releases.

| Year | Releases | Kalshi | Ridge | AR(3) | Naive |
|---|---|---|---|---|---|
| 2021 | 7 | 0.206 | 0.284 | 0.309 | 0.306 |
| 2022 | 12 | 0.099 | 0.127 | 0.313 | 0.289 |
| 2023 | 12 | 0.060 | 0.142 | 0.173 | 0.208 |
| 2024 | 12 | 0.107 | 0.144 | 0.147 | 0.144 |
| 2025 | 10 | 0.095 | 0.171 | 0.155 | 0.174 |
| 2026 | 10 | 0.037 | 0.080 | 0.171 | 0.219 |

Per-year samples are small (7–12 releases), so read the table as a consistency check, not as precise yearly estimates.

## Method

1. **Target.** Kalshi's CPI markets settle on the first-release, seasonally adjusted, headline CPI month-over-month change, rounded to one decimal. I rebuilt that number from FRED/ALFRED vintages and matched Kalshi's settled value exactly for all 63 usable releases before modelling anything.
2. **No look-ahead.** Features come from ALFRED vintages: each CPI month uses only data that was published at least a day before its release. Models are trained with an expanding window (walk-forward) and only ever see earlier months. Tests check that changing the target or later data cannot change an earlier forecast.
3. **Models.** Naive (last month's change), AR(3), and ridge regression on lagged CPI, lagged core CPI, gasoline price change, unemployment change and wage growth (alpha chosen by time-series cross-validation).
4. **From forecast to probability.** Each model's forecast is the centre of a normal distribution whose spread is the RMSE of its own previous walk-forward errors (never the current month's). For a "more than X%" contract, the probability uses a +0.05 continuity correction, because published CPI is rounded to one decimal.
5. **Market price.** Kalshi's price from the hourly candle ending 24 hours before close (mid-price when the spread is at most 10 cents, otherwise the last trade).
6. **Scoring.** Brier score on identical contracts for every forecaster. Bootstrap confidence intervals resample releases.

The rules were written down in [`protocol.md`](protocol.md) before any results were seen. Changes made afterwards are in its change log, each with the reason and whether it was decided before or after seeing scores.

## Limitations

- **63 releases is a small sample.** Intervals are wide for anything finer than the overall comparison.
- **Missing market prices.** 98 contracts had no usable price 24 hours before close, mostly thin markets in 2023–2024. They are excluded for every forecaster, so the comparison stays fair, but results are for contracts that traded.
- **Excluded releases.** October and November 2025 are excluded because no comparable CPI change exists (government shutdown). Inputs for December 2025 to February 2026 are filled with the average monthly change across the gap, identically for all models.
- **Gas price history.** The weekly gasoline series has no point-in-time history before 28 Sep 2009, so models train from late 2009 and the first forecast is September 2014.
- **Simple models.** Ridge and AR with a normal predictive distribution are a deliberate baseline. A stronger model, richer features or a better-calibrated distribution could narrow the gap. This project does not claim the market is unbeatable.
- **Prices are not trades.** Fees, spreads and liquidity are ignored. Nothing here trades, and this is not investment advice.

## Reproduce

Needs Python 3 and a free [FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html). Raw and processed data are not committed; the scripts rebuild them.

```bash
pip install -r requirements.txt
python3 scripts/01_pull_kalshi.py                         # Kalshi CPI events, contracts, 24h-before prices (no key)
FRED_API_KEY=your_key python3 scripts/02_pull_fred.py     # FRED/ALFRED vintages
python3 scripts/03_check_cpi_definition.py                # checks the target matches Kalshi settlement (63/63)
python3 scripts/04_build_features.py                      # point-in-time features
python3 scripts/05_forecast_and_score.py                  # walk-forward forecasts and Brier scores
python3 scripts/06_summary_chart.py                       # chart and per-year table
PYTHONPATH=src:tests python3 -m pytest -q tests           # 17 tests
```

## Layout

```
protocol.md        rules fixed before results, plus change log
src/cpi_kalshi/    Kalshi client, parsing, features, models, scoring
scripts/           numbered pipeline, run in order
tests/             unit tests, including no-look-ahead checks, and synthetic data
results/           Brier summary, per-year table, charts
```

## Data and credits

Market data from the public [Kalshi API](https://docs.kalshi.com). Economic data from FRED/ALFRED, Federal Reserve Bank of St. Louis. This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.
