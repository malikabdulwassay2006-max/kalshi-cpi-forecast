# Can public economic data beat prediction markets? CPI forecasts vs Kalshi

Status: **in progress** (Phase 1: data pipeline). No results yet.

Compares CPI forecasts built from free FRED/ALFRED data with the prices of Kalshi's CPI contracts
across ~65 monthly releases (2021 to 2026), scored with the Brier score. Method is fixed in `protocol.md`.

## Run it
```bash
pip install -r requirements.txt
python scripts/01_pull_kalshi.py            # no key needed
FRED_API_KEY=your_key python scripts/02_pull_fred.py   # free key from fred.stlouisfed.org
PYTHONPATH=src pytest -q tests
```
Raw data is not committed (`data/` is git-ignored). Kalshi market data is public.

## What is verified so far
- Parsing and snapshot logic tested offline against a real Kalshi API response (`tests/`).
- The two pull scripts have NOT yet run end to end: first run may need small fixes
  (candlestick field names, historical endpoint paths for older markets).

## Roadmap
1. Data pipeline (this phase)  2. Forecast models  3. Scoring and comparison  4. Write-up (+ optional Streamlit page)
