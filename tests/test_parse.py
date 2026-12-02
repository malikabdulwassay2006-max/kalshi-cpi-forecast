import json
from pathlib import Path

from cpi_kalshi.parse import candle_prices, hours_before, market_row, snapshot, to_dollars

FIX = Path(__file__).parent / "fixtures" / "kalshi_markets_KXCPI-26SEP.json"


def test_market_rows_from_real_response():
    markets = json.loads(FIX.read_text())["markets"]
    rows = [market_row(m) for m in markets]
    assert len(rows) == 14
    assert all(r["strike_type"] == "greater" for r in rows)
    assert all(r["outcome"] in (0, 1) for r in rows)
    # settled outcomes must be monotone: if CPI > 0.4% is yes, then CPI > 0.3% must be yes too
    by_strike = sorted(rows, key=lambda r: r["floor_strike"])
    outcomes = [r["outcome"] for r in by_strike]
    assert outcomes == sorted(outcomes, reverse=True)


def test_to_dollars():
    assert to_dollars("0.9100") == 0.91
    assert to_dollars(91) == 0.91
    assert to_dollars(None) is None


def test_snapshot_uses_only_past_candles_and_mid():
    candles = [
        {"end_period_ts": 100, "yes_bid": {"close_dollars": "0.40"}, "yes_ask": {"close_dollars": "0.44"}},
        {"end_period_ts": 200, "yes_bid": {"close_dollars": "0.90"}, "yes_ask": {"close_dollars": "0.94"}},
    ]
    s = snapshot(candles, target_ts=150)  # the ts=200 candle is in the future and must be ignored
    assert s["candle_end_ts"] == 100 and abs(s["price"] - 0.42) < 1e-9 and s["source"] == "mid"


def test_snapshot_falls_back_to_last_trade_when_spread_wide():
    candles = [{"end_period_ts": 100, "yes_bid": {"close_dollars": "0.10"},
                "yes_ask": {"close_dollars": "0.90"}, "price": {"close_dollars": "0.55"}}]
    s = snapshot(candles, 100)
    assert s["source"] == "last" and s["price"] == 0.55


def test_snapshot_empty():
    assert snapshot([], 100)["price"] is None


def test_hours_before():
    assert hours_before("2026-10-14T12:29:00Z", 24) == hours_before("2026-10-13T12:29:00Z", 0)
