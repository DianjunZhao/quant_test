import pandas as pd

from quant_test.strategy import get_rebalance_dates, select_stocks


def test_select_stocks_filters_by_roe_and_low_pe() -> None:
    pe_row = pd.Series({"000001": 8.0, "000002": 12.0, "000003": 5.0, "000004": -3.0})
    roe_row = pd.Series({"000001": 18.0, "000002": 16.0, "000003": 10.0, "000004": 30.0})

    selected = select_stocks(pe_row, roe_row, top_n=2, roe_min=15.0)

    assert list(selected.index) == ["000001", "000002"]
    assert selected["weight"].sum() == 1.0


def test_get_rebalance_dates_supports_monthly_and_every_20_days() -> None:
    dates = pd.bdate_range("2020-01-01", periods=45)

    monthly = get_rebalance_dates(dates, "monthly")
    every_20 = get_rebalance_dates(dates, "every_20_trading_days", rebalance_days=20)

    assert len(monthly) >= 2
    assert every_20[0] == dates[0]
    assert every_20[-1] == dates[-1]
