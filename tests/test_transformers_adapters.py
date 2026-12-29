"""Portable adapter contract tests with injected deterministic model boundaries."""

import asyncio
import json
import wave
from pathlib import Path
from uuid import uuid4

from app.services.multimodal import transformers_adapters
from app.services.multimodal.contracts import LanguageInput, SpeechInput, VisionInput
from app.services.multimodal.transformers_adapters import (
    TransformersMedGemmaVisionProcessor,
    TransformersQwenLanguageProcessor,
    TransformersWhisperRecognizer,
)
from PIL import Image


class FakeModel:
    """Minimal lifecycle object used to verify adapter contracts without weights."""


def test_transformers_whisper_adapter_returns_approved_model_transcript(
    tmp_path: Path, monkeypatch
) -> None:
    model_dir = tmp_path / "whisper"
    model_dir.mkdir()
    audio_path = tmp_path / "synthetic.wav"
    with wave.open(str(audio_path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\0\0" * 1600)
    decoded_audio = object()
    monkeypatch.setattr(
        transformers_adapters,
        "_read_wav_16khz_mono",
        lambda _path: decoded_audio,
    )
    generated_audio = []

    def generate(_model, _processor, audio_data, _language, _device):
        generated_audio.append(audio_data)
        return "synthetic transcript"

    provider = TransformersWhisperRecognizer(
        model_dir,
        "openai/whisper-small",
        "revision-en",
        device="cpu",
        loader=lambda _path, _device: (FakeModel(), object()),
        generate_fn=generate,
    )

    result = asyncio.run(
        provider.transcribe(
            SpeechInput(
                evidence_id=uuid4(),
                file_path=str(audio_path),
                language="en",
                media_type="audio/wav",
            )
        )
    )

    assert result.model_identifier == "openai/whisper-small"
    assert result.transcript == "synthetic transcript"
    assert result.language == "en"
    assert generated_audio == [decoded_audio]
    asyncio.run(provider.unload())
    assert provider._model is None


def test_transformers_qwen_adapter_validates_exact_source_spans(tmp_path: Path) -> None:
    model_dir = tmp_path / "qwen"
    model_dir.mkdir()
    source = "My wrist hurts"
    response = json.dumps(
        {
            "facts": [
                {
                    "field": "reported_symptom",
                    "value": "hurts",
                    "source_text": source,
                    "start_offset": 9,
                    "end_offset": 14,
                    "verified_by_patient": False,
                }
            ],
            "needs_clarification": ["When did it start?"],
        }
    )
    provider = TransformersQwenLanguageProcessor(
        model_dir,
        model_revision="revision-qwen",
        device="cpu",
        loader=lambda _path, _device: (FakeModel(), object()),
        generate_fn=lambda _model, _processor, _prompt, _device: response,
    )

    result = asyncio.run(
        provider.extract(LanguageInput(evidence_id=uuid4(), source_text=source, language="en"))
    )

    assert result.model_identifier == "Qwen/Qwen3.5-2B"
    assert result.facts[0].value == "hurts"
    assert result.facts[0].source_text == source
    assert result.needs_clarification == ["When did it start?"]
    asyncio.run(provider.unload())
    assert provider._model is None


def test_transformers_medgemma_adapter_validates_visible_observations(tmp_path: Path) -> None:
    model_dir = tmp_path / "medgemma"
    model_dir.mkdir()
    image_path = tmp_path / "synthetic.png"
    Image.new("RGB", (8, 8), color="blue").save(image_path)
    response = json.dumps(
        {
            "observations": [
                {
                    "characteristic": "image_quality",
                    "description": "A blue synthetic square is visible.",
                    "certainty": "clear",
                }
            ],
            "limitations": ["The image cannot show internal injury."],
        }
    )
    provider = TransformersMedGemmaVisionProcessor(
        model_dir,
        model_revision="revision-medgemma",
        device="cpu",
        loader=lambda _path, _device: (FakeModel(), object()),
        generate_fn=lambda _model, _processor, _prompt, _image, _device: response,
    )

    result = asyncio.run(
        provider.inspect(
            VisionInput(
                evidence_id=uuid4(),
                file_path=str(image_path),
                media_type="image/png",
            )
        )
    )

    assert result.model_identifier == "google/medgemma-1.5-4b-it"
    assert result.observations[0].characteristic == "image_quality"
    asyncio.run(provider.unload())
    assert provider._model is None
