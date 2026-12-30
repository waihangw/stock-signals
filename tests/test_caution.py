from datetime import datetime

import pandas as pd

from app import store
from app.caution import assess, flag_table, level
from app.data import _demo


def test_flags_do_not_use_future_data():
    df, spy = _demo("TEST"), _demo("SPY")
    pd.testing.assert_frame_equal(flag_table(df, spy).iloc[:-100], flag_table(df.iloc[:-100], spy.iloc[:-100]))


def test_a_steady_fall_is_high_caution():
    idx = pd.bdate_range("2024-01-01", periods=300)
    fall = pd.DataFrame({"close": [500.0 - i for i in range(300)]}, index=idx).assign(volume=100)
    fall["high"] = fall["close"]
    flat = fall.assign(close=100.0)
    assert assess(fall, flat)["level"] == "High caution"


def test_levels():
    assert level([]) == "No flags"
    assert level(["overheated"]) == "Stretched"
    assert level(["below_50d"]) == "Caution"


def test_old_readings_are_deleted(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    row = {"symbol": "AAA", "close": 1.0, "level": "Caution", "flags": ["x"]}
    for day in ("2026-01-05", "2026-09-28", "2026-12-28", "2026-12-29"):
        store.save([{**row, "date": day}], datetime.fromisoformat(day + "T12:00"))
    with store.closing(store._connect()) as db:
        counts = dict(db.execute("SELECT kind, COUNT(*) FROM readings GROUP BY kind"))
    assert counts == {"daily": 2, "intraday": 2}
    assert store.days_flagged("AAA") == 2
