"""Validated contracts shared by local model providers and deterministic mocks."""

from __future__ import annotations

from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SpeechInput(BaseModel):
    """Audio reference and the patient-selected language for recognition."""

    evidence_id: UUID
    file_path: str
    language: Literal["en", "pcm"]
    media_type: str


class SpeechSegment(BaseModel):
    """One optional time-bounded transcript segment."""

    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def end_follows_start(self) -> SpeechSegment:
        if self.end_seconds < self.start_seconds:
            raise ValueError("segment end must be at or after its start")
        return self


class SpeechResult(BaseModel):
    """Raw ASR output, retained unchanged until patient confirmation."""

    evidence_id: UUID
    model_identifier: str
    model_revision: str
    language: Literal["en", "pcm"]
    transcript: str
    segments: list[SpeechSegment] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    latency_ms: float = Field(ge=0)


class TranscriptCorrection(BaseModel):
    """Explicit patient confirmation/correction without overwriting ASR text."""

    evidence_id: UUID
    asr_transcript: str
    patient_transcript: str
    patient_confirmed: bool


class ExtractedFact(BaseModel):
    """A model-extracted statement tied to an exact source substring."""

    field: Literal[
        "body_location",
        "reported_symptom",
        "mechanism",
        "onset",
        "duration",
        "functional_effect",
        "other_reported_detail",
    ]
    value: str = Field(min_length=1, max_length=1000)
    source_text: str = Field(min_length=1, max_length=100_000)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    evidence_id: UUID
    verified_by_patient: bool = False

    @model_validator(mode="after")
    def source_span_matches(self) -> ExtractedFact:
        if self.end_offset <= self.start_offset:
            raise ValueError("source span must be non-empty")
        if self.end_offset > len(self.source_text):
            raise ValueError("source span exceeds source text")
        if not self.source_text[self.start_offset : self.end_offset].strip():
            raise ValueError("source span must point to non-whitespace text")
        return self


class LanguageInput(BaseModel):
    """Patient wording and evidence identity for structured extraction."""

    evidence_id: UUID
    source_text: str = Field(min_length=1, max_length=100_000)
    language: Literal["en", "pcm"]


class LanguageResult(BaseModel):
    """Validated extracted evidence; this is not a diagnosis or triage result."""

    evidence_id: UUID
    model_identifier: str
    model_revision: str
    source_text: str
    facts: list[ExtractedFact] = Field(default_factory=list)
    needs_clarification: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    latency_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def facts_reference_same_source(self) -> LanguageResult:
        for fact in self.facts:
            if fact.evidence_id != self.evidence_id or fact.source_text != self.source_text:
                raise ValueError("all facts must reference this result's evidence and text")
        return self


class VisionInput(BaseModel):
    """Image reference; no clinical prompt or hidden text is accepted."""

    evidence_id: UUID
    file_path: str
    media_type: Literal["image/jpeg", "image/png", "image/webp"]


class VisibleObservation(BaseModel):
    """Visible characteristic only, without diagnosis or severity inference."""

    characteristic: Literal[
        "visible_skin_color_change",
        "visible_open_skin_area",
        "visible_swelling_or_shape_change",
        "visible_bruising",
        "visible_bleeding",
        "image_quality",
        "other_visible_characteristic",
    ]
    description: str = Field(min_length=1, max_length=1000)
    certainty: Literal["clear", "uncertain"]


class VisionResult(BaseModel):
    """Image observations with explicit image and model limitations."""

    evidence_id: UUID
    model_identifier: str
    model_revision: str
    observations: list[VisibleObservation] = Field(default_factory=list)
    limitations: list[str] = Field(min_length=1)
    latency_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def reject_diagnostic_language(self) -> VisionResult:
        prohibited = ("fracture", "broken bone", "internal injury", "severity", "diagnosis")
        for observation in self.observations:
            lowered = observation.description.casefold()
            if any(term in lowered for term in prohibited):
                raise ValueError("vision observations must describe visible characteristics only")
        return self


class EmbeddingInput(BaseModel):
    """Text batch passed to an explicitly configured embedding provider."""

    texts: list[str] = Field(min_length=1, max_length=256)
    task: Literal["query", "passage"] = "query"


class EmbeddingResult(BaseModel):
    """Finite, non-empty vectors returned in input order."""

    model_identifier: str
    model_revision: str
    vectors: list[list[float]] = Field(min_length=1)

    @model_validator(mode="after")
    def vectors_have_consistent_dimensions(self) -> EmbeddingResult:
        dimensions = {len(vector) for vector in self.vectors}
        if 0 in dimensions or len(dimensions) != 1:
            raise ValueError("embedding vectors must share a non-zero dimension")
        return self


class SpeechRecognizer(Protocol):
    """Provider-independent asynchronous speech recognition interface."""

    async def transcribe(self, request: SpeechInput) -> SpeechResult: ...

    async def unload(self) -> None: ...


class LanguageProcessor(Protocol):
    """Provider-independent structured language extraction interface."""

    async def extract(self, request: LanguageInput) -> LanguageResult: ...

    async def unload(self) -> None: ...


class VisionProcessor(Protocol):
    """Provider-independent visible image evidence interface."""

    async def inspect(self, request: VisionInput) -> VisionResult: ...

    async def unload(self) -> None: ...


class EmbeddingProvider(Protocol):
    """Provider-independent text embedding interface."""

    async def embed(self, request: EmbeddingInput) -> EmbeddingResult: ...

    async def unload(self) -> None: ...


class AdapterMetadata(BaseModel):
    """Safe public metadata for a configured provider without local paths."""

    model_config = ConfigDict(frozen=True)

    provider: str
    model_identifier: str
    model_revision: str
    local_only: bool = True
