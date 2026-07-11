# quant-test

基于 Python 的基础量化选股项目，默认面向 A 股，使用 `ROE > 15% + 低 PE 前 10` 的价值策略进行月度或每 20 个交易日调仓回测。

## 功能概览

- 股票池：默认沪深300，可切换中证500
- 因子：`ROE > 15%` 后按 `PE` 升序选前 `10` 只
- 回测区间：默认 `2020-01-01` 到 `2023-12-31`
- 输出：累计收益率、年度收益率、最大回撤、夏普比率、持仓明细、策略与基准净值图
- 可选 LLM 报告：支持 `--model`、`--backend api`、`--api-base`、`--api-key-env`

## 项目结构

```text
.
├── AGENTS.md
├── pyproject.toml
├── src/quant_test/
│   ├── backtest.py
│   ├── cli.py
│   ├── data.py
│   ├── llm.py
│   ├── metrics.py
│   ├── models.py
│   ├── reporting.py
│   └── strategy.py
├── tests/
└── outputs/
```

## 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

如果只需运行主程序：

```bash
pip install -e .
```

## 运行示例

```bash
quant-test run \
  --pool hs300 \
  --start 2020-01-01 \
  --end 2023-12-31 \
  --top-n 10 \
  --roe-min 15 \
  --rebalance monthly \
  --max-workers 8
```

按每 20 个交易日调仓：

```bash
quant-test run --pool hs300 --rebalance every_20_trading_days
```

生成可选 LLM 报告：

```bash
export DEEPSEEK_API_KEY=your_api_key
quant-test run \
  --pool hs300 \
  --llm-report \
  --model deepseek-chat \
  --backend api \
  --api-base https://api.deepseek.com \
  --api-key-env DEEPSEEK_API_KEY
```

输出文件默认写入 `outputs/`：

- `outputs/holdings.csv`
- `outputs/summary.json`
- `outputs/equity_curve.png`
- `outputs/report.md`（启用 `--llm-report` 时）

为减少重复下载，运行过程中会将已抓取的股票池、价格、PE、ROE 和基准数据缓存到 `.cache/quant_test/`。后续相同参数重跑会优先复用缓存。

## 数据说明

- 主数据源为 `akshare`
- 股票价格使用前复权日线
- PE 使用日度估值序列
- ROE 使用财报指标并按报告期向后填充到交易日
- 若个股数据抓取失败，会自动跳过并在结果说明中记录

当前实现是一个“基本可运行”版本，重点是逻辑闭环和可扩展性。ROE 的历史对齐采用报告期前向填充，这是简化假设，不等同于严格使用财报披露日的无未来函数处理。

## 实际数据源兼容说明

- 个股价格优先使用 `akshare.stock_zh_a_hist`
- 若该接口在当前环境不可用，会自动回退到 `akshare.stock_zh_a_hist_tx`
- ROE 优先尝试新浪财务分析接口，若为空则回退到东方财富财务分析接口
- PE 当前使用百度估值接口

因此，在不同网络环境下，首次全量跑沪深300可能较慢；建议先用 `--symbols-limit 5` 或 `--symbols-limit 20` 做联通性验证，再跑完整股票池

如果网络稳定，可通过 `--max-workers` 提高并发下载速度，例如 `--max-workers 8`。

## 测试

```bash
pytest
```
