# Repository Guidelines

## Project Goal
Build a runnable Python quant stock-selection project for A-shares by default, with a complete data, strategy, backtest, metrics, and reporting loop.

## Functional Requirements
- Default stock universe: CSI 300 (`hs300`), with optional CSI 500 (`zz500`).
- Keep the code extensible for a US-equity fallback universe if A-share data access is limited.
- Core strategy at each rebalance date:
  - filter stocks with `ROE > 15%`
  - sort remaining stocks by `PE` ascending
  - hold the top `10` names
- Rebalance modes:
  - default `monthly`
  - optional `every_20_trading_days`
- Backtest window:
  - `2020-01-01` to `2023-12-31`
- Benchmark:
  - use CSI 300 for A-share runs

## Output Requirements
The project must produce:
- cumulative return
- annual returns by year
- max drawdown
- Sharpe ratio
- strategy and benchmark equity curves on one chart
- Chinese labels in plots

## Technical Requirements
- Language: Python
- Preferred libraries:
  - `pandas`
  - `numpy`
  - `matplotlib`
  - `akshare` as primary data source
- Use a simple pandas-based backtest loop unless there is a strong reason to add a framework.
- Handle missing values, suspended stocks, and unavailable fundamentals explicitly.
- Keep quantitative results deterministic and reproducible.

## CLI Requirements
Expose a CLI similar to:

`quant-test run --pool hs300 --start 2020-01-01 --end 2023-12-31 --top-n 10 --roe-min 15 --rebalance monthly`

Support optional report-generation parameters:
- `--llm-report`
- `--model`
- `--backend`
- `--api-base`
- `--api-key-env`

## LLM Usage Boundary
LLM integration is optional and must be limited to explanation or report generation. It may read computed backtest outputs, but it must not generate, adjust, or replace quantitative results such as returns, drawdowns, Sharpe ratios, holdings, or rankings.

## Expected Layout
- `pyproject.toml`
- `src/quant_test/`
- `tests/`
- `outputs/`
- `README.md`

## Engineering Rules
- Prefer small modules such as `data.py`, `strategy.py`, `backtest.py`, `metrics.py`, and `reporting.py`.
- Add minimal tests for factor filtering, PE ranking, metric calculations, and missing-data handling.
- Fail clearly when external data cannot be downloaded.
- Do not hardcode API keys; use environment variables such as `DEEPSEEK_API_KEY`.
