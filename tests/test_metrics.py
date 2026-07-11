import math

import pandas as pd

from quant_test.metrics import annual_returns, cumulative_return, max_drawdown, sharpe_ratio


def test_metrics_functions_return_expected_values() -> None:
    nav = pd.Series([1.0, 1.1, 1.0, 1.2], index=pd.bdate_range("2020-01-01", periods=4))
    returns = nav.pct_change().fillna(0.0)

    assert math.isclose(cumulative_return(nav), 0.2, rel_tol=1e-9)
    assert math.isclose(max_drawdown(nav), -0.09090909090909094, rel_tol=1e-9)
    assert 2020 in annual_returns(returns).index
    assert sharpe_ratio(returns) != 0.0
