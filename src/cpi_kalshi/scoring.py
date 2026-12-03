"""Turn forecasts into Kalshi-style probabilities and score them against the market."""
import numpy as np
import pandas as pd
from scipy.stats import norm

from cpi_kalshi.models import MODELS


def prob_above(strike, mu, sigma):
    """P(published one-decimal CPI change > strike).
    Published values are rounded to 0.1, so 'more than 0.4' means the published value is 0.5 or higher,
    i.e. the unrounded change is at least 0.45. Hence the +0.05 continuity correction."""
    return 1 - norm.cdf((strike + 0.05 - mu) / sigma)


def score_contracts(contracts, wf):
    """contracts: Kalshi rows (event month, floor_strike, outcome, snap_price). wf: walk-forward with sigmas."""
    d = contracts.merge(wf, left_on="month", right_index=True, how="inner", suffixes=("", "_wf"))
    d = d.dropna(subset=[f"sigma_{m}" for m in MODELS])
    d["brier_market"] = (d["snap_price"] - d["outcome"]) ** 2
    for m in MODELS:
        d[f"p_{m}"] = prob_above(d["floor_strike"], d[m], d[f"sigma_{m}"])
        d[f"brier_{m}"] = (d[f"p_{m}"] - d["outcome"]) ** 2
    return d


def event_level(d):
    cols = ["brier_market"] + [f"brier_{m}" for m in MODELS]
    return d.groupby("event_ticker")[cols].mean()


def bootstrap_diff(ev, model, n=5000, seed=0):
    """Mean(model Brier - market Brier) with a 95% CI that resamples whole releases."""
    diff = (ev[f"brier_{model}"] - ev["brier_market"]).to_numpy()
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(n)])
    return diff.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5)
