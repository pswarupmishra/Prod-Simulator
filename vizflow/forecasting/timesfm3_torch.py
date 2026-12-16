"""Native multivariate inference on Linux/WSL/Windows and CPU/CUDA hosts."""

import importlib.metadata
import platform

from ..config import get_settings
from .base import ProviderError
from .runtime import MODEL_REVISION, resolve_checkpoint
from .timesfm3_mlx import TimesFM3MlxProvider


def choose_device(torch, requested="auto"):
    if requested not in {"auto", "cpu", "cuda"}:
        raise ProviderError("VIZFLOW_AI_DEVICE must be auto, cpu or cuda.")
    if requested == "cuda" and not torch.cuda.is_available():
        raise ProviderError(
            "CUDA was requested but is unavailable. Install a CUDA-enabled backend and expose the GPU, or select cpu/auto."
        )
    return ("cuda" if torch.cuda.is_available() else "cpu") if requested == "auto" else requested


class TimesFM3TorchProvider(TimesFM3MlxProvider):
    name = "timesfm3_torch"
    device = None

    def _load(self):
        if self._forecaster is not None:
            return self._forecaster
        try:
            import torch
            from timesfm3.torch.timesfm3_forecaster import ModelConfig, TimesFM3Forecaster
        except ImportError as exc:
            raise ProviderError(
                'Inference backend is not installed. Run pip install -e ".[ai]" or rebuild the Docker image.'
            ) from exc
        self.device = choose_device(torch, get_settings().vizflow_ai_device)
        self.checkpoint = resolve_checkpoint(self.checkpoint)
        try:
            self._forecaster = TimesFM3Forecaster(
                ModelConfig(
                    checkpoint_path=self.checkpoint, local_files_only=True, device=self.device
                )
            )
        except Exception as exc:
            raise ProviderError(
                "Model initialization failed. Check the checkpoint, available memory and selected device."
            ) from exc
        return self._forecaster

    def health(self):
        try:
            import torch

            return {
                "ok": True,
                "provider": self.name,
                "device": choose_device(torch, get_settings().vizflow_ai_device),
                "weights_loaded": self._forecaster is not None,
            }
        except (ImportError, ProviderError) as exc:
            return {"ok": False, "provider": self.name, "detail": str(exc)}

    def manifest(self):
        import torch

        return {
            "provider": self.name,
            "package_version": importlib.metadata.version("timesfm"),
            "torch_version": torch.__version__,
            "checkpoint": self.checkpoint,
            "checkpoint_revision": MODEL_REVISION,
            "preprocessing": "native",
            "device": f"PyTorch/{self.device}",
            "os": platform.system(),
            "architecture": platform.machine(),
            "license_use": "non-commercial, non-production only",
        }
