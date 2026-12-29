import pandas as pd

from app.data import _demo
from app.rotation import RULES, TICKERS, backtest, month_ends, spy_hold, trend_10m

PRICES = pd.DataFrame({t: _demo(t)["close"] for t in TICKERS})


def test_history_does_not_change_when_later_data_arrives():
    for rule in RULES:
        full = backtest(PRICES, rule, "2015-01-01", "2099-12-31")
        part = backtest(PRICES.loc[:"2020-06-15"], rule, "2015-01-01", "2099-12-31")
        pd.testing.assert_series_equal(part, full.loc[:part.index[-1]], check_freq=False)


def test_buy_and_hold_matches_the_price():
    curve = backtest(PRICES, spy_hold, "2015-01-01", "2016-12-31", cost=0)
    spy = PRICES["SPY"].loc["2015-01-01":"2016-12-31"]
    assert abs(curve.iat[-1] / curve.iat[0] - spy.iat[-1] / spy.iat[0]) < 1e-9


def test_unfinished_month_is_not_used():
    assert month_ends(PRICES.loc[:"2020-06-15"])[-1] == pd.Timestamp("2020-05-29")


def test_trend_rule_moves_to_cash_in_a_fall():
    monthly = pd.DataFrame({"SPY": range(100, 87, -1), "SHY": [100] * 13})
    assert trend_10m(monthly) == {"SHY": 1.0}
