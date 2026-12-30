"""Check every 5 minutes during US market hours and alert on changes.

    python -m app.worker

A signal seen during the day is "provisional": it can vanish before the close.
Each kind of message is sent at most once per stock per day.
"""
import copy
import json
import logging
import os
import time
from pathlib import Path

from . import caution, data, store
from .notify import DEFAULT_WATCHLIST, send
from .signals import run

INTERVAL = 300
STATE_FILE = Path(os.getenv("STATE_FILE", "state.json"))
log = logging.getLogger("worker")


def market_window(now) -> bool:
    """Weekdays 09:30-17:00 New York: the session plus time to confirm the close."""
    return now.weekday() < 5 and (9, 30) <= (now.hour, now.minute) < (17, 0)


def updates(state: dict, rows: list[dict], today: str, provisional: bool) -> tuple[list[str], dict]:
    """Return the messages to send and the new state. Does not change `state`."""
    state = copy.deepcopy(state)
    messages = []
    for r in rows:
        if r["date"] != today:  # holiday, or no candle yet today
            continue
        symbol = r["symbol"]
        entry = state.get(symbol)
        if not entry or entry["date"] != today:
            entry = state[symbol] = {"date": today, "sent": []}
        sent = entry["sent"]
        signal = r["signal"] if r["signal"] in ("BUY", "SELL") else None

        def add(key, text):
            if key not in sent:
                sent.append(key)
                messages.append(f"{text} - {symbol} at {r['close']} (RSI {r['rsi']})")

        if signal:
            stage, label = ("early", "provisional") if provisional else ("confirmed", "CONFIRMED at close")
            add(f"{signal}:{stage}", f"{signal} {label}: {r['reason']}")
        for other in ("BUY", "SELL"):
            if other != signal and f"{other}:early" in sent:
                if provisional:
                    add(f"{other}:cancelled", f"{other} signal gone for now")
                else:
                    add(f"{other}:dropped", f"{other} NOT confirmed at close")
    return messages, state


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def check(symbols: list[str]) -> None:
    spy = data.get_prices("SPY", live=True)
    rows, readings, failed = [], [], []
    for symbol in symbols:
        try:
            prices = data.get_prices(symbol, live=True)
            latest = run(prices, spy, "2015-01-01")["latest"]
            rows.append({"symbol": symbol, **latest})
            readings.append({"symbol": symbol, **caution.assess(prices, spy)})
        except Exception:
            log.exception("Could not check %s", symbol)
            failed.append(symbol)
    today = data.ny_now().strftime("%Y-%m-%d")
    store.save([r for r in readings if r["date"] == today], data.ny_now())
    messages, state = updates(load_state(), rows, today, data.is_provisional(today))
    if messages and os.getenv("NTFY_TOPIC"):
        send("\n".join(messages))
    # Saved only after a successful send, so a failed alert is retried.
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state))
    log.info("Checked %d stocks, sent %d alerts", len(rows), len(messages))
    if failed:
        raise RuntimeError("Could not load: " + ", ".join(failed))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    watchlist = os.getenv("WATCHLIST") or DEFAULT_WATCHLIST
    symbols = [s.strip().upper() for s in watchlist.split(",") if s.strip()]
    if os.getenv("NTFY_TOPIC"):
        send("Stock signals worker started: " + ", ".join(symbols))
    else:
        log.info("NTFY_TOPIC not set: recording only, no notifications")
    failures = 0
    while True:
        if market_window(data.ny_now()):
            try:
                check(symbols)
                failures = 0
            except Exception as e:
                failures += 1
                log.error("Check failed: %s", e)
                if failures == 3 and os.getenv("NTFY_TOPIC"):  # warn once, not every 5 minutes
                    try:
                        send(f"Warning: 3 checks in a row failed. {e}")
                    except RuntimeError:
                        log.error("Could not send the warning")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
