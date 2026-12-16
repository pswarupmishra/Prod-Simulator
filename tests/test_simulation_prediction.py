from datetime import date
from types import SimpleNamespace

import numpy as np
import pytest

from vizflow.forecasting.base import ForecastOutput, ProviderError
from vizflow.forecasting.simulation_prediction import next_dates, predict_saved_run
from vizflow.forecasting.timesfm3_mlx import TimesFM3MlxProvider


class FakeProvider:
    def forecast(self, y, c, horizon, settings):
        self.y, self.c = y, c
        quantiles = np.tile(np.arange(1.0, 10.0), (len(y), horizon, 1))
        return ForecastOutput(quantiles[:, :, 4], quantiles)

    def manifest(self):
        return {"provider": "test"}


def inputs():
    dataset = SimpleNamespace(
        id="dataset",
        interval="day",
        values=[
            {"date": "2026-01-01", "x": 1.0, "a": 2.0, "b": 3.0},
            {"date": "2026-01-02", "x": 4.0, "a": 5.0, "b": 6.0},
        ],
    )
    run = SimpleNamespace(
        interval="day",
        number_of_periods=2,
        values=[{"date": "2026-01-03", "x": 7.0}, {"date": "2026-01-04", "x": 8.0}],
    )
    mapping = SimpleNamespace(id="mapping-version", x_kpi_ids=["x"], y_kpi_ids=["a", "b"])
    return dataset, run, mapping


def test_aligns_all_targets_with_historical_and_future_predictors_without_mutation():
    provider = FakeProvider()
    dataset, run, mapping = inputs()
    values, manifest = predict_saved_run(provider, dataset, run, mapping)
    assert provider.y.tolist() == [[2, 5], [3, 6]]
    assert provider.c.tolist() == [[1, 4, 7, 8]]
    assert values[0]["a"] == {"min": 1.0, "median": 5.0, "max": 9.0}
    assert manifest["input_shapes"] == {"Y": [2, 2], "C": [1, 4]}
    assert manifest["quantile_levels"] == {"min": 0.1, "median": 0.5, "max": 0.9}
    assert "a" not in run.values[0]


@pytest.mark.parametrize("case", ["missing_history", "missing_future", "wrong_date", "gap", "bool"])
def test_rejects_incomplete_or_misaligned_data(case):
    dataset, run, mapping = inputs()
    if case == "missing_history":
        dataset.values[0]["a"] = None
    if case == "missing_future":
        run.values[0]["x"] = None
    if case == "wrong_date":
        run.values[0]["date"] = "2026-01-05"
    if case == "gap":
        dataset.values[1]["date"] = "2026-01-04"
    if case == "bool":
        dataset.values[0]["a"] = True
    with pytest.raises(ValueError):
        predict_saved_run(FakeProvider(), dataset, run, mapping)


def test_calendar_periods_remain_aligned_to_the_anchor():
    assert next_dates(date(2024, 1, 31), "month", 2) == ["2024-02-29", "2024-03-31"]
    assert next_dates(date(2024, 2, 29), "year", 1) == ["2025-02-28"]


@pytest.mark.parametrize("targets", [1, 2, 4])
def test_timesfm_adapter_supports_variable_target_counts(targets):
    provider = TimesFM3MlxProvider()
    provider.validate(np.ones((targets, 100)), np.ones((2, 110)), 10)
    with pytest.raises(ProviderError):
        provider.validate(np.ones((targets, 100)), np.ones((2, 100)), 10)
