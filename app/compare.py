"""Compare a few fixed rules. Choose on 2015-2022, then check the winner on 2023+.

    python -m app.compare

The rules and the selection score were set before looking at results. Do not
tune them against the 2023+ figures, or that check stops meaning anything.
"""
import statistics

import pandas as pd

from . import data
from .report import SYMBOLS
from .signals import CAPITAL, Rules, run

CHOOSE = ("2015-01-01", "2022-12-31")
CHECK = ("2023-01-01", "2099-12-31")


def above_200(df):
    """Hold while the close is above its 200-day average."""
    return df["close"] > df["close"].rolling(200).mean()


def cross_50_200(df):
    """Hold while the 50-day average is above the 200-day average."""
    return df["close"].rolling(50).mean() > df["close"].rolling(200).mean()


def breakout_20_10(df):
    """Enter above the prior 20-day high, leave below the prior 10-day low."""
    high = df["high"].rolling(20).max().shift(1)
    low = df["low"].rolling(10).min().shift(1)
    state = pd.Series(float("nan"), index=df.index)
    state[df["close"] > high] = 1.0
    state[df["close"] < low] = 0.0
    return state.ffill().fillna(0.0).astype(bool)


def buy_and_hold(df):
    return pd.Series(True, index=df.index)


RULES = {"above_200": above_200, "cross_50_200": cross_50_200, "breakout_20_10": breakout_20_10}


def equity_curve(df, want: pd.Series, start: str, end: str, costs: Rules = Rules()):
    """Yesterday's close decides; the trade fills at today's open."""
    position = want.shift(1, fill_value=False).loc[start:end]
    d = df.loc[start:end]
    cash, shares, values = CAPITAL, 0.0, []
    for hold, open_, close in zip(position, d["open"], d["close"]):
        if hold and not shares:
            shares, cash = cash / ((open_ + costs.slippage) * (1 + costs.commission)), 0.0
        elif not hold and shares:
            cash, shares = shares * (open_ - costs.slippage) * (1 - costs.commission), 0.0
        values.append(cash + shares * close)
    return pd.Series(values, index=d.index)


def measure(curve: pd.Series) -> dict:
    full = pd.concat([pd.Series([CAPITAL]), curve], ignore_index=True)
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    growth = curve.iat[-1] / CAPITAL
    yearly = (growth ** (1 / years) - 1) * 100
    drop = float((full / full.cummax() - 1).min()) * 100
    return {"total": (growth - 1) * 100, "yearly": yearly, "drop": drop,
            "score": yearly / abs(drop) if drop else 0.0}


def evaluate(prices: dict, name: str, period, spy: pd.DataFrame) -> dict:
    """Median of each measure across all stocks."""
    results = []
    for df in prices.values():
        df = df.loc[:period[1]]
        if len(df.loc[period[0]:]) < 250 or len(df.loc[:period[0]]) < 200:
            continue  # not enough history for a fair comparison
        if name == "dip_current":
            res = run(df, spy.loc[:period[1]], period[0])["stats"]
            years = (df.index[-1] - df.loc[period[0]:].index[0]).days / 365.25
            yearly = ((1 + res["strategy_return"] / 100) ** (1 / years) - 1) * 100
            drop = res["strategy_drawdown"]
            results.append({"total": res["strategy_return"], "yearly": yearly, "drop": drop,
                            "score": yearly / abs(drop) if drop else 0.0})
        else:
            want = buy_and_hold(df) if name == "buy_and_hold" else RULES[name](df)
            results.append(measure(equity_curve(df, want, *period)))
    summary = {k: round(statistics.median(r[k] for r in results), 2) for k in results[0]}
    return {"rule": name, "stocks": len(results), **summary}


def show(stage: str, row: dict) -> None:
    print(stage + " " + " ".join(f"{k}={v}" for k, v in row.items()))


def main() -> None:
    spy = data.get_prices("SPY")
    prices = {s: data.get_prices(s) for s in SYMBOLS}
    chosen_on = [evaluate(prices, n, CHOOSE, spy) for n in (*RULES, "dip_current", "buy_and_hold")]
    for row in chosen_on:
        show("CHOOSE", row)
    winner = max((r for r in chosen_on if r["rule"] != "buy_and_hold"), key=lambda r: r["score"])["rule"]
    print("WINNER", winner)
    for name in (winner, "buy_and_hold"):
        show("CHECK", evaluate(prices, name, CHECK, spy))


if __name__ == "__main__":
    main()
