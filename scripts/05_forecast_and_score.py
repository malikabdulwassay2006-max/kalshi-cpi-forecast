"""Walk-forward forecasts, then score them against Kalshi prices.
Run: python3 scripts/05_forecast_and_score.py
Outputs: data/processed/walk_forward.csv, results/brier_summary.csv, results/brier_chart.png"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cpi_kalshi.models import MODELS, add_sigma, walk_forward  # noqa: E402
from cpi_kalshi.parse import contract_strike, event_month  # noqa: E402
from cpi_kalshi.scoring import bootstrap_diff, event_level, score_contracts  # noqa: E402

feat = pd.read_csv("data/processed/features.csv", parse_dates=["month"]).set_index("month")
wf = add_sigma(walk_forward(feat))
wf.to_csv("data/processed/walk_forward.csv")
print("walk-forward months:", len(wf), "|", wf.index.min().date(), "to", wf.index.max().date())

kal = pd.read_csv("data/processed/kalshi_cpi_markets.csv", dtype={"expiration_value": str})
kal["month"] = kal["event_ticker"].map(event_month)
kal["strike"] = kal.apply(contract_strike, axis=1)
print("contracts total:", len(kal), "| 'more than X%' contracts recognised:", int(kal["strike"].notna().sum()),
      "| of those, old-format (read from ticker + rules):", int((kal["strike"].notna() & kal["strike_type"].isna()).sum()))
kal = kal[kal["strike"].notna() & kal["outcome"].notna() & kal["snap_price"].notna()].copy()
kal["floor_strike"] = kal["strike"]
# safety check: the yes/no result must agree with the settled CPI value on every contract
settled = pd.to_numeric(kal["expiration_value"].str.replace("%", "", regex=False).str.strip(), errors="coerce")
bad = kal[(settled > kal["strike"]).astype(int) != kal["outcome"].astype(int)]
print("contracts whose result disagrees with the settled value:", len(bad))
if len(bad):
    print(bad[["ticker", "strike", "outcome", "expiration_value"]].to_string())
# Oct and Nov 2025 have no comparable CPI change (government shutdown); they drop out via the merge

d = score_contracts(kal, wf)
ev = event_level(d)
print(f"\nreleases scored: {len(ev)} | contracts scored: {len(d)}")

rows = [{"forecaster": "Kalshi market (24h before)", "brier": ev["brier_market"].mean(),
         "diff_vs_market": 0.0, "ci_low": np.nan, "ci_high": np.nan}]
for m in MODELS:
    mean_diff, lo, hi = bootstrap_diff(ev, m)
    rows.append({"forecaster": m, "brier": ev[f"brier_{m}"].mean(), "diff_vs_market": mean_diff,
                 "ci_low": lo, "ci_high": hi})
res = pd.DataFrame(rows)
rmse = {m: float(np.sqrt(((wf.loc[wf.index.isin(d['month'].unique()), 'y'] -
                           wf.loc[wf.index.isin(d['month'].unique()), m]) ** 2).mean())) for m in MODELS}
res["point_rmse"] = res["forecaster"].map(rmse)

Path("results").mkdir(exist_ok=True)
res.to_csv("results/brier_summary.csv", index=False)
pd.set_option("display.float_format", lambda x: f"{x:.4f}")
print("\nBrier score: lower is better. diff_vs_market < 0 means better than the market.")
print(res.to_string(index=False))
print("\nNOTE: with this few releases the confidence intervals are wide. A CI that contains 0 means")
print("we cannot tell the forecaster apart from the market.")

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(res["forecaster"], res["brier"], color=["#444"] + ["#4c78a8"] * len(MODELS))
ax.set_ylabel("Brier score (lower is better)")
ax.set_title(f"CPI threshold forecasts vs Kalshi, {len(ev)} releases")
plt.xticks(rotation=15)
plt.tight_layout()
plt.savefig("results/brier_chart.png", dpi=150)
print("saved results/brier_summary.csv and results/brier_chart.png")
