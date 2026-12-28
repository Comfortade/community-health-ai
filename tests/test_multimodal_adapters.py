"""Local adapter routing and output validation with injected fake runtimes."""

import asyncio
import json
from uuid import uuid4

import pytest
from app.services.multimodal.adapters import (
    LocalMedGemmaVisionProcessor,
    LocalQwenLanguageProcessor,
    LocalWhisperRecognizer,
    RoutingSpeechRecognizer,
    TranscriptReviewService,
)
from app.services.multimodal.contracts import LanguageInput, SpeechInput, VisionInput
from pydantic import ValidationError


def test_speech_router_selects_pidgin_model_and_keeps_patient_correction(tmp_path) -> None:
    audio_path = tmp_path / "synthetic.wav"
    audio_path.write_bytes(b"synthetic audio placeholder")
    english_model = tmp_path / "english"
    pidgin_model = tmp_path / "pidgin"
    english_model.mkdir()
    pidgin_model.mkdir()
    calls: list[str] = []

    def transcribe(_path, *, path_or_hf_repo, task):
        calls.append(path_or_hf_repo)
        assert task == "transcribe"
        return {"text": "My hand dey pain me.", "segments": []}

    router = RoutingSpeechRecognizer(
        LocalWhisperRecognizer(
            english_model,
            "openai/whisper-small",
            "r1",
            transcribe_fn=transcribe,
        ),
        LocalWhisperRecognizer(
            pidgin_model,
            "Africanvoice/african_voices_naija_small",
            "r2",
            transcribe_fn=transcribe,
        ),
    )
    evidence_id = uuid4()
    result = asyncio.run(
        router.transcribe(
            SpeechInput(
                evidence_id=evidence_id,
                file_path=str(audio_path),
                language="pcm",
                media_type="audio/wav",
            )
        )
    )
    correction = TranscriptReviewService().confirm(result, "My hand dey pain me well well.")

    assert calls == [str(pidgin_model)]
    assert correction.asr_transcript == result.transcript
    assert correction.patient_transcript == "My hand dey pain me well well."
    assert result.evidence_id == correction.evidence_id == evidence_id


def test_qwen_adapter_validates_structured_fact_offsets(tmp_path) -> None:
    source = "My hand hurts."
    evidence_id = uuid4()
    payload = {
        "facts": [
            {
                "field": "reported_symptom",
                "value": "hand hurts",
                "source_text": source,
                "start_offset": 3,
                "end_offset": len(source),
                "verified_by_patient": False,
            }
        ],
        "needs_clarification": [],
    }
    processor = LocalQwenLanguageProcessor(
        tmp_path,
        model_revision="qwen-revision",
        loader=lambda _path: (object(), object()),
        generate_fn=lambda *_args, **_kwargs: json.dumps(payload),
    )
    result = asyncio.run(
        processor.extract(LanguageInput(evidence_id=evidence_id, source_text=source, language="en"))
    )

    assert result.source_text == source
    assert result.facts[0].evidence_id == evidence_id
    assert source[result.facts[0].start_offset : result.facts[0].end_offset] == "hand hurts"


def test_qwen_adapter_rebases_fragment_spans_to_original_patient_wording(tmp_path) -> None:
    source = "My hand hurts."
    evidence_id = uuid4()
    payload = {
        "facts": [
            {
                "field": "reported_symptom",
                "value": "hand hurts.",
                "source_text": "hand hurts.",
                "start_offset": 0,
                "end_offset": len("hand hurts."),
                "verified_by_patient": True,
            },
            {
                "field": "reported_symptom",
                "value": "unfounded symptom",
                "source_text": "unrelated model wording",
                "start_offset": 0,
                "end_offset": len("unrelated model wording"),
            },
        ],
        "needs_clarification": [],
    }
    processor = LocalQwenLanguageProcessor(
        tmp_path,
        model_revision="qwen-revision",
        loader=lambda _path: (object(), object()),
        generate_fn=lambda *_args, **_kwargs: json.dumps(payload),
    )

    result = asyncio.run(
        processor.extract(
            LanguageInput(evidence_id=evidence_id, source_text=source, language="pcm")
        )
    )

    assert len(result.facts) == 1
    assert result.facts[0].source_text == source
    assert source[result.facts[0].start_offset : result.facts[0].end_offset] == "hand hurts."
    assert result.facts[0].verified_by_patient is False
    assert any("could not be aligned" in item for item in result.limitations)


def test_qwen_adapter_rejects_malformed_model_output(tmp_path) -> None:
    processor = LocalQwenLanguageProcessor(
        tmp_path,
        loader=lambda _path: (object(), object()),
        generate_fn=lambda *_args, **_kwargs: "not json",
    )

    with pytest.raises(ValueError, match="not valid JSON"):
        asyncio.run(
            processor.extract(
                LanguageInput(evidence_id=uuid4(), source_text="Synthetic text.", language="en")
            )
        )


def test_medgemma_adapter_rejects_diagnosis_in_image_output(tmp_path) -> None:
    image_path = tmp_path / "synthetic.png"
    image_path.write_bytes(b"synthetic image placeholder")
    processor = LocalMedGemmaVisionProcessor(
        tmp_path,
        model_revision="medgemma-revision",
        loader=lambda _path: (object(), object()),
        generate_fn=lambda *_args, **_kwargs: json.dumps(
            {
                "observations": [
                    {
                        "characteristic": "other_visible_characteristic",
                        "description": "A fracture is visible.",
                        "certainty": "clear",
                    }
                ],
                "limitations": ["synthetic"],
            }
        ),
    )

    with pytest.raises(ValidationError, match="visible characteristics only"):
        asyncio.run(
            processor.inspect(
                VisionInput(
                    evidence_id=uuid4(),
                    file_path=str(image_path),
                    media_type="image/png",
                )
            )
        )
