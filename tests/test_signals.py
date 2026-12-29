import pandas as pd

from app.data import _demo
from app.signals import Rules, rsi, run


def test_rsi_stays_in_range():
    values = rsi(_demo("TEST")["close"], 14).dropna()
    assert values.between(0, 100).all()


def test_signals_do_not_use_future_data():
    df, spy = _demo("TEST"), _demo("SPY")
    cut = df.index[-300]
    full = run(df, spy, "2015-01-01")["markers"]
    part = run(df[:cut], spy[:cut], "2015-01-01")["markers"]
    assert part == [m for m in full if pd.Timestamp(m["time"]) <= cut]


def test_buys_fill_on_a_later_day_than_the_signal():
    res = run(_demo("TEST"), _demo("SPY"), "2015-01-01", Rules(use_market_filter=False))
    buys = [m["time"] for m in res["markers"] if m["type"] == "BUY"]
    assert res["trades"]
    assert all(signal < t["entry_date"] for signal, t in zip(buys, res["trades"]))
