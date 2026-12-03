"""Point-in-time features: for each CPI month, use only data that existed 24 hours before its release."""
import numpy as np
import pandas as pd

FEATURES = ["cpi_lag1", "cpi_lag2", "cpi_lag3", "core_lag1", "gas_mom", "unrate_chg", "wage_mom"]
FIRST_MONTH = pd.Timestamp("2005-01-01")


def load_vintages(path):
    f = pd.read_csv(path, dtype=str)
    f = f[f["value"] != "."].copy()  # FRED marks missing values with "."
    f["value"] = f["value"].astype(float)
    f["date"] = pd.to_datetime(f["date"])
    return f  # realtime_start / realtime_end stay ISO strings: they sort correctly as text


def asof(f, series_id, day):
    """The series exactly as it was known on `day` (an ISO 'YYYY-MM-DD' string)."""
    s = f[(f["series_id"] == series_id) & (f["realtime_start"] <= day) & (f["realtime_end"] >= day)]
    return s.set_index("date")["value"].sort_index()


def pct_change(s, month):
    prev = month - pd.DateOffset(months=1)
    if month in s.index and prev in s.index:
        return (s[month] / s[prev] - 1) * 100
    return np.nan


def mm_filled(s, month):
    """Monthly % change for `month`. If the month, or the month before it, was never published (the Oct 2025
    shutdown gap), spread the change across the gap evenly: the per-month geometric average."""
    before = s[s.index < month] if month not in s.index else s[s.index < month]
    if len(before) == 0:
        return np.nan
    prev = before.index[-1]
    if month in s.index:
        end, end_val = month, s[month]
    else:
        after = s[s.index > month]
        if len(after) == 0:
            return np.nan
        end, end_val = after.index[0], after.iloc[0]
    k = (end.year - prev.year) * 12 + (end.month - prev.month)
    return ((end_val / s[prev]) ** (1 / k) - 1) * 100


def unrate_change(u, p1):
    """Change in the unemployment rate over the latest month, per month, skipping unpublished months."""
    have = u[u.index <= p1]
    if len(have) < 2:
        return np.nan
    a, b = have.index[-1], have.index[-2]
    k = (a.year - b.year) * 12 + (a.month - b.month)
    return (have.iloc[-1] - have.iloc[-2]) / k


def month_mean(s, month):
    part = s[(s.index >= month) & (s.index < month + pd.DateOffset(months=1))]
    return part.mean() if len(part) else np.nan


def build_features(f):
    """One row per CPI month. `y` is the first-release one-decimal m/m change (what Kalshi settles on)."""
    cpi_rows = f[f["series_id"] == "CPIAUCSL"]
    release = cpi_rows.groupby("date")["realtime_start"].min()  # first vintage containing the month = release day
    out = []
    for month, rel in release.items():
        if month < FIRST_MONTH:
            continue
        rel_ts = pd.Timestamp(rel)
        days_after_month_end = (rel_ts - (month + pd.offsets.MonthEnd(0))).days
        if not 3 <= days_after_month_end <= 45:  # sanity: CPI is published roughly 10-20 days after the month ends
            continue
        info_day = (rel_ts - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        cpi = asof(f, "CPIAUCSL", info_day)
        core = asof(f, "CPILFESL", info_day)
        gas = asof(f, "GASREGW", info_day)
        unrate = asof(f, "UNRATE", info_day)
        wages = asof(f, "AHETPI", info_day)
        p1, p2 = month - pd.DateOffset(months=1), month - pd.DateOffset(months=2)
        y = round(pct_change(asof(f, "CPIAUCSL", rel), month), 1)  # as published on release day
        gas_now, gas_prev = month_mean(gas, month), month_mean(gas, p1)
        out.append({
            "month": month, "release_day": rel, "info_day": info_day, "y": y,
            "cpi_lag1": mm_filled(cpi, p1), "cpi_lag2": mm_filled(cpi, p2),
            "cpi_lag3": mm_filled(cpi, month - pd.DateOffset(months=3)),
            "core_lag1": mm_filled(core, p1),
            "gas_mom": (gas_now / gas_prev - 1) * 100 if gas_prev and not np.isnan(gas_now) else np.nan,
            "unrate_chg": unrate_change(unrate, p1),
            "wage_mom": pct_change(wages, p1),
        })
    df = pd.DataFrame(out).set_index("month").sort_index()
    return df
