"""Portable PyTorch/Transformers adapters for approved model families.

Imports are lazy so the FastAPI app and mock workflows do not require PyTorch,
Transformers, CUDA or MLX. Weights are loaded from local pinned snapshots only.
"""

from __future__ import annotations

import asyncio
import gc
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

from app.services.multimodal.adapters import (
    MEDGEMMA_ID,
    QWEN_ID,
    WHISPER_ENGLISH_ID,
    WHISPER_PIDGIN_ID,
    _json_payload,
    _language_prompt,
    _read_wav_16khz_mono,
    _validated_extracted_facts,
)
from app.services.multimodal.contracts import (
    LanguageInput,
    LanguageResult,
    SpeechInput,
    SpeechResult,
    VisionInput,
    VisionResult,
)

ModelLoader = Callable[[str, str], tuple[Any, Any]]
TextGenerator = Callable[[Any, Any, str, str], str]
ImageGenerator = Callable[[Any, Any, str, Path, str], str]
SpeechGenerator = Callable[[Any, Any, Any, str, str], str]


class TransformersWhisperRecognizer:
    """Approved Whisper checkpoints using PyTorch and Transformers on CPU/CUDA/MPS."""

    def __init__(
        self,
        model_path: Path,
        model_identifier: str,
        model_revision: str,
        *,
        device: str,
        loader: ModelLoader | None = None,
        generate_fn: SpeechGenerator | None = None,
    ) -> None:
        self.model_path = model_path
        self.model_identifier = model_identifier
        self.model_revision = model_revision
        self.device = device
        self._loader = loader
        self._generate_fn = generate_fn
        self._model: Any | None = None
        self._processor: Any | None = None

    async def transcribe(self, request: SpeechInput) -> SpeechResult:
        if not self.model_path.is_dir():
            raise RuntimeError("configured local Transformers speech model is unavailable")
        audio_path = Path(request.file_path)
        if not audio_path.is_file():
            raise RuntimeError("private audio evidence is unavailable")
        if request.language not in {"en", "pcm"}:
            raise ValueError("speech language is not supported")
        if audio_path.suffix.casefold() != ".wav":
            raise RuntimeError("portable Transformers speech currently requires WAV audio")
        await self._ensure_loaded()
        start = time.perf_counter()
        audio = await asyncio.to_thread(_read_wav_16khz_mono, audio_path)
        transcript = await asyncio.to_thread(
            self._generate, audio, request.language
        )
        transcript = transcript.strip()
        if not transcript:
            raise ValueError("speech provider returned an empty transcript")
        limitations = ["Speech recognition can mishear accents, low-resource speech and noise."]
        if request.language == "pcm":
            limitations.append("Nigerian Pidgin recognition needs patient confirmation.")
        return SpeechResult(
            evidence_id=request.evidence_id,
            model_identifier=self.model_identifier,
            model_revision=self.model_revision,
            language=request.language,
            transcript=transcript,
            segments=[],
            limitations=limitations,
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self._model = None
        self._processor = None
        await _release_torch_device(self.device)

    async def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        loader = self._loader or _load_whisper
        self._model, self._processor = await asyncio.to_thread(
            loader, str(self.model_path), self.device
        )

    def _generate(self, audio: Any, language: str) -> str:
        if self._model is None or self._processor is None:
            raise RuntimeError("Transformers Whisper model is not loaded")
        if self._generate_fn:
            return self._generate_fn(self._model, self._processor, audio, language, self.device)
        import torch

        features = self._processor(
            audio, sampling_rate=16000, return_tensors="pt"
        ).input_features
        features = features.to(device=self.device, dtype=self._model.dtype)
        generation: dict[str, Any] = {"max_new_tokens": 256}
        if language == "en":
            generation["forced_decoder_ids"] = self._processor.get_decoder_prompt_ids(
                language="english", task="transcribe"
            )
        with torch.inference_mode():
            output = self._model.generate(features, **generation)
        return str(self._processor.batch_decode(output, skip_special_tokens=True)[0])


class TransformersQwenLanguageProcessor:
    """Use the approved Qwen3.5-2B Transformers-format multimodal checkpoint."""

    def __init__(
        self,
        model_path: Path,
        *,
        model_revision: str,
        device: str,
        loader: ModelLoader | None = None,
        generate_fn: TextGenerator | None = None,
    ) -> None:
        self.model_path = model_path
        self.model_revision = model_revision
        self.device = device
        self._loader = loader
        self._generate_fn = generate_fn
        self._model: Any | None = None
        self._processor: Any | None = None

    async def extract(self, request: LanguageInput) -> LanguageResult:
        await self._ensure_loaded()
        start = time.perf_counter()
        response = await asyncio.to_thread(self._generate, _language_prompt(request))
        payload = _json_payload(response)
        facts, alignment_warnings = _validated_extracted_facts(payload, request)
        clarification_values = payload.get("needs_clarification", [])
        needs_clarification = (
            [item for item in clarification_values if isinstance(item, str)]
            if isinstance(clarification_values, list)
            else []
        )
        return LanguageResult(
            evidence_id=request.evidence_id,
            model_identifier=QWEN_ID,
            model_revision=self.model_revision,
            source_text=request.source_text,
            facts=facts,
            needs_clarification=needs_clarification,
            limitations=[
                "Extracted evidence is unverified and is not a clinical assessment.",
                *alignment_warnings,
            ],
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self._model = None
        self._processor = None
        await _release_torch_device(self.device)

    async def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        if not self.model_path.is_dir():
            raise RuntimeError("configured local Qwen Transformers model is unavailable")
        loader = self._loader or _load_multimodal_causal_model
        self._model, self._processor = await asyncio.to_thread(
            loader, str(self.model_path), self.device
        )

    def _generate(self, prompt: str) -> str:
        if self._model is None or self._processor is None:
            raise RuntimeError("Transformers Qwen model is not loaded")
        if self._generate_fn:
            return self._generate_fn(self._model, self._processor, prompt, self.device)
        import torch

        messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
        inputs = self._processor.apply_chat_template(
            messages,
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        ).to(self.device)
        input_length = inputs["input_ids"].shape[-1]
        with torch.inference_mode():
            output = self._model.generate(**inputs, max_new_tokens=350, do_sample=False)
        return str(self._processor.decode(output[0][input_length:], skip_special_tokens=True))


class TransformersMedGemmaVisionProcessor:
    """Extract visible image characteristics with approved MedGemma 1.5 4B."""

    def __init__(
        self,
        model_path: Path,
        *,
        model_revision: str,
        device: str,
        loader: ModelLoader | None = None,
        generate_fn: ImageGenerator | None = None,
    ) -> None:
        self.model_path = model_path
        self.model_revision = model_revision
        self.device = device
        self._loader = loader
        self._generate_fn = generate_fn
        self._model: Any | None = None
        self._processor: Any | None = None

    async def inspect(self, request: VisionInput) -> VisionResult:
        if not self.model_path.is_dir():
            raise RuntimeError("configured local gated vision model is unavailable")
        image_path = Path(request.file_path)
        if not image_path.is_file():
            raise RuntimeError("private image evidence is unavailable")
        await self._ensure_loaded()
        prompt = (
            "Report only directly visible image evidence. Never infer a diagnosis, injury, "
            "cause or urgency. Return exactly one JSON object, without markdown, with this "
            'shape: {"observations":[],"limitations":["Image cannot show internal injury."]}. '
            "Each observation must contain a characteristic code, short description and "
            "certainty. Allowed characteristic codes: visible_skin_color_change, "
            "visible_open_skin_area, visible_swelling_or_shape_change, visible_bruising, "
            "visible_bleeding, image_quality, other_visible_characteristic. Certainty is "
            "clear or uncertain. Report image quality limits when they affect visibility."
        )
        start = time.perf_counter()
        response = await asyncio.to_thread(self._generate, prompt, image_path)
        payload = _json_payload(response)
        return VisionResult(
            evidence_id=request.evidence_id,
            model_identifier=MEDGEMMA_ID,
            model_revision=self.model_revision,
            observations=payload.get("observations", []),
            limitations=payload.get("limitations")
            or ["Image-only evidence cannot establish internal injury or clinical urgency."],
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self._model = None
        self._processor = None
        await _release_torch_device(self.device)

    async def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        loader = self._loader or _load_multimodal_causal_model
        self._model, self._processor = await asyncio.to_thread(
            loader, str(self.model_path), self.device
        )

    def _generate(self, prompt: str, image_path: Path) -> str:
        if self._model is None or self._processor is None:
            raise RuntimeError("Transformers MedGemma model is not loaded")
        if self._generate_fn:
            return self._generate_fn(self._model, self._processor, prompt, image_path, self.device)
        import torch

        with Image.open(image_path) as image:
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": image.convert("RGB")},
                        {"type": "text", "text": prompt},
                    ],
                }
            ]
            inputs = self._processor.apply_chat_template(
                messages,
                add_generation_prompt=True,
                tokenize=True,
                return_dict=True,
                return_tensors="pt",
            ).to(self.device)
        input_length = inputs["input_ids"].shape[-1]
        with torch.inference_mode():
            output = self._model.generate(**inputs, max_new_tokens=300, do_sample=False)
        return str(self._processor.decode(output[0][input_length:], skip_special_tokens=True))


def _load_whisper(model_path: str, device: str) -> tuple[Any, Any]:
    try:
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    except Exception as exc:
        raise RuntimeError("PyTorch Transformers speech dependencies are unavailable") from exc
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        model_path,
        torch_dtype=_torch_dtype(torch, device),
        low_cpu_mem_usage=True,
        local_files_only=True,
    )
    model.to(device).eval()
    processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
    return model, processor


def _load_multimodal_causal_model(model_path: str, device: str) -> tuple[Any, Any]:
    try:
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor
    except Exception as exc:
        raise RuntimeError("PyTorch Transformers multimodal dependencies are unavailable") from exc
    model = AutoModelForMultimodalLM.from_pretrained(
        model_path,
        torch_dtype=_torch_dtype(torch, device),
        low_cpu_mem_usage=True,
        local_files_only=True,
    )
    model.to(device).eval()
    processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
    return model, processor


def _torch_dtype(torch: Any, device: str) -> Any:
    if device == "cpu":
        return torch.float32
    if device == "cuda" and torch.cuda.is_bf16_supported():
        return torch.bfloat16
    return torch.float16


async def _release_torch_device(device: str) -> None:
    if device not in {"cuda", "mps"}:
        gc.collect()
        return
    gc.collect()
    try:
        import torch

        if device == "cuda":
            torch.cuda.empty_cache()
        elif device == "mps":
            torch.mps.empty_cache()
    except (ImportError, AttributeError, RuntimeError):
        pass


__all__ = [
    "TransformersMedGemmaVisionProcessor",
    "TransformersQwenLanguageProcessor",
    "TransformersWhisperRecognizer",
    "WHISPER_ENGLISH_ID",
    "WHISPER_PIDGIN_ID",
]
