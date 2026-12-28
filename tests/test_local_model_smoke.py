"""Opt-in, one-model-per-process native Apple Silicon inference checks."""

import asyncio
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from app.services.multimodal.adapters import (
    MEDGEMMA_ID,
    QWEN_ID,
    WHISPER_ENGLISH_ID,
    WHISPER_ENGLISH_REVISION,
    WHISPER_PIDGIN_ID,
    WHISPER_PIDGIN_REVISION,
    LocalMedGemmaVisionProcessor,
    LocalQwenLanguageProcessor,
    LocalWhisperRecognizer,
)
from app.services.multimodal.contracts import (
    EmbeddingInput,
    LanguageInput,
    SpeechInput,
    VisionInput,
)
from app.services.multimodal.embeddings import E5_MODEL_ID, E5_REVISION, LocalE5EmbeddingProvider
from app.services.multimodal.manager import InferenceMeasurement, ModelManager
from app.services.retrieval.search import HybridRetriever, KnowledgeSection
from PIL import Image


async def _provider(provider):
    """Return an already constructed provider through the lazy manager factory."""
    return provider


def _print_measurement(model: str, measurement: InferenceMeasurement) -> None:
    """Print only runtime measurements, never generated or input content."""
    print(
        f"MODEL_METRICS model={model} latency_ms={measurement.latency_ms:.1f} "
        f"process_peak_rss_bytes={measurement.process_peak_memory_bytes}"
    )


def _make_synthetic_speech(directory: Path, phrase: str) -> Path:
    """Synthesize a non-identifiable system voice and convert it to mono WAV."""
    source = directory / "synthetic-speech.aiff"
    target = directory / "synthetic-speech.wav"
    subprocess.run(
        ["/usr/bin/say", "-o", str(source), phrase],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    subprocess.run(
        ["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@16000", str(source), str(target)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    return target


def _run_whisper_smoke(
    *,
    model_path: Path,
    model_identifier: str,
    model_revision: str,
    language: str,
    phrase: str,
    tmp_path: Path,
) -> None:
    """Run one ASR checkpoint, capture metrics, then unload its provider."""
    audio_path = _make_synthetic_speech(tmp_path, phrase)
    provider = LocalWhisperRecognizer(model_path, model_identifier, model_revision)
    manager = ModelManager(default_timeout_seconds=300)
    manager.register("speech", lambda: _provider(provider))
    result = asyncio.run(
        manager.invoke(
            "speech",
            "transcribe",
            SpeechInput(
                evidence_id=uuid4(),
                file_path=str(audio_path),
                language=language,
                media_type="audio/wav",
            ),
        )
    )
    assert result.model_identifier == model_identifier
    assert result.transcript.strip()
    assert result.segments
    assert manager.loaded_providers == ("speech",)
    measurement = manager.measurements[-1]
    _print_measurement(model_identifier, measurement)
    asyncio.run(manager.unload("speech"))
    assert manager.loaded_providers == ()


@pytest.mark.local_model
def test_native_english_whisper_small(tmp_path: Path) -> None:
    model_path = os.environ.get("CHAI_WHISPER_EN_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_WHISPER_EN_MLX_PATH to the converted approved checkpoint")
    _run_whisper_smoke(
        model_path=Path(model_path),
        model_identifier=WHISPER_ENGLISH_ID,
        model_revision=WHISPER_ENGLISH_REVISION,
        language="en",
        phrase="The weather is clear and the road is quiet today.",
        tmp_path=tmp_path,
    )


@pytest.mark.local_model
def test_native_african_voices_naija_small(tmp_path: Path) -> None:
    model_path = os.environ.get("CHAI_WHISPER_PCM_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_WHISPER_PCM_MLX_PATH to the converted approved checkpoint")
    _run_whisper_smoke(
        model_path=Path(model_path),
        model_identifier=WHISPER_PIDGIN_ID,
        model_revision=WHISPER_PIDGIN_REVISION,
        language="pcm",
        phrase="My hand dey pain me small.",
        tmp_path=tmp_path,
    )


@pytest.mark.local_model
def test_native_qwen3_5_2b() -> None:
    model_path = os.environ.get("CHAI_QWEN_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_QWEN_MLX_PATH to the pinned local Qwen checkpoint")
    source = "Synthetic example: my wrist hurts after playing tennis."
    provider = LocalQwenLanguageProcessor(
        Path(model_path),
        model_revision="15852e8c16360a2fea060d615a32b45270f8a8fc",
    )
    manager = ModelManager(default_timeout_seconds=300)
    manager.register("language", lambda: _provider(provider))
    result = asyncio.run(
        manager.invoke(
            "language",
            "extract",
            LanguageInput(evidence_id=uuid4(), source_text=source, language="en"),
        )
    )
    assert result.model_identifier == QWEN_ID
    assert result.source_text == source
    assert all(fact.source_text == source for fact in result.facts)
    assert manager.loaded_providers == ("language",)
    measurement = manager.measurements[-1]
    _print_measurement(QWEN_ID, measurement)
    asyncio.run(manager.unload("language"))
    assert manager.loaded_providers == ()


@pytest.mark.local_model
def test_native_medgemma_1_5_4b(tmp_path: Path) -> None:
    model_path = os.environ.get("CHAI_MEDGEMMA_MLX_PATH")
    if not model_path:
        pytest.skip("set CHAI_MEDGEMMA_MLX_PATH to the pinned local 4-bit checkpoint")
    image_path = tmp_path / "synthetic-shape.png"
    image = Image.new("RGB", (224, 224), color=(230, 230, 230))
    for x in range(54, 170):
        for y in range(65, 182):
            image.putpixel((x, y), (45, 110, 190))
    image.save(image_path)
    provider = LocalMedGemmaVisionProcessor(
        Path(model_path),
        model_revision="762746b7a72b0b68dd8fa3f9aea5dc3980674d23",
    )
    manager = ModelManager(default_timeout_seconds=300)
    manager.register("vision", lambda: _provider(provider))
    result = asyncio.run(
        manager.invoke(
            "vision",
            "inspect",
            VisionInput(
                evidence_id=uuid4(),
                file_path=str(image_path),
                media_type="image/png",
            ),
        )
    )
    assert result.model_identifier == MEDGEMMA_ID
    assert isinstance(result.observations, list)
    assert result.limitations
    assert manager.loaded_providers == ("vision",)
    _print_measurement(MEDGEMMA_ID, manager.measurements[-1])
    asyncio.run(manager.unload("vision"))
    assert manager.loaded_providers == ()


@pytest.mark.local_model
def test_native_multilingual_e5_small() -> None:
    model_path = os.environ.get("CHAI_E5_MODEL_PATH")
    if not model_path:
        pytest.skip("set CHAI_E5_MODEL_PATH to the pinned local E5 checkpoint")
    provider = LocalE5EmbeddingProvider(Path(model_path), model_revision=E5_REVISION)
    manager = ModelManager(default_timeout_seconds=180)
    manager.register("embedding", lambda: _provider(provider))
    query = "Which synthetic reference mentions wrist discomfort?"
    relevant = "A synthetic example reports wrist discomfort after playing."
    unrelated = "A synthetic example describes ankle discomfort after walking."
    query_result = asyncio.run(
        manager.invoke(
            "embedding",
            "embed",
            EmbeddingInput(texts=[query], task="query"),
        )
    )
    passage_result = asyncio.run(
        manager.invoke(
            "embedding",
            "embed",
            EmbeddingInput(texts=[relevant, unrelated], task="passage"),
        )
    )
    assert query_result.model_identifier == passage_result.model_identifier == E5_MODEL_ID
    assert provider._device == "mps"
    assert len(query_result.vectors) == 1
    assert len(passage_result.vectors) == 2
    vectors = query_result.vectors + passage_result.vectors
    assert all(len(vector) == 384 for vector in vectors)
    assert all(
        sum(value * value for value in vector) == pytest.approx(1.0, abs=1e-4)
        for vector in vectors
    )
    for task, measurement in zip(
        ("query", "passage"), manager.measurements, strict=True
    ):
        _print_measurement(f"{E5_MODEL_ID}/{task}", measurement)
    sections = [
        KnowledgeSection(
            document_id=uuid4(),
            section_id=uuid4(),
            title="Synthetic reference",
            heading="Relevant wrist example",
            content=relevant,
            version="fixture-v1",
            license="synthetic",
            synthetic_fixture=True,
            embedding=passage_result.vectors[0],
        ),
        KnowledgeSection(
            document_id=uuid4(),
            section_id=uuid4(),
            title="Synthetic reference",
            heading="Unrelated ankle example",
            content=unrelated,
            version="fixture-v1",
            license="synthetic",
            synthetic_fixture=True,
            embedding=passage_result.vectors[1],
        ),
    ]
    retrieval = asyncio.run(HybridRetriever(provider).search(query, sections))
    assert retrieval.vector_search_used is True
    assert retrieval.results[0].heading == "Relevant wrist example"
    asyncio.run(manager.unload("embedding"))
    assert manager.loaded_providers == ()
    assert provider._model is None
