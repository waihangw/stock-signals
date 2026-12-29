import pandas as pd

from app.health import assess

IDX = pd.bdate_range("2025-01-01", "2026-03-13")
FLAT = pd.Series(100.0, index=IDX)


def test_rising_market_is_healthy_and_unfinished_month_is_ignored():
    spy = pd.Series(range(100, 100 + len(IDX)), index=IDX, dtype=float)
    spy["2026-03-01":] = 1.0  # a crash in the unfinished month must not count
    res = assess(spy, FLAT, pd.Timestamp("2026-03-13"))
    assert res["status"] == "Healthy" and res["as_of"] == "2026-02-27"


def test_falling_market_is_weak():
    spy = pd.Series(range(1000, 1000 - len(IDX), -1), index=IDX, dtype=float)
    assert assess(spy, FLAT, pd.Timestamp("2026-03-13"))["status"] == "Weak"


def test_month_counts_once_the_next_month_starts():
    res = assess(FLAT[:"2026-02-27"], FLAT[:"2026-02-27"], pd.Timestamp("2026-03-01"))
    assert res["as_of"] == "2026-02-27"
