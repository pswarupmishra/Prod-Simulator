from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .data import PreparedData
from .model import Forecaster


@dataclass(frozen=True)
class ForecastRequest:
    data: PreparedData


@dataclass(frozen=True)
class ForecastResult:
    baseline: np.ndarray
    with_drivers: np.ndarray
    lower_80: np.ndarray
    upper_80: np.ndarray

    @property
    def impact(self) -> np.ndarray:
        return self.with_drivers - self.baseline


def run_simulation(request: ForecastRequest, forecaster: Forecaster) -> ForecastResult:
    d = request.data
    horizon = len(d.future_dates)
    combined_drivers = {
        name: np.concatenate([history, d.future_drivers[name]]).astype(np.float32)
        for name, history in d.historical_drivers.items()
    }
    baseline, quantiles = forecaster.forecast(d.target, horizon)
    with_drivers, _ = forecaster.forecast_with_drivers(d.target, combined_drivers)
    baseline = np.asarray(baseline, dtype=float).reshape(-1)[:horizon]
    with_drivers = np.asarray(with_drivers, dtype=float).reshape(-1)[:horizon]
    q = np.asarray(quantiles)
    if q.ndim != 2 or q.shape[0] < horizon or q.shape[1] < 9:
        raise RuntimeError("TimesFM returned an unexpected quantile forecast shape.")
    return ForecastResult(
        baseline=baseline,
        with_drivers=with_drivers,
        lower_80=q[:horizon, 0],
        upper_80=q[:horizon, 8],
    )
