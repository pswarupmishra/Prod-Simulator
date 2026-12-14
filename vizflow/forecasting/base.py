from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


class ProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class ForecastOutput:
    point: np.ndarray
    quantiles: np.ndarray | None


class Provider(ABC):
    name: str

    @abstractmethod
    def capabilities(self) -> dict: ...

    @abstractmethod
    def health(self) -> dict: ...

    def validate(self, y: np.ndarray, c: np.ndarray, horizon: int) -> None:
        if y.ndim != 2 or y.shape[0] != 3:
            raise ProviderError(f"Y must have shape (3, L), got {y.shape}")
        if c.ndim != 2 or c.shape[1] != y.shape[1] + horizon:
            raise ProviderError(f"C must have shape (N-3, L+M), got {c.shape}")
        if not np.isfinite(y).all() or not np.isfinite(c).all():
            raise ProviderError("provider inputs must be finite")

    @abstractmethod
    def forecast(
        self, y: np.ndarray, c: np.ndarray, horizon: int, settings: dict
    ) -> ForecastOutput: ...

    @abstractmethod
    def manifest(self) -> dict: ...
