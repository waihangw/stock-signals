"""Send today's BUY and SELL signals to Telegram.

    python -m app.notify             # send only new signals from today's US close
    python -m app.notify --summary   # send the status of every stock (setup test)
    python -m app.notify --dry-run   # print instead of sending
"""
import argparse
import json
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
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": text[:4000]}).encode(),
        headers={"Content-Type": "application/json"},
    )
    # Never print the URL: it contains the bot token.
    try:
        urllib.request.urlopen(request, timeout=20)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telegram rejected the message (HTTP {e.code})") from None
    except urllib.error.URLError:
        raise RuntimeError("Could not reach Telegram") from None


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
