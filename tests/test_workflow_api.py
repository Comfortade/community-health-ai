"""Synthetic API workflow, assessment, clarification and case status tests."""

from uuid import uuid4

from app.core.config import Settings, get_settings
from app.main import app
from app.models.enums import PreferredLanguage
from app.services.multimodal.fusion import EvidenceModality, EvidenceObservation, ObservationState

from tests.auth_fixtures import PATIENT_TOKEN, PROFESSIONAL_ACCOUNTS


def _observation(
    concept: str,
    value: str,
    modality: EvidenceModality = EvidenceModality.TEXT,
) -> dict:
    return EvidenceObservation(
        evidence_id=uuid4(),
        modality=modality,
        observation_type="synthetic patient report",
        value=value,
        normalized_concept=concept,
        state=ObservationState.POSITIVE,
        supporting_source=value,
        model_identifier="synthetic-fixture",
        model_revision="fixture-v1",
        limitations=["Synthetic API test only."],
    ).model_dump(mode="json")


def _create_case(client) -> str:
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite+pysqlite:///:memory:", inference_mode="mock",
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    patient_response = client.post(
        "/api/v1/patients",
        json={"preferred_language": PreferredLanguage.ENGLISH.value},
    )
    assert patient_response.status_code == 201
    case_response = client.post(
        "/api/v1/cases",
        json={
            "patient_id": patient_response.json()["id"],
            "original_patient_complaint": "Synthetic hand complaint.",
            "language": PreferredLanguage.ENGLISH.value,
        },
    )
    assert case_response.status_code == 201
    return case_response.json()["id"]


def test_process_clarify_resume_and_read_assessment(client) -> None:
    case_id = _create_case(client)
    response = client.post(
        f"/api/v1/cases/{case_id}/process",
        json={"observations": [_observation("body_location", "right hand")]},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_clarification"
    assert response.json()["professional_review_required"] is True
    assert response.json()["clinical_urgency"] == "unassessed"
    status_response = client.get(f"/api/v1/cases/{case_id}/status")
    assert status_response.json()["status"] == "awaiting_clarification"

    assessment = client.get(f"/api/v1/cases/{case_id}/assessment")
    assert assessment.status_code == 200
    assert assessment.json()["reported_symptoms"][0]["value"] == "right hand"
    assert assessment.json()["missing_information"] == ["onset"]
    assert assessment.json()["clinical_urgency"] == "unassessed"

    resumed = client.post(
        f"/api/v1/cases/{case_id}/clarifications",
        json={
            "observations": [
                _observation("mechanism", "fell while walking"),
                _observation("onset", "this morning"),
            ]
        },
    )
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "ready_for_professional_review"
    assert resumed.json()["observation_count"] == 3
    assert resumed.json()["missing_information"] == []

    final_assessment = client.get(f"/api/v1/cases/{case_id}/assessment").json()
    assert len(final_assessment["multimodal_observations"]) == 3
    assert final_assessment["professional_review_required"] is True
    assert final_assessment["clinical_urgency"] == "unassessed"


def test_clarification_endpoint_rejects_cases_not_paused(client) -> None:
    case_id = _create_case(client)
    response = client.post(
        f"/api/v1/cases/{case_id}/clarifications",
        json={"observations": [_observation("onset", "synthetic")]},
    )

    assert response.status_code == 409


def test_local_model_failure_does_not_fall_back_to_mock(client, tmp_path) -> None:
    case_id = _create_case(client)
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite+pysqlite:///:memory:",
        inference_mode="local",
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
        qwen_model_path=tmp_path / "missing-approved-qwen",
    )
    evidence = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        data={"modality": "text", "content": "My hand hurts today."},
    )
    assert evidence.status_code == 201
    response = client.post(
        f"/api/v1/cases/{case_id}/process",
        json={"observations": [_observation("reported_symptom", "My hand hurts today.")]},
    )
    assert response.status_code == 503
    assert "No mock result was substituted" in response.json()["detail"]
    assert client.get(f"/api/v1/cases/{case_id}/status").json()["status"] == "intake"
