"""What happened in the 20 trading days after each flag, against all days.

    python -m app.flagtest
"""
import pandas as pd

from . import data
from .caution import LABELS, WEAKNESS, flag_table
from .report import SYMBOLS

AHEAD = 20


def outcomes(df: pd.DataFrame, spy: pd.DataFrame, start: str) -> pd.DataFrame:
    """Flags on each day, with the result of buying at the next day's close."""
    flags = flag_table(df, spy)
    entry = df["close"].shift(-1)
    flags["ret"] = df["close"].shift(-1 - AHEAD) / entry - 1
    flags["worst"] = df["low"].rolling(AHEAD).min().shift(-1 - AHEAD) / entry - 1
    flags["high_caution"] = flags[list(WEAKNESS)].sum(axis=1) >= 3
    ready = pd.Series(range(len(df)), index=df.index) >= 252
    return flags[ready & flags["ret"].notna() & (flags.index >= start)]


def summarize(table: pd.DataFrame) -> list[dict]:
    groups = {"all_days": table}
    groups.update({name: table[table[name]] for name in (*LABELS, "high_caution")})
    return [{"flag": name, "cases": len(g),
             "median_20d": round(float(g["ret"].median()) * 100, 2),
             "fell": round(float((g["ret"] < 0).mean()) * 100, 1),
             "dipped_10": round(float((g["worst"] <= -0.10).mean()) * 100, 1)}
            for name, g in groups.items() if len(g)]


def main() -> None:
    spy = data.get_prices("SPY")
    prices = [data.get_prices(s) for s in SYMBOLS]
    for label, start, end in (("2014-2022", "2014-01-01", "2022-12-31"), ("2023-now", "2023-01-01", "2099-12-31")):
        table = pd.concat([outcomes(df, spy, start).loc[:end] for df in prices])
        for row in summarize(table):
            print(f"FLAG {label} " + " ".join(f"{k}={v}" for k, v in row.items()))


if __name__ == "__main__":
    main()
