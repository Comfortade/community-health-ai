"""Cross-portal synthetic intake through accepted simulated care workflow."""

from app.core.config import Settings, get_settings
from app.main import app
from app.models import Facility, FacilityAvailability
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.auth_fixtures import (
    CLINICIAN_HEADERS,
    FACILITY_HEADERS,
    PATIENT_HEADERS,
    PROFESSIONAL_ACCOUNTS,
)

PATIENT = PATIENT_HEADERS
CLINICIAN = CLINICIAN_HEADERS
FACILITY = FACILITY_HEADERS


def observation(evidence_id: str, concept: str, value: str) -> dict:
    return {
        "evidence_id": evidence_id,
        "modality": "text",
        "observation_type": "patient_reported",
        "value": value,
        "normalized_concept": concept,
        "state": "positive",
        "supporting_source": value,
        "model_identifier": "synthetic-fixture",
        "model_revision": "workflow-test-v1",
        "verification_state": "patient_confirmed",
        "limitations": ["Synthetic workflow test; no model inference."],
    }


def test_full_synthetic_patient_to_facility_workflow(
    client: TestClient, db_session: Session
) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite+pysqlite:///:memory:", inference_mode="mock",
        demo_patient_token=PATIENT_HEADERS["Authorization"].removeprefix("Bearer "),
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    patient = client.post(
        "/api/v1/patients",
        headers=PATIENT,
        json={"preferred_language": "pcm", "age_group": "adult"},
    ).json()
    case = client.post(
        "/api/v1/cases",
        headers=PATIENT,
        json={
            "patient_id": patient["id"],
            "original_patient_complaint": "Synthetic wrist discomfort after a fall.",
            "language": "pcm",
        },
    ).json()
    case_id = case["id"]
    saved = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=PATIENT,
        data={"modality": "text", "content": "My wrist hurts after I fell."},
    )
    assert saved.status_code == 201

    processing = client.post(
        f"/api/v1/cases/{case_id}/process",
        headers=PATIENT,
        json={
            "observations": [
                observation(saved.json()["id"], "patient_reported", "My wrist hurts after I fell.")
            ]
        },
    )
    assert processing.status_code == 200
    assert processing.json()["status"] == "awaiting_clarification"
    clarification = client.post(
        f"/api/v1/cases/{case_id}/clarifications",
        headers=PATIENT,
        json={
            "observations": [
                observation(saved.json()["id"], "body_location", "right wrist"),
                observation(saved.json()["id"], "mechanism", "fell while walking"),
                observation(saved.json()["id"], "onset", "this morning"),
            ]
        },
    )
    assert clarification.status_code == 200
    assert clarification.json()["professional_review_required"] is True
    reviewer_notifications = client.get("/api/v1/notifications", headers=CLINICIAN)
    assert reviewer_notifications.status_code == 200
    assert any(
        item["event_type"] == "synthetic_case_ready_for_review"
        and item["payload"]["case_id"] == case_id
        for item in reviewer_notifications.json()
    )

    facility = Facility(
        external_id="synthetic-lagos-demo-001",
        name="Fictional workflow clinic",
        facility_type="fictional clinic",
        latitude=6.5244,
        longitude=3.3792,
        address="Synthetic Lagos location",
        capabilities={"first_aid": "confirmed"},
        emergency_services="simulated",
        availability=FacilityAvailability.UNKNOWN,
        data_source="synthetic full-workflow fixture",
        is_simulated=True,
    )
    db_session.add(facility)
    db_session.commit()
    consent = client.post(
        f"/api/v1/cases/{case_id}/consent",
        headers=PATIENT,
        json={
            "share_case_details": True,
            "share_location": True,
            "location_is_synthetic": True,
            "latitude": 6.524,
            "longitude": 3.379,
        },
    )
    assert consent.status_code == 200

    reviewed = client.post(
        f"/api/v1/cases/{case_id}/clinical-review",
        headers=CLINICIAN,
        json={"clinical_urgency": "urgent", "evidence_ids": [saved.json()["id"]]},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["alerts_created"] == 1
    matched = client.post(
        "/api/v1/facilities/search",
        headers=PATIENT,
        json={
            "case_id": case_id,
            "required_capabilities": ["first_aid"],
            "requirements_source": "synthetic_scenario",
        },
    )
    assert matched.status_code == 200
    assert matched.json()[0]["simulated"] is True
    assert matched.json()[0]["availability"] == "unknown"

    referral = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={
            "facility_id": matched.json()[0]["facility_id"],
            "idempotency_key": "full-synthetic-workflow-referral",
        },
    )
    assert referral.status_code == 201
    inbox = client.get("/api/v1/facility/referrals", headers=FACILITY)
    assert inbox.status_code == 200
    assert any(item["id"] == referral.json()["id"] for item in inbox.json())
    accepted = client.post(f"/api/v1/referrals/{referral.json()['id']}/accept", headers=FACILITY)
    assert accepted.status_code == 200
    assert client.get("/api/v1/notifications", headers=PATIENT).json()

    journey = client.patch(
        f"/api/v1/referrals/{referral.json()['id']}/journey",
        headers=PATIENT,
        json={"journey_status": "en_route"},
    )
    assert journey.status_code == 200
    for status in ("arrived", "admitted", "receiving_care", "completed"):
        journey = client.patch(
            f"/api/v1/referrals/{referral.json()['id']}/journey",
            headers=FACILITY,
            json={"journey_status": status},
        )
        assert journey.status_code == 200
        assert journey.json()["journey_status"] == status
