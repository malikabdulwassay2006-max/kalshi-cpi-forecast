"""Pull every settled Kalshi CPI contract and its price 24 hours before the release.

Run from the repo root:  python scripts/01_pull_kalshi.py
Output: data/processed/kalshi_cpi_markets.csv
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cpi_kalshi.kalshi import Kalshi  # noqa: E402
from cpi_kalshi.parse import hours_before, market_row, parse_ts, snapshot  # noqa: E402

SERIES = "KXCPI"
SNAPSHOT_HOURS_BEFORE_CLOSE = 24  # fixed in protocol.md before looking at any results

k = Kalshi()
cutoff = k.historical_cutoff()
settled_cutoff = parse_ts(cutoff["market_settled_ts"])
print("Markets settled before", settled_cutoff, "come from the /historical endpoints")

events = k.paginate("/events", "events", {"series_ticker": SERIES, "status": "settled", "limit": 200})
print("settled CPI events:", len(events))

rows = []
for ev in sorted(events, key=lambda e: e["event_ticker"]):
    et = ev["event_ticker"]
    markets = k.paginate("/markets", "markets", {"event_ticker": et, "limit": 1000})
    if not markets:  # older markets may only exist in the historical partition
        markets = k.paginate("/historical/markets", "markets", {"event_ticker": et, "limit": 1000})
    if not markets:
        print("WARNING: no markets found for", et)
        continue
    for m in markets:
        row = market_row(m)
        row["event_title"] = ev.get("title")
        target = hours_before(m["close_time"], SNAPSHOT_HOURS_BEFORE_CLOSE)
        is_old = parse_ts(m.get("settlement_ts")) is not None and parse_ts(m["settlement_ts"]) < settled_cutoff
        path = (f"/historical/markets/{m['ticker']}/candlesticks" if is_old
                else f"/series/{SERIES}/markets/{m['ticker']}/candlesticks")
        params = {"start_ts": target - 48 * 3600, "end_ts": target + 3600, "period_interval": 60}
        try:
            candles = k.get(path, params).get("candlesticks", [])
        except Exception as exc:  # keep going; report gaps at the end
            print("candle fetch failed", m["ticker"], exc)
            candles = []
        row.update({f"snap_{key}": v for key, v in snapshot(candles, target).items()})
        rows.append(row)

df = pd.DataFrame(rows)
out = Path("data/processed")
out.mkdir(parents=True, exist_ok=True)
df.to_csv(out / "kalshi_cpi_markets.csv", index=False)
print("\nrows:", len(df), "| events:", df["event_ticker"].nunique())
print("with a usable 24h-before price:", int(df["snap_price"].notna().sum()))
print("snapshot source counts:\n", df["snap_source"].value_counts(dropna=False))
print("\nCHECK THIS: the contract rules should say headline CPI, month over month.")
print(df["rules_primary"].dropna().iloc[0])
