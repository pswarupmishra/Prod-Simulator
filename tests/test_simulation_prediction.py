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
        self.settings = settings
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


def test_parameter_snapshot_is_validated_forwarded_and_changes_execution_hash():
    from vizflow.forecasting.model_parameters import ModelParameters

    provider = FakeProvider()
    dataset, run, mapping = inputs()
    _, default_manifest = predict_saved_run(provider, dataset, run, mapping)
    parameters = dict(
        max_context_length=90,
        use_znorm=True,
        use_symmetric_averaging=True,
        make_positive=True,
        padding_mode="edge",
    )
    _, custom_manifest = predict_saved_run(provider, dataset, run, mapping, parameters)
    assert provider.settings == parameters == custom_manifest["parameters"]
    assert custom_manifest["input_sha256"] != default_manifest["input_sha256"]
    assert default_manifest["parameters"] == ModelParameters().model_dump()
    parameters["max_context_length"] = 200
    assert custom_manifest["parameters"]["max_context_length"] == 90


@pytest.mark.parametrize(
    "parameters",
    [
        {"max_context_length": 1},
        {"max_context_length": 16000},
        {"max_context_length": 2.5},
        {"use_znorm": "yes"},
        {"padding_mode": "zero"},
        {"temperature": 0.5},
    ],
)
def test_rejects_invalid_or_unsupported_parameters(parameters):
    with pytest.raises(ValueError):
        predict_saved_run(FakeProvider(), *inputs(), parameters)


def test_adapter_applies_native_parameters_and_restores_config(monkeypatch):
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Config:
        max_context_length: int = 15360

    class Forecaster:
        config = Config()
        fail = False

        def predict(self, y, **kwargs):
            self.applied_context = y.shape[1]
            self.applied_options = kwargs
            if self.fail:
                raise RuntimeError("test failure")
            q = np.tile(np.arange(9.0), (len(y), kwargs["horizon"], 1))
            return SimpleNamespace(forecast=q[:, :, 4], quantiles=q)

    model = Forecaster()
    provider = TimesFM3MlxProvider()
    monkeypatch.setattr(provider, "_load", lambda: model)
    parameters = dict(
        max_context_length=90,
        use_znorm=True,
        use_symmetric_averaging=True,
        make_positive=True,
        padding_mode="edge",
    )
    provider.forecast(np.ones((2, 100)), np.ones((1, 102)), 2, parameters)
    assert model.applied_context == 90
    assert model.applied_options["past_future_covariates"].shape == (1, 92)
    assert model.applied_options["use_znorm"] is True
    assert model.applied_options["use_symmetric_averaging"] is True
    assert model.applied_options["make_positive"] is True
    assert model.applied_options["padding_mode"] == "edge"
    assert model.applied_options["sort_quantiles"] is True
    assert model.config.max_context_length == 15360
    model.fail = True
    with pytest.raises(RuntimeError):
        provider.forecast(np.ones((2, 100)), np.ones((1, 102)), 2, parameters)
    assert model.config.max_context_length == 15360


@pytest.mark.parametrize("targets", [1, 2, 4])
def test_timesfm_adapter_supports_variable_target_counts(targets):
    provider = TimesFM3MlxProvider()
    provider.validate(np.ones((targets, 100)), np.ones((2, 110)), 10)
    with pytest.raises(ProviderError):
        provider.validate(np.ones((targets, 100)), np.ones((2, 100)), 10)
