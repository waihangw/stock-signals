"""Each rule checked against numbers worked out by hand or a plain loop."""
import pandas as pd
import pytest

from app.data import _demo, clean
from app.signals import Rules, rsi, simulate

NO_COST = dict(commission=0.0, slippage=0.0)


def frame(rows):
    """rows: (open, low, close, rsi); the long-term average is fixed at 50."""
    idx = pd.bdate_range("2026-01-05", periods=len(rows))
    d = pd.DataFrame(rows, columns=["open", "low", "close", "rsi"], index=idx, dtype=float)
    d["high"] = d[["open", "close"]].max(axis=1)
    return d.assign(slow_ma=50.0, market_ok=True, macd_hist=0.0, vol_ratio=1.0, breakout=False)


def test_rsi_matches_wilder_by_hand():
    close = _demo("TEST")["close"].iloc[:300]
    changes = close.diff().iloc[1:].tolist()
    gain = sum(max(c, 0) for c in changes[:14]) / 14
    loss = sum(max(-c, 0) for c in changes[:14]) / 14
    for c in changes[14:]:
        gain = (gain * 13 + max(c, 0)) / 14
        loss = (loss * 13 + max(-c, 0)) / 14
    out = rsi(close, 14)
    assert out.iloc[:14].isna().all() and out.iloc[14:].notna().all()
    assert out.iat[-1] == pytest.approx(100 * gain / (gain + loss))


def test_buy_then_take_profit_fill_at_next_open():
    d = frame([(100, 99, 100, 35), (100, 99, 100, 45), (101, 100, 105, 60),
               (106, 105, 110, 75), (111, 110, 112, 72)])
    res = simulate(d, Rules(**NO_COST))
    trade = res["trades"][0]
    assert (trade["entry"], trade["exit"], trade["reason"]) == (101, 111, "RSI high")
    assert res["stats"]["strategy_return"] == 9.9  # 111 / 101 - 1


@pytest.mark.parametrize("day, expected", [((100, 90, 95, 50), 92.0),   # touched during the day
                                           ((85, 84, 86, 50), 85.0)])   # gapped below the stop
def test_stop_loss_fill(day, expected):
    d = frame([(100, 99, 100, 35), (100, 99, 100, 45), (100, 99, 100, 50), day])
    trade = simulate(d, Rules(**NO_COST))["trades"][0]
    assert (trade["exit"], trade["reason"]) == (expected, "Stop loss")


def test_costs_reduce_both_results():
    d = frame([(100, 99, 100, 50)] * 3)
    assert simulate(d, Rules())["stats"]["hold_return"] < 0


def test_drawdown_counts_a_fall_from_the_starting_money():
    d = frame([(100, 79, 80, 50), (80, 79, 80, 50)])
    assert simulate(d, Rules(**NO_COST))["stats"]["hold_drawdown"] == -20.0


def test_unfinished_candle_signals_but_does_not_count():
    d = frame([(100, 99, 100, 50), (100, 99, 100, 35), (100, 99, 130, 45)])
    res = simulate(d, Rules(**NO_COST), provisional=True)
    assert res["latest"]["signal"] == "BUY" and res["stats"]["hold_return"] == 0.0


def test_bad_rows_are_removed():
    df = _demo("TEST").iloc[:5].copy()
    df.iloc[1, df.columns.get_loc("close")] = 0
    df.iloc[2, df.columns.get_loc("high")] = df.iloc[2]["low"] - 1
    assert len(clean(pd.concat([df, df.iloc[[4]]]))) == 3


def test_buy_level_must_be_below_sell_level():
    with pytest.raises(ValueError):
        Rules(rsi_buy=70, rsi_sell=40)
