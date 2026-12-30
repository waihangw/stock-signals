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
- Daily strategy. Intraday, the last price stands in for today's close, so signals are provisional.
- The backtest covers confirmed daily signals only, not acting on provisional ones.
- yfinance is an unofficial Yahoo data source: fine for personal use, can break.
- No login. Keep it on your own machine unless you add one.
- Backtests are not a promise of future results. Not financial advice.

## Phone alerts (ntfy)
1. Install the ntfy app (Android or iOS).
2. Make up a long random topic name and subscribe to it in the app.
   Anyone who knows the name can read your alerts, so never commit it.
3. In the GitHub repo: Settings > Secrets and variables > Actions, add the secret NTFY_TOPIC.
4. Optional: add a variable WATCHLIST, e.g. AAPL,MSFT,TSLA
5. Actions tab > Daily alerts > Run workflow. You should get a summary.

After that it runs on weekdays and messages you only when there is a BUY or SELL.
GitHub may start scheduled runs late.

## Always-on server (checks every 5 minutes)
1. Create a Google Cloud e2-micro VM (us-west1, us-central1 or us-east1), Debian,
   30 GB standard disk. Set a budget alert. Check current free-tier terms.
2. SSH in (the Cloud Console has an SSH button), then:

       sudo apt update && sudo apt install -y git
       curl -fsSL https://get.docker.com | sudo sh
       git clone https://github.com/waihangw/stock-signals   # private repo: use a token or deploy key
       cd stock-signals
       cp .env.example .env && nano .env      # add your NTFY_TOPIC
       sudo docker compose up -d --build

3. You should get "worker started" notification. Logs: sudo docker compose logs -f worker
4. Dashboard, from your computer (needs the gcloud CLI):
   gcloud compute ssh VM_NAME -- -L 8000:localhost:8000
   then open http://localhost:8000
5. Once this works, disable the "Daily alerts" workflow in the Actions tab to avoid duplicates.

Update later: git pull && sudo docker compose up -d --build

## Backtest report
    python -m app.report
30 stocks over three periods. Also in the Actions tab under "Backtest report" (download report.csv).
The stocks are well-known names picked today, which flatters past results.

Compare alternative rules: python -m app.compare
Published monthly ETF rules: python -m app.rotation

The dashboard shows a monthly market health panel (app/health.py).

## Caution list
Warning flags per stock. With the worker running, 5-minute readings are kept 7 calendar days and daily summaries 90 days (app/store.py).
Test the flags: python -m app.flagtest
