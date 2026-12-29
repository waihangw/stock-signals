from app.notify import build_message


def row(symbol, signal, date):
    return {"symbol": symbol, "signal": signal, "date": date, "close": 10.0, "rsi": 50.0, "reason": ""}


def test_only_todays_buy_and_sell_are_sent():
    rows = [row("AAA", "BUY", "2026-12-29"), row("BBB", "HOLD", "2026-12-29"), row("CCC", "SELL", "2026-12-28")]
    message = build_message(rows, [], "2026-12-29", summary=False)
    assert "AAA" in message and "BBB" not in message and "CCC" not in message


def test_nothing_new_sends_nothing():
    assert build_message([row("AAA", "WAIT", "2026-12-29")], [], "2026-12-29", summary=False) is None


def test_failures_are_reported():
    assert "ZZZ" in build_message([], ["ZZZ"], "2026-12-29", summary=False)
