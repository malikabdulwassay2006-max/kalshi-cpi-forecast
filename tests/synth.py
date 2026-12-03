"""Practice data shaped like the real FRED/Kalshi files, so the pipeline can be tested offline."""
import numpy as np
import pandas as pd

FAR = "9999-12-31"


def make_vintages(start="2003-01-01", end="2026-09-01", seed=0):
    rng = np.random.default_rng(seed)
    months = pd.date_range(start, end, freq="MS")
    gas = 2.0 + np.cumsum(rng.normal(0, 0.05, len(months)))           # monthly gas level
    gas_chg = np.r_[0, np.diff(gas) / gas[:-1] * 100]
    mm = 0.2 + 0.05 * gas_chg + rng.normal(0, 0.15, len(months))      # true m/m % change
    idx = 200 * np.cumprod(1 + mm / 100)
    core = 200 * np.cumprod(1 + (0.2 + rng.normal(0, 0.05, len(months))) / 100)
    unrate = 5 + np.cumsum(rng.normal(0, 0.05, len(months)))
    wage = 20 * np.cumprod(1 + (0.3 + rng.normal(0, 0.1, len(months))) / 100)
    rows = []

    def add(series, month, value, release):
        rows.append((series, month.strftime("%Y-%m-%d"), release.strftime("%Y-%m-%d"), FAR, f"{value:.4f}"))

    for i, m in enumerate(months):
        cpi_release = m + pd.offsets.MonthEnd(0) + pd.Timedelta(days=14)   # ~14th of next month
        jobs_release = m + pd.offsets.MonthEnd(0) + pd.Timedelta(days=5)
        add("CPIAUCSL", m, idx[i], cpi_release)
        add("CPILFESL", m, core[i], cpi_release)
        add("UNRATE", m, unrate[i], jobs_release)
        add("AHETPI", m, wage[i], jobs_release)
        for w in range(4):  # four weekly gas prices in the month
            day = m + pd.Timedelta(days=7 * w)
            add("GASREGW", day, gas[i], day + pd.Timedelta(days=1))
    f = pd.DataFrame(rows, columns=["series_id", "date", "realtime_start", "realtime_end", "value"])
    return f, months, mm


def make_kalshi(months, mm, first="2021-07-01", seed=1, price_noise=0.08):
    rng = np.random.default_rng(seed)
    out = []
    for m, change in zip(months, mm):
        if m < pd.Timestamp(first):
            continue
        y = round(change, 1)
        tick = f"KXCPI-{m.strftime('%y%b').upper()}"
        close = (m + pd.offsets.MonthEnd(0) + pd.Timedelta(days=14, hours=12, minutes=29)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for strike in np.round(np.arange(-0.3, 1.0, 0.1), 1):
            outcome = 1 if y > strike else 0
            truth = 1 / (1 + np.exp(-(y - strike - 0.05) / 0.12))
            price = float(np.clip(truth + rng.normal(0, price_noise), 0.01, 0.99))
            out.append({"event_ticker": tick, "ticker": f"{tick}-T{strike}", "strike_type": "greater",
                        "floor_strike": strike, "outcome": outcome, "close_time": close,
                        "snap_price": price, "expiration_value": f"{y}"})
    return pd.DataFrame(out)
