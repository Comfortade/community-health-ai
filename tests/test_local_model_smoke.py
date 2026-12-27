"""Opt-in smoke checks for a locally converted Qwen MLX checkpoint."""

import os

import pytest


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
