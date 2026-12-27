"""Offline contracts and mock provider checks."""

import asyncio
from uuid import uuid4

import pytest
from app.services.multimodal.contracts import (
    EmbeddingInput,
    ExtractedFact,
    LanguageInput,
    SpeechInput,
    VisionInput,
    VisionResult,
)
from app.services.multimodal.mock import (
    MockEmbeddingProvider,
    MockLanguageProcessor,
    MockSpeechRecognizer,
    MockVisionProcessor,
)
from pydantic import ValidationError


def test_mock_speech_preserves_transcript_and_evidence_reference() -> None:
    evidence_id = uuid4()
    request = SpeechInput(
        evidence_id=evidence_id,
        file_path="/unused/synthetic.wav",
        language="pcm",
        media_type="audio/wav",
    )

    result = asyncio.run(MockSpeechRecognizer("I fall yesterday.").transcribe(request))

    assert result.evidence_id == evidence_id
    assert result.language == "pcm"
    assert result.transcript == "I fall yesterday."
    assert "not an audio transcription" in result.limitations[0]


def test_mock_language_result_keeps_exact_source_span() -> None:
    evidence_id = uuid4()
    source_text = "My hand hurts after I fell."
    result = asyncio.run(
        MockLanguageProcessor().extract(
            LanguageInput(evidence_id=evidence_id, source_text=source_text, language="en")
        )
    )

    assert result.source_text == source_text
    assert len(result.facts) == 1
    assert result.facts[0].source_text[result.facts[0].start_offset : result.facts[0].end_offset]
    assert result.facts[0].verified_by_patient is False


def test_vision_contract_rejects_diagnostic_or_severity_language() -> None:
    with pytest.raises(ValidationError, match="visible characteristics only"):
        VisionResult(
            evidence_id=uuid4(),
            model_identifier="mock://vision",
            model_revision="fixture-v1",
            observations=[
                {
                    "characteristic": "other_visible_characteristic",
                    "description": "A fracture is visible.",
                    "certainty": "clear",
                }
            ],
            limitations=["synthetic test"],
            latency_ms=0,
        )


def test_embedding_mock_is_deterministic_and_dimension_consistent() -> None:
    provider = MockEmbeddingProvider(dimensions=32)
    request = EmbeddingInput(texts=["swollen hand", "hand swelling"])

    first = asyncio.run(provider.embed(request))
    second = asyncio.run(provider.embed(request))

    assert first.vectors == second.vectors
    assert len(first.vectors) == len(request.texts)
    assert all(len(vector) == 32 for vector in first.vectors)


def test_facts_cannot_claim_a_source_span_outside_patient_text() -> None:
    with pytest.raises(ValidationError, match="source span exceeds source text"):
        ExtractedFact(
            field="reported_symptom",
            value="pain",
            source_text="pain",
            start_offset=0,
            end_offset=5,
            evidence_id=uuid4(),
        )


def test_mock_vision_is_explicitly_limited_to_synthetic_output() -> None:
    request = VisionInput(
        evidence_id=uuid4(),
        file_path="/unused/synthetic.png",
        media_type="image/png",
    )
    result = asyncio.run(MockVisionProcessor().inspect(request))

    assert result.observations == []
    assert "no image was inspected" in result.limitations[0]
