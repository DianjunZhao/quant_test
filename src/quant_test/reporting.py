from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "quant_test_mpl"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from quant_test.metrics import cumulative_return
from quant_test.models import BacktestResult, PerformanceSummary, RunArtifacts


plt.rcParams["font.sans-serif"] = [
    "Arial Unicode MS",
    "PingFang SC",
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
]
plt.rcParams["axes.unicode_minus"] = False


def ensure_output_paths(output_dir: str | Path) -> RunArtifacts:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    return RunArtifacts(
        output_dir=path,
        plot_path=path / "equity_curve.png",
        holdings_path=path / "holdings.csv",
        summary_path=path / "summary.json",
        report_path=path / "report.md",
    )


def save_holdings(result: BacktestResult, path: str | Path) -> None:
    result.holdings.to_csv(path, index=False)


def save_summary(
    summary: PerformanceSummary,
    benchmark_nav: pd.Series,
    benchmark_name: str,
    notes: list[str],
    path: str | Path,
) -> None:
    payload = {
        "strategy": {
            "cumulative_return": summary.cumulative_return,
            "max_drawdown": summary.max_drawdown,
            "sharpe_ratio": summary.sharpe_ratio,
            "annual_returns": {str(year): float(value) for year, value in summary.annual_returns.items()},
        },
        "benchmark": {
            "name": benchmark_name,
            "cumulative_return": cumulative_return(benchmark_nav),
        },
        "notes": notes,
    }
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def save_equity_curve(
    result: BacktestResult,
    benchmark_name: str,
    path: str | Path,
) -> None:
    figure, axis = plt.subplots(figsize=(12, 6))
    axis.plot(result.nav.index, result.nav.values, label="策略净值", linewidth=2)
    axis.plot(result.benchmark_nav.index, result.benchmark_nav.values, label=f"{benchmark_name}净值", linewidth=2)
    axis.set_title("策略净值与基准净值对比")
    axis.set_xlabel("日期")
    axis.set_ylabel("净值")
    axis.legend()
    axis.grid(alpha=0.3)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


def format_terminal_summary(
    summary: PerformanceSummary,
    benchmark_nav: pd.Series,
    benchmark_name: str,
) -> str:
    annual_lines = "\n".join(
        f"  {int(year)}: {value:.2%}" for year, value in summary.annual_returns.items()
    ) or "  无年度收益率数据"
    return (
        f"策略累计收益率: {summary.cumulative_return:.2%}\n"
        f"{benchmark_name}累计收益率: {cumulative_return(benchmark_nav):.2%}\n"
        f"最大回撤: {summary.max_drawdown:.2%}\n"
        f"夏普比率: {summary.sharpe_ratio:.4f}\n"
        f"年度收益率:\n{annual_lines}"
    )
