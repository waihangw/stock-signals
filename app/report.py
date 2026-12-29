"""Backtest the same rules on many stocks and separate time periods.

    python -m app.report              # prints the summary, writes report.csv
"""
import statistics

import pandas as pd

from . import data
from .signals import Rules, run

SYMBOLS = ("AAPL MSFT NVDA AMZN GOOGL META TSLA JPM BAC V MA JNJ UNH PFE KO PEP PG WMT "
           "COST HD MCD DIS NKE XOM CVX CAT BA INTC CSCO T").split()

PERIODS = [("2015-2018", "2015-01-01", "2018-12-31"),
           ("2019-2022", "2019-01-01", "2022-12-31"),
           ("2023-now", "2023-01-01", "2099-12-31")]


def backtest(prices: dict, spy: pd.DataFrame, rules: Rules = Rules()) -> pd.DataFrame:
    rows = []
    for name, start, end in PERIODS:
        for symbol, df in prices.items():
            try:
                res = run(df[:end], spy[:end], start, rules)
            except ValueError as e:
                print(f"Skipped {symbol} {name}: {e}")
                continue
            done = [t["pnl_pct"] for t in res["trades"] if "exit" in t]
            rows.append({"period": name, "symbol": symbol, **res["stats"],
                         "wins": sum(p > 0 for p in done), "trade_pnl_sum": sum(done)})
    return pd.DataFrame(rows)


def summarize(results: pd.DataFrame) -> list[dict]:
    out = []
    for name, g in results.groupby("period", sort=False):
        trades = int(g["trades"].sum())
        med = lambda col: round(statistics.median(g[col]), 1)
        out.append({
            "period": name,
            "stocks": len(g),
            "beat_hold": int((g["strategy_return"] > g["hold_return"]).sum()),
            "made_money": int((g["strategy_return"] > 0).sum()),
            "median_strategy": med("strategy_return"),
            "median_hold": med("hold_return"),
            "median_strategy_drop": med("strategy_drawdown"),
            "median_hold_drop": med("hold_drawdown"),
            "median_time_in_market": med("time_in_market"),
            "trades": trades,
            "win_rate": round(100 * g["wins"].sum() / trades, 1) if trades else None,
            "avg_trade": round(g["trade_pnl_sum"].sum() / trades, 2) if trades else None,
        })
    return out


def main() -> None:
    spy = data.get_prices("SPY")
    prices = {}
    for symbol in SYMBOLS:
        try:
            prices[symbol] = data.get_prices(symbol)
        except Exception as e:
            print(f"Could not load {symbol}: {e}")
    results = backtest(prices, spy)
    results.drop(columns=["wins", "trade_pnl_sum"]).to_csv("report.csv", index=False)
    if data.DEMO:
        print("DEMO DATA - prices are made up")
    for row in summarize(results):
        print("SUMMARY " + " ".join(f"{k}={v}" for k, v in row.items()))


if __name__ == "__main__":
    main()
