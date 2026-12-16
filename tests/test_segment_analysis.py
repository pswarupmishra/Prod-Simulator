from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from vizflow.forecasting.base import ForecastOutput
from vizflow.forecasting.segment_analysis import SegmentOptions, rolling_validation
from vizflow.identity import required_operation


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
