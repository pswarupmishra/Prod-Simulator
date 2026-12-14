import numpy as np

from .base import ForecastOutput, Provider


class DeterministicProvider(Provider):
    name = "deterministic"

    def capabilities(self) -> dict:
        return {"max_context": 16000, "max_horizon": 1000, "quantiles": True, "covariates": True}

    def health(self) -> dict:
        return {"ok": True, "provider": self.name}

    def manifest(self) -> dict:
        return {
            "provider": self.name,
            "version": "1",
            "preprocessing": "none",
            "device": "cpu",
            "description": "Test-only conditional linear response provider",
        }

    def forecast(
        self, y: np.ndarray, c: np.ndarray, horizon: int, settings: dict
    ) -> ForecastOutput:
        self.validate(y, c, horizon)
        history = y.shape[1]
        future = c[:, history:]
        past = c[:, :history]
        scale = np.std(past, axis=1)
        scale = np.where(scale < 1e-6, 1.0, scale)
        baseline = np.mean(past[:, -min(7, history) :], axis=1)
        normalized_delta = (future - baseline[:, None]) / scale[:, None]
        weights = np.linspace(0.12, 0.04, c.shape[0], dtype=np.float64)
        response = weights @ normalized_delta if c.shape[0] else np.zeros(horizon)
        slope = (y[:, -1] - y[:, max(0, history - 8)]) / min(7, history - 1 or 1)
        steps = np.arange(1, horizon + 1)
        point = (
            y[:, -1, None]
            + slope[:, None] * steps
            + response[None, :] * np.maximum(np.std(y, axis=1), 1)[:, None]
        )
        spread = np.maximum(np.std(y[:, -min(30, history) :], axis=1), 1e-3)[:, None]
        levels = np.arange(0.1, 1.0, 0.1)
        offsets = np.array([-1.2816, -0.8416, -0.5244, -0.2533, 0, 0.2533, 0.5244, 0.8416, 1.2816])
        quantiles = point[:, :, None] + spread[:, :, None] * offsets[None, None, :]
        assert quantiles.shape == (3, horizon, len(levels))
        return ForecastOutput(point=point, quantiles=quantiles)
