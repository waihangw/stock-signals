"""Test published monthly allocation rules on ETFs.

    python -m app.rotation

Parameters follow the common published versions and are not tuned here.
Decided on the month's last close, traded at the next day's close.
"""
import pandas as pd

from . import data

SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU"]
FIVE = ["SPY", "EFA", "IEF", "DBC", "VNQ"]
TICKERS = sorted({*SECTORS, *FIVE, "AGG", "SHY"})
CASH = "SHY"  # short-term US Treasuries stand in for cash
COST = 0.001  # on every dollar bought or sold
PERIODS = [("2007-2012", "2007-01-01", "2012-12-31"), ("2013-2019", "2013-01-01", "2019-12-31"),
           ("2020-now", "2020-01-01", "2099-12-31"), ("ALL", "2007-01-01", "2099-12-31")]


def _above_10m(m):
    return m > m.rolling(10).mean()


def trend_10m(m):
    """Faber: hold SPY above its 10-month average, else cash."""
    return {"SPY": 1.0} if _above_10m(m["SPY"]).iat[-1] else {CASH: 1.0}


def momentum_12m(m):
    """Time-series momentum: hold SPY if it beat cash over 12 months."""
    year = m.iloc[-1] / m.iloc[-13] - 1
    return {"SPY": 1.0} if year["SPY"] > year[CASH] else {CASH: 1.0}


def dual_momentum(m):
    """Antonacci-style: the stronger of US/foreign stocks, or bonds in a weak market."""
    year = m.iloc[-1] / m.iloc[-13] - 1
    if year["SPY"] <= year[CASH]:
        return {"AGG": 1.0}
    return {"SPY": 1.0} if year["SPY"] >= year["EFA"] else {"EFA": 1.0}


def sector_top3(m):
    """Relative strength: the three strongest sectors over 12 months."""
    year = (m.iloc[-1] / m.iloc[-13] - 1)[SECTORS]
    return {s: 1 / 3 for s in year.nlargest(3).index}


def five_asset_trend(m):
    """Faber five assets: 20% each, moved to cash when below its 10-month average."""
    above = _above_10m(m[FIVE]).iloc[-1]
    weights = {CASH: 0.0}
    for name in FIVE:
        key = name if above[name] else CASH
        weights[key] = weights.get(key, 0.0) + 0.2
    return weights


def spy_hold(m):
    return {"SPY": 1.0}


def sixty_forty(m):
    return {"SPY": 0.6, "AGG": 0.4}


RULES = [trend_10m, momentum_12m, dual_momentum, sector_top3, five_asset_trend, sixty_forty, spy_hold]


def month_ends(prices: pd.DataFrame) -> pd.DatetimeIndex:
    """Last trading day of each finished month."""
    days = prices.index.to_series().groupby(prices.index.to_period("M")).max()
    return pd.DatetimeIndex(days.iloc[:-1])  # the newest month may be unfinished


def backtest(prices: pd.DataFrame, rule, start: str, end: str, cost: float = COST) -> pd.Series:
    prices = prices.loc[:end]
    monthly = prices.loc[month_ends(prices)]
    orders = {}  # execution day -> target weights
    for i in range(12, len(monthly)):
        nxt = prices.index[prices.index.get_loc(monthly.index[i]) + 1]
        orders[nxt] = rule(monthly.iloc[: i + 1])
    days = prices.loc[start:end].index
    earlier = [d for d in orders if d < days[0]]
    if earlier:  # start the period already holding what the rule said
        orders[days[0]] = orders[max(earlier)]
    returns = prices.pct_change().fillna(0.0)
    held, cash, values = pd.Series(0.0, index=prices.columns), 10_000.0, []
    for day in days:
        held *= 1 + returns.loc[day]
        if day in orders:
            total = held.sum() + cash
            target = pd.Series(orders[day], dtype=float).reindex(prices.columns, fill_value=0.0)
            total -= (target * total - held).abs().sum() * cost
            held, cash = target * total, 0.0
        values.append(held.sum() + cash)
    return pd.Series(values, index=days)


def measure(curve: pd.Series) -> dict:
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    full = pd.concat([pd.Series([10_000.0]), curve], ignore_index=True)
    yearly = ((curve.iat[-1] / 10_000) ** (1 / years) - 1) * 100
    drop = float((full / full.cummax() - 1).min()) * 100
    return {"yearly": round(yearly, 1), "drop": round(drop, 1),
            "score": round(yearly / abs(drop), 2) if drop else 0.0}


def load() -> pd.DataFrame:
    closes = {t: data.get_history(t, "2003-01-01")["close"] for t in TICKERS}
    return pd.DataFrame(closes).dropna()  # begins when every ETF exists


def main() -> None:
    prices = load()
    print("ROT data", prices.index[0].date(), "to", prices.index[-1].date())
    for name, start, end in PERIODS:
        for rule in RULES:
            row = measure(backtest(prices, rule, start, end))
            print(f"ROT {name} {rule.__name__} " + " ".join(f"{k}={v}" for k, v in row.items()))
    monthly = prices.loc[month_ends(prices)]
    for rule in RULES[:5]:
        held = {k: round(v, 2) for k, v in rule(monthly).items() if v}
        print(f"ROT holding-since-{monthly.index[-1].date()} {rule.__name__} {held}")


if __name__ == "__main__":
    main()
