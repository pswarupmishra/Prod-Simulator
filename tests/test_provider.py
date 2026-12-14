import numpy as np
import pytest

from vizflow.forecasting.base import ProviderError
from vizflow.forecasting.deterministic import DeterministicProvider


@pytest.mark.parametrize("inputs,history,horizon", [(2, 365, 2), (47, 365, 30), (1, 20, 1)])
def test_deterministic_contract(inputs, history, horizon):
    rng = np.random.default_rng(42)
    y = rng.normal(size=(3, history)).astype(np.float32)
    c = rng.normal(size=(inputs, history + horizon)).astype(np.float32)
    result = DeterministicProvider().forecast(y, c, horizon, {})
    assert result.point.shape == (3, horizon)
    assert result.quantiles.shape == (3, horizon, 9)
    assert np.all(np.diff(result.quantiles, axis=2) >= 0)


def test_invalid_shape_fails_explicitly():
    with pytest.raises(ProviderError, match="Y must have shape"):
        DeterministicProvider().forecast(np.zeros((2, 10)), np.zeros((3, 12)), 2, {})


def test_plan_perturbation_changes_forecast():
    y = np.arange(60, dtype=np.float32).reshape(3, 20)
    c = np.ones((2, 22), dtype=np.float32)
    changed = c.copy()
    changed[1, -1] = 5
    provider = DeterministicProvider()
    assert not np.array_equal(
        provider.forecast(y, c, 2, {}).point, provider.forecast(y, changed, 2, {}).point
    )
