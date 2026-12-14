from __future__ import annotations

from functools import lru_cache
from typing import Optional, Protocol

import numpy as np


class Forecaster(Protocol):
    def forecast(self, target: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]: ...

    def forecast_with_drivers(
        self, target: np.ndarray, drivers: dict[str, np.ndarray]
    ) -> tuple[np.ndarray, np.ndarray]: ...


class TimesFMForecaster:
    """Adapter for TimesFM 3.0 research weights (non-commercial use only)."""

    def __init__(self, positive_target: bool = True):
        try:
            from timesfm3 import ModelConfig, TimesFM3Evaluator
        except ImportError as exc:
            raise RuntimeError("TimesFM 3 is not installed. Run: pip install -e '.[timesfm]'") from exc

        self._model = TimesFM3Evaluator(
            ModelConfig(
                checkpoint_path="google/timesfm-3.0-pytorch",
                per_core_batch_size=1,
                device="cpu",
            )
        )
        self._positive_target = positive_target

    def _predict(self, target: np.ndarray, horizon: int, drivers: Optional[np.ndarray] = None):
        outputs = list(
            self._model.predict_batch(
                [target],
                horizon=horizon,
                past_future_covariates=None if drivers is None else [drivers],
                return_quantiles=True,
                use_symmetric_averaging=False,
                make_positive=self._positive_target,
                sort_quantiles=True,
                use_znorm=True,
                padding_mode="edge",
            )
        )
        return outputs[0]

    def forecast(self, target: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
        output = self._predict(target, horizon)
        return np.asarray(output.forecast), np.asarray(output.quantiles)

    def forecast_with_drivers(
        self, target: np.ndarray, drivers: dict[str, np.ndarray]
    ) -> tuple[np.ndarray, np.ndarray]:
        matrix = np.stack(list(drivers.values())).astype(np.float32)
        horizon = matrix.shape[1] - len(target)
        output = self._predict(target, horizon, matrix)
        return np.asarray(output.forecast), np.asarray(output.quantiles)


@lru_cache(maxsize=2)
def load_timesfm(positive_target: bool = True) -> TimesFMForecaster:
    return TimesFMForecaster(positive_target)
