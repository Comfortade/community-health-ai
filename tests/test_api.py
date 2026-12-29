"""Health, status, intake and evidence endpoint tests."""

import io
import wave
from pathlib import Path
from uuid import UUID

from app.core.config import Settings, get_settings
from app.models import Assessment, CaseEvent, ClinicalUrgency
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from tests.auth_fixtures import PATIENT_TOKEN, PROFESSIONAL_ACCOUNTS


def create_patient(client: TestClient) -> dict:
    """Create and return a synthetic patient through the public API."""
    response = client.post(
        "/api/v1/patients",
        json={"preferred_language": "pcm", "age_group": "adult"},
    )
    assert response.status_code == 201
    return response.json()


def create_case(client: TestClient, patient_id: str) -> dict:
    """Create and return a synthetic case with source wording preserved."""
    response = client.post(
        "/api/v1/cases",
        json={
            "patient_id": patient_id,
            "original_patient_complaint": "My wrist pain start after I fall.",
            "language": "pcm",
            "reported_injury_mechanism": "Fall",
            "reported_onset": "Today",
            "reported_duration": "About two hours",
            "suspected_injury_categories": ["sprains_and_strains"],
        },
    )
    assert response.status_code == 201
    return response.json()


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_status_endpoint_returns_non_sensitive_configuration(client: TestClient) -> None:
    response = client.get("/api/v1/status")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "Community Health AI"
    assert body["version"] == "0.1.0"
    assert body["database_configured"] is True
    assert body["inference_mode"] == "mock"
    assert body["inference_runtime"] == "mock"
    assert body["inference_device"] == "none"
    assert body["inference_ready"] is True
    assert body["inference_issue"] == ""
    assert "database_url" not in body


def test_frontend_cors_is_limited_to_local_vite_origins(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/status",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    denied = client.options(
        "/api/v1/status",
        headers={"Origin": "https://public.example", "Access-Control-Request-Method": "POST"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    assert denied.headers.get("access-control-allow-origin") is None


def test_guest_session_is_httponly_revocable_and_case_scoped(client: TestClient) -> None:
    guest = TestClient(client.app)
    response = guest.post(
        "/api/v1/guest-sessions",
        json={"preferred_name": "Ama", "age_group": None, "preferred_language": "pcm"},
    )
    assert response.status_code == 201
    patient_id = response.json()["patient_id"]
    cookie = response.headers["set-cookie"]
    assert "httponly" in cookie.lower()
    assert "samesite=strict" in cookie.lower()

    case = guest.post(
        "/api/v1/cases",
        json={
            "patient_id": patient_id,
            "original_patient_complaint": "My hand hurts",
            "language": "pcm",
            "suspected_injury_categories": [],
        },
    )
    assert case.status_code == 201
    case_path = f"/api/v1/cases/{case.json()['id']}"
    assert guest.get(case_path).status_code == 200
    recovered = guest.get("/api/v1/guest-sessions/current")
    assert recovered.status_code == 200
    assert recovered.json()["patient_id"] == patient_id
    assert recovered.json()["case_id"] == case.json()["id"]
    assert recovered.json()["complaint"] == "My hand hurts"
    assert "token" not in recovered.json()

    second = guest.post(
        "/api/v1/guest-sessions",
        json={
            "preferred_name": "Guest two",
            "age_group": None,
            "preferred_language": "en",
        },
    )
    other = TestClient(client.app)
    other.cookies.update(second.cookies)
    assert other.get(case_path).status_code == 404

    assert guest.delete("/api/v1/guest-sessions").status_code == 204
    assert guest.get(case_path).status_code == 401


def test_patient_and_case_creation_add_default_assessment_and_event(
    client: TestClient, db_session: Session
) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])

    assert patient["anonymized_demo_identifier"].startswith("demo-")
    assert case["original_patient_complaint"] == "My wrist pain start after I fall."
    assert case["reported_injury_mechanism"] == "Fall"
    assert case["suspected_injury_categories"] == ["sprains_and_strains"]
    assessment = db_session.get(Assessment, UUID(case["id"]))
    assert assessment is not None
    assert assessment.clinical_urgency is ClinicalUrgency.UNASSESSED
    events = db_session.query(CaseEvent).filter_by(case_id=UUID(case["id"])).all()
    assert len(events) == 1
    assert events[0].event_type.value == "case_created"


def test_get_case_and_events_return_created_records(client: TestClient) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])

    case_response = client.get(f"/api/v1/cases/{case['id']}")
    event_response = client.get(f"/api/v1/cases/{case['id']}/events")

    assert case_response.status_code == 200
    assert case_response.json()["original_patient_complaint"] == (
        "My wrist pain start after I fall."
    )
    assert event_response.status_code == 200
    assert [event["event_type"] for event in event_response.json()] == ["case_created"]


def test_case_creation_rejects_unknown_patient(client: TestClient) -> None:
    response = client.post(
        "/api/v1/cases",
        json={
            "patient_id": "0f22e903-f876-4c7b-bdd8-79ddc35f1c3f",
            "original_patient_complaint": "My hand hurts.",
            "language": "en",
        },
    )

    assert response.status_code == 404


def test_text_evidence_can_be_added_and_listed(client: TestClient) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])

    created = client.post(
        f"/api/v1/cases/{case['id']}/evidence",
        data={"modality": "text", "content": "The pain got worse after I fell."},
    )
    listed = client.get(f"/api/v1/cases/{case['id']}/evidence")

    assert created.status_code == 201
    assert created.json()["original_content"] == "The pain got worse after I fell."
    assert created.json()["private_file_available"] is False
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["source_provenance"] == {"source": "patient_text_entry"}
    events = client.get(f"/api/v1/cases/{case['id']}/events").json()
    assert [event["event_type"] for event in events] == ["case_created", "evidence_added"]


def test_image_upload_is_private_and_response_hides_storage_reference(
    client: TestClient, tmp_path: Path
) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])
    storage_root = tmp_path / "private-uploads"
    settings = Settings(
        _env_file=None, upload_storage_dir=storage_root, max_upload_bytes=2048,
        demo_patient_token=PATIENT_TOKEN, demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    client.app.dependency_overrides[get_settings] = lambda: settings
    image_data = io.BytesIO()
    Image.new("RGB", (2, 2), color="green").save(image_data, format="PNG")

    response = client.post(
        f"/api/v1/cases/{case['id']}/evidence",
        data={"modality": "image"},
        files={"upload": ("../injury.png", image_data.getvalue(), "image/png")},
    )

    assert response.status_code == 201
    assert response.json()["private_file_available"] is True
    assert "private_file_ref" not in response.json()
    content = client.get(f"/api/v1/evidence/{response.json()['id']}/content")
    assert content.status_code == 200
    assert content.headers["content-type"] == "image/png"
    assert content.headers["cache-control"] == "no-store"
    stored_files = list(storage_root.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name != "injury.png"


def test_audio_upload_rejects_extension_content_mismatch(
    client: TestClient, tmp_path: Path
) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        upload_storage_dir=tmp_path / "private-uploads",
        max_upload_bytes=1024,
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    fake_audio = io.BytesIO()
    with wave.open(fake_audio, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\x00\x00" * 8)

    response = client.post(
        f"/api/v1/cases/{case['id']}/evidence",
        data={"modality": "audio"},
        files={"upload": ("audio.mp3", fake_audio.getvalue(), "audio/mpeg")},
    )

    assert response.status_code == 415
    assert list((tmp_path / "private-uploads").iterdir()) == []


def test_audio_upload_enforces_configured_size(client: TestClient, tmp_path: Path) -> None:
    patient = create_patient(client)
    case = create_case(client, patient["id"])
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        upload_storage_dir=tmp_path / "private-uploads",
        max_upload_bytes=8,
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    audio_data = io.BytesIO()
    with wave.open(audio_data, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\x00\x00" * 20)

    response = client.post(
        f"/api/v1/cases/{case['id']}/evidence",
        data={"modality": "audio"},
        files={"upload": ("audio.wav", audio_data.getvalue(), "audio/wav")},
    )

    assert response.status_code == 413
    assert list((tmp_path / "private-uploads").iterdir()) == []


def test_missing_case_routes_return_not_found(client: TestClient) -> None:
    missing_id = "0f22e903-f876-4c7b-bdd8-79ddc35f1c3f"

    assert client.get(f"/api/v1/cases/{missing_id}").status_code == 404
    assert client.get(f"/api/v1/cases/{missing_id}/evidence").status_code == 404
    assert client.get(f"/api/v1/cases/{missing_id}/events").status_code == 404
