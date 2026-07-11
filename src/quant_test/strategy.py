from __future__ import annotations

import pandas as pd


def get_rebalance_dates(
    trade_dates: pd.DatetimeIndex,
    rebalance: str,
    rebalance_days: int = 20,
) -> list[pd.Timestamp]:
    if trade_dates.empty:
        return []

    if rebalance == "monthly":
        grouped = pd.Series(trade_dates, index=trade_dates).groupby(trade_dates.to_period("M")).last()
        return [pd.Timestamp(value) for value in grouped.tolist()]

    if rebalance == "every_20_trading_days":
        dates = list(trade_dates[::rebalance_days])
        if dates[-1] != trade_dates[-1]:
            dates.append(trade_dates[-1])
        return [pd.Timestamp(value) for value in dates]

    raise ValueError(f"Unsupported rebalance mode: {rebalance}")


def select_stocks(
    pe_row: pd.Series,
    roe_row: pd.Series,
    top_n: int,
    roe_min: float,
) -> pd.DataFrame:
    frame = pd.DataFrame({"pe": pe_row, "roe": roe_row}).dropna()
    if frame.empty:
        return pd.DataFrame(columns=["pe", "roe", "weight"])

    selected = frame.loc[(frame["roe"] > roe_min) & (frame["pe"] > 0)].copy()
    if selected.empty:
        return pd.DataFrame(columns=["pe", "roe", "weight"])

    selected = selected.sort_values(by=["pe", "roe"], ascending=[True, False]).head(top_n)
    selected["weight"] = 1.0 / len(selected)
    selected.index.name = "symbol"
    return selected
