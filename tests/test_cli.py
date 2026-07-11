from __future__ import annotations

import json

import pandas as pd

from quant_test import cli
from quant_test.models import MarketData


def _sample_market_data() -> MarketData:
    dates = pd.bdate_range("2020-01-01", periods=50)
    prices = pd.DataFrame(
        {
            "000001": [10 + idx * 0.08 for idx in range(len(dates))],
            "000002": [8 + idx * 0.05 for idx in range(len(dates))],
            "000003": [12 + idx * 0.01 for idx in range(len(dates))],
        },
        index=dates,
    )
    pe = pd.DataFrame(
        {
            "000001": [8.0] * len(dates),
            "000002": [10.0] * len(dates),
            "000003": [25.0] * len(dates),
        },
        index=dates,
    )
    roe = pd.DataFrame(
        {
            "000001": [18.0] * len(dates),
            "000002": [16.0] * len(dates),
            "000003": [8.0] * len(dates),
        },
        index=dates,
    )
    benchmark = pd.Series([1 + idx * 0.01 for idx in range(len(dates))], index=dates, name="沪深300")
    return MarketData(
        prices=prices,
        pe=pe,
        roe=roe,
        benchmark_close=benchmark,
        benchmark_name="沪深300",
        universe=["000001", "000002", "000003"],
        notes=["synthetic test data"],
    )


def test_cli_run_generates_outputs(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        cli.AkshareDataProvider,
        "load_market_data",
        lambda self, pool, start, end, symbols_limit=None, max_workers=8: _sample_market_data(),
    )

    exit_code = cli.main(
        [
            "run",
            "--pool",
            "hs300",
            "--start",
            "2020-01-01",
            "--end",
            "2023-12-31",
            "--output-dir",
            str(tmp_path),
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "holdings.csv").exists()
    assert (tmp_path / "summary.json").exists()
    assert (tmp_path / "equity_curve.png").exists()

    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert "strategy" in summary
    assert "benchmark" in summary
    assert summary["benchmark"]["name"] == "沪深300"


def test_cli_run_generates_llm_report(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        cli.AkshareDataProvider,
        "load_market_data",
        lambda self, pool, start, end, symbols_limit=None, max_workers=8: _sample_market_data(),
    )
    monkeypatch.setattr(cli, "generate_report", lambda *args, **kwargs: "synthetic llm report")

    exit_code = cli.main(
        [
            "run",
            "--pool",
            "hs300",
            "--llm-report",
            "--api-base",
            "https://api.deepseek.com",
            "--output-dir",
            str(tmp_path),
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "report.md").read_text(encoding="utf-8") == "synthetic llm report"
