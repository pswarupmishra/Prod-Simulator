from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from vizflow.forecasting.base import ForecastOutput
from vizflow.forecasting.segment_analysis import SegmentOptions, rolling_validation
from vizflow.identity import required_operation
from vizflow.forecasting.segment_analysis import ValidationOptions, selected_validation


def test_selected_range_uses_raw_context_and_never_heldout_targets():
    provider = RecordingProvider()
    mapping = SimpleNamespace(id='map', x_kpi_ids=['x'], y_kpi_ids=['y'])
    options = ValidationOptions(start_date='2026-01-03', end_date='2026-01-06',
                                forecast_periods=3, x_ids=['x'], y_ids=['y'])
    result = selected_validation(provider, data(), mapping, options)
    assert provider.calls[0][0].tolist() == [[4, 6, 8, 10]]
    assert provider.calls[0][1].tolist() == [[2, 3, 4, 5, 6, 7, 8]]
    assert [r['date'] for r in result['actual']] == ['2026-01-07','2026-01-08','2026-01-09']
    assert required_operation('/api/v1/simulations/s/input-runs/r/validation', 'POST') == 'forecast.run'


def test_selected_range_rejects_insufficient_holdout_and_unmapped_variables():
    provider = RecordingProvider()
    mapping = SimpleNamespace(id='map', x_kpi_ids=['x'], y_kpi_ids=['y'])
    with pytest.raises(ValueError, match='Not enough'):
        selected_validation(provider, data(), mapping, ValidationOptions(
            start_date='2026-01-03', end_date='2026-01-10', forecast_periods=3, y_ids=['y']))
    with pytest.raises(ValueError, match='distinct variables'):
        selected_validation(provider, data(), mapping, ValidationOptions(
            start_date='2026-01-03', end_date='2026-01-06', forecast_periods=3, y_ids=['unknown']))
    assert not provider.calls


def test_all_kpis_forecast_without_any_heldout_covariates():
    class AllTargetsProvider(RecordingProvider):
        def forecast(self, y, c, horizon, settings):
            self.calls.append((y.copy(), c.copy(), horizon, settings))
            medians = np.repeat(y[:, -1:], horizon, axis=1)
            return ForecastOutput(medians, np.stack([medians + offset for offset in range(-4, 5)], axis=2))
    provider = AllTargetsProvider()
    mapping = SimpleNamespace(id='map', x_kpi_ids=['x'], y_kpi_ids=['y'])
    result = selected_validation(provider, data(), mapping, ValidationOptions(
        start_date='2026-01-03', end_date='2026-01-06', forecast_periods=3,
        x_ids=[], y_ids=['x','y']))
    assert provider.calls[0][0].tolist() == [[2,3,4,5],[4,6,8,10]]
    assert provider.calls[0][1].shape == (0,7)
    assert set(result['predictions'][0]) == {'date','x','y'}


class RecordingProvider:
    def __init__(self):
        self.calls = []

    def forecast(self, y, c, horizon, settings):
        self.calls.append((y.copy(), c.copy(), horizon, settings))
        medians = c[:, -horizon:] * 2
        quantiles = np.stack([medians + offset for offset in range(-4, 5)], axis=2)
        return ForecastOutput(medians, quantiles)

    def manifest(self):
        return {'provider': 'test'}


def data(n=11):
    return SimpleNamespace(id='history', interval='day', values=[
        {'date': (date(2026, 1, 1)+timedelta(days=i)).isoformat(), 'x': i, 'y': i*2}
        for i in range(n)])


def test_rolling_segments_cover_holdout_once_with_no_target_leakage():
    provider = RecordingProvider()
    mapping = SimpleNamespace(id='map', x_kpi_ids=['x'], y_kpi_ids=['y'])
    result = rolling_validation(provider, data(), mapping, SegmentOptions(training_percent=45, forecast_periods=3))
    assert result['tested_periods'] == 7
    assert [len(s['actual']) for s in result['segments']] == [3, 3, 1]
    assert provider.calls[0][0].tolist() == [[0, 2, 4, 6]]
    assert provider.calls[1][0].tolist() == [[6, 8, 10, 12]]
    assert provider.calls[0][1].tolist() == [[0, 1, 2, 3, 4, 5, 6]]
    assert len({r['date'] for s in result['segments'] for r in s['actual']}) == 7
    assert all(s['metrics']['y']['mae'] == 0 for s in result['segments'])
    assert required_operation('/api/v1/simulations/s/input-runs/r/segment-analysis', 'POST') == 'forecast.run'


def test_invalid_history_and_excessive_segment_count_rejected():
    mapping = SimpleNamespace(id='map', x_kpi_ids=['x'], y_kpi_ids=['y'])
    with pytest.raises(ValueError, match='at least 2'):
        rolling_validation(RecordingProvider(), data(), mapping, SegmentOptions(training_percent=1))
    with pytest.raises(ValueError, match='50 segments'):
        rolling_validation(RecordingProvider(), data(200), mapping, SegmentOptions(forecast_periods=1))
    dataset = data()
    dataset.values[-1]['y'] = None
    provider = RecordingProvider()
    with pytest.raises(ValueError, match='invalid historical'):
        rolling_validation(provider, dataset, mapping, SegmentOptions())
    assert not provider.calls
