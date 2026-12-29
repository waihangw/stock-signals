"""Indicators, buy/sell rules and backtest. No network access in this module."""
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Rules:
    slow_len: int = 200
    fast_len: int = 50
    rsi_len: int = 14
    rsi_buy: float = 40
    rsi_sell: float = 70
    stop_pct: float = 8.0
    use_market_filter: bool = True
    commission: float = 0.001  # 0.1% per side
    slippage: float = 0.02     # USD per share per fill

    def __post_init__(self):
        if self.rsi_buy >= self.rsi_sell:
            raise ValueError("RSI buy level must be below the sell level")


CAPITAL = 10_000.0


def _wilder(values: pd.Series, length: int) -> pd.Series:
    """Wilder smoothing: seeded with a simple average, as TradingView does."""
    seeded = values.copy()
    seeded.iloc[: length - 1] = float("nan")
    if len(values) >= length:
        seeded.iloc[length - 1] = values.iloc[:length].mean()
    return seeded.ewm(alpha=1 / length, adjust=False).mean()


def rsi(close: pd.Series, length: int) -> pd.Series:
    delta = close.diff().iloc[1:]
    gain = _wilder(delta.clip(lower=0), length)
    loss = _wilder(-delta.clip(upper=0), length)
    out = 100 * gain / (gain + loss)
    out[(gain + loss) == 0] = 50.0  # price never moved
    return out.reindex(close.index)


def add_indicators(df: pd.DataFrame, spy: pd.DataFrame, r: Rules) -> pd.DataFrame:
    out = df.copy()
    c = out["close"]
    out["slow_ma"] = c.rolling(r.slow_len).mean()
    out["fast_ma"] = c.rolling(r.fast_len).mean()
    out["rsi"] = rsi(c, r.rsi_len)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    out["macd_hist"] = macd - macd.ewm(span=9, adjust=False).mean()
    out["vol_ratio"] = out["volume"] / out["volume"].rolling(20).mean()
    out["breakout"] = c > out["high"].rolling(20).max().shift(1)
    # Use the previous SPY day, matching the Pine Script version.
    healthy = (spy["close"] > spy["close"].rolling(200).mean()).shift(1, fill_value=False)
    out["market_ok"] = healthy.reindex(out.index, method="ffill").fillna(False).astype(bool)
    return out


def run(df: pd.DataFrame, spy: pd.DataFrame, start: str, r: Rules = Rules(),
        provisional: bool = False) -> dict:
    """provisional=True means the last candle is unfinished: it can raise a
    signal, but it is left out of the performance figures."""
    d = add_indicators(df, spy, r)
    d = d[(d.index >= pd.Timestamp(start)) & d["slow_ma"].notna()]
    if len(d) < 2:
        raise ValueError("Not enough history for this symbol and start date")
    return simulate(d, r, provisional)


def simulate(d: pd.DataFrame, r: Rules, provisional: bool = False) -> dict:
    """Signals are decided on a day's close and filled at the next day's open."""

    prev_rsi = d["rsi"].shift(1)
    prev_above = (d["close"] >= d["slow_ma"]).shift(1, fill_value=False)

    cash, shares, entry = CAPITAL, 0.0, 0.0
    pending = None  # "buy" or "sell", filled at the next open
    markers, trades, equity, invested = [], [], [], []
    last_event = None

    def close_position(day, price, reason):
        nonlocal cash, shares
        fill = price - r.slippage
        cash = shares * fill * (1 - r.commission)
        pnl = (fill * (1 - r.commission)) / (entry * (1 + r.commission)) - 1
        trades[-1].update(exit_date=day, exit=round(fill, 2), reason=reason, pnl_pct=round(pnl * 100, 2))
        shares = 0.0

    for i, (ts, row) in enumerate(d.iterrows()):
        day = ts.strftime("%Y-%m-%d")
        last_event = None

        if pending == "buy":
            entry = row["open"] + r.slippage
            shares = cash / (entry * (1 + r.commission))
            cash = 0.0
            trades.append({"entry_date": day, "entry": round(entry, 2)})
        elif pending == "sell":
            close_position(day, row["open"], trades[-1].pop("pending_reason"))
        pending = None

        if shares:
            stop = entry * (1 - r.stop_pct / 100)
            if row["low"] <= stop:
                # A gap below the stop fills at the open, not at the stop price.
                close_position(day, min(row["open"], stop), "Stop loss")
                markers.append({"time": day, "type": "SELL", "reason": "Stop loss"})
                last_event = ("SELL", "Stop loss")

        if shares:
            take_profit = prev_rsi.iat[i] <= r.rsi_sell < row["rsi"]
            trend_break = prev_above.iat[i] and row["close"] < row["slow_ma"]
            if take_profit or trend_break:
                reason = "RSI high" if take_profit else "Trend break"
                pending = "sell"
                trades[-1]["pending_reason"] = reason
                markers.append({"time": day, "type": "SELL", "reason": reason})
                last_event = ("SELL", reason)
        elif last_event is None:
            market_ok = row["market_ok"] or not r.use_market_filter
            if row["close"] > row["slow_ma"] and market_ok and prev_rsi.iat[i] <= r.rsi_buy < row["rsi"]:
                pending = "buy"
                markers.append({"time": day, "type": "BUY", "reason": "RSI recovery"})
                last_event = ("BUY", "RSI recovery")

        equity.append(cash + shares * row["close"])
        invested.append(shares > 0)

    for t in trades:
        t.pop("pending_reason", None)

    # Buy and hold pays the same entry costs as the strategy.
    hold_shares = CAPITAL / ((d["open"].iat[0] + r.slippage) * (1 + r.commission))
    done = len(d) - 1 if provisional else len(d)  # completed days only
    curve = pd.Series(equity[:done])
    hold = pd.Series(hold_shares * d["close"].to_numpy()[:done])
    cutoff = d.index[done - 1].strftime("%Y-%m-%d")
    closed = [t for t in trades if "exit" in t and t["exit_date"] <= cutoff]
    last = d.iloc[-1]

    def total_return(values):
        return round((float(values.iat[-1]) / CAPITAL - 1) * 100, 1)

    def drawdown(values):
        full = pd.concat([pd.Series([CAPITAL]), values], ignore_index=True)
        return round(float((full / full.cummax() - 1).min()) * 100, 1)

    return {
        "data": d,
        "markers": markers,
        "trades": trades,
        "latest": {
            "date": d.index[-1].strftime("%Y-%m-%d"),
            "close": round(float(last["close"]), 2),
            "signal": last_event[0] if last_event else ("HOLD" if shares else "WAIT"),
            "reason": last_event[1] if last_event else "",
            "trend": "Up" if last["close"] > last["slow_ma"] else "Down",
            "market": "Healthy" if last["market_ok"] else "Weak",
            "rsi": round(float(last["rsi"]), 1),
            "macd": "Rising" if last["macd_hist"] > 0 else "Falling",
            "vol_ratio": round(float(last["vol_ratio"]), 1),
            "breakout": bool(last["breakout"]),
        },
        "stats": {
            "strategy_return": total_return(curve),
            "hold_return": total_return(hold),
            "strategy_drawdown": drawdown(curve),
            "hold_drawdown": drawdown(hold),
            "time_in_market": round(100 * sum(invested[:done]) / done, 1),
            "trades": len(closed),
            "win_rate": round(100 * sum(t["pnl_pct"] > 0 for t in closed) / len(closed), 1) if closed else None,
        },
    }
