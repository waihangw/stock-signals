"""Daily price data. Yahoo Finance via yfinance, or synthetic data when DEMO=1."""
import os
import time
import zlib
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

DEMO = os.getenv("DEMO") == "1"
CACHE_SECONDS = 240  # shorter than the 5-minute check interval
_cache: dict[str, tuple[float, pd.DataFrame]] = {}


def _demo(symbol: str) -> pd.DataFrame:
    rng = np.random.default_rng(zlib.crc32(symbol.encode()))
    idx = pd.bdate_range("2013-01-01", datetime.now().date())
    close = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.016, len(idx))))
    open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.004, len(idx)))
    return pd.DataFrame({
        "open": open_,
        "high": np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, len(idx))),
        "low": np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, len(idx))),
        "close": close,
        "volume": rng.integers(1_000_000, 9_000_000, len(idx)),
    }, index=idx)


def ny_now() -> datetime:
    return datetime.now(ZoneInfo("America/New_York"))


def is_provisional(date: str) -> bool:
    """True when this is today's candle and the US close is not final yet."""
    now = ny_now()
    return date == now.strftime("%Y-%m-%d") and (now.hour, now.minute) < (16, 15)


def _drop_unfinished_day(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) and is_provisional(df.index[-1].strftime("%Y-%m-%d")):
        return df.iloc[:-1]
    return df


def _yahoo(symbol: str, start: str = "2013-01-01") -> pd.DataFrame:
    import yfinance as yf

    raw = yf.Ticker(symbol).history(start=start, interval="1d", auto_adjust=True)
    if raw.empty:
        raise ValueError(f"No data for {symbol}")
    df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df.index = df.index.tz_localize(None).normalize()
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Sort, de-duplicate and drop rows that cannot be real candles."""
    df = df[~df.index.duplicated(keep="last")].sort_index().dropna()
    good = (df[["open", "high", "low", "close"]] > 0).all(axis=1) & (df["high"] >= df["low"])
    return df[good]


def is_stale(date: str) -> bool:
    """True if the newest candle is older than a long weekend."""
    return (ny_now().date() - pd.Timestamp(date).date()).days > 5


def get_prices(symbol: str, live: bool = False) -> pd.DataFrame:
    """With live=True, keep today's unfinished candle (last price so far)."""
    hit = _cache.get(symbol)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        df = hit[1]
    else:
        df = clean(_demo(symbol) if DEMO else _yahoo(symbol))
        _cache[symbol] = (time.time(), df)
    return df if live else _drop_unfinished_day(df)


def get_history(symbol: str, start: str) -> pd.DataFrame:
    """Longer history for research; completed days only, not cached."""
    return _drop_unfinished_day(clean(_yahoo(symbol, start)))
