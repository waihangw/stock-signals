"""FastAPI backend. Also serves the frontend from ../static."""
import logging
import re
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from . import caution, data, health, store
from .signals import Rules, run

app = FastAPI(title="Stock Signals")
log = logging.getLogger("stock-signals")
SYMBOL = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")


def analyse(symbol: str, start: str, rules: Rules) -> dict:
    symbol = symbol.strip().upper()
    if not SYMBOL.match(symbol):
        raise HTTPException(400, "Invalid symbol")
    try:
        prices = data.get_prices(symbol, live=True)
        provisional = len(prices) > 0 and data.is_provisional(prices.index[-1].strftime("%Y-%m-%d"))
        res = run(prices, data.get_prices("SPY", live=True), start, rules, provisional)
        res["latest"]["provisional"] = provisional
        res["latest"]["stale"] = data.is_stale(res["latest"]["date"])
        return res
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception:
        log.exception("Failed to analyse %s", symbol)
        raise HTTPException(502, "Could not load market data")


def rules_from(rsi_buy: float, rsi_sell: float, stop_pct: float, market_filter: bool) -> Rules:
    try:
        return Rules(rsi_buy=rsi_buy, rsi_sell=rsi_sell, stop_pct=stop_pct, use_market_filter=market_filter)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/health")
def market_health():
    try:
        return health.current()
    except Exception:
        log.exception("Failed to assess market health")
        raise HTTPException(502, "Could not load market data")


@app.get("/api/caution")
def caution_list(symbols: str):
    names = list(dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip()))[:30]
    rows = []
    try:
        spy = data.get_prices("SPY", live=True)
    except Exception:
        log.exception("Failed to load SPY")
        raise HTTPException(502, "Could not load market data")
    for name in names:
        if not SYMBOL.match(name):
            continue
        try:
            row = caution.assess(data.get_prices(name, live=True), spy)
            rows.append({"symbol": name, **row, "days_flagged": store.days_flagged(name)})
        except Exception:
            log.exception("Could not assess %s", name)
    order = ["High caution", "Caution", "Stretched", "No flags"]
    rows.sort(key=lambda r: (order.index(r["level"]), -len(r["flags"])))
    return {"rows": rows}


@app.get("/api/scan")
def scan(
    symbols: str,
    start: str = Query("2015-01-01", pattern=r"^20\d\d-\d\d-\d\d$"),
    rsi_buy: float = Query(40, ge=1, le=99),
    rsi_sell: float = Query(70, ge=1, le=99),
    stop_pct: float = Query(8, ge=0.5, le=50),
    market_filter: bool = True,
):
    rules = rules_from(rsi_buy, rsi_sell, stop_pct, market_filter)
    names = list(dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip()))[:30]
    rows = []
    for name in names:
        try:
            res = analyse(name, start, rules)
            rows.append({"symbol": name, **res["latest"], **res["stats"]})
        except HTTPException as e:
            rows.append({"symbol": name, "error": e.detail})
    return {"demo": data.DEMO, "rows": rows}


@app.get("/api/stock/{symbol}")
def stock(
    symbol: str,
    start: str = Query("2015-01-01", pattern=r"^20\d\d-\d\d-\d\d$"),
    rsi_buy: float = Query(40, ge=1, le=99),
    rsi_sell: float = Query(70, ge=1, le=99),
    stop_pct: float = Query(8, ge=0.5, le=50),
    market_filter: bool = True,
):
    res = analyse(symbol, start, rules_from(rsi_buy, rsi_sell, stop_pct, market_filter))
    d: pd.DataFrame = res.pop("data")
    times = d.index.strftime("%Y-%m-%d")

    def line(col):
        return [{"time": t, "value": round(float(v), 2)} for t, v in zip(times, d[col]) if pd.notna(v)]

    candles = [
        {"time": t, "open": round(float(o), 2), "high": round(float(h), 2),
         "low": round(float(l), 2), "close": round(float(c), 2)}
        for t, o, h, l, c in zip(times, d["open"], d["high"], d["low"], d["close"])
    ]
    return {**res, "candles": candles, "slow_ma": line("slow_ma"), "fast_ma": line("fast_ma"), "rsi": line("rsi")}


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True), name="static")
