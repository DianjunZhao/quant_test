from __future__ import annotations

import math

import pandas as pd

from quant_test.models import PerformanceSummary


TRADING_DAYS_PER_YEAR = 252


def cumulative_return(nav: pd.Series) -> float:
    if nav.empty:
        return 0.0
    return float(nav.iloc[-1] / nav.iloc[0] - 1.0)


def annual_returns(daily_returns: pd.Series) -> pd.Series:
    if daily_returns.empty:
        return pd.Series(dtype=float)
    annual = (1.0 + daily_returns).groupby(daily_returns.index.year).prod() - 1.0
    annual.index.name = "year"
    return annual


def max_drawdown(nav: pd.Series) -> float:
    if nav.empty:
        return 0.0
    running_max = nav.cummax()
    drawdown = nav / running_max - 1.0
    return float(drawdown.min())


def sharpe_ratio(daily_returns: pd.Series, risk_free_rate: float = 0.0) -> float:
    if daily_returns.empty:
        return 0.0
    excess = daily_returns - risk_free_rate / TRADING_DAYS_PER_YEAR
    volatility = excess.std(ddof=0)
    if math.isclose(volatility, 0.0):
        return 0.0
    return float(excess.mean() / volatility * math.sqrt(TRADING_DAYS_PER_YEAR))


def summarize_performance(nav: pd.Series, daily_returns: pd.Series) -> PerformanceSummary:
    return PerformanceSummary(
        cumulative_return=cumulative_return(nav),
        annual_returns=annual_returns(daily_returns),
        max_drawdown=max_drawdown(nav),
        sharpe_ratio=sharpe_ratio(daily_returns),
    )
