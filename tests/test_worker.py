from datetime import datetime

from app.worker import market_window, updates

DAY = "2026-12-29"


def rows(signal, date=DAY):
    return [{"symbol": "AAA", "date": date, "signal": signal, "reason": "x", "close": 10, "rsi": 41}]


def test_provisional_then_cancelled_without_repeats():
    first, state = updates({}, rows("BUY"), DAY, True)
    again, state = updates(state, rows("BUY"), DAY, True)
    gone, state = updates(state, rows("WAIT"), DAY, True)
    back, state = updates(state, rows("BUY"), DAY, True)
    assert "provisional" in first[0] and again == [] and "gone" in gone[0] and back == []


def test_close_confirms_or_drops():
    _, state = updates({}, rows("BUY"), DAY, True)
    confirmed, _ = updates(state, rows("BUY"), DAY, False)
    dropped, _ = updates(state, rows("WAIT"), DAY, False)
    assert "CONFIRMED" in confirmed[0] and "NOT confirmed" in dropped[0]


def test_old_candle_is_ignored():
    assert updates({}, rows("BUY", "2026-12-28"), DAY, True)[0] == []


def test_market_window():
    assert market_window(datetime(2026, 12, 29, 10, 0))
    assert not market_window(datetime(2026, 12, 29, 9, 0))
    assert not market_window(datetime(2027, 1, 2, 10, 0))  # Saturday
