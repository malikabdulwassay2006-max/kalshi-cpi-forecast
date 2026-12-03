"""Year-by-year breakdown and the summary chart for the README.
Run: python3 scripts/06_summary_chart.py   (after 04 and 05)
Outputs: results/brier_by_year.csv, results/summary_chart.png. Descriptive only: no rule from protocol.md changes."""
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
kal = pd.read_csv("data/processed/kalshi_cpi_markets.csv", dtype={"expiration_value": str})
kal["month"] = kal["event_ticker"].map(event_month)
kal["floor_strike"] = kal.apply(contract_strike, axis=1)
kal = kal[kal["floor_strike"].notna() & kal["outcome"].notna() & kal["snap_price"].notna()]
ev = event_level(score_contracts(kal, wf))
ev["year"] = [event_month(t).year for t in ev.index]

cols = {"brier_market": "Kalshi", "brier_ridge": "Ridge", "brier_ar3": "AR(3)", "brier_naive": "Naive"}
by_year = ev.groupby("year").agg(releases=("brier_market", "size"), **{v: (k, "mean") for k, v in cols.items()})
by_year.to_csv("results/brier_by_year.csv")
overall = {v: ev[k].mean() for k, v in cols.items()}
gap, lo, hi = bootstrap_diff(ev, "ridge")
won = int((ev["brier_ridge"] < ev["brier_market"]).sum())

pd.set_option("display.float_format", lambda x: f"{x:.3f}")
print(by_year.to_string())
print(f"\nReleases scored: {len(ev)}. Ridge beat Kalshi in {won} of them; Kalshi beat ridge in {len(ev) - won}.")

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLORS = {"Kalshi": "#257de0", "Ridge": "#f47230", "AR(3)": "#00b894", "Naive": "#f2a600"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
names = list(COLORS)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={"width_ratios": [1, 2.1]})
fig.patch.set_facecolor("white")
for a in (a1, a2):
    a.set_facecolor("white")
    a.grid(axis="y", color=GRID, linewidth=0.8)
    a.set_axisbelow(True)
    for side in ("top", "right", "left"):
        a.spines[side].set_visible(False)
    a.spines["bottom"].set_color(GRID)
    a.tick_params(colors=MUTED, length=0)
    a.set_ylabel("")

# left: overall
for i, n in enumerate(names):
    a1.bar(i, overall[n], width=0.62, color=COLORS[n], linewidth=0)
    a1.text(i, overall[n] + 0.004, f"{overall[n]:.3f}", ha="center", va="bottom", fontsize=9, color=INK)
a1.set_xticks(range(len(names)), names, fontsize=9, color=INK)
a1.set_title(f"All {len(ev)} releases", loc="left", fontsize=10, color=INK, fontweight="bold")
a1.set_ylim(0, max(overall.values()) * 1.18)

# right: by year
w = 0.2
for j, n in enumerate(names):
    x = np.arange(len(by_year)) + (j - 1.5) * w
    a2.bar(x, by_year[n], width=w * 0.9, color=COLORS[n], linewidth=0, label=n)
a2.set_xticks(range(len(by_year)), [f"{y}\n(n={r})" for y, r in zip(by_year.index, by_year["releases"])], fontsize=9, color=INK)
a2.set_title("By year (n = releases)", loc="left", fontsize=10, color=INK, fontweight="bold")
a2.legend(frameon=False, ncol=4, fontsize=9, loc="upper right", labelcolor=INK)
a2.set_ylim(0, max(by_year[names].max()) * 1.25)

market_wins_all = all(bootstrap_diff(ev, m)[1] > 0 for m in MODELS)  # every model's CI sits above zero
title = ("Kalshi prices beat all three public-data models" if market_wins_all
         else "Kalshi prices vs three public-data models") + " on CPI threshold forecasts (Brier score, lower is better)"
fig.suptitle(title,
             x=0.01, ha="left", fontsize=12, color=INK, fontweight="bold")
fig.text(0.01, 0.90, f"Ridge minus Kalshi: {gap:+.3f} (95% CI {lo:.3f} to {hi:.3f}, bootstrap over releases). "
         f"Ridge beat Kalshi in {won} of {len(ev)} releases.", ha="left", fontsize=9, color=MUTED)
plt.tight_layout(rect=(0, 0, 1, 0.89))
plt.savefig("results/summary_chart.png", dpi=170, facecolor="white")
print("saved results/brier_by_year.csv and results/summary_chart.png")
