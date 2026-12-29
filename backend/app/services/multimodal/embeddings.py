"""Local multilingual E5 embeddings with query/passage formatting and portable devices."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.services.multimodal.contracts import EmbeddingInput, EmbeddingResult
from app.services.multimodal.runtime import available_torch_devices

E5_MODEL_ID = "intfloat/multilingual-e5-small"
E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
E5_DIMENSIONS = 384
E5_MAX_LENGTH = 512


class LocalE5EmbeddingProvider:
    """Generate normalized E5 vectors on CPU, NVIDIA CUDA, or Apple MPS."""

    def __init__(
        self,
        model_path: Path,
        *,
        model_revision: str = E5_REVISION,
        device: str | None = None,
        loader: Callable[[str, str | None], tuple[Any, Any, str]] | None = None,
    ) -> None:
        self.model_path = model_path
        self.model_revision = model_revision
        self.requested_device = device
        self._loader = loader
        self._model: Any | None = None
        self._tokenizer: Any | None = None
        self._device: str | None = None

    async def embed(self, request: EmbeddingInput) -> EmbeddingResult:
        await self._ensure_loaded()
        vectors = await asyncio.to_thread(self._embed_sync, request)
        return EmbeddingResult(
            model_identifier=E5_MODEL_ID,
            model_revision=self.model_revision,
            vectors=vectors,
        )

    async def unload(self) -> None:
        """Release model references and clear the MPS allocator cache when used."""
        used_mps = self._device == "mps"
        used_cuda = self._device == "cuda"
        self._model = None
        self._tokenizer = None
        self._device = None
        if used_mps or used_cuda:
            try:
                import torch

                if used_mps:
                    torch.mps.empty_cache()
                else:
                    torch.cuda.empty_cache()
            except (AttributeError, RuntimeError):
                pass

    async def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        if not self.model_path.is_dir():
            raise RuntimeError("configured local E5 model directory is unavailable")
        loader = self._loader or _load_e5
        self._model, self._tokenizer, self._device = await asyncio.to_thread(
            loader, str(self.model_path), self.requested_device
        )

    def _embed_sync(self, request: EmbeddingInput) -> list[list[float]]:
        import torch
        import torch.nn.functional as functional

        formatted = [_format_text(text, request.task) for text in request.texts]
        encoded = self._tokenizer(
            formatted,
            max_length=E5_MAX_LENGTH,
            padding=True,
            truncation=True,
            return_tensors="pt",
        )
        encoded = {name: tensor.to(self._device) for name, tensor in encoded.items()}
        with torch.inference_mode():
            output = self._model(**encoded)
            hidden = output.last_hidden_state
            mask = encoded["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
            normalized = functional.normalize(pooled, p=2, dim=1)
        vectors = normalized.detach().to("cpu").tolist()
        for vector in vectors:
            norm = math.sqrt(sum(value * value for value in vector))
            if len(vector) != E5_DIMENSIONS or not math.isfinite(norm) or abs(norm - 1) > 1e-4:
                raise ValueError("E5 returned an invalid normalized 384-dimensional vector")
        return vectors


def _format_text(text: str, task: str) -> str:
    """Apply exactly the E5 retrieval prefix without duplicating a prior prefix."""
    value = text.strip()
    if not value:
        raise ValueError("embedding text must not be empty")
    for prefix in ("query:", "passage:"):
        if value.casefold().startswith(prefix):
            value = value[len(prefix) :].lstrip()
            break
    return f"{task}: {value}"


def _load_e5(model_path: str, requested_device: str | None) -> tuple[Any, Any, str]:
    """Load only local pinned files and choose a requested available device."""
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
    except Exception as exc:
        raise RuntimeError("local E5 inference dependencies are unavailable") from exc

    available = available_torch_devices(torch)
    if requested_device in (None, "auto"):
        device = available[0]
    elif requested_device in available:
        device = requested_device
    else:
        raise RuntimeError(
            f"requested E5 device {requested_device!r} is unavailable; "
            f"detected devices: {', '.join(available)}"
        )
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    model = AutoModel.from_pretrained(model_path, local_files_only=True)
    model.eval()
    model.to(device)
    return model, tokenizer, device
