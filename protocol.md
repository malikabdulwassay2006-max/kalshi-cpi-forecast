# Protocol (fixed BEFORE looking at any results)

Question: do forecasts built from free public macro data match or beat Kalshi's CPI market prices?

1. **Target:** month-over-month change in headline CPI (seasonally adjusted), the quantity Kalshi's
   "Will CPI rise more than X%?" contracts settle on. Confirm against `rules_primary` on the first data pull.
2. **Market price:** Kalshi price 24 hours before the contract's close time (bid-ask midpoint when the
   spread is 10 cents or less, otherwise last trade). One snapshot rule for every contract.
3. **Data:** FRED/ALFRED vintages only. Each forecast may use only data that was published before the
   release it predicts.
4. **Models (three):** (a) naive: same as last month; (b) autoregressive model; (c) ridge regression
   with a few indicators (lagged CPI, core CPI, gasoline, unemployment, wages).
5. **Testing:** expanding window. For each release, fit only on earlier data, then forecast that release.
6. **From forecast to probability:** normal distribution centered on the forecast, spread equal to the
   model's past out-of-sample error. Probability of each Kalshi threshold = P(CPI change > X).
7. **Scoring:** Brier score on every threshold contract (lower is better), plus error of each forecast's
   expected CPI. Bootstrap confidence intervals that resample whole releases, since contracts from the
   same release are correlated.
8. **Reporting:** every result is reported, including losses. No changing rules 1-7 after seeing results.
   Any change is logged below with the reason and date.

## Change log
2026-12-02: Excluded the Oct 2025 and Nov 2025 releases. The BLS did not publish a comparable one-month CPI change for them because of the federal government shutdown, so there is no forecastable target. Decided before running any forecasts.
