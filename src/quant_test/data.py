from __future__ import annotations

import importlib
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd

from quant_test.models import MarketData


class DataError(RuntimeError):
    """Raised when market data cannot be fetched or normalized."""


POOL_TO_INDEX = {
    "hs300": {"code": "000300", "name": "沪深300", "symbol": "sh000300"},
    "zz500": {"code": "000905", "name": "中证500", "symbol": "sh000905"},
}


def _to_timestamp(value: str | pd.Timestamp) -> pd.Timestamp:
    return pd.Timestamp(value).normalize()


def _find_column(columns: list[str], patterns: list[str]) -> str | None:
    for pattern in patterns:
        for column in columns:
            if pattern.lower() in str(column).lower():
                return column
    return None


def _coerce_numeric(series: pd.Series) -> pd.Series:
    if series.dtype == object:
        cleaned = (
            series.astype(str)
            .str.replace(",", "", regex=False)
            .str.replace("%", "", regex=False)
            .str.replace("--", "", regex=False)
        )
        return pd.to_numeric(cleaned, errors="coerce")
    return pd.to_numeric(series, errors="coerce")


def _normalize_stock_code(value: str) -> str:
    digits = re.sub(r"\D", "", str(value))
    return digits[-6:]


def _symbol_with_market(symbol: str) -> str:
    code = _normalize_stock_code(symbol)
    market = "SH" if code.startswith(("600", "601", "603", "605", "688", "689")) else "SZ"
    return f"{code}.{market}"


def _symbol_with_market_prefix(symbol: str) -> str:
    code = _normalize_stock_code(symbol)
    market = "sh" if code.startswith(("600", "601", "603", "605", "688", "689")) else "sz"
    return f"{market}{code}"


def _index_meta(pool: str) -> dict[str, str]:
    try:
        return POOL_TO_INDEX[pool]
    except KeyError as exc:
        raise DataError(f"Unsupported pool: {pool}") from exc


def _call_ak_function(ak: object, attempts: list[tuple[str, Callable[[Callable[..., object]], object]]]) -> object:
    errors: list[str] = []
    for name, caller in attempts:
        func = getattr(ak, name, None)
        if func is None:
            errors.append(f"{name}: missing")
            continue
        try:
            result = caller(func)
            if isinstance(result, (pd.DataFrame, pd.Series)) and result.empty:
                errors.append(f"{name}: empty result")
                continue
            return result
        except Exception as exc:  # pragma: no cover - live API behavior
            errors.append(f"{name}: {exc}")
    joined = "; ".join(errors)
    raise DataError(f"All akshare attempts failed: {joined}")


def _extract_series(frame: pd.DataFrame, date_candidates: list[str], value_candidates: list[str]) -> pd.Series:
    date_col = _find_column(frame.columns.tolist(), date_candidates)
    value_col = _find_column(frame.columns.tolist(), value_candidates)
    if date_col is None or value_col is None:
        raise DataError(f"Could not locate required columns in frame: {frame.columns.tolist()}")
    series = frame[[date_col, value_col]].copy()
    series[date_col] = pd.to_datetime(series[date_col], errors="coerce")
    series[value_col] = _coerce_numeric(series[value_col])
    series = series.dropna(subset=[date_col, value_col]).drop_duplicates(subset=[date_col]).sort_values(date_col)
    return series.set_index(date_col)[value_col]


@dataclass(slots=True)
class AkshareDataProvider:
    """Fetches A-share data with akshare and normalizes it for the backtest engine."""

    ak: object = field(init=False, repr=False)
    cache_dir: Path = field(default_factory=lambda: Path(".cache/quant_test"), repr=False)

    def __post_init__(self) -> None:
        try:
            self.ak = importlib.import_module("akshare")
        except ModuleNotFoundError as exc:
            raise DataError(
                "akshare is not installed. Run `pip install -e .` or `pip install akshare` first."
            ) from exc
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, category: str, key: str) -> Path:
        safe_key = re.sub(r"[^A-Za-z0-9_.-]+", "_", key)
        path = self.cache_dir / category
        path.mkdir(parents=True, exist_ok=True)
        return path / f"{safe_key}.csv"

    def _read_cached_series(self, category: str, key: str) -> pd.Series | None:
        path = self._cache_path(category, key)
        if not path.exists():
            return None
        frame = pd.read_csv(path)
        if frame.empty or "date" not in frame.columns or "value" not in frame.columns:
            return None
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["date", "value"]).sort_values("date")
        if frame.empty:
            return None
        return frame.set_index("date")["value"]

    def _write_cached_series(self, category: str, key: str, series: pd.Series) -> None:
        path = self._cache_path(category, key)
        frame = series.rename("value").reset_index()
        frame.columns = ["date", "value"]
        frame.to_csv(path, index=False)

    def _read_cached_universe(self, pool: str) -> list[str] | None:
        path = self._cache_path("meta", f"universe_{pool}")
        if not path.exists():
            return None
        frame = pd.read_csv(path)
        if "symbol" not in frame.columns:
            return None
        symbols = [str(value).zfill(6) for value in frame["symbol"].dropna().astype(str).tolist()]
        return symbols or None

    def _write_cached_universe(self, pool: str, symbols: list[str]) -> None:
        path = self._cache_path("meta", f"universe_{pool}")
        pd.DataFrame({"symbol": symbols}).to_csv(path, index=False)

    def get_universe(self, pool: str) -> list[str]:
        cached = self._read_cached_universe(pool)
        if cached is not None:
            return cached
        meta = _index_meta(pool)
        frame = _call_ak_function(
            self.ak,
            [
                ("index_stock_cons", lambda func: func(symbol=meta["code"])),
                ("index_stock_cons_csindex", lambda func: func(symbol=meta["code"])),
                ("index_stock_cons_weight_csindex", lambda func: func(symbol=meta["code"])),
            ],
        )
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise DataError(f"Universe fetch returned empty data for {pool}")
        code_col = _find_column(frame.columns.tolist(), ["品种代码", "成分券代码", "证券代码", "代码", "cons_code"])
        if code_col is None:
            code_col = frame.columns[0]
        symbols = sorted({_normalize_stock_code(value) for value in frame[code_col].tolist() if str(value).strip()})
        if not symbols:
            raise DataError(f"No constituents were parsed for {pool}")
        self._write_cached_universe(pool, symbols)
        return symbols

    def get_price_history(self, symbol: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
        cache_key = f"{symbol}_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}_qfq"
        cached = self._read_cached_series("prices", cache_key)
        if cached is not None:
            return cached.rename(symbol)
        frame = _call_ak_function(
            self.ak,
            [
                (
                    "stock_zh_a_hist",
                    lambda func: func(
                        symbol=symbol,
                        period="daily",
                        start_date=start.strftime("%Y%m%d"),
                        end_date=end.strftime("%Y%m%d"),
                        adjust="qfq",
                    ),
                ),
                (
                    "stock_zh_a_hist_tx",
                    lambda func: func(
                        symbol=_symbol_with_market_prefix(symbol),
                        start_date=start.strftime("%Y%m%d"),
                        end_date=end.strftime("%Y%m%d"),
                        adjust="qfq",
                    ),
                ),
            ],
        )
        if frame.empty:
            raise DataError(f"Price history is empty for {symbol}")
        series = _extract_series(frame, ["日期", "date"], ["收盘", "close"]).rename(symbol)
        self._write_cached_series("prices", cache_key, series)
        return series

    def get_benchmark_history(self, pool: str, start: pd.Timestamp, end: pd.Timestamp) -> tuple[str, pd.Series]:
        cache_key = f"{pool}_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}"
        cached = self._read_cached_series("benchmark", cache_key)
        meta = _index_meta(pool)
        if cached is not None:
            return meta["name"], cached.rename(meta["name"])
        frame = _call_ak_function(
            self.ak,
            [
                (
                    "index_zh_a_hist",
                    lambda func: func(
                        symbol=meta["code"],
                        period="daily",
                        start_date=start.strftime("%Y%m%d"),
                        end_date=end.strftime("%Y%m%d"),
                    ),
                ),
                ("stock_zh_index_daily_em", lambda func: func(symbol=meta["symbol"])),
                ("stock_zh_index_daily", lambda func: func(symbol=meta["symbol"])),
            ],
        )
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise DataError(f"Benchmark history is empty for {pool}")
        series = _extract_series(frame, ["日期", "date"], ["收盘", "close"]).rename(meta["name"])
        series = series.loc[(series.index >= start) & (series.index <= end)]
        self._write_cached_series("benchmark", cache_key, series)
        return meta["name"], series

    def get_pe_history(self, symbol: str) -> pd.Series:
        cached = self._read_cached_series("pe", symbol)
        if cached is not None:
            return cached.rename(symbol)
        frame = _call_ak_function(
            self.ak,
            [
                (
                    "stock_zh_valuation_baidu",
                    lambda func: func(symbol=symbol, indicator="市盈率(TTM)", period="近五年"),
                ),
                (
                    "stock_zh_valuation_baidu",
                    lambda func: func(symbol=symbol, indicator="市盈率(TTM)", period="近一年"),
                ),
            ],
        )
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise DataError(f"PE history is empty for {symbol}")
        series = _extract_series(frame, ["trade_date", "日期", "date"], ["value", "pe_ttm", "pe", "市盈率"]).rename(symbol)
        self._write_cached_series("pe", symbol, series)
        return series

    def get_roe_history(self, symbol: str) -> pd.Series:
        cached = self._read_cached_series("roe", symbol)
        if cached is not None:
            return cached.rename(symbol)
        frame = _call_ak_function(
            self.ak,
            [
                ("stock_financial_analysis_indicator", lambda func: func(symbol=symbol)),
                (
                    "stock_financial_analysis_indicator_em",
                    lambda func: func(symbol=_symbol_with_market(symbol), indicator="按报告期"),
                ),
            ],
        )
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise DataError(f"ROE history is empty for {symbol}")
        candidates = [
            "ROEJQ",
            "ROEKCJQ",
            "净资产收益率(%)",
            "净资产收益率",
            "ROE",
            "摊薄净资产收益率",
            "加权净资产收益率",
        ]
        series = _extract_series(frame, ["REPORT_DATE", "报告期", "日期", "截止日期", "date"], candidates).rename(symbol)
        self._write_cached_series("roe", symbol, series)
        return series

    def _fetch_symbol_bundle(
        self,
        symbol: str,
        start_ts: pd.Timestamp,
        end_ts: pd.Timestamp,
    ) -> tuple[str, pd.Series, pd.Series, pd.Series]:
        price = self.get_price_history(symbol, start_ts, end_ts)
        pe = self.get_pe_history(symbol)
        roe = self.get_roe_history(symbol)
        return symbol, price, pe, roe

    def load_market_data(
        self,
        pool: str,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp,
        symbols_limit: int | None = None,
        max_workers: int = 8,
    ) -> MarketData:
        start_ts = _to_timestamp(start)
        end_ts = _to_timestamp(end)
        if start_ts > end_ts:
            raise DataError("Start date must be on or before end date")

        universe = self.get_universe(pool)
        if symbols_limit is not None:
            universe = universe[:symbols_limit]

        benchmark_name, benchmark_close = self.get_benchmark_history(pool, start_ts, end_ts)
        price_frames: list[pd.Series] = []
        pe_frames: list[pd.Series] = []
        roe_frames: list[pd.Series] = []
        notes: list[str] = []

        worker_count = max(1, min(max_workers, len(universe)))
        if worker_count == 1:
            for symbol in universe:
                try:
                    _, price, pe_item, roe_item = self._fetch_symbol_bundle(symbol, start_ts, end_ts)
                    price_frames.append(price)
                    pe_frames.append(pe_item)
                    roe_frames.append(roe_item)
                except Exception as exc:  # pragma: no cover - live API behavior
                    notes.append(f"{symbol}: skipped because {exc}")
        else:
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                future_map = {
                    executor.submit(self._fetch_symbol_bundle, symbol, start_ts, end_ts): symbol for symbol in universe
                }
                for future in as_completed(future_map):
                    symbol = future_map[future]
                    try:
                        _, price, pe_item, roe_item = future.result()
                        price_frames.append(price)
                        pe_frames.append(pe_item)
                        roe_frames.append(roe_item)
                    except Exception as exc:  # pragma: no cover - live API behavior
                        notes.append(f"{symbol}: skipped because {exc}")

        if not price_frames:
            raise DataError("No stock price histories were downloaded successfully")

        prices = pd.concat(price_frames, axis=1).sort_index()
        prices = prices.loc[(prices.index >= start_ts) & (prices.index <= end_ts)]
        prices = prices.ffill()

        pe = pd.concat(pe_frames, axis=1).sort_index() if pe_frames else pd.DataFrame(index=prices.index)
        roe = pd.concat(roe_frames, axis=1).sort_index() if roe_frames else pd.DataFrame(index=prices.index)

        pe = pe.reindex(prices.index).ffill(limit=5)
        roe = roe.reindex(prices.index).ffill()
        benchmark_close = benchmark_close.reindex(prices.index).ffill().dropna()

        common_symbols = sorted(set(prices.columns) & set(pe.columns) & set(roe.columns))
        if not common_symbols:
            raise DataError("No symbols have complete price, PE, and ROE coverage")

        prices = prices[common_symbols]
        pe = pe[common_symbols]
        roe = roe[common_symbols]

        prices = prices.loc[benchmark_close.index]
        pe = pe.loc[benchmark_close.index]
        roe = roe.loc[benchmark_close.index]

        notes.append(
            "ROE is aligned by report date forward-fill; benchmark and stock series are synchronized on trading dates."
        )
        return MarketData(
            prices=prices,
            pe=pe,
            roe=roe,
            benchmark_close=benchmark_close,
            benchmark_name=benchmark_name,
            universe=common_symbols,
            notes=notes,
        )
