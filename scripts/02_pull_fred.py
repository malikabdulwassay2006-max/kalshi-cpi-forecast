"""Download point-in-time (vintage) macro data from FRED/ALFRED.

Needs a free API key: https://fred.stlouisfed.org/docs/api/api_key.html
Run:  FRED_API_KEY=your_key python scripts/02_pull_fred.py
Output: data/processed/fred_vintages.csv (one row per observation per vintage)
"""
import os
import sys
from pathlib import Path

import pandas as pd
import requests

KEY = os.environ.get("FRED_API_KEY")
if not KEY:
    sys.exit("Set FRED_API_KEY first (free key from fred.stlouisfed.org).")

SERIES = {
    "CPIAUCSL": "CPI, all items, seasonally adjusted",
    "CPILFESL": "Core CPI, seasonally adjusted",
    "GASREGW": "US regular gasoline price, weekly",
    "UNRATE": "Unemployment rate",
    "AHETPI": "Average hourly earnings, private employees",
}

frames = []
for sid, name in SERIES.items():
    r = requests.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={
            "series_id": sid, "api_key": KEY, "file_type": "json",
            "realtime_start": "1776-07-04", "realtime_end": "9999-12-31",  # every vintage (ALFRED)
            "limit": 100000,
        },
        timeout=60,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json()["observations"])
    df["series_id"] = sid
    frames.append(df)
    print(f"{sid}: {len(df)} rows ({name})")

out = Path("data/processed")
out.mkdir(parents=True, exist_ok=True)
pd.concat(frames).to_csv(out / "fred_vintages.csv", index=False)
print("saved", out / "fred_vintages.csv")
