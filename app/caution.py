"""Warning flags per stock. Thresholds were fixed before testing (see flagtest.py)."""
import pandas as pd

from .signals import rsi

WEAKNESS = {
    "below_200d": "Below 200-day average",
    "below_50d": "Below 50-day average",
    "off_high": "15%+ below 1-year high",
    "heavy_selling": "Down 2%+ on heavy volume",
    "lagging_spy": "10+ points behind SPY over 3 months",
}
STRETCHED = {"overheated": "RSI above 70"}
LABELS = {**WEAKNESS, **STRETCHED}


def flag_table(df: pd.DataFrame, spy: pd.DataFrame) -> pd.DataFrame:
    """One True/False column per flag, using only data up to each day."""
    c = df["close"]
    spy_close = spy["close"].reindex(df.index, method="ffill")
    return pd.DataFrame({
        "below_200d": c < c.rolling(200).mean(),
        "below_50d": c < c.rolling(50).mean(),
        "off_high": c <= df["high"].rolling(252).max() * 0.85,
        "heavy_selling": (c.pct_change() <= -0.02) & (df["volume"] > 1.5 * df["volume"].rolling(20).mean().shift(1)),
        "lagging_spy": (c.pct_change(63) - spy_close.pct_change(63)) <= -0.10,
        "overheated": rsi(c, 14) > 70,
    })


def level(active: list[str]) -> str:
    weak = sum(f in WEAKNESS for f in active)
    if weak >= 3:
        return "High caution"
    if weak:
        return "Caution"
    return "Stretched" if "overheated" in active else "No flags"


def assess(df: pd.DataFrame, spy: pd.DataFrame) -> dict:
    if len(df) < 253:
        raise ValueError("Need at least a year of history")
    last = flag_table(df, spy).iloc[-1]
    active = [name for name in LABELS if last[name]]
    return {
        "date": df.index[-1].strftime("%Y-%m-%d"),
        "close": round(float(df["close"].iat[-1]), 2),
        "level": level(active),
        "flags": [LABELS[f] for f in active],
    }
