"""Deterministic structured late-fusion tests with synthetic observations."""

from uuid import uuid4

import pytest
from app.models.enums import EvidenceModality
from app.services.multimodal.fusion import (
    EvidenceFusionService,
    EvidenceObservation,
    ObservationState,
    VerificationState,
)
from pydantic import ValidationError


def observation(
    modality: EvidenceModality,
    concept: str,
    value: str,
    *,
    state: ObservationState = ObservationState.POSITIVE,
    source: str | None = None,
) -> EvidenceObservation:
    source_value = source or value
    return EvidenceObservation(
        evidence_id=uuid4(),
        modality=modality,
        observation_type=(
            "reported_symptom" if modality is not EvidenceModality.IMAGE else "visible"
        ),
        value=value,
        normalized_concept=concept,
        state=state,
        supporting_source=source_value,
        model_identifier="synthetic-fixture",
        model_revision="fixture-v1",
        limitations=["Synthetic test data."],
    )


@pytest.mark.parametrize(
    "modalities",
    [
        (EvidenceModality.TEXT,),
        (EvidenceModality.AUDIO,),
        (EvidenceModality.IMAGE,),
        (EvidenceModality.TEXT, EvidenceModality.AUDIO),
        (EvidenceModality.TEXT, EvidenceModality.IMAGE),
        (EvidenceModality.TEXT, EvidenceModality.AUDIO, EvidenceModality.IMAGE),
    ],
)
def test_fusion_preserves_all_modalities_and_source_ids(modalities) -> None:
    observations = [
        observation(modality, "body_location", "right hand") for modality in modalities
    ]

    result = EvidenceFusionService().fuse(observations)

    assert [item.modality for item in result.observations] == list(modalities)
    assert result.source_evidence_ids == [item.evidence_id for item in observations]
    assert result.missing_information == ["mechanism", "onset"]


def test_aliases_normalize_without_dropping_complementary_observations() -> None:
    first = observation(EvidenceModality.TEXT, "swelling", "puffy around hand")
    second = observation(
        EvidenceModality.IMAGE,
        "visible_swelling_or_shape_change",
        "puffy around hand",
    )

    result = EvidenceFusionService().fuse([first, second])

    assert len(result.observations) == 2
    assert {item.normalized_concept for item in result.observations} == {"visible_swelling"}
    assert result.duplicate_observation_groups == [[first.observation_id, second.observation_id]]


def test_conflicting_positive_and_negative_evidence_requests_clarification() -> None:
    positive = observation(
        EvidenceModality.TEXT,
        "reported_pain",
        "pain",
        state=ObservationState.POSITIVE,
    )
    negative = observation(
        EvidenceModality.AUDIO,
        "pain",
        "no pain",
        state=ObservationState.NEGATIVE,
    )

    result = EvidenceFusionService().fuse([positive, negative])

    assert len(result.conflicts) == 1
    assert set(result.conflicts[0].observation_ids) == {
        positive.observation_id,
        negative.observation_id,
    }
    assert any("conflicting reports" in item for item in result.clarification_questions)


def test_unknown_unavailable_negative_and_positive_remain_distinct() -> None:
    values = [
        observation(EvidenceModality.TEXT, "pain", "not asked", state=ObservationState.UNKNOWN),
        observation(
            EvidenceModality.AUDIO,
            "bleeding",
            "audio unavailable",
            state=ObservationState.UNAVAILABLE,
        ),
        observation(
            EvidenceModality.TEXT,
            "weakness",
            "none reported",
            state=ObservationState.NEGATIVE,
        ),
        observation(
            EvidenceModality.IMAGE,
            "bruising",
            "visible discoloration",
            state=ObservationState.POSITIVE,
        ),
    ]

    result = EvidenceFusionService().fuse(values)

    assert [item.state for item in result.observations] == [item.state for item in values]
    assert not result.conflicts
    assert len(result.clarification_questions) >= 2


def test_no_observations_means_missing_information_not_negative_evidence() -> None:
    result = EvidenceFusionService().fuse([])

    assert result.observations == []
    assert result.missing_information == ["body_location", "mechanism", "onset"]
    assert result.conflicts == []


def test_review_state_and_model_limitations_survive_fusion() -> None:
    item = observation(EvidenceModality.TEXT, "body_location", "left ankle")
    item = item.model_copy(update={"verification_state": VerificationState.PATIENT_CONFIRMED})

    result = EvidenceFusionService().fuse([item])

    assert result.observations[0].verification_state is VerificationState.PATIENT_CONFIRMED
    assert result.observations[0].limitations == ["Synthetic test data."]


def test_invalid_source_offsets_are_rejected() -> None:
    with pytest.raises(ValidationError, match="source offsets exceed"):
        EvidenceObservation(
            evidence_id=uuid4(),
            modality=EvidenceModality.TEXT,
            observation_type="body_location",
            value="hand",
            normalized_concept="body_location",
            state=ObservationState.POSITIVE,
            supporting_source="hand",
            source_start_offset=0,
            source_end_offset=20,
            model_identifier="synthetic",
            model_revision="fixture-v1",
        )
