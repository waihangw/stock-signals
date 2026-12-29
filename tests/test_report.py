from app.data import _demo
from app.report import backtest, summarize


def test_report_covers_each_period_without_later_data():
    spy = _demo("SPY")
    prices = {"AAA": _demo("AAA"), "BBB": _demo("BBB")}
    summary = summarize(backtest(prices, spy))
    assert [r["period"] for r in summary] == ["2015-2018", "2019-2022", "2023-now"]
    cut = {s: df[:"2018-12-31"] for s, df in prices.items()}
    early = backtest(cut, spy[:"2018-12-31"])
    assert summarize(early[early["period"] == "2015-2018"])[0] == summary[0]
