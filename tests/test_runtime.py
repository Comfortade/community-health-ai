"""Deterministic checks for runtime and device selection without model downloads."""

import pytest
from app.services.multimodal.runtime import RuntimeUnavailableError, select_runtime


def test_auto_prefers_mlx_only_on_native_apple_silicon_when_requested_device_is_auto() -> None:
    selection = select_runtime(
        "auto",
        "auto",
        system="Darwin",
        machine="arm64",
        mlx_available=True,
        transformers_available=True,
        torch_devices=("mps", "cpu"),
    )

    assert (selection.runtime, selection.device) == ("mlx", "metal")


def test_auto_selects_portable_transformers_on_linux_cpu() -> None:
    selection = select_runtime(
        "auto",
        "auto",
        system="Linux",
        machine="x86_64",
        mlx_available=False,
        transformers_available=True,
        torch_devices=("cpu",),
    )

    assert (selection.runtime, selection.device) == ("transformers", "cpu")


def test_explicit_cuda_is_never_replaced_by_cpu_or_mock() -> None:
    with pytest.raises(RuntimeUnavailableError, match="requested device 'cuda' is unavailable"):
        select_runtime(
            "transformers",
            "cuda",
            system="Linux",
            machine="x86_64",
            mlx_available=False,
            transformers_available=True,
            torch_devices=("cpu",),
        )


def test_explicit_mlx_on_non_apple_platform_reports_unsupported_configuration() -> None:
    with pytest.raises(RuntimeUnavailableError, match="native Apple Silicon macOS"):
        select_runtime(
            "mlx",
            "auto",
            system="Linux",
            machine="x86_64",
            mlx_available=True,
            transformers_available=True,
            torch_devices=("cpu",),
        )


def test_missing_optional_runtimes_report_actionable_error() -> None:
    with pytest.raises(RuntimeUnavailableError, match="no local inference runtime is installed"):
        select_runtime(
            "auto",
            "auto",
            system="Windows",
            machine="AMD64",
            mlx_available=False,
            transformers_available=False,
            torch_devices=(),
        )
