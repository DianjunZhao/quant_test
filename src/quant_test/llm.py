from __future__ import annotations

import json
import os
from urllib import error, request

from quant_test.models import LLMConfig, PerformanceSummary


class LLMReportError(RuntimeError):
    """Raised when the optional LLM report cannot be generated."""


def generate_report(
    config: LLMConfig,
    summary: PerformanceSummary,
    benchmark_cumulative_return: float,
    benchmark_name: str,
    notes: list[str],
) -> str:
    if not config.enabled:
        return ""
    if config.backend != "api":
        raise LLMReportError(f"Unsupported backend: {config.backend}")
    api_key = os.getenv(config.api_key_env)
    if not api_key:
        raise LLMReportError(f"Missing API key in environment variable {config.api_key_env}")
    if not config.api_base:
        raise LLMReportError("api_base is required when --llm-report is enabled")

    payload = {
        "model": config.model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a quant research assistant. Summarize the backtest result. "
                    "Do not invent or alter any quantitative result."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Strategy cumulative return: {summary.cumulative_return:.4%}\n"
                    f"Benchmark ({benchmark_name}) cumulative return: {benchmark_cumulative_return:.4%}\n"
                    f"Max drawdown: {summary.max_drawdown:.4%}\n"
                    f"Sharpe ratio: {summary.sharpe_ratio:.4f}\n"
                    f"Annual returns:\n{summary.annual_returns.to_string()}\n"
                    f"Notes:\n- " + "\n- ".join(notes)
                ),
            },
        ],
        "temperature": 0.2,
    }
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url=config.api_base.rstrip("/") + "/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=60) as response:  # pragma: no cover - network dependent
            data = json.loads(response.read().decode("utf-8"))
    except error.URLError as exc:  # pragma: no cover - network dependent
        raise LLMReportError(f"LLM API request failed: {exc}") from exc

    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:  # pragma: no cover - network dependent
        raise LLMReportError(f"Unexpected LLM response format: {data}") from exc
