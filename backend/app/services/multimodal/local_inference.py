"""Sequential provider-independent orchestration for the approved local models."""

from __future__ import annotations

from app.core.config import Settings
from app.models import EvidenceItem, PatientCase
from app.models.enums import EvidenceModality, ProcessingStatus
from app.services.multimodal.adapters import (
    MEDGEMMA_ID,
    MEDGEMMA_REVISION,
    MEDGEMMA_SOURCE_REVISION,
    QWEN_ID,
    QWEN_REVISION,
    WHISPER_ENGLISH_ID,
    WHISPER_ENGLISH_REVISION,
    WHISPER_PIDGIN_ID,
    WHISPER_PIDGIN_REVISION,
    LocalMedGemmaVisionProcessor,
    LocalQwenLanguageProcessor,
    LocalWhisperRecognizer,
)
from app.services.multimodal.contracts import LanguageInput, SpeechInput, VisionInput
from app.services.multimodal.fusion import EvidenceObservation, ObservationState
from app.services.multimodal.manager import ModelManager
from app.services.multimodal.runtime import RuntimeSelection, resolve_runtime
from app.services.multimodal.transformers_adapters import (
    TransformersMedGemmaVisionProcessor,
    TransformersQwenLanguageProcessor,
    TransformersWhisperRecognizer,
)
from app.services.storage import PrivateFileStorage


async def transcribe_local(
    *, evidence: EvidenceItem, language: str, settings: Settings, storage: PrivateFileStorage
) -> str:
    """Transcribe one patient recording through the language-selected approved model."""
    if evidence.modality is not EvidenceModality.AUDIO or not evidence.private_file_ref:
        raise ValueError("audio evidence is unavailable")
    selection = _selection(settings)
    if language == "pcm":
        model_id, revision = WHISPER_PIDGIN_ID, WHISPER_PIDGIN_REVISION
        model_path = (
            settings.whisper_pidgin_path
            if selection.runtime == "mlx"
            else settings.whisper_pidgin_transformers_path
        )
    else:
        model_id, revision = WHISPER_ENGLISH_ID, WHISPER_ENGLISH_REVISION
        model_path = (
            settings.whisper_english_path
            if selection.runtime == "mlx"
            else settings.whisper_english_transformers_path
        )
    path = storage.resolve_for_read(evidence.private_file_ref)
    manager = ModelManager(default_timeout_seconds=300)
    provider = _speech_provider(model_path, model_id, revision, selection)
    manager.register("speech", lambda: _ready(provider))
    try:
        result = await manager.invoke(
            "speech",
            "transcribe",
            SpeechInput(
                evidence_id=evidence.id,
                file_path=str(path),
                language=language,
                media_type=evidence.source_provenance.get("media_type", "audio/wav"),
            ),
        )
        return result.transcript
    finally:
        await manager.unload_all()


async def infer_case_evidence(
    *,
    case: PatientCase,
    evidence_items: list[EvidenceItem],
    settings: Settings,
    storage: PrivateFileStorage,
) -> list[EvidenceObservation]:
    """Run Qwen and MedGemma serially; preserve each model result's source ID."""
    observations: list[EvidenceObservation] = []
    text_items = [
        item
        for item in evidence_items
        if item.modality is EvidenceModality.TEXT
        and item.original_content
        and item.processing_status is not ProcessingStatus.AWAITING_CONFIRMATION
    ]
    image_items = [
        item
        for item in evidence_items
        if item.modality is EvidenceModality.IMAGE and item.private_file_ref
    ]
    selection = _selection(settings) if text_items or image_items else None
    if text_items:
        manager = ModelManager(default_timeout_seconds=300)
        provider = _language_provider(settings, selection)
        manager.register("language", lambda: _ready(provider))
        try:
            for item in text_items:
                source_text = item.original_content or ""
                result = await manager.invoke(
                    "language",
                    "extract",
                    LanguageInput(
                        evidence_id=item.id, source_text=source_text, language=case.language.value
                    ),
                )
                for fact in result.facts:
                    observations.append(
                        EvidenceObservation(
                            evidence_id=fact.evidence_id,
                            modality=EvidenceModality.TEXT,
                            observation_type=f"qwen_extracted_{fact.field}",
                            value=fact.value,
                            normalized_concept=fact.field,
                            state=ObservationState.POSITIVE,
                            supporting_source=fact.source_text,
                            source_start_offset=fact.start_offset,
                            source_end_offset=fact.end_offset,
                            model_identifier=QWEN_ID,
                            model_revision=QWEN_REVISION,
                            limitations=result.limitations,
                        )
                    )
        finally:
            await manager.unload_all()

    if image_items:
        manager = ModelManager(default_timeout_seconds=300)
        provider = _vision_provider(settings, selection)
        manager.register("vision", lambda: _ready(provider))
        try:
            for item in image_items:
                path = storage.resolve_for_read(item.private_file_ref or "")
                media_type = item.source_provenance.get("media_type")
                result = await manager.invoke(
                    "vision",
                    "inspect",
                    VisionInput(evidence_id=item.id, file_path=str(path), media_type=media_type),
                )
                if not result.observations:
                    observations.append(
                        EvidenceObservation(
                            evidence_id=item.id,
                            modality=EvidenceModality.IMAGE,
                            observation_type="visual_observation_not_extracted",
                            value="The model did not extract a reliable visible characteristic.",
                            normalized_concept="visual_observation",
                            state=ObservationState.UNKNOWN,
                            supporting_source=(
                                "The uploaded image was processed, but no reliable visible "
                                "characteristic was extracted."
                            ),
                            model_identifier=MEDGEMMA_ID,
                            model_revision=result.model_revision,
                            limitations=result.limitations,
                        )
                    )
                    continue
                observations.extend(
                    EvidenceObservation(
                        evidence_id=result.evidence_id,
                        modality=EvidenceModality.IMAGE,
                        observation_type=visible.characteristic,
                        value=visible.description,
                        normalized_concept=visible.characteristic,
                        state=ObservationState.POSITIVE,
                        supporting_source=visible.description,
                        model_identifier=MEDGEMMA_ID,
                        model_revision=result.model_revision,
                        limitations=result.limitations,
                    )
                    for visible in result.observations
                )
        finally:
            await manager.unload_all()
    return observations


async def _ready(provider):
    return provider


def _selection(settings: Settings) -> RuntimeSelection:
    return resolve_runtime(settings.inference_runtime, settings.inference_device)


def _speech_provider(model_path, model_id, revision, selection):
    if selection.runtime == "mlx":
        return LocalWhisperRecognizer(model_path, model_id, revision)
    return TransformersWhisperRecognizer(
        model_path, model_id, revision, device=selection.device
    )


def _language_provider(settings: Settings, selection: RuntimeSelection | None):
    if selection is None:
        raise RuntimeError("local inference runtime was not resolved")
    if selection.runtime == "mlx":
        return LocalQwenLanguageProcessor(settings.qwen_model_path, model_revision=QWEN_REVISION)
    return TransformersQwenLanguageProcessor(
        settings.qwen_transformers_path,
        model_revision=QWEN_REVISION,
        device=selection.device,
    )


def _vision_provider(settings: Settings, selection: RuntimeSelection | None):
    if selection is None:
        raise RuntimeError("local inference runtime was not resolved")
    if selection.runtime == "mlx":
        return LocalMedGemmaVisionProcessor(
            settings.medgemma_model_path, model_revision=MEDGEMMA_REVISION
        )
    return TransformersMedGemmaVisionProcessor(
        settings.medgemma_transformers_path,
        model_revision=MEDGEMMA_SOURCE_REVISION,
        device=selection.device,
    )
