import pandas as pd

from quant_test.backtest import run_backtest
from quant_test.models import MarketData, StrategyConfig


def test_run_backtest_generates_nav_and_holdings() -> None:
    dates = pd.bdate_range("2020-01-01", periods=40)
    prices = pd.DataFrame(
        {
            "000001": [10 + idx * 0.10 for idx in range(len(dates))],
            "000002": [8 + idx * 0.08 for idx in range(len(dates))],
            "000003": [12 + idx * 0.02 for idx in range(len(dates))],
        },
        index=dates,
    )
    pe = pd.DataFrame(
        {
            "000001": [8.0] * len(dates),
            "000002": [10.0] * len(dates),
            "000003": [30.0] * len(dates),
        },
        index=dates,
    )
    roe = pd.DataFrame(
        {
            "000001": [20.0] * len(dates),
            "000002": [18.0] * len(dates),
            "000003": [5.0] * len(dates),
        },
        index=dates,
    )
    benchmark = pd.Series([1 + idx * 0.01 for idx in range(len(dates))], index=dates, name="沪深300")
    data = MarketData(
        prices=prices,
        pe=pe,
        roe=roe,
        benchmark_close=benchmark,
        benchmark_name="沪深300",
        universe=["000001", "000002", "000003"],
    )
    config = StrategyConfig(
        pool="hs300",
        start=dates[0],
        end=dates[-1],
        top_n=2,
        roe_min=15.0,
        rebalance="monthly",
        rebalance_days=20,
    )

    result = run_backtest(data, config)

    assert not result.nav.empty
    assert result.nav.iloc[-1] > 1.0
    assert not result.holdings.empty


def test_run_backtest_handles_missing_prices_without_crashing() -> None:
    dates = pd.bdate_range("2020-01-01", periods=25)
    prices = pd.DataFrame(
        {
            "000001": [10.0, 10.2, 10.3, None, 10.5] * 5,
            "000002": [8.0, 8.1, None, 8.3, 8.4] * 5,
        },
        index=dates,
    ).ffill()
    pe = pd.DataFrame({"000001": [8.0] * len(dates), "000002": [9.0] * len(dates)}, index=dates)
    roe = pd.DataFrame({"000001": [18.0] * len(dates), "000002": [20.0] * len(dates)}, index=dates)
    benchmark = pd.Series([1 + idx * 0.01 for idx in range(len(dates))], index=dates, name="沪深300")
    data = MarketData(
        prices=prices,
        pe=pe,
        roe=roe,
        benchmark_close=benchmark,
        benchmark_name="沪深300",
        universe=["000001", "000002"],
    )
    config = StrategyConfig(
        pool="hs300",
        start=dates[0],
        end=dates[-1],
        top_n=2,
        roe_min=15.0,
        rebalance="every_20_trading_days",
        rebalance_days=20,
    )

    result = run_backtest(data, config)

    assert result.daily_returns.notna().all()
    assert result.nav.notna().all()
