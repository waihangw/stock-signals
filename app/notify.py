"""Send today's BUY and SELL signals to your phone through ntfy.

    python -m app.notify             # send only new signals from today's US close
    python -m app.notify --summary   # send the status of every stock (setup test)
    python -m app.notify --dry-run   # print instead of sending
"""
import argparse
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from . import data
from .signals import run

DEFAULT_WATCHLIST = "AAPL,MSFT,NVDA,AMZN,GOOGL,SPY,QQQ"


def collect(symbols: list[str]) -> tuple[list[dict], list[str]]:
    spy = data.get_prices("SPY")
    rows, failed = [], []
    for symbol in symbols:
        try:
            latest = run(data.get_prices(symbol), spy, "2015-01-01")["latest"]
            rows.append({"symbol": symbol, **latest})
        except Exception as e:
            print(f"{symbol}: {e}", file=sys.stderr)
            failed.append(symbol)
    return rows, failed


def build_message(rows: list[dict], failed: list[str], today: str, summary: bool) -> str | None:
    """Return the text to send, or None when there is nothing new."""
    if not summary:
        # The date check stops a holiday from repeating the previous day's alert.
        rows = [r for r in rows if r["signal"] in ("BUY", "SELL") and r["date"] == today]
    lines = [
        f"{r['signal']} {r['symbol']} at {r['close']} (RSI {r['rsi']}, {r['date']})"
        + (f" - {r['reason']}" if r["reason"] else "")
        for r in rows
    ]
    if failed:
        lines.append("Could not load: " + ", ".join(failed))
    if data.DEMO and lines:
        lines.insert(0, "DEMO DATA - prices are made up")
    return "\n".join(lines) if lines else None


def send(text: str) -> None:
    topic = os.getenv("NTFY_TOPIC")
    if not topic:
        raise RuntimeError("Set NTFY_TOPIC")
    server = os.getenv("NTFY_SERVER") or "https://ntfy.sh"
    request = urllib.request.Request(
        f"{server.rstrip('/')}/{topic}",
        data=text[:3500].encode(),  # ntfy limits message size
        headers={"Title": "Stock signals"},
        method="POST",
    )
    # Never print the URL: anyone who knows the topic can read the alerts.
    try:
        urllib.request.urlopen(request, timeout=20)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"ntfy rejected the message (HTTP {e.code})") from None
    except urllib.error.URLError:
        raise RuntimeError("Could not reach ntfy") from None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    watchlist = os.getenv("WATCHLIST") or DEFAULT_WATCHLIST
    symbols = [s.strip().upper() for s in watchlist.split(",") if s.strip()]
    rows, failed = collect(symbols)
    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    message = build_message(rows, failed, today, args.summary)

    if message is None:
        print("No new signals")
    elif args.dry_run:
        print(message)
    else:
        try:
            send(message)
        except RuntimeError as e:
            sys.exit(str(e))
        print("Sent")
    if failed:
        sys.exit(1)  # marks the run as failed so GitHub notifies you


if __name__ == "__main__":
    main()
