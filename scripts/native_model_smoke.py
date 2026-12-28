"""Convert approved local Whisper checkpoints and run native MLX smoke tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"
HF_CACHE = TOOLS / "hf-cache"
CONVERTER_REVISION = "796f5b53cab69a3d48a44233ce21aae889e94a08"
CONVERTER_URL = (
    "https://raw.githubusercontent.com/ml-explore/mlx-examples/"
    f"{CONVERTER_REVISION}/whisper/convert.py"
)
CONVERTER_PATH = TOOLS / f"mlx-whisper-convert-{CONVERTER_REVISION}.py"
PYTHON = ROOT / ".venv/bin/python"

WHISPER_MODELS = (
    (
        "english-whisper",
        HF_CACHE
        / "models--openai--whisper-small/snapshots/"
        "973afd24965f72e36ca33b3055d56a652f456b4d",
    ),
    (
        "african-voices-naija-small",
        HF_CACHE
        / "models--Africanvoice--african_voices_naija_small/snapshots/"
        "8d67396f7e2ab94181eb8c63b62115b2246b8299",
    ),
)


def _ensure_converter() -> None:
    """Fetch only the pinned official converter source, never model weights."""
    if CONVERTER_PATH.is_file():
        return
    CONVERTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    partial = CONVERTER_PATH.with_suffix(".py.incomplete")
    with urlopen(CONVERTER_URL, timeout=60) as response, partial.open("wb") as target:
        while chunk := response.read(1024 * 1024):
            target.write(chunk)
    partial.replace(CONVERTER_PATH)


def _convert_whisper(name: str, source: Path) -> Path:
    """Idempotently convert one approved HF snapshot into ignored MLX storage."""
    output = TOOLS / "native-mlx" / name
    weights = output / "weights.safetensors"
    if weights.is_file() and (output / "config.json").is_file():
        return output
    if not (source / "model.safetensors").is_file():
        raise FileNotFoundError(f"approved local source weights missing for {name}")

    subprocess.run(
        [
            str(PYTHON),
            str(CONVERTER_PATH),
            "--torch-name-or-path",
            str(source),
            "--mlx-path",
            str(output),
            "--dtype",
            "float16",
        ],
        cwd=ROOT,
        check=True,
    )
    generated = output / "model.safetensors"
    if generated.is_file() and not weights.exists():
        generated.replace(weights)
    if not weights.is_file() or not (output / "config.json").is_file():
        raise RuntimeError(f"Whisper conversion did not produce MLX files for {name}")
    return output


def _run_test(test_name: str, environment_name: str, model_path: Path) -> int:
    """Run one model test in its own fresh process for meaningful peak RSS."""
    environment = os.environ.copy()
    environment[environment_name] = str(model_path)
    command = [
        str(PYTHON),
        "-m",
        "pytest",
        "-s",
        "-q",
        "tests/test_local_model_smoke.py",
        "-k",
        test_name,
    ]
    print(f"\n=== Native model check: {test_name} ===", flush=True)
    result = subprocess.run(command, cwd=ROOT, env=environment, check=False)
    return result.returncode


def main() -> int:
    """Convert the two pinned Whisper files, then test five approved models serially."""
    _ensure_converter()
    whisper_paths = {
        name: _convert_whisper(name, source) for name, source in WHISPER_MODELS
    }
    medgemma = (
        HF_CACHE
        / "models--mlx-community--medgemma-1.5-4b-it-4bit/snapshots/"
        "762746b7a72b0b68dd8fa3f9aea5dc3980674d23"
    )
    qwen = (
        HF_CACHE
        / "models--Qwen--Qwen3.5-2B/snapshots/"
        "15852e8c16360a2fea060d615a32b45270f8a8fc"
    )
    test_specs = (
        (
            "native_english_whisper_small",
            "CHAI_WHISPER_EN_MLX_PATH",
            whisper_paths["english-whisper"],
        ),
        (
            "native_african_voices_naija_small",
            "CHAI_WHISPER_PCM_MLX_PATH",
            whisper_paths["african-voices-naija-small"],
        ),
        ("native_qwen3_5_2b", "CHAI_QWEN_MLX_PATH", qwen),
        ("native_medgemma_1_5_4b", "CHAI_MEDGEMMA_MLX_PATH", medgemma),
        (
            "native_multilingual_e5_small",
            "CHAI_E5_MODEL_PATH",
            HF_CACHE
            / "models--intfloat--multilingual-e5-small/snapshots/"
            "614241f622f53c4eeff9890bdc4f31cfecc418b3",
        ),
    )

    failures: list[str] = []
    for test_name, environment_name, model_path in test_specs:
        if not model_path.is_dir():
            failures.append(f"{test_name}: pinned local checkpoint is missing")
            continue
        if _run_test(test_name, environment_name, model_path):
            failures.append(test_name)
    if failures:
        print("\nNative model checks failed: " + ", ".join(failures), file=sys.stderr)
        return 1
    print("\nAll five native model checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
