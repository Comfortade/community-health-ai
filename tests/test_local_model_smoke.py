"""Opt-in smoke checks for local Qwen and MedGemma MLX checkpoints."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import pytest
from app.services.multimodal.adapters import LocalMedGemmaVisionProcessor
from app.services.multimodal.contracts import VisionInput
from PIL import Image


@pytest.mark.local_model
def test_local_qwen_checkpoint_generates_text() -> None:
    model_path = os.environ.get("CHAI_QWEN_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_QWEN_MLX_PATH to an approved local MLX checkpoint")

    mlx_lm = pytest.importorskip("mlx_lm")
    model, tokenizer = mlx_lm.load(model_path)
    output = mlx_lm.generate(
        model,
        tokenizer,
        prompt='Return only the word "ready".',
        max_tokens=8,
    )
    assert isinstance(output, str)
    assert output.strip()


@pytest.mark.local_model
def test_local_medgemma_checkpoint_extracts_visible_evidence(tmp_path) -> None:
    model_path = os.environ.get("CHAI_MEDGEMMA_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_MEDGEMMA_MLX_PATH to the approved local MLX checkpoint")

    image_path = tmp_path / "synthetic.png"
    Image.new("RGB", (96, 96), color=(120, 90, 80)).save(image_path)
    processor = LocalMedGemmaVisionProcessor(
        Path(model_path),
        model_revision="762746b7a72b0b68dd8fa3f9aea5dc3980674d23",
    )
    result = asyncio.run(
        processor.inspect(
            VisionInput(
                evidence_id=uuid4(),
                file_path=str(image_path),
                media_type="image/png",
            )
        )
    )
    assert result.model_identifier == "google/medgemma-1.5-4b-it"
    assert result.observations
    assert result.limitations
