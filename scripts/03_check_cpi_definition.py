"""Check which CPI measure Kalshi's CPI contracts settle on.

For each settled event, rebuild the month-over-month % change in seasonally adjusted headline CPI
exactly as it was published on release day (first-release vintage vs the prior month as known then),
round to one decimal, and compare with the value Kalshi settled on.

Run:  python3 scripts/03_check_cpi_definition.py
"""
import re

import pandas as pd

MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}

fred = pd.read_csv("data/processed/fred_vintages.csv", dtype=str)
fred = fred[(fred["series_id"] == "CPIAUCSL") & (fred["value"] != ".")].copy()
fred["value"] = fred["value"].astype(float)
fred["date"] = pd.to_datetime(fred["date"])  # realtime_* stay ISO strings: they sort correctly as text

kal = pd.read_csv("data/processed/kalshi_cpi_markets.csv", dtype={"expiration_value": str})
kal["expiration_value"] = pd.to_numeric(kal["expiration_value"].str.replace("%", "", regex=False).str.strip(), errors="coerce")
events = kal.groupby("event_ticker")["expiration_value"].first().dropna()

rows = []
for ticker, settled in events.items():
    m = re.search(r"-(\d{2})([A-Z]{3})$", ticker)
    if not m:
        continue
    target = pd.Timestamp(year=2000 + int(m.group(1)), month=MONTHS[m.group(2)], day=1)
    cur = fred[fred["date"] == target]
    if cur.empty:
        continue
    first = cur["realtime_start"].min()  # release day: the first vintage that contains this month
    idx_t = cur.loc[cur["realtime_start"] == first, "value"].iloc[0]
    prev = fred[(fred["date"] == target - pd.DateOffset(months=1)) & (fred["realtime_start"] <= first)]
    prev = prev[prev["realtime_end"] >= first]
    if prev.empty:
        continue
    idx_prev = prev.sort_values("realtime_start").iloc[-1]["value"]
    pct = (idx_t / idx_prev - 1) * 100
    rows.append({"event": ticker, "release_day": first, "computed": round(pct, 1), "kalshi": settled})

res = pd.DataFrame(rows)
res["diff"] = (res["computed"] - res["kalshi"]).round(1)
print(f"events compared: {len(res)} of {len(events)}")
print(f"exact matches:   {(res['diff'] == 0).sum()}")
print(f"within 0.1:      {(res['diff'].abs() <= 0.1).sum()}")
bad = res[res["diff"].abs() > 0.1]
if len(bad):
    print("\nBIGGER MISMATCHES:")
    print(bad.to_string(index=False))
