"""Run one synthetic audio+image workflow through actual local MLX models."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from app.services.multimodal.adapters import (
    MEDGEMMA_ID,
    MEDGEMMA_REVISION,
    QWEN_ID,
    QWEN_REVISION,
    WHISPER_ENGLISH_ID,
    WHISPER_ENGLISH_REVISION,
    LocalMedGemmaVisionProcessor,
    LocalQwenLanguageProcessor,
    LocalWhisperRecognizer,
    TranscriptReviewService,
)
from app.services.multimodal.contracts import LanguageInput, SpeechInput, VisionInput
from app.services.multimodal.fusion import (
    EvidenceFusionService,
    EvidenceModality,
    EvidenceObservation,
    ObservationState,
    VerificationState,
)
from app.services.multimodal.manager import ModelManager
from app.services.orchestration.workflow import run_case_workflow
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "speech": Path(os.getenv("CHAI_WHISPER_EN_MLX_PATH", ".tools/native-mlx/english-whisper")),
    "language": Path(
        os.getenv(
            "CHAI_QWEN_MLX_PATH",
            ".tools/hf-cache/models--Qwen--Qwen3.5-2B/snapshots/"
            "15852e8c16360a2fea060d615a32b45270f8a8fc",
        )
    ),
    "vision": Path(
        os.getenv(
            "CHAI_MEDGEMMA_MLX_PATH",
            ".tools/hf-cache/models--mlx-community--medgemma-1.5-4b-it-4bit/"
            "snapshots/762746b7a72b0b68dd8fa3f9aea5dc3980674d23",
        )
    ),
}


def _synthetic_audio(directory: Path, words: str) -> Path:
    source = directory / "synthetic-voice.aiff"
    target = directory / "synthetic-voice.wav"
    subprocess.run(
        ["/usr/bin/say", "-o", str(source), words],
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


def _synthetic_image(directory: Path) -> Path:
    path = directory / "synthetic-geometric-image.png"
    image = Image.new("RGB", (224, 224), (230, 230, 230))
    ImageDraw.Draw(image).rounded_rectangle((54, 65, 170, 182), radius=8, fill=(45, 110, 190))
    image.save(path)
    return path


async def _instance(provider):
    return provider


def _measurement(manager: ModelManager, name: str) -> None:
    result = manager.measurements[-1]
    print(
        f"NATIVE_MODEL model={name} latency_ms={result.latency_ms:.1f} "
        f"process_peak_rss_bytes={result.process_peak_memory_bytes}"
    )


def main() -> int:
    """Infer from synthetic speech and an image, fuse evidence, and run LangGraph."""
    missing = [name for name, path in MODELS.items() if not path.is_dir()]
    if missing:
        raise SystemExit(f"Missing cached approved model path(s): {', '.join(missing)}")

    patient_text = "My wrist hurts after I fell while walking this morning."
    with tempfile.TemporaryDirectory(prefix="chai-native-multimodal-") as temporary:
        directory = Path(temporary)
        audio_path = _synthetic_audio(directory, patient_text)
        image_path = _synthetic_image(directory)
        audio_id, text_id, image_id = uuid4(), uuid4(), uuid4()
        manager = ModelManager(default_timeout_seconds=300)
        speech = LocalWhisperRecognizer(
            MODELS["speech"], WHISPER_ENGLISH_ID, WHISPER_ENGLISH_REVISION
        )
        manager.register("speech", lambda: _instance(speech))
        transcript = asyncio.run(
            manager.invoke(
                "speech",
                "transcribe",
                SpeechInput(
                    evidence_id=audio_id,
                    file_path=str(audio_path),
                    language="en",
                    media_type="audio/wav",
                ),
            )
        )
        _measurement(manager, WHISPER_ENGLISH_ID)
        asyncio.run(manager.unload("speech"))

        correction = TranscriptReviewService().confirm(transcript, patient_text)
        language = LocalQwenLanguageProcessor(MODELS["language"], model_revision=QWEN_REVISION)
        manager.register("language", lambda: _instance(language))
        extracted = asyncio.run(
            manager.invoke(
                "language",
                "extract",
                LanguageInput(
                    evidence_id=text_id, source_text=correction.patient_transcript, language="en"
                ),
            )
        )
        _measurement(manager, QWEN_ID)
        asyncio.run(manager.unload("language"))

        vision = LocalMedGemmaVisionProcessor(MODELS["vision"], model_revision=MEDGEMMA_REVISION)
        manager.register("vision", lambda: _instance(vision))
        visual = asyncio.run(
            manager.invoke(
                "vision",
                "inspect",
                VisionInput(
                    evidence_id=image_id, file_path=str(image_path), media_type="image/png"
                ),
            )
        )
        _measurement(manager, MEDGEMMA_ID)
        asyncio.run(manager.unload("vision"))

    observations = [
        EvidenceObservation(
            evidence_id=audio_id,
            modality=EvidenceModality.AUDIO,
            observation_type="raw_speech_recognition",
            value=transcript.transcript,
            normalized_concept="speech_transcript",
            state=ObservationState.POSITIVE,
            supporting_source=transcript.transcript,
            model_identifier=transcript.model_identifier,
            model_revision=transcript.model_revision,
            limitations=transcript.limitations,
        ),
        EvidenceObservation(
            evidence_id=audio_id,
            modality=EvidenceModality.AUDIO,
            observation_type="patient_corrected_transcript",
            value=correction.patient_transcript,
            normalized_concept="patient_reported",
            state=ObservationState.POSITIVE,
            supporting_source=correction.patient_transcript,
            model_identifier="patient-entered",
            model_revision="synthetic-native-workflow-v1",
            verification_state=VerificationState.PATIENT_CONFIRMED,
            limitations=["Synthetic patient correction; it does not confirm a diagnosis."],
        ),
    ]
    for fact in extracted.facts:
        observations.append(
            EvidenceObservation(
                evidence_id=text_id,
                modality=EvidenceModality.TEXT,
                observation_type=f"qwen_extracted_{fact.field}",
                value=fact.value,
                normalized_concept=fact.field,
                state=ObservationState.POSITIVE,
                supporting_source=fact.source_text,
                source_start_offset=fact.start_offset,
                source_end_offset=fact.end_offset,
                model_identifier=extracted.model_identifier,
                model_revision=extracted.model_revision,
                limitations=extracted.limitations,
            )
        )
    if visual.observations:
        for item in visual.observations:
            observations.append(
                EvidenceObservation(
                    evidence_id=image_id,
                    modality=EvidenceModality.IMAGE,
                    observation_type=item.characteristic,
                    value=item.description,
                    normalized_concept=item.characteristic,
                    state=(
                        ObservationState.POSITIVE
                        if item.certainty == "clear"
                        else ObservationState.UNKNOWN
                    ),
                    supporting_source=(
                        "Synthetic geometric image generated for native model verification."
                    ),
                    model_identifier=visual.model_identifier,
                    model_revision=visual.model_revision,
                    limitations=visual.limitations,
                )
            )
    else:
        observations.append(
            EvidenceObservation(
                evidence_id=image_id,
                modality=EvidenceModality.IMAGE,
                observation_type="image_model_execution",
                value=(
                    "The approved vision model ran and returned no allowed visible characteristic."
                ),
                normalized_concept="image_model_execution",
                state=ObservationState.POSITIVE,
                supporting_source=(
                    "Synthetic geometric image generated for native model verification."
                ),
                model_identifier=visual.model_identifier,
                model_revision=visual.model_revision,
                limitations=visual.limitations,
            )
        )

    fused = EvidenceFusionService().fuse(observations)
    case_id = uuid4()
    workflow = run_case_workflow(
        case_id=case_id,
        incoming_observations=[item.model_dump(mode="json") for item in fused.observations],
        database_url="sqlite+pysqlite:///:memory:",
    )
    first_workflow_status = workflow["workflow_status"]
    if workflow["workflow_status"] == "awaiting_clarification":
        follow_up_values = (
            ("body_location", "right wrist"),
            ("mechanism", "fell while walking"),
            ("onset", "this morning"),
        )
        follow_up = [
            EvidenceObservation(
                evidence_id=uuid4(),
                modality=EvidenceModality.TEXT,
                observation_type="patient_clarification",
                value=value,
                normalized_concept=concept,
                state=ObservationState.POSITIVE,
                supporting_source=value,
                model_identifier="patient-entered",
                model_revision="synthetic-native-workflow-v1",
                verification_state=VerificationState.PATIENT_CONFIRMED,
                limitations=["Synthetic patient follow-up; no clinical inference."],
            )
            for concept, value in follow_up_values
        ]
        workflow = run_case_workflow(
            case_id=case_id,
            incoming_observations=[item.model_dump(mode="json") for item in follow_up],
            database_url="sqlite+pysqlite:///:memory:",
        )
    assert {item.modality for item in fused.observations} == {
        EvidenceModality.AUDIO,
        EvidenceModality.TEXT,
        EvidenceModality.IMAGE,
    }
    assert workflow["workflow_status"] == "ready_for_professional_review", (
        "native multimodal graph did not resume: "
        f"initial={first_workflow_status} resumed={workflow['workflow_status']} "
        f"missing={workflow.get('missing_information')} "
        f"attempts={workflow.get('clarification_attempts')}"
    )
    assert workflow["professional_review_required"] is True
    assert workflow["clinical_urgency"] == "unassessed"
    print(
        "NATIVE_MULTIMODAL status=passed models=whisper-small,qwen3.5-2b,medgemma-1.5-4b "
        f"observations={len(fused.observations)} modalities=audio,text,image "
        f"workflow_status={workflow['workflow_status']} urgency=unassessed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
