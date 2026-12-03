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

## Change log (continued)
- 2026-12-02 (decided AFTER seeing that 21 of 63 releases were being silently dropped, BEFORE seeing any scores for them):
  1. Old-format Kalshi contracts (Jun 2021 - Nov 2022, 18 releases, 121 contracts, strike_type empty) are now included. Strike is read from the ticker (-T0.4) and accepted only if the rules text says "more than X%" with the same X. Same question as the newer "greater" contracts. Safety check: every scored contract's result must agree with the settled CPI value.
  2. Dec 2025, Jan 2026 and Feb 2026 releases were dropped because the unpublished Oct 2025 CPI (and unemployment) left empty inputs. Those inputs are now filled with the per-month average change across the gap, identically for all models. Oct and Nov 2025 releases themselves remain excluded.
  3. Known limitation: the weekly gas-price series has no point-in-time history before 2009-09-28, so models are trained from late 2009 and first forecast in Sep 2014.
- 2026-12-02 (again before seeing scores for these contracts): the old-format contract reader now also accepts negative strikes written TN0.4 (= -0.4) and 7 contracts from Oct 2021 and Aug 2022. Four had negative strikes. Three (Oct 2021) have a broken rules template with no number ("more than || percent ||%"); for those the title must say "more than X%" with the same X as the ticker. All 7 settled consistently with the CPI value. Aim: all 63 non-excluded releases scored.
