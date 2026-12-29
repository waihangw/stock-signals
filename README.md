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

## Telegram alerts
1. In Telegram, message @BotFather, send /newbot and copy the token.
2. Send your new bot any message, then open
   https://api.telegram.org/bot<TOKEN>/getUpdates and copy the number at chat > id.
3. In the GitHub repo: Settings > Secrets and variables > Actions, add secrets
   TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Never commit the token.
4. Optional: add a variable WATCHLIST, e.g. AAPL,MSFT,TSLA
5. Actions tab > Daily alerts > Run workflow. You should get a summary.

After that it runs on weekdays and messages you only when there is a BUY or SELL.
GitHub may start scheduled runs late.
