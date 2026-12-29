"""Authenticated referral, notification, consent and journey API workflow tests."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
from app.core.config import Settings, get_settings
from app.main import app
from app.models import (
    CaseEvent,
    Facility,
    FacilityAvailability,
    NotificationRecord,
    Referral,
    TransactionalOutbox,
)
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.auth_fixtures import (
    CLINICIAN_HEADERS,
    FACILITY_HEADERS,
    PATIENT_HEADERS,
    PATIENT_TOKEN,
    PROFESSIONAL_ACCOUNTS,
)

PATIENT = PATIENT_HEADERS
FACILITY = FACILITY_HEADERS
CLINICIAN = CLINICIAN_HEADERS


def make_case(client: TestClient) -> str:
    patient = client.post(
        "/api/v1/patients", headers=PATIENT, json={"preferred_language": "en"}
    ).json()
    response = client.post(
        "/api/v1/cases",
        headers=PATIENT,
        json={
            "patient_id": patient["id"],
            "original_patient_complaint": "Synthetic wrist pain",
            "language": "en",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def make_facility(database: Session, *, external_id: str = "synthetic-lagos-demo-001") -> Facility:
    facility = Facility(
        external_id=external_id,
        name=f"Fictional {external_id}",
        facility_type="fictional clinic",
        latitude=6.5244,
        longitude=3.3792,
        address="Synthetic Lagos location",
        capabilities={"first_aid": "confirmed"},
        emergency_services="simulated",
        availability=FacilityAvailability.UNKNOWN,
        data_source="synthetic test fixture",
        is_simulated=True,
    )
    database.add(facility)
    database.commit()
    return facility


def create_pending_referral(client: TestClient, case_id: str, facility: Facility) -> str:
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
    review = client.post(
        f"/api/v1/cases/{case_id}/clinical-review",
        headers=CLINICIAN,
        json={"clinical_urgency": "urgent", "evidence_ids": []},
    )
    assert review.status_code == 200
    assessment = client.get(f"/api/v1/cases/{case_id}/assessment", headers=PATIENT)
    assert assessment.status_code == 200
    assert assessment.json()["clinical_urgency"] == "urgent"
    case_status = client.get(f"/api/v1/cases/{case_id}/status", headers=PATIENT)
    assert case_status.status_code == 200
    assert case_status.json()["clinical_urgency"] == "urgent"
    response = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={"facility_id": str(facility.id), "idempotency_key": f"test-referral-{case_id}"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_unassessed_case_cannot_create_referral(client: TestClient, db_session: Session) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
    client.post(
        f"/api/v1/cases/{case_id}/consent",
        headers=PATIENT,
        json={"share_case_details": True},
    )
    response = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={"facility_id": str(facility.id), "idempotency_key": f"unassessed-{case_id}"},
    )
    assert response.status_code == 403
    assert "healthcare professional must confirm" in response.json()["detail"]


def test_nonsynthetic_consented_location_never_calls_osrm(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite+pysqlite:///:memory:", osrm_base_url="https://routing.invalid",
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    case_id = make_case(client)
    facility = make_facility(db_session)
    consent = client.post(
        f"/api/v1/cases/{case_id}/consent",
        headers=PATIENT,
        json={
            "share_case_details": True,
            "share_location": True,
            "location_is_synthetic": False,
            "latitude": 6.524,
            "longitude": 3.379,
        },
    )
    assert consent.status_code == 200

    def forbidden_external_request(*_args, **_kwargs):
        raise AssertionError("actual coordinates must not be sent to OSRM")

    monkeypatch.setattr(httpx, "get", forbidden_external_request)
    response = client.post(
        "/api/v1/facilities/search",
        headers=PATIENT,
        json={
            "case_id": case_id,
            "required_capabilities": ["first_aid"],
            "requirements_source": "synthetic_scenario",
        },
    )
    assert response.status_code == 200
    matched = next(item for item in response.json() if item["facility_id"] == str(facility.id))
    assert matched["route_duration_seconds"] is None


def test_consent_referral_acceptance_outbox_and_patient_journey(
    client: TestClient, db_session: Session
) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
    referral_id = create_pending_referral(client, case_id, facility)
    duplicate = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={"facility_id": str(facility.id), "idempotency_key": f"test-referral-{case_id}"},
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == referral_id

    professional_view = client.get(f"/api/v1/professional/cases/{case_id}", headers=FACILITY)
    assert professional_view.status_code == 200
    assert professional_view.json()["reported_complaint"] == "Synthetic wrist pain"
    assert client.get("/api/v1/facility/referrals", headers=FACILITY).json()[0]["id"] == referral_id

    accepted = client.post(f"/api/v1/referrals/{referral_id}/accept", headers=FACILITY)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    assert "do not wait" in accepted.json()["emergency_advice"]
    accepted_again = client.post(f"/api/v1/referrals/{referral_id}/accept", headers=FACILITY)
    assert accepted_again.status_code == 200

    patient_notifications = client.get("/api/v1/notifications", headers=PATIENT).json()
    assert [item["event_type"] for item in patient_notifications] == ["referral_accepted"]
    assert all(item["simulated"] is True for item in patient_notifications)

    step = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=PATIENT,
        json={"journey_status": "en_route"},
    )
    assert step.status_code == 200
    assert step.json()["journey_status"] == "en_route"
    invalid = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=PATIENT,
        json={"journey_status": "admitted"},
    )
    assert invalid.status_code == 409

    arrived = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=FACILITY,
        json={"journey_status": "arrived"},
    )
    assert arrived.status_code == 200
    admitted = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=FACILITY,
        json={"journey_status": "admitted"},
    )
    assert admitted.status_code == 200
    receiving = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=FACILITY,
        json={"journey_status": "receiving_care"},
    )
    assert receiving.status_code == 200
    completed = client.patch(
        f"/api/v1/referrals/{referral_id}/journey",
        headers=FACILITY,
        json={"journey_status": "completed"},
    )
    assert completed.status_code == 200

    assert db_session.scalar(select(Referral).where(Referral.id == UUID(referral_id)))
    assert db_session.query(CaseEvent).filter_by(case_id=UUID(case_id)).count() >= 8
    outbox_count = db_session.query(TransactionalOutbox).count()
    notification_count = db_session.query(NotificationRecord).count()
    from app.services.referral.lifecycle import materialize_outbox

    assert materialize_outbox(db_session) == 0
    db_session.commit()
    assert db_session.query(TransactionalOutbox).count() == outbox_count
    assert db_session.query(NotificationRecord).count() == notification_count


def test_consent_is_required_and_can_be_revoked(client: TestClient, db_session: Session) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
    blocked = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={"facility_id": str(facility.id), "idempotency_key": f"no-consent-{case_id}"},
    )
    assert blocked.status_code == 403
    assert (
        client.post(
            f"/api/v1/cases/{case_id}/consent",
            headers=PATIENT,
            json={"share_case_details": True},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/cases/{case_id}/consent", headers=PATIENT).status_code == 204
    blocked_again = client.post(
        f"/api/v1/cases/{case_id}/referrals",
        headers=PATIENT,
        json={"facility_id": str(facility.id), "idempotency_key": f"revoked-{case_id}"},
    )
    assert blocked_again.status_code == 403


def test_role_boundaries_facility_scope_and_notification_replay(
    client: TestClient, db_session: Session
) -> None:
    case_id = make_case(client)
    other_facility = make_facility(db_session, external_id="synthetic-other-demo-facility")
    referral_id = create_pending_referral(client, case_id, other_facility)
    hidden = client.get(f"/api/v1/referrals/{referral_id}", headers=FACILITY)
    assert hidden.status_code == 403
    assert client.get(f"/api/v1/professional/cases/{case_id}", headers=FACILITY).status_code == 403
    assert (
        client.post(
            f"/api/v1/referrals/{referral_id}/accept", headers={"Authorization": ""}
        ).status_code
        == 401
    )
    forbidden_accept = client.post(f"/api/v1/referrals/{referral_id}/accept", headers=CLINICIAN)
    assert forbidden_accept.status_code == 403
    patient_stream = client.get("/api/v1/notifications", headers=PATIENT).json()
    assert len(patient_stream) == 0
    facility_stream = client.get("/api/v1/notifications", headers=FACILITY).json()
    assert facility_stream == []
    replay = client.get("/api/v1/notifications?after_sequence=0", headers=FACILITY).json()
    assert replay == []


def test_clinician_review_creates_only_consented_synthetic_urgent_alerts(
    client: TestClient, db_session: Session
) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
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
    response = client.post(
        f"/api/v1/cases/{case_id}/clinical-review",
        headers=CLINICIAN,
        json={"clinical_urgency": "urgent", "evidence_ids": ["synthetic-evidence-1"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["alerts_created"] == 1
    alerts = client.get("/api/v1/notifications", headers=FACILITY).json()
    assert len(alerts) == 1
    assert alerts[0]["event_type"] == "synthetic_urgent_case_alert"
    assert alerts[0]["payload"]["demonstration"] is True
    assert facility.external_id == "synthetic-lagos-demo-001"


def test_patient_can_cancel_only_pending_referrals(client: TestClient, db_session: Session) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
    referral_id = create_pending_referral(client, case_id, facility)
    cancelled = client.post(f"/api/v1/referrals/{referral_id}/cancel", headers=PATIENT)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    repeated = client.post(f"/api/v1/referrals/{referral_id}/cancel", headers=PATIENT)
    assert repeated.status_code == 409


def test_pending_referral_expiry_is_explicit_and_audited(
    client: TestClient, db_session: Session
) -> None:
    case_id = make_case(client)
    facility = make_facility(db_session)
    referral_id = create_pending_referral(client, case_id, facility)
    referral = db_session.get(Referral, UUID(referral_id))
    assert referral is not None
    referral.created_at = datetime.now(UTC) - timedelta(days=1)
    db_session.commit()
    from app.services.referral.lifecycle import expire_pending_referrals

    assert expire_pending_referrals(db_session, before=datetime.now(UTC)) == 1
    db_session.commit()
    assert db_session.get(Referral, UUID(referral_id)).status.value == "expired"
