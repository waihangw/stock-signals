import pandas as pd

from app.compare import RULES, equity_curve
from app.data import _demo
from app.signals import Rules


def test_rules_do_not_use_future_data():
    df = _demo("TEST")
    for rule in RULES.values():
        pd.testing.assert_series_equal(rule(df).iloc[:-200], rule(df.iloc[:-200]))


def test_trade_fills_at_the_next_open():
    idx = pd.bdate_range("2026-01-05", periods=4)
    df = pd.DataFrame({"open": [10.0, 20, 30, 40], "close": [15.0, 25, 35, 45]}, index=idx)
    want = pd.Series([True, True, False, False], index=idx)
    curve = equity_curve(df, want, "2026-01-05", "2026-01-31", Rules(commission=0, slippage=0))
    assert curve.tolist() == [10000, 12500, 17500, 20000]  # bought at 20, sold at 40
