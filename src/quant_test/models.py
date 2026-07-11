from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


@dataclass(slots=True)
class StrategyConfig:
    pool: str
    start: pd.Timestamp
    end: pd.Timestamp
    top_n: int = 10
    roe_min: float = 15.0
    rebalance: str = "monthly"
    rebalance_days: int = 20


@dataclass(slots=True)
class MarketData:
    prices: pd.DataFrame
    pe: pd.DataFrame
    roe: pd.DataFrame
    benchmark_close: pd.Series
    benchmark_name: str
    universe: list[str]
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class BacktestResult:
    nav: pd.Series
    benchmark_nav: pd.Series
    daily_returns: pd.Series
    benchmark_returns: pd.Series
    weights: pd.DataFrame
    holdings: pd.DataFrame
    rebalance_dates: list[pd.Timestamp]


@dataclass(slots=True)
class PerformanceSummary:
    cumulative_return: float
    annual_returns: pd.Series
    max_drawdown: float
    sharpe_ratio: float


@dataclass(slots=True)
class LLMConfig:
    enabled: bool = False
    model: str = ""
    backend: str = "api"
    api_base: str = ""
    api_key_env: str = "DEEPSEEK_API_KEY"


@dataclass(slots=True)
class RunArtifacts:
    output_dir: Path
    plot_path: Path
    holdings_path: Path
    summary_path: Path
    report_path: Path | None = None
