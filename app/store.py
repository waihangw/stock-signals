"""Small SQLite store with automatic clean-up. Price history is not kept:
it is downloaded again when needed."""
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

KEEP_DAYS = {"intraday": 7, "daily": 90}  # calendar days; 7 covers 5 trading days


def _connect() -> sqlite3.Connection:
    path = Path(os.getenv("DB_PATH", "data/stocks.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS readings (
        kind TEXT, symbol TEXT, taken TEXT, day TEXT, close REAL, level TEXT, flags TEXT,
        PRIMARY KEY (kind, symbol, taken))""")
    return db


def save(rows: list[dict], now: datetime) -> None:
    """Keep every reading as 'intraday' and the latest one per day as 'daily'."""
    with closing(_connect()) as db, db:
        for r in rows:
            values = (r["symbol"], r["date"], r["close"], r["level"], "; ".join(r["flags"]))
            for kind, taken in (("intraday", now.strftime("%Y-%m-%d %H:%M")), ("daily", r["date"])):
                db.execute("INSERT OR REPLACE INTO readings (kind, taken, symbol, day, close, level, flags) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?)", (kind, taken, *values))
        for kind, days in KEEP_DAYS.items():
            cutoff = (now - timedelta(days=days)).strftime("%Y-%m-%d")
            db.execute("DELETE FROM readings WHERE kind = ? AND day < ?", (kind, cutoff))


def days_flagged(symbol: str) -> int:
    """Stored trading days in a row, newest first, with a weakness flag."""
    with closing(_connect()) as db:
        levels = db.execute("SELECT level FROM readings WHERE kind = 'daily' AND symbol = ? "
                            "ORDER BY day DESC", (symbol,)).fetchall()
    count = 0
    for (name,) in levels:
        if name not in ("Caution", "High caution"):
            break
        count += 1
    return count
