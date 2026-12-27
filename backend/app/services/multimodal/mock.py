"""Deterministic adapters for offline tests and synthetic demonstrations."""

from __future__ import annotations

import hashlib
import math
import time

from app.services.multimodal.contracts import (
    EmbeddingInput,
    EmbeddingResult,
    LanguageInput,
    LanguageResult,
    SpeechInput,
    SpeechResult,
    VisionInput,
    VisionResult,
)

MOCK_REVISION = "fixture-v1"


class MockSpeechRecognizer:
    """Return a configured transcript and never inspect or persist audio bytes."""

    def __init__(self, transcript: str = "Synthetic audio transcript for review.") -> None:
        self.transcript = transcript
        self.loaded = False

    async def transcribe(self, request: SpeechInput) -> SpeechResult:
        start = time.perf_counter()
        return SpeechResult(
            evidence_id=request.evidence_id,
            model_identifier="mock://speech",
            model_revision=MOCK_REVISION,
            language=request.language,
            transcript=self.transcript,
            limitations=["Synthetic mock output; it is not an audio transcription."],
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self.loaded = False


class MockLanguageProcessor:
    """Echo source text as one attributed detail without interpreting it."""

    def __init__(self) -> None:
        self.loaded = False

    async def extract(self, request: LanguageInput) -> LanguageResult:
        start = time.perf_counter()
        fact = {
            "field": "other_reported_detail",
            "value": request.source_text,
            "source_text": request.source_text,
            "start_offset": 0,
            "end_offset": len(request.source_text),
            "evidence_id": request.evidence_id,
            "verified_by_patient": False,
        }
        return LanguageResult(
            evidence_id=request.evidence_id,
            model_identifier="mock://language",
            model_revision=MOCK_REVISION,
            source_text=request.source_text,
            facts=[fact],
            limitations=["Synthetic mock output; no clinical interpretation was performed."],
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self.loaded = False


class MockVisionProcessor:
    """Return no image finding unless an explicit synthetic fixture is supplied."""

    def __init__(self, descriptions: tuple[str, ...] = ()) -> None:
        self.descriptions = descriptions
        self.loaded = False

    async def inspect(self, request: VisionInput) -> VisionResult:
        start = time.perf_counter()
        observations = [
            {
                "characteristic": "other_visible_characteristic",
                "description": item,
                "certainty": "clear",
            }
            for item in self.descriptions
        ]
        return VisionResult(
            evidence_id=request.evidence_id,
            model_identifier="mock://vision",
            model_revision=MOCK_REVISION,
            observations=observations,
            limitations=[
                "Synthetic mock output; no image was inspected.",
                "A photograph cannot establish an internal injury or clinical urgency.",
            ],
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    async def unload(self) -> None:
        self.loaded = False


class MockEmbeddingProvider:
    """Stable signed token-hash vectors for deterministic tests, not semantic use."""

    def __init__(self, dimensions: int = 64) -> None:
        if dimensions < 8:
            raise ValueError("mock embedding dimensions must be at least 8")
        self.dimensions = dimensions
        self.loaded = False

    async def embed(self, request: EmbeddingInput) -> EmbeddingResult:
        vectors: list[list[float]] = []
        for text in request.texts:
            vector = [0.0] * self.dimensions
            for token in text.casefold().split():
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=16).digest()
                index = int.from_bytes(digest[:8], "big") % self.dimensions
                sign = 1.0 if digest[8] & 1 else -1.0
                vector[index] += sign
            norm = math.sqrt(sum(item * item for item in vector))
            if norm:
                vector = [item / norm for item in vector]
            vectors.append(vector)
        return EmbeddingResult(
            model_identifier="mock://token-hash",
            model_revision=MOCK_REVISION,
            vectors=vectors,
        )

    async def unload(self) -> None:
        self.loaded = False
