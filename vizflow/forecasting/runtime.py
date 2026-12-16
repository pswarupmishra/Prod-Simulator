"""Lazy backend selection: importing the API must not import GPU libraries."""

import importlib.util
import platform
from pathlib import Path

from ..config import get_settings
from .base import ProviderError

MODEL_REPO = "google/timesfm-3.0-pytorch"
MODEL_REVISION = "297aa8f81ab7e152fa70c00de64e2da596d50572"


def choose_backend(system=None, machine=None, requested=None, mlx_available=None):
    system, machine = system or platform.system(), machine or platform.machine()
    requested = requested or get_settings().vizflow_ai_backend
    apple = system == "Darwin" and machine.lower() in {"arm64", "aarch64"}
    if requested not in {"auto", "mlx", "torch"}:
        raise ProviderError("VIZFLOW_AI_BACKEND must be auto, mlx or torch.")
    if requested == "mlx":
        if not apple:
            raise ProviderError(
                "The selected backend requires Apple Silicon. Use VIZFLOW_AI_BACKEND=auto or torch."
            )
        return "mlx"
    if requested == "torch":
        return "torch"
    if mlx_available is None:
        mlx_available = importlib.util.find_spec("mlx") is not None if apple else False
    return "mlx" if apple and mlx_available else "torch"


def resolve_checkpoint(configured=None):
    settings = get_settings()
    path = configured or settings.vizflow_model_checkpoint or settings.timesfm_checkpoint
    if path:
        resolved = Path(path).expanduser()
        if not resolved.exists():
            raise ProviderError(
                "Configured model checkpoint is missing on this machine. Set VIZFLOW_MODEL_CHECKPOINT to a local directory or clear the old path to use the model cache."
            )
        return str(resolved)
    try:
        from huggingface_hub import snapshot_download

        return snapshot_download(
            MODEL_REPO,
            revision=MODEL_REVISION,
            local_files_only=not settings.vizflow_model_allow_download,
        )
    except Exception as exc:
        raise ProviderError(
            "Model weights are unavailable. Prepare the local model cache or enable VIZFLOW_MODEL_ALLOW_DOWNLOAD=true. See the setup guide."
        ) from exc


def create_provider():
    if choose_backend() == "mlx":
        from .timesfm3_mlx import TimesFM3MlxProvider

        return TimesFM3MlxProvider()
    from .timesfm3_torch import TimesFM3TorchProvider

    return TimesFM3TorchProvider()
