"""Platform and optional runtime selection for local model inference."""

from __future__ import annotations

import importlib.util
import json
import platform
import subprocess
import sys
from dataclasses import dataclass
from typing import Literal

RuntimeName = Literal["mlx", "transformers"]


class RuntimeUnavailableError(RuntimeError):
    """A requested local inference runtime or device is not usable here."""


@dataclass(frozen=True)
class RuntimeSelection:
    """Resolved local inference runtime and execution device."""

    runtime: RuntimeName
    device: str


def select_runtime(
    requested_runtime: str,
    requested_device: str,
    *,
    system: str,
    machine: str,
    mlx_available: bool,
    transformers_available: bool,
    torch_devices: tuple[str, ...],
) -> RuntimeSelection:
    """Select only an installed runtime and a compatible device."""
    arm_mac = system == "Darwin" and machine.casefold() in {"arm64", "aarch64"}
    runtime = requested_runtime
    if runtime == "auto":
        if requested_device in {"cpu", "cuda", "mps"}:
            runtime = "transformers"
        elif arm_mac and mlx_available:
            runtime = "mlx"
        elif transformers_available:
            runtime = "transformers"
        else:
            raise RuntimeUnavailableError(
                "no local inference runtime is installed; install the inference-mlx or "
                "inference-transformers extra, or select INFERENCE_MODE=mock explicitly"
            )

    if runtime == "mlx":
        if not arm_mac:
            raise RuntimeUnavailableError(
                "MLX inference requires native Apple Silicon macOS; select the Transformers "
                "runtime for CPU or compatible NVIDIA CUDA devices"
            )
        if not mlx_available:
            raise RuntimeUnavailableError(
                "the MLX runtime is not installed; run `uv sync --extra inference-mlx`"
            )
        if requested_device not in {"auto", "mps"}:
            raise RuntimeUnavailableError(
                f"MLX cannot use the requested {requested_device!r} device; choose auto or mps"
            )
        return RuntimeSelection(runtime="mlx", device="metal")

    if runtime != "transformers":
        raise RuntimeUnavailableError(f"unsupported inference runtime: {runtime!r}")
    if not transformers_available:
        raise RuntimeUnavailableError(
            "PyTorch and Transformers are unavailable; run `uv sync --extra "
            "inference-transformers`"
        )

    if requested_device == "auto":
        device = next((item for item in ("cuda", "mps", "cpu") if item in torch_devices), None)
    else:
        device = requested_device if requested_device in torch_devices else None
    if device is None:
        available = ", ".join(torch_devices) or "none"
        raise RuntimeUnavailableError(
            f"requested device {requested_device!r} is unavailable; detected devices: {available}"
        )
    return RuntimeSelection(runtime="transformers", device=device)


def resolve_runtime(requested_runtime: str, requested_device: str) -> RuntimeSelection:
    """Inspect installed runtimes and hardware without loading any model weights."""
    mlx_available = all(
        _has_module(module) for module in ("mlx", "mlx_whisper", "mlx_lm", "mlx_vlm")
    )
    system = platform.system()
    machine = platform.machine()
    if (
        requested_runtime == "auto"
        and requested_device == "auto"
        and system == "Darwin"
        and machine.casefold() in {"arm64", "aarch64"}
        and mlx_available
    ):
        return RuntimeSelection(runtime="mlx", device="metal")
    transformers_available = _has_module("torch") and _has_module("transformers")
    torch_devices: tuple[str, ...] = ()
    torch_probe_issue = ""
    if transformers_available:
        torch_devices = _probe_torch_devices()
        if not torch_devices:
            transformers_available = False
            torch_probe_issue = (
                "PyTorch is installed but could not initialize on this Python/platform; "
                "install a compatible PyTorch build and verify its CPU/CUDA support"
            )
    try:
        return select_runtime(
            requested_runtime,
            requested_device,
            system=system,
            machine=machine,
            mlx_available=mlx_available,
            transformers_available=transformers_available,
            torch_devices=torch_devices,
        )
    except RuntimeUnavailableError as exc:
        if torch_probe_issue and requested_runtime in {"auto", "transformers"}:
            raise RuntimeUnavailableError(torch_probe_issue) from exc
        raise


def _probe_torch_devices() -> tuple[str, ...]:
    """Probe PyTorch in a child process so a broken native wheel cannot abort FastAPI."""
    probe = (
        "import json, torch; devices=['cpu']; "
        "devices.insert(0, 'cuda') if torch.cuda.is_available() else None; "
        "mps=getattr(torch.backends, 'mps', None); "
        "devices.insert(0, 'mps') if mps is not None and mps.is_available() else None; "
        "print(json.dumps(devices))"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-c", probe],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        value = json.loads(result.stdout.strip().splitlines()[-1])
        return tuple(device for device in value if device in {"cpu", "cuda", "mps"})
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, IndexError):
        return ()


def available_torch_devices(torch: object) -> tuple[str, ...]:
    """List usable PyTorch devices in preferred order without allocating tensors."""
    detected = ["cpu"]
    if torch.cuda.is_available():  # type: ignore[attr-defined]
        detected.insert(0, "cuda")
    mps = getattr(torch.backends, "mps", None)  # type: ignore[attr-defined]
    if mps is not None and mps.is_available():
        detected.insert(0, "mps")
    return tuple(detected)


def inference_runtime_status(mode: str, runtime: str, device: str) -> dict[str, str | bool]:
    """Return non-sensitive runtime status suitable for the status API."""
    if mode == "mock":
        return {
            "inference_runtime": "mock",
            "inference_device": "none",
            "inference_ready": True,
            "inference_issue": "",
        }
    try:
        selection = resolve_runtime(runtime, device)
    except RuntimeUnavailableError as exc:
        return {
            "inference_runtime": "unavailable",
            "inference_device": "none",
            "inference_ready": False,
            "inference_issue": str(exc),
        }
    return {
        "inference_runtime": selection.runtime,
        "inference_device": selection.device,
        "inference_ready": True,
        "inference_issue": "",
    }


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False
