import importlib.metadata
import platform
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..config import get_settings
from .base import ForecastOutput, Provider, ProviderError


class TimesFM3MlxProvider(Provider):
    name = "timesfm3_mlx"
    _forecaster = None

    def __init__(self):
        self.checkpoint = get_settings().timesfm_checkpoint

    def capabilities(self) -> dict:
        return {
            "max_variates": 32,
            "max_context": 16000,
            "max_horizon": 1000,
            "quantiles": True,
            "covariates": True,
        }

    def health(self) -> dict:
        try:
            version = importlib.metadata.version("timesfm")
            ok = bool(self.checkpoint)
            return {
                "ok": ok,
                "provider": self.name,
                "version": version,
                "checkpoint": self.checkpoint,
            }
        except importlib.metadata.PackageNotFoundError:
            return {"ok": False, "provider": self.name, "detail": "timesfm is not installed"}

    def _load(self):
        if self._forecaster is not None:
            return self._forecaster
        if not self.checkpoint:
            try:
                from huggingface_hub import snapshot_download

                self.checkpoint = snapshot_download(
                    "google/timesfm-3.0-pytorch",
                    revision="297aa8f81ab7e152fa70c00de64e2da596d50572",
                    local_files_only=True,
                )
            except Exception as exc:
                raise ProviderError(
                    "Configure TIMESFM_CHECKPOINT with a downloaded TimesFM 3 checkpoint. No automatic download or fallback is used."
                ) from exc
        if not Path(self.checkpoint).exists():
            raise ProviderError("The configured TimesFM checkpoint does not exist locally.")
        try:
            from timesfm3.mlx.timesfm3_forecaster import ModelConfig, TimesFM3Forecaster

            config = ModelConfig(checkpoint_path=self.checkpoint, local_files_only=True)
            self._forecaster = TimesFM3Forecaster(config)
        except Exception as exc:
            raise ProviderError(f"TimesFM 3 MLX unavailable: {exc}") from exc
        return self._forecaster

    def validate(self, y: np.ndarray, c: np.ndarray, horizon: int) -> None:
        if y.ndim != 2 or y.shape[0] < 1 or y.shape[1] < 2:
            raise ProviderError("At least one Y target and two historical periods are required")
        if c.ndim != 2 or c.shape[1] != y.shape[1] + horizon:
            raise ProviderError("X predictors must cover historical and future periods")
        if not np.isfinite(y).all() or not np.isfinite(c).all():
            raise ProviderError("All model inputs must be finite numeric values")
        if y.shape[0] + c.shape[0] > 32:
            raise ProviderError("TimesFM 3 checkpoint supports at most 32 variates")
        if y.shape[1] > 16000 or not 1 <= horizon <= 1000:
            raise ProviderError("TimesFM 3 context or horizon limit exceeded")

    def forecast(
        self, y: np.ndarray, c: np.ndarray, horizon: int, settings: dict
    ) -> ForecastOutput:
        self.validate(y, c, horizon)
        out = self._load().predict(
            y.astype(np.float32),
            horizon=horizon,
            past_future_covariates=c.astype(np.float32),
            return_quantiles=True,
        )
        point = np.asarray(out.forecast)
        quantiles = np.asarray(out.quantiles)
        if point.shape != (y.shape[0], horizon) or quantiles.shape != (y.shape[0], horizon, 9):
            raise ProviderError(
                f"unexpected TimesFM output shapes {point.shape}, {quantiles.shape}"
            )
        if not np.isfinite(point).all() or not np.isfinite(quantiles).all():
            raise ProviderError("TimesFM produced non-finite output")
        if np.any(np.diff(quantiles, axis=2) < 0):
            raise ProviderError("TimesFM quantiles are not ordered")
        return ForecastOutput(point=point, quantiles=quantiles)

    def manifest(self) -> dict:
        return {
            "provider": self.name,
            "package_version": importlib.metadata.version("timesfm"),
            "checkpoint": self.checkpoint,
            "checkpoint_revision": "297aa8f81ab7e152fa70c00de64e2da596d50572",
            "preprocessing": "TimesFM native",
            "device": f"MLX/{platform.machine()}",
            "license_use": "non-commercial, non-production only",
        }


@lru_cache(maxsize=1)
def simulation_timesfm_provider():
    """Keep one local model loaded; the prediction service serializes inference."""
    return TimesFM3MlxProvider()
