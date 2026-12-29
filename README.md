# Stock Signals

FastAPI backend + browser dashboard for daily US stock buy/sell signals.

## Run
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload

Open http://localhost:8000

No internet data? Run with DEMO=1 (made-up prices).
PowerShell: $env:DEMO="1"

## Test
    pip install pytest
    python -m pytest

## Layout
    app/signals.py     rules and backtest (change your strategy here)
    app/data.py        price data (swap providers here)
    app/main.py        API: /api/scan, /api/stock/{symbol}
    static/index.html  dashboard

## Limits
- Daily candles only; today's candle is ignored until the US close.
- yfinance is an unofficial Yahoo data source: fine for personal use, can break.
- No login. Keep it on your own machine unless you add one.
- Backtests are not a promise of future results. Not financial advice.
