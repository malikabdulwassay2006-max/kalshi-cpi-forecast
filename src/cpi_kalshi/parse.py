"""Turn raw Kalshi JSON into flat rows. Pure functions, so they can be tested offline."""
from datetime import datetime, timedelta, timezone


def to_dollars(x):
    """Kalshi returns prices as dollar strings ('0.9100') or, in older fields, integer cents (91)."""
    if x is None or x == "":
        return None
    v = float(x)
    return v / 100 if v > 1 else v


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def market_row(m):
    """One row per CPI threshold contract, e.g. 'Will CPI rise more than 0.4% in September 2026?'"""
    return {
        "event_ticker": m["event_ticker"],
        "ticker": m["ticker"],
        "title": m.get("title"),
        "strike_type": m.get("strike_type"),
        "floor_strike": m.get("floor_strike"),
        "cap_strike": m.get("cap_strike"),
        "result": m.get("result"),  # 'yes' / 'no'
        "outcome": 1 if m.get("result") == "yes" else 0 if m.get("result") == "no" else None,
        "close_time": m.get("close_time"),  # moment trading stops, around the release
        "settlement_ts": m.get("settlement_ts"),
        "volume": m.get("volume_fp"),
        "expiration_value": m.get("expiration_value"),
        "rules_primary": m.get("rules_primary"),
    }


def _pick(d, *names):
    for n in names:
        if isinstance(d, dict) and d.get(n) is not None:
            return d[n]
    return None


def candle_prices(c):
    """Pull bid, ask and last-trade close from one candlestick, tolerating field-name variants."""
    bid = to_dollars(_pick(c.get("yes_bid", {}), "close_dollars", "close"))
    ask = to_dollars(_pick(c.get("yes_ask", {}), "close_dollars", "close"))
    last = to_dollars(_pick(c.get("price", {}), "close_dollars", "close"))
    return bid, ask, last


def snapshot(candles, target_ts, max_spread=0.10):
    """Price as of `target_ts` (unix seconds): the last candle that ended at or before it.
    Uses the bid-ask midpoint when the spread is tight, otherwise the last trade price."""
    usable = [c for c in candles if c.get("end_period_ts") is not None and c["end_period_ts"] <= target_ts]
    if not usable:
        return {"price": None, "source": None, "candle_end_ts": None}
    c = max(usable, key=lambda x: x["end_period_ts"])
    bid, ask, last = candle_prices(c)
    if bid is not None and ask is not None and ask >= bid and (ask - bid) <= max_spread:
        return {"price": (bid + ask) / 2, "source": "mid", "candle_end_ts": c["end_period_ts"]}
    if last is not None:
        return {"price": last, "source": "last", "candle_end_ts": c["end_period_ts"]}
    return {"price": None, "source": None, "candle_end_ts": c["end_period_ts"]}


def hours_before(close_time_iso, hours):
    t = parse_ts(close_time_iso)
    return int((t - timedelta(hours=hours)).replace(tzinfo=timezone.utc).timestamp())
