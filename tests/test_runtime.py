import sys
from types import SimpleNamespace

import pytest

from vizflow.config import get_settings
from vizflow.forecasting.base import ProviderError
from vizflow.forecasting.runtime import choose_backend, resolve_checkpoint
from vizflow.forecasting.timesfm3_torch import TimesFM3TorchProvider, choose_device


@pytest.mark.parametrize(
    "system,machine,mlx,expected",
    [
        ("Darwin", "arm64", True, "mlx"),
        ("Darwin", "arm64", False, "torch"),
        ("Darwin", "x86_64", True, "torch"),
        ("Linux", "x86_64", True, "torch"),
        ("Linux", "aarch64", True, "torch"),
        ("Windows", "AMD64", True, "torch"),
    ],
)
def test_backend_selection_without_importing_gpu_libraries(system, machine, mlx, expected):
    assert choose_backend(system, machine, "auto", mlx) == expected


def test_forced_apple_backend_rejects_linux():
    with pytest.raises(ProviderError):
        choose_backend("Linux", "x86_64", "mlx")


@pytest.mark.parametrize(
    "available,requested,expected",
    [(True, "auto", "cuda"), (False, "auto", "cpu"), (True, "cpu", "cpu")],
)
def test_device_selection(available, requested, expected):
    torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: available))
    assert choose_device(torch, requested) == expected
    if not available:
        with pytest.raises(ProviderError):
            choose_device(torch, "cuda")


def test_missing_explicit_checkpoint_has_actionable_error(tmp_path):
    with pytest.raises(ProviderError, match="this machine"):
        resolve_checkpoint(str(tmp_path / "missing"))


def test_torch_loader_uses_local_weights_and_auto_device(monkeypatch, tmp_path):
    from vizflow.forecasting import timesfm3_torch

    captured = {}

    class Config:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    fake_module = SimpleNamespace(
        ModelConfig=Config, TimesFM3Forecaster=lambda config: SimpleNamespace(config=config)
    )
    monkeypatch.setitem(
        sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
    )
    monkeypatch.setitem(sys.modules, "timesfm3.torch.timesfm3_forecaster", fake_module)
    monkeypatch.setattr(timesfm3_torch, "resolve_checkpoint", lambda path: str(tmp_path))
    monkeypatch.setattr(get_settings(), "vizflow_ai_device", "auto")
    provider = TimesFM3TorchProvider()
    assert provider._load() is provider._load()
    assert captured == {"checkpoint_path": str(tmp_path), "local_files_only": True, "device": "cpu"}
