"""Monthly market health for the S&P 500 (SPY). A risk gauge, not a forecast.

    python -m app.health
"""
import pandas as pd

from . import data


def assess(spy: pd.Series, cash: pd.Series, today: pd.Timestamp) -> dict:
    """Read both rules at the last finished month. spy and cash are daily closes."""
    prices = pd.DataFrame({"spy": spy, "cash": cash}).dropna()
    monthly = prices.groupby(prices.index.to_period("M")).tail(1)
    monthly = monthly[monthly.index.to_period("M") < today.to_period("M")]
    if len(monthly) < 13:
        raise ValueError("Need at least 13 finished months")
    last = monthly.iloc[-1]
    average = monthly["spy"].iloc[-10:].mean()
    year = last / monthly.iloc[-13] - 1
    trend = bool(last["spy"] > average)
    momentum = bool(year["spy"] > year["cash"])
    return {
        "as_of": monthly.index[-1].strftime("%Y-%m-%d"),
        "status": "Healthy" if trend and momentum else "Weak" if not (trend or momentum) else "Mixed",
        "trend_ok": trend,
        "vs_10m_average_pct": round(float(last["spy"] / average - 1) * 100, 1),
        "momentum_ok": momentum,
        "return_12m_pct": round(float(year["spy"]) * 100, 1),
        "cash_12m_pct": round(float(year["cash"]) * 100, 1),
    }


def current() -> dict:
    today = pd.Timestamp(data.ny_now().date())
    res = assess(data.get_prices("SPY")["close"], data.get_prices("SHY")["close"], today)
    return {**res, "demo": data.DEMO}


if __name__ == "__main__":
    print("HEALTH", current())
