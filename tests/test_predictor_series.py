from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from vizflow.forecasting.base import ForecastOutput
from vizflow.forecasting.predictor_series import forecast_predictor
from vizflow.identity import required_operation


class Provider:
    def forecast(self, y, c, horizon, settings):
        self.y, self.c, self.horizon = y, c, horizon
        quantiles = np.tile(np.arange(1., 10.), (1, horizon, 1))
        return ForecastOutput(quantiles[:, :, 4], quantiles)

    def manifest(self):
        return {'provider': 'test'}


def test_predictor_uses_only_its_own_history_without_future_covariates():
    dataset = SimpleNamespace(id='data', interval='day', values=[
        {'date': (date(2026, 1, 1)+timedelta(days=i)).isoformat(), 'x': i+1., 'y': 999.}
        for i in range(3)])
    provider = Provider()
    assert forecast_predictor(provider, dataset, 'x', ['2026-01-04','2026-01-05']) == [5., 5.]
    assert provider.y.tolist() == [[1, 2, 3]]
    assert provider.c.shape == (0, 5)
    assert required_operation('/api/v1/simulations/s/predictor-series', 'POST') == 'input.manage'
    with pytest.raises(ValueError, match='immediately'):
        forecast_predictor(provider, dataset, 'x', ['2026-01-06'])
