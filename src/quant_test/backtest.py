from __future__ import annotations

import pandas as pd

from quant_test.models import BacktestResult, MarketData, StrategyConfig
from quant_test.strategy import get_rebalance_dates, select_stocks


def run_backtest(data: MarketData, config: StrategyConfig) -> BacktestResult:
    trade_dates = data.prices.index.intersection(data.benchmark_close.index)
    prices = data.prices.reindex(trade_dates).ffill()
    pe = data.pe.reindex(trade_dates).ffill(limit=5)
    roe = data.roe.reindex(trade_dates).ffill()
    benchmark_close = data.benchmark_close.reindex(trade_dates).ffill()

    stock_returns = prices.pct_change().fillna(0.0)
    benchmark_returns = benchmark_close.pct_change().fillna(0.0)
    rebalance_dates = get_rebalance_dates(trade_dates, config.rebalance, config.rebalance_days)

    weights = pd.DataFrame(0.0, index=trade_dates, columns=prices.columns)
    holdings_rows: list[dict[str, object]] = []

    for idx, rebalance_date in enumerate(rebalance_dates):
        selection = select_stocks(
            pe.loc[rebalance_date],
            roe.loc[rebalance_date],
            top_n=config.top_n,
            roe_min=config.roe_min,
        )
        if selection.empty:
            continue

        location = trade_dates.get_loc(rebalance_date)
        if location >= len(trade_dates) - 1:
            continue

        effective_start = trade_dates[location + 1]
        effective_end = rebalance_dates[idx + 1] if idx + 1 < len(rebalance_dates) else trade_dates[-1]
        weights.loc[effective_start:effective_end, selection.index] = selection["weight"].to_numpy()

        for symbol, row in selection.iterrows():
            holdings_rows.append(
                {
                    "rebalance_date": rebalance_date,
                    "effective_date": effective_start,
                    "symbol": symbol,
                    "weight": row["weight"],
                    "pe": row["pe"],
                    "roe": row["roe"],
                }
            )

    daily_returns = (weights * stock_returns).sum(axis=1)
    nav = (1.0 + daily_returns).cumprod()
    benchmark_nav = (1.0 + benchmark_returns).cumprod()
    holdings = pd.DataFrame(holdings_rows)

    return BacktestResult(
        nav=nav.rename("strategy_nav"),
        benchmark_nav=benchmark_nav.rename("benchmark_nav"),
        daily_returns=daily_returns.rename("strategy_return"),
        benchmark_returns=benchmark_returns.rename("benchmark_return"),
        weights=weights,
        holdings=holdings,
        rebalance_dates=rebalance_dates,
    )
