"""Pydantic request validation tests for Stage 2 entities."""

import pytest
from app.models.enums import PreferredLanguage, SuspectedInjuryCategory
from app.schemas.case import PatientCaseCreate
from app.schemas.evidence import EvidenceTextCreate
from app.schemas.patient import PatientCreate
from pydantic import ValidationError


def test_patient_create_accepts_supported_language_and_optional_age_group() -> None:
    patient = PatientCreate(preferred_language="pcm", age_group="adult")

    assert patient.preferred_language is PreferredLanguage.NIGERIAN_PIDGIN
    assert patient.age_group == "adult"


def test_case_preserves_patient_wording_and_mechanism_separately() -> None:
    case = PatientCaseCreate(
        patient_id="0f22e903-f876-4c7b-bdd8-79ddc35f1c3f",
        original_patient_complaint="My ankle pain start after I fall yesterday.",
        language="pcm",
        reported_injury_mechanism="Fall",
        reported_onset="Yesterday",
        reported_duration="One day",
        suspected_injury_categories=["sprains_and_strains"],
    )

    assert case.original_patient_complaint.startswith("My ankle pain")
    assert case.reported_injury_mechanism == "Fall"
    assert case.suspected_injury_categories == [SuspectedInjuryCategory.SPRAINS_AND_STRAINS]


@pytest.mark.parametrize("complaint", ["", "   ", "\n\t"])
def test_case_rejects_blank_complaints(complaint: str) -> None:
    with pytest.raises(ValidationError):
        PatientCaseCreate(
            patient_id="0f22e903-f876-4c7b-bdd8-79ddc35f1c3f",
            original_patient_complaint=complaint,
            language="en",
        )


def test_case_rejects_duplicate_injury_categories() -> None:
    with pytest.raises(ValidationError, match="must be unique"):
        PatientCaseCreate(
            patient_id="0f22e903-f876-4c7b-bdd8-79ddc35f1c3f",
            original_patient_complaint="My arm hurts after a fall.",
            language="en",
            suspected_injury_categories=["cuts_and_wounds", "cuts_and_wounds"],
        )


def test_text_evidence_schema_rejects_empty_content() -> None:
    with pytest.raises(ValidationError):
        EvidenceTextCreate(content="  ")
