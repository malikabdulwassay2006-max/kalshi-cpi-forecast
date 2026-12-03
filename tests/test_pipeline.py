import numpy as np
import pandas as pd
import pytest

from cpi_kalshi.features import FEATURES, asof, build_features
from cpi_kalshi.models import MODELS, add_sigma, walk_forward
from cpi_kalshi.parse import event_month
from cpi_kalshi.scoring import prob_above, score_contracts, event_level
from synth import make_kalshi, make_vintages


@pytest.fixture(scope="module")
def world():
    f, months, mm = make_vintages()
    f["date"] = pd.to_datetime(f["date"])
    f["value"] = f["value"].astype(float)
    return f, months, mm


def test_prob_above_uses_rounding_correction():
    # 'more than 0.4' = published 0.5 or higher = unrounded >= 0.45, so mu=0.45 is a coin flip
    assert abs(prob_above(0.4, 0.45, 0.2) - 0.5) < 1e-9
    assert prob_above(0.4, 0.9, 0.1) > 0.99 and prob_above(0.4, 0.0, 0.1) < 0.01


def test_event_month():
    assert event_month("KXCPI-26SEP") == pd.Timestamp("2026-09-01")
    assert event_month("CPI-21AUG") == pd.Timestamp("2021-08-01")


def test_asof_hides_data_published_later(world):
    f, _, _ = world
    day = "2020-03-10"  # before Feb-2020 CPI was released (~Mar 14)
    cpi = asof(f, "CPIAUCSL", day)
    assert pd.Timestamp("2020-01-01") in cpi.index and pd.Timestamp("2020-02-01") not in cpi.index


def test_features_match_truth_and_dates(world):
    f, months, mm = world
    df = build_features(f)
    m = pd.Timestamp("2015-06-01")
    i = list(months).index(m)
    assert df.loc[m, "y"] == round(mm[i], 1)
    assert abs(df.loc[m, "cpi_lag1"] - mm[i - 1]) < 0.01
    assert pd.Timestamp(df.loc[m, "info_day"]) < pd.Timestamp(df.loc[m, "release_day"])
    assert df[FEATURES + ["y"]].dropna().shape[0] > 200


def test_walk_forward_has_no_lookahead(world):
    f, _, _ = world
    df = build_features(f).dropna(subset=FEATURES + ["y"])
    wf = walk_forward(df, min_train=60)
    month = wf.index[100]
    tampered = df.copy()
    tampered.loc[tampered.index >= month, "y"] += 5  # wreck the target from `month` onward (the target itself and the future)
    wf2 = walk_forward(tampered, min_train=60)
    # forecast for `month` is built from earlier months only, so it must not change
    for m in MODELS:
        assert wf.loc[month, m] == pytest.approx(wf2.loc[month, m])


def test_sigma_excludes_current_month(world):
    f, _, _ = world
    df = build_features(f).dropna(subset=FEATURES + ["y"])
    wf = add_sigma(walk_forward(df))
    month = wf.index[80]
    wf_bad = wf.copy()
    wf_bad.loc[month, "y"] += 100  # a huge error this month must not change this month's sigma
    wf_bad = add_sigma(wf_bad.drop(columns=[c for c in wf_bad if c.startswith("sigma_")]))
    assert wf.loc[month, "sigma_ridge"] == pytest.approx(wf_bad.loc[month, "sigma_ridge"])


def test_models_beat_nothing_but_run_end_to_end(world):
    f, months, mm = world
    df = build_features(f)
    wf = add_sigma(walk_forward(df))
    kal = make_kalshi(months, mm)
    kal["month"] = kal["event_ticker"].map(event_month)
    d = score_contracts(kal, wf)
    ev = event_level(d)
    assert len(ev) > 50
    # synthetic CPI depends on gas, so ridge (which sees gas) should beat the naive forecast
    assert ev["brier_ridge"].mean() < ev["brier_naive"].mean()


def test_contract_strike_new_and_old_format():
    from cpi_kalshi.parse import contract_strike
    new = {"strike_type": "greater", "floor_strike": 0.4, "ticker": "KXCPI-26SEP-T0.4", "rules_primary": ""}
    old = {"strike_type": float("nan"), "floor_strike": float("nan"), "ticker": "CPI-21AUG-T0.4",
           "rules_primary": "If the CPI increases by more than 0.4% in August, then the market resolves to Yes."}
    wrong = dict(old, rules_primary="If the CPI increases by more than 0.5% in August, then Yes.")
    other = dict(old, rules_primary="If CPI is between 0.4% and 0.5%, then Yes.")
    assert contract_strike(new) == 0.4 and contract_strike(old) == 0.4
    assert pd.isna(contract_strike(wrong)) and pd.isna(contract_strike(other))
    assert pd.isna(contract_strike(dict(new, strike_type="between")))


def test_gap_lags_are_filled_and_ordinary_months_unchanged():
    from cpi_kalshi.features import mm_filled
    idx = pd.to_datetime(["2025-08-01", "2025-09-01", "2025-11-01", "2025-12-01"])
    s = pd.Series([100.0, 101.0, 103.02, 103.5], index=idx)  # Oct missing: Sep->Nov rose 2.0% over 2 months
    avg = ((103.02 / 101.0) ** 0.5 - 1) * 100
    assert mm_filled(s, pd.Timestamp("2025-09-01")) == pytest.approx(1.0)       # ordinary month
    assert mm_filled(s, pd.Timestamp("2025-11-01")) == pytest.approx(avg)        # month after the gap
    assert mm_filled(s, pd.Timestamp("2025-10-01")) == pytest.approx(avg)        # the missing month itself
    assert mm_filled(s, pd.Timestamp("2025-12-01")) == pytest.approx((103.5 / 103.02 - 1) * 100)


def test_gap_does_not_drop_later_months(world):
    f, months, _ = world
    f = f[~((f.series_id.isin(["CPIAUCSL", "CPILFESL", "UNRATE"])) & (f.date == pd.Timestamp("2024-10-01")))]
    df = build_features(f)
    for m in ["2024-12-01", "2025-01-01", "2025-02-01"]:
        assert df.loc[pd.Timestamp(m), FEATURES].notna().all()


def test_contract_strike_negative_and_broken_template():
    from cpi_kalshi.parse import contract_strike
    nan = float("nan")
    neg = {"strike_type": nan, "ticker": "CPI-22AUG-TN0.4", "title": "Will inflation rise more than -0.4% in August?",
           "rules_primary": "CPI increases by more than -0.4% in August 2022, then the market resolves to Yes."}
    assert contract_strike(neg) == -0.4
    broken = {"strike_type": nan, "ticker": "CPI-21OCT-T0.4",
              "title": "Will the Consumer Price Index rise more than 0.4% in October 2021?",
              "rules_primary": "If the CPI increases by more than || percent ||% in October 2021, then the market resolves to Yes."}
    assert contract_strike(broken) == 0.4
    assert pd.isna(contract_strike(dict(broken, title="Will CPI rise more than 0.9% in October 2021?")))  # title disagrees
    pct = dict(broken, ticker="CPI-21OCT-T0.5", rules_primary="If the CPI increases by more than 0.50 percent% in October 2021, then Yes.")
    assert contract_strike(pct) == 0.5
    assert pd.isna(contract_strike(dict(neg, ticker="CPI-22AUG-T0.4")))  # sign must match the rules
