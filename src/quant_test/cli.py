from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from quant_test.backtest import run_backtest
from quant_test.data import AkshareDataProvider, DataError
from quant_test.llm import LLMReportError, generate_report
from quant_test.metrics import summarize_performance
from quant_test.models import LLMConfig, StrategyConfig


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="quant-test", description="Basic factor-based quant backtest.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run the backtest.")
    run_parser.add_argument("--pool", choices=["hs300", "zz500"], default="hs300")
    run_parser.add_argument("--start", default="2020-01-01")
    run_parser.add_argument("--end", default="2023-12-31")
    run_parser.add_argument("--top-n", type=int, default=10)
    run_parser.add_argument("--roe-min", type=float, default=15.0)
    run_parser.add_argument(
        "--rebalance",
        choices=["monthly", "every_20_trading_days"],
        default="monthly",
    )
    run_parser.add_argument("--rebalance-days", type=int, default=20)
    run_parser.add_argument("--output-dir", default="outputs")
    run_parser.add_argument("--symbols-limit", type=int, default=None)
    run_parser.add_argument("--max-workers", type=int, default=8)
    run_parser.add_argument("--llm-report", action="store_true")
    run_parser.add_argument("--model", default="deepseek-chat")
    run_parser.add_argument("--backend", default="api")
    run_parser.add_argument("--api-base", default="")
    run_parser.add_argument("--api-key-env", default="DEEPSEEK_API_KEY")
    return parser


def run_command(args: argparse.Namespace) -> int:
    from quant_test.reporting import (
        ensure_output_paths,
        format_terminal_summary,
        save_equity_curve,
        save_holdings,
        save_summary,
    )

    provider = AkshareDataProvider()
    data = provider.load_market_data(
        pool=args.pool,
        start=args.start,
        end=args.end,
        symbols_limit=args.symbols_limit,
        max_workers=args.max_workers,
    )
    config = StrategyConfig(
        pool=args.pool,
        start=pd.Timestamp(args.start),
        end=pd.Timestamp(args.end),
        top_n=args.top_n,
        roe_min=args.roe_min,
        rebalance=args.rebalance,
        rebalance_days=args.rebalance_days,
    )
    result = run_backtest(data, config)
    summary = summarize_performance(result.nav, result.daily_returns)

    artifacts = ensure_output_paths(args.output_dir)
    save_holdings(result, artifacts.holdings_path)
    save_summary(summary, result.benchmark_nav, data.benchmark_name, data.notes, artifacts.summary_path)
    save_equity_curve(result, data.benchmark_name, artifacts.plot_path)
    print(format_terminal_summary(summary, result.benchmark_nav, data.benchmark_name))
    print(f"持仓明细已保存到: {artifacts.holdings_path}")
    print(f"净值图已保存到: {artifacts.plot_path}")
    print(f"汇总结果已保存到: {artifacts.summary_path}")

    llm_config = LLMConfig(
        enabled=args.llm_report,
        model=args.model,
        backend=args.backend,
        api_base=args.api_base,
        api_key_env=args.api_key_env,
    )
    if llm_config.enabled:
        report = generate_report(
            llm_config,
            summary,
            benchmark_cumulative_return=float(result.benchmark_nav.iloc[-1] / result.benchmark_nav.iloc[0] - 1.0),
            benchmark_name=data.benchmark_name,
            notes=data.notes,
        )
        Path(artifacts.report_path).write_text(report, encoding="utf-8")
        print(f"LLM 报告已保存到: {artifacts.report_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return run_command(args)
    except (DataError, LLMReportError, ValueError) as exc:
        print(f"运行失败: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
