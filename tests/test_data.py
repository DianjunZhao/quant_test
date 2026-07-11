from __future__ import annotations

import pandas as pd

from quant_test.data import DataError, _call_ak_function


class _FakeAk:
    def empty_frame(self) -> pd.DataFrame:
        return pd.DataFrame()

    def ok_frame(self) -> pd.DataFrame:
        return pd.DataFrame({"date": ["2020-01-01"], "value": [1.0]})


def test_call_ak_function_skips_empty_results_and_uses_fallback() -> None:
    ak = _FakeAk()
    result = _call_ak_function(
        ak,
        [
            ("empty_frame", lambda func: func()),
            ("ok_frame", lambda func: func()),
        ],
    )
    assert isinstance(result, pd.DataFrame)
    assert not result.empty


def test_call_ak_function_raises_when_all_attempts_fail() -> None:
    ak = _FakeAk()
    try:
        _call_ak_function(ak, [("empty_frame", lambda func: func())])
    except DataError as exc:
        assert "empty result" in str(exc)
    else:
        raise AssertionError("Expected DataError to be raised")
