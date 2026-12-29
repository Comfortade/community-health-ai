"""Versioned API routes."""

import asyncio
import json
import secrets
import time
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import DemoPrincipal, get_demo_principal, require_facility, require_role
from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, get_db
from app.models import (
    AgeGroup,
    Assessment,
    AssessmentReviewStatus,
    CaseConsent,
    CaseEvent,
    CaseEventType,
    CaseStatus,
    ClinicalUrgency,
    EvidenceItem,
    EvidenceModality,
    Facility,
    GuestSession,
    NotificationRecord,
    Patient,
    PatientCase,
    ProcessingStatus,
    Referral,
    ReferralStatus,
)
from app.schemas.case import PatientCaseCreate, PatientCaseRead
from app.schemas.event import CaseEventRead
from app.schemas.evidence import EvidenceRead, EvidenceTextCreate
from app.schemas.patient import PatientCreate, PatientRead
from app.schemas.referral import (
    ClinicianReviewRequest,
    ClinicianReviewResponse,
    ConsentRequest,
    FacilityMatchRead,
    FacilitySearchRequest,
    JourneyUpdate,
    ReferralCreate,
    ReferralRead,
)
from app.schemas.status import HealthResponse, StatusResponse
from app.schemas.workflow import (
    AssessmentResponse,
    CaseStatusResponse,
    CaseWorkflowRequest,
    CaseWorkflowResponse,
)
from app.services.multimodal.fusion import EvidenceObservation
from app.services.multimodal.local_inference import infer_case_evidence, transcribe_local
from app.services.multimodal.runtime import inference_runtime_status
from app.services.orchestration.workflow import run_case_workflow
from app.services.referral.facilities import MockRouter, OSRMRouter, match_facilities
from app.services.referral.lifecycle import (
    accept_referral,
    cancel_referral,
    create_consent,
    create_referral,
    create_urgent_demo_alerts,
    decline_referral,
    materialize_outbox,
    notify_reviewer_case_ready,
    update_journey,
)
from app.services.retrieval.search import RetrievalResult
from app.services.storage import (
    PrivateFileStorage,
    UploadTooLargeError,
    UploadValidationError,
)
from app.services.triage.protocol import assign_clinical_urgency

router = APIRouter()


@router.post("/api/v1/guest-sessions", status_code=status.HTTP_201_CREATED, tags=["patients"])
def create_guest_session(
    payload: dict,
    response: Response,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, str]:
    """Create an anonymous patient and issue a revocable HttpOnly session cookie."""
    language = payload.get("preferred_language", "en")
    if language not in {"en", "pcm"}:
        raise HTTPException(status_code=422, detail="choose English or Nigerian Pidgin")
    name = payload.get("preferred_name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        raise HTTPException(
            status_code=422,
            detail="enter a first name or preferred name of at most 80 characters",
        )
    if "age_group" not in payload:
        raise HTTPException(
            status_code=422,
            detail="choose an age group or explicitly prefer not to answer",
        )
    age_group = payload.get("age_group")
    valid_age_groups = {item.value for item in AgeGroup}
    if age_group is not None and age_group not in valid_age_groups:
        raise HTTPException(status_code=422, detail="age group is invalid")
    patient_id = uuid4()
    patient = Patient(
        id=patient_id,
        anonymized_demo_identifier=f"guest-{uuid4().hex[:16]}",
        demo_account_id=f"guest:{patient_id}",
        preferred_name=name.strip() if name and name.strip() else None,
        preferred_language=language,
        age_group=age_group,
    )
    raw_cookie = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(hours=settings.guest_session_hours)
    database.add(patient)
    database.flush()
    database.add(
        GuestSession(
            patient_id=patient_id,
            token_digest=sha256(raw_cookie.encode()).hexdigest(),
            expires_at=expires_at,
        )
    )
    database.commit()
    response.set_cookie(
        settings.guest_session_cookie_name,
        raw_cookie,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        max_age=settings.guest_session_hours * 3600,
        path="/",
    )
    return {"patient_id": str(patient_id), "expires_at": expires_at.isoformat()}


@router.delete("/api/v1/guest-sessions", status_code=status.HTTP_204_NO_CONTENT, tags=["patients"])
def revoke_guest_session(
    request: Request,
    response: Response,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Revoke the current guest session and clear its browser cookie."""
    raw_cookie = request.cookies.get(settings.guest_session_cookie_name)
    if raw_cookie:
        session = database.scalar(
            select(GuestSession).where(
                GuestSession.token_digest == sha256(raw_cookie.encode()).hexdigest()
            )
        )
        if session and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            database.commit()
    response.delete_cookie(settings.guest_session_cookie_name, path="/", samesite="strict")


@router.get("/api/v1/guest-sessions/current", tags=["patients"])
def current_guest_session(
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> dict[str, str | None]:
    """Recover the current browser-managed guest and its most recent case after reload."""
    if principal.role != "patient" or not principal.subject.startswith("guest:"):
        raise HTTPException(status_code=401, detail="patient guest session required")
    patient = database.scalar(select(Patient).where(Patient.demo_account_id == principal.subject))
    if patient is None:
        raise HTTPException(status_code=401, detail="patient guest session is no longer valid")
    latest_case = database.scalar(
        select(PatientCase)
        .where(PatientCase.patient_id == patient.id)
        .order_by(PatientCase.created_at.desc())
        .limit(1)
    )
    latest_referral = (
        database.scalar(
            select(Referral)
            .where(Referral.case_id == latest_case.id)
            .order_by(Referral.created_at.desc())
            .limit(1)
        )
        if latest_case
        else None
    )
    return {
        "patient_id": str(patient.id),
        "preferred_language": patient.preferred_language.value,
        "case_id": str(latest_case.id) if latest_case else None,
        "complaint": latest_case.original_patient_complaint if latest_case else None,
        "referral_id": str(latest_referral.id) if latest_referral else None,
    }


def _patient_case(database: Session, case_id: UUID, principal: DemoPrincipal) -> PatientCase:
    """Enforce case ownership for all patient-side endpoints."""
    require_role(principal, "patient")
    case = database.get(PatientCase, case_id)
    if case is None or case.patient.demo_account_id != principal.subject:
        raise HTTPException(status_code=404, detail="case not found")
    return case


def _professional_case_access(
    database: Session, case_id: UUID, principal: DemoPrincipal
) -> PatientCase:
    """Require detail consent and a pending/accepted referral to this facility."""
    if principal.role != "professional" or principal.facility_id is None:
        raise HTTPException(status_code=403, detail="facility professional access required")
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    facility = database.scalar(
        select(Facility).where(Facility.external_id == principal.facility_id)
    )
    referral = database.scalar(
        select(Referral).where(
            Referral.case_id == case.id,
            Referral.facility_id == (facility.id if facility else None),
            Referral.status.in_([ReferralStatus.PENDING, ReferralStatus.ACCEPTED]),
        )
    )
    if consent is None or consent.revoked_at is not None or not consent.share_case_details:
        raise HTTPException(status_code=403, detail="case-detail consent is required")
    if referral is None:
        raise HTTPException(status_code=403, detail="case is not referred to this facility")
    return case


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Return a lightweight liveness response without touching the database."""
    return HealthResponse(status="ok")


@router.get("/api/v1/status", response_model=StatusResponse, tags=["status"])
def application_status(
    settings: Annotated[Settings, Depends(get_settings)],
) -> StatusResponse:
    """Expose non-sensitive application configuration for local verification."""
    return StatusResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        version="0.1.0",
        database_configured=bool(settings.database_url),
        inference_mode=settings.inference_mode,
        **inference_runtime_status(
            settings.inference_mode, settings.inference_runtime, settings.inference_device
        ),
    )


@router.post(
    "/api/v1/patients",
    response_model=PatientRead,
    status_code=status.HTTP_201_CREATED,
    tags=["patients"],
)
def create_patient(
    patient_data: PatientCreate,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Patient:
    """Create a synthetic patient with a generated demonstration identifier."""
    require_role(principal, "patient")
    patient = Patient(
        anonymized_demo_identifier=f"demo-{uuid4().hex[:12]}",
        demo_account_id=principal.subject,
        preferred_language=patient_data.preferred_language,
        age_group=patient_data.age_group,
    )
    database.add(patient)
    database.commit()
    database.refresh(patient)
    return patient


@router.post(
    "/api/v1/cases",
    response_model=PatientCaseRead,
    status_code=status.HTTP_201_CREATED,
    tags=["cases"],
)
def create_case(
    case_data: PatientCaseCreate,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> PatientCase:
    """Create a case, its default unassessed record and initial audit event."""
    require_role(principal, "patient")
    patient = database.get(Patient, case_data.patient_id)
    if patient is None or patient.demo_account_id != principal.subject:
        raise HTTPException(status_code=404, detail="patient not found")

    case = PatientCase(
        patient_id=case_data.patient_id,
        original_patient_complaint=case_data.original_patient_complaint,
        language=case_data.language,
        reported_injury_mechanism=case_data.reported_injury_mechanism,
        reported_onset=case_data.reported_onset,
        reported_duration=case_data.reported_duration,
        suspected_injury_categories=[item.value for item in case_data.suspected_injury_categories],
        assessment_status=CaseStatus.INTAKE,
    )
    case.assessment = Assessment()
    case.events.append(
        CaseEvent(
            event_type=CaseEventType.CASE_CREATED,
            previous_status=None,
            new_status=CaseStatus.INTAKE,
            actor="patient",
        )
    )
    database.add(case)
    database.commit()
    database.refresh(case)
    return case


@router.get(
    "/api/v1/cases/{case_id}",
    response_model=PatientCaseRead,
    tags=["cases"],
)
def get_case(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> PatientCase:
    """Return a case while preserving the original patient complaint."""
    return _patient_case(database, case_id, principal)


async def _process_case_observations(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Session,
    settings: Settings,
    principal: DemoPrincipal,
) -> CaseWorkflowResponse:
    """Run configured local inference or explicitly selected deterministic mocks."""
    case = _patient_case(database, case_id, principal)
    try:
        incoming = list(request.observations)
        if settings.inference_mode == "local":
            storage = PrivateFileStorage(settings.upload_storage_dir)
            evidence_items = list(
                database.scalars(select(EvidenceItem).where(EvidenceItem.case_id == case.id)).all()
            )
            incoming.extend(
                await infer_case_evidence(
                    case=case, evidence_items=evidence_items, settings=settings, storage=storage
                )
            )
        state = await asyncio.to_thread(
            run_case_workflow,
            case_id=case_id,
            incoming_observations=[item.model_dump(mode="json") for item in incoming],
            database_url=settings.database_url,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Local model processing failed. Check the approved model files and configured "
                "inference runtime/device, then retry. No mock result was substituted."
                if settings.inference_mode == "local"
                else "The deterministic workflow could not run; check local database configuration."
            ),
        ) from exc

    assessment = case.assessment
    if assessment is None:
        assessment = Assessment(case_id=case.id)
        case.assessment = assessment
        database.add(assessment)

    observations = [
        EvidenceObservation.model_validate(item) for item in state.get("observations", [])
    ]
    observation_data = [item.model_dump(mode="json") for item in observations]
    history_concepts = {"mechanism", "onset", "duration"}
    assessment.consolidated_symptoms = [
        item
        for item in observation_data
        if item["modality"] != EvidenceModality.IMAGE.value
        and item["normalized_concept"] not in history_concepts
    ]
    assessment.visual_observations = [
        item for item in observation_data if item["modality"] == EvidenceModality.IMAGE.value
    ]
    assessment.injury_history = [
        item for item in observation_data if item["normalized_concept"] in history_concepts
    ]
    assessment.retrieval_references = state.get("retrieval_results", [])
    assessment.missing_information = state.get("missing_information", [])
    assessment.conflicting_observations = state.get("conflicts", [])
    assessment.clarification_questions = state.get("clarification_questions", [])
    assessment.structured_summary = state.get("assessment", {}).get(
        "structured_summary",
        "Evidence is awaiting clarification before professional review.",
    )
    assessment.review_status = (
        AssessmentReviewStatus.AWAITING_CLARIFICATION
        if state["workflow_status"] == "awaiting_clarification"
        else AssessmentReviewStatus.REQUIRES_PROFESSIONAL_REVIEW
    )
    assessment.clinical_urgency = ClinicalUrgency.UNASSESSED
    previous_status = case.assessment_status
    case.assessment_status = CaseStatus(state["workflow_status"])
    case.events.append(
        CaseEvent(
            event_type=(
                CaseEventType.CLARIFICATION_REQUESTED
                if case.assessment_status is CaseStatus.AWAITING_CLARIFICATION
                else CaseEventType.ASSESSMENT_UPDATED
            ),
            previous_status=previous_status,
            new_status=case.assessment_status,
            actor="workflow",
        )
    )
    database.add(case)
    if case.assessment_status is CaseStatus.READY_FOR_PROFESSIONAL_REVIEW:
        notify_reviewer_case_ready(database, case_id=case.id)
    database.commit()

    return CaseWorkflowResponse(
        case_id=case.id,
        status=case.assessment_status,
        observation_count=len(observations),
        missing_information=assessment.missing_information,
        conflicts=assessment.conflicting_observations,
        clarification_questions=assessment.clarification_questions,
        clarification_attempts=state.get("clarification_attempts", 0),
        professional_review_required=True,
        clinical_urgency=ClinicalUrgency.UNASSESSED,
    )


@router.post(
    "/api/v1/cases/{case_id}/process",
    response_model=CaseWorkflowResponse,
    tags=["workflow"],
)
async def process_case(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> CaseWorkflowResponse:
    """Validate and process synthetic structured evidence for a case."""
    return await _process_case_observations(case_id, request, database, settings, principal)


@router.post(
    "/api/v1/cases/{case_id}/clarifications",
    response_model=CaseWorkflowResponse,
    tags=["workflow"],
)
async def submit_case_clarification(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> CaseWorkflowResponse:
    """Resume a paused case with new validated synthetic evidence."""
    case = _patient_case(database, case_id, principal)
    if case.assessment_status is not CaseStatus.AWAITING_CLARIFICATION:
        raise HTTPException(status_code=409, detail="case is not awaiting clarification")
    return await _process_case_observations(case_id, request, database, settings, principal)


@router.get(
    "/api/v1/cases/{case_id}/assessment",
    response_model=AssessmentResponse,
    tags=["assessments"],
)
def get_case_assessment(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> AssessmentResponse:
    """Return the consolidated evidence and review requirements."""
    case = _patient_case(database, case_id, principal)
    assessment = case.assessment
    if assessment is None:
        raise HTTPException(status_code=404, detail="assessment not found")
    observation_items = [
        *assessment.consolidated_symptoms,
        *assessment.visual_observations,
        *assessment.injury_history,
    ]
    observations_by_id = {item["observation_id"]: item for item in observation_items}
    observations = [
        EvidenceObservation.model_validate(item) for item in observations_by_id.values()
    ]
    references = [RetrievalResult.model_validate(item) for item in assessment.retrieval_references]
    return AssessmentResponse(
        case_id=case.id,
        status=case.assessment_status,
        reported_symptoms=[
            EvidenceObservation.model_validate(item) for item in assessment.consolidated_symptoms
        ],
        suspected_injury_categories=case.suspected_injury_categories,
        multimodal_observations=observations,
        missing_information=assessment.missing_information,
        conflicting_observations=assessment.conflicting_observations,
        clarification_questions=assessment.clarification_questions,
        references=references,
        clinician_summary=assessment.structured_summary or "",
        professional_review_required=assessment.review_status
        in {
            AssessmentReviewStatus.AWAITING_CLARIFICATION,
            AssessmentReviewStatus.REQUIRES_PROFESSIONAL_REVIEW,
        },
        clinical_urgency=(
            assessment.clinical_urgency if assessment else ClinicalUrgency.UNASSESSED
        ),
    )


@router.get(
    "/api/v1/cases/{case_id}/status",
    response_model=CaseStatusResponse,
    tags=["cases"],
)
def get_case_status(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> CaseStatusResponse:
    """Return workflow state and any explicitly assigned professional urgency."""
    case = _patient_case(database, case_id, principal)
    assessment = case.assessment
    return CaseStatusResponse(
        case_id=case.id,
        status=case.assessment_status,
        professional_review_required=assessment is not None
        and assessment.review_status
        in {
            AssessmentReviewStatus.AWAITING_CLARIFICATION,
            AssessmentReviewStatus.REQUIRES_PROFESSIONAL_REVIEW,
        },
        clinical_urgency=(
            assessment.clinical_urgency if assessment else ClinicalUrgency.UNASSESSED
        ),
    )


def get_upload_storage(settings: Settings = Depends(get_settings)) -> PrivateFileStorage:
    """Build the local upload storage adapter from environment settings."""
    return PrivateFileStorage(settings.upload_storage_dir)


@router.post(
    "/api/v1/cases/{case_id}/evidence",
    response_model=EvidenceRead,
    status_code=status.HTTP_201_CREATED,
    tags=["evidence"],
)
async def create_evidence(
    case_id: UUID,
    modality: Annotated[EvidenceModality, Form()],
    database: Annotated[Session, Depends(get_db)],
    storage: Annotated[PrivateFileStorage, Depends(get_upload_storage)],
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
    content: Annotated[str | None, Form()] = None,
    upload: Annotated[UploadFile | None, File()] = None,
) -> EvidenceRead:
    """Add text, audio or image evidence using multipart form data."""
    case = _patient_case(database, case_id, principal)

    stored_file = None
    try:
        if modality is EvidenceModality.TEXT:
            if upload is not None or content is None:
                raise HTTPException(
                    status_code=422, detail="text evidence requires content and no file"
                )
            text_data = EvidenceTextCreate(content=content)
            original_content = text_data.content
            private_file_ref = None
            provenance = {"source": "patient_text_entry"}
        else:
            if upload is None or content is not None:
                raise HTTPException(
                    status_code=422, detail="audio/image evidence requires one uploaded file"
                )
            upload_data = await upload.read(settings.max_upload_bytes + 1)
            stored_file = storage.store_bytes(
                filename=upload.filename,
                data=upload_data,
                modality=modality,
                max_bytes=settings.max_upload_bytes,
            )
            original_content = None
            private_file_ref = stored_file.reference
            provenance = {
                "source": "patient_upload",
                "media_type": stored_file.media_type,
                "size_bytes": stored_file.size_bytes,
            }

        evidence = EvidenceItem(
            case_id=case.id,
            modality=modality,
            original_content=original_content,
            private_file_ref=private_file_ref,
            source_provenance=provenance,
            processing_status=ProcessingStatus.PENDING,
        )
        event = CaseEvent(
            case_id=case.id,
            event_type=CaseEventType.EVIDENCE_ADDED,
            previous_status=case.assessment_status,
            new_status=case.assessment_status,
            actor="patient",
        )
        database.add_all([evidence, event])
        database.commit()
        database.refresh(evidence)
        return EvidenceRead.model_validate(evidence).model_copy(
            update={"private_file_available": evidence.private_file_ref is not None}
        )
    except UploadTooLargeError as exc:
        database.rollback()
        if stored_file is not None:
            storage.remove(stored_file.reference)
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UploadValidationError as exc:
        database.rollback()
        if stored_file is not None:
            storage.remove(stored_file.reference)
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception:
        database.rollback()
        if stored_file is not None:
            storage.remove(stored_file.reference)
        raise
    finally:
        if upload is not None:
            await upload.close()


@router.get(
    "/api/v1/cases/{case_id}/evidence",
    response_model=list[EvidenceRead],
    tags=["evidence"],
)
def list_case_evidence(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> list[EvidenceRead]:
    """List case evidence without exposing private filesystem paths."""
    _patient_case(database, case_id, principal)
    statement = (
        select(EvidenceItem)
        .where(EvidenceItem.case_id == case_id)
        .order_by(EvidenceItem.created_at)
    )
    return [
        EvidenceRead.model_validate(item).model_copy(
            update={"private_file_available": item.private_file_ref is not None}
        )
        for item in database.scalars(statement)
    ]


@router.post("/api/v1/cases/{case_id}/evidence/{evidence_id}/transcript", tags=["evidence"])
async def transcribe_patient_audio(
    case_id: UUID,
    evidence_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[PrivateFileStorage, Depends(get_upload_storage)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> dict[str, str]:
    """Return actual local ASR output for patient confirmation or correction."""
    case = _patient_case(database, case_id, principal)
    evidence = database.get(EvidenceItem, evidence_id)
    if (
        evidence is None
        or evidence.case_id != case.id
        or evidence.modality is not EvidenceModality.AUDIO
    ):
        raise HTTPException(status_code=404, detail="audio evidence not found")
    if settings.inference_mode == "mock":
        transcript = "Synthetic mock transcript: audio input received."
        inference_source = "deterministic_mock"
        model_identifier = "mock-speech"
    else:
        try:
            transcript = await transcribe_local(
                evidence=evidence, language=case.language.value, settings=settings, storage=storage
            )
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Local speech recognition failed. Check the approved model and audio format, "
                    "then retry."
                ),
            ) from exc
        inference_source = "local_speech_recognition"
        model_identifier = (
            "Africanvoice/african_voices_naija_small"
            if case.language.value == "pcm"
            else "openai/whisper-small"
        )
    transcript_evidence = EvidenceItem(
        case_id=case.id,
        modality=EvidenceModality.TEXT,
        original_content=transcript,
        source_provenance={
            "source": inference_source,
            "model_identifier": model_identifier,
            "patient_confirmation_required": True,
        },
        processing_status=ProcessingStatus.AWAITING_CONFIRMATION,
    )
    database.add(transcript_evidence)
    database.commit()
    database.refresh(transcript_evidence)
    return {
        "transcript": transcript,
        "language": case.language.value,
        "inference": "mock" if settings.inference_mode == "mock" else "actual_local_model",
        "evidence_id": str(transcript_evidence.id),
    }


@router.get("/api/v1/evidence/{evidence_id}/content", tags=["evidence"])
def read_evidence_content(
    evidence_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    storage: Annotated[PrivateFileStorage, Depends(get_upload_storage)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
):
    """Serve a private upload only to its patient or authorized reviewer/facility."""
    evidence = database.get(EvidenceItem, evidence_id)
    if evidence is None or evidence.private_file_ref is None:
        raise HTTPException(status_code=404, detail="evidence file not found")
    case = database.get(PatientCase, evidence.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    if principal.role == "patient":
        _patient_case(database, case.id, principal)
    elif principal.role == "professional":
        _professional_case_access(database, case.id, principal)
    elif principal.role != "clinician":
        raise HTTPException(status_code=403, detail="evidence access denied")
    try:
        path = storage.resolve_for_read(evidence.private_file_ref)
    except UploadValidationError as exc:
        raise HTTPException(status_code=404, detail="evidence file unavailable") from exc
    media_type = evidence.source_provenance.get("media_type", "application/octet-stream")
    return FileResponse(
        path, media_type=media_type, filename=path.name, headers={"Cache-Control": "no-store"}
    )


@router.get(
    "/api/v1/cases/{case_id}/events",
    response_model=list[CaseEventRead],
    tags=["cases"],
)
def list_case_events(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> list[CaseEventRead]:
    """List chronological audit events for a case."""
    _patient_case(database, case_id, principal)
    statement = (
        select(CaseEvent)
        .where(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at, CaseEvent.id)
    )
    return list(database.scalars(statement))


@router.post("/api/v1/cases/{case_id}/consent", tags=["referrals"])
def save_case_consent(
    case_id: UUID,
    request: ConsentRequest,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> dict:
    """Record or renew patient-controlled case/location sharing consent."""
    case = _patient_case(database, case_id, principal)
    consent = create_consent(
        database,
        case_id=case.id,
        patient_account_id=principal.subject,
        share_case_details=request.share_case_details,
        share_location=request.share_location,
        location_is_synthetic=request.location_is_synthetic,
        latitude=request.latitude,
        longitude=request.longitude,
    )
    database.commit()
    return {
        "case_id": str(case_id),
        "share_case_details": consent.share_case_details,
        "share_location": consent.share_location,
        "location_is_synthetic": consent.location_is_synthetic,
        "revoked": False,
        "demonstration": True,
    }


@router.delete(
    "/api/v1/cases/{case_id}/consent", status_code=status.HTTP_204_NO_CONTENT, tags=["referrals"]
)
def revoke_case_consent(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> None:
    case = _patient_case(database, case_id, principal)
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    if consent is not None:
        consent.revoked_at = datetime.now(UTC)
        consent.share_case_details = False
        consent.share_location = False
        consent.location_is_synthetic = False
        consent.latitude = None
        consent.longitude = None
        database.commit()


@router.post(
    "/api/v1/facilities/search", response_model=list[FacilityMatchRead], tags=["facilities"]
)
def search_facilities(
    request: FacilitySearchRequest,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> list[FacilityMatchRead]:
    """Search nearby facilities using only an explicitly consented location."""
    case = _patient_case(database, request.case_id, principal)
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    if consent is None or consent.revoked_at is not None or not consent.share_location:
        raise HTTPException(status_code=403, detail="synthetic location consent is required")
    if request.requirements_source == "clinician_confirmed":
        raise HTTPException(
            status_code=403, detail="clinician-confirmed requirements require clinician review"
        )
    if consent.location_is_synthetic:
        router_provider = (
            OSRMRouter(settings.osrm_base_url) if settings.osrm_base_url else MockRouter()
        )
    else:
        router_provider = None
    results = match_facilities(
        database,
        origin=(consent.longitude, consent.latitude),
        required_capabilities=request.required_capabilities,
        consented=True,
        synthetic_location=consent.location_is_synthetic,
        requirements_authorized=True,
        router=router_provider,
        radius_meters=request.radius_meters,
    )
    return [
        FacilityMatchRead(
            facility_id=match.facility.id,
            name=match.facility.name,
            facility_type=match.facility.facility_type,
            latitude=match.facility.latitude,
            longitude=match.facility.longitude,
            address=match.facility.address,
            capabilities=match.facility.capabilities,
            emergency_services=match.facility.emergency_services,
            availability=match.facility.availability.value,
            data_source=match.facility.data_source,
            last_verified_at=match.facility.last_verified_at,
            simulated=match.facility.is_simulated,
            straight_line_meters=match.straight_line_meters,
            route_distance_meters=match.route.distance_meters if match.route else None,
            route_duration_seconds=match.route.duration_seconds if match.route else None,
            reasons=list(match.reasons),
            limitations=list(match.limitations),
        )
        for match in results
    ]


@router.post(
    "/api/v1/cases/{case_id}/referrals",
    response_model=ReferralRead,
    status_code=status.HTTP_201_CREATED,
    tags=["referrals"],
)
def make_referral(
    case_id: UUID,
    request: ReferralCreate,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    case = _patient_case(database, case_id, principal)
    facility = database.get(Facility, request.facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail="facility not found")
    try:
        referral = create_referral(
            database,
            case=case,
            facility=facility,
            actor_id=principal.subject,
            idempotency_key=request.idempotency_key,
        )
        database.commit()
        database.refresh(referral)
        return referral
    except PermissionError as exc:
        database.rollback()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _authorized_referral(
    database: Session, referral_id: UUID, principal: DemoPrincipal
) -> Referral:
    referral = database.get(Referral, referral_id)
    if referral is None:
        raise HTTPException(status_code=404, detail="referral not found")
    if principal.role == "patient":
        case = _patient_case(database, referral.case_id, principal)
        if case.id != referral.case_id:
            raise HTTPException(status_code=404, detail="referral not found")
    elif principal.role == "professional":
        facility = database.get(Facility, referral.facility_id)
        if facility is None or facility.external_id != principal.facility_id:
            raise HTTPException(status_code=403, detail="facility-specific access denied")
    else:
        raise HTTPException(status_code=403, detail="role cannot access referrals")
    return referral


@router.get("/api/v1/referrals/{referral_id}", response_model=ReferralRead, tags=["referrals"])
def get_referral(
    referral_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    return _authorized_referral(database, referral_id, principal)


@router.get(
    "/api/v1/facility/referrals", response_model=list[ReferralRead], tags=["facility portal"]
)
def list_facility_referrals(
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> list[Referral]:
    if principal.role != "professional" or principal.facility_id is None:
        raise HTTPException(status_code=403, detail="facility professional access required")
    facility = database.scalar(
        select(Facility).where(Facility.external_id == principal.facility_id)
    )
    if facility is None:
        raise HTTPException(status_code=403, detail="facility account is not configured")
    return list(
        database.scalars(
            select(Referral)
            .where(
                Referral.facility_id == facility.id,
                Referral.status.in_([ReferralStatus.PENDING, ReferralStatus.ACCEPTED]),
            )
            .order_by(Referral.created_at)
        )
    )


@router.get("/api/v1/professional/cases", tags=["clinical review"])
def professional_case_queue(
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
    urgency: ClinicalUrgency | None = None,
) -> list[dict]:
    """List only consented cases for the reviewer or the signed-in facility."""
    if principal.role == "clinician":
        statement = (
            select(PatientCase)
            .join(CaseConsent, CaseConsent.case_id == PatientCase.id)
            .where(CaseConsent.share_case_details.is_(True), CaseConsent.revoked_at.is_(None))
        )
    elif principal.role == "professional" and principal.facility_id is not None:
        facility = database.scalar(
            select(Facility).where(Facility.external_id == principal.facility_id)
        )
        if facility is None:
            raise HTTPException(status_code=403, detail="facility account is not configured")
        statement = (
            select(PatientCase)
            .join(Referral, Referral.case_id == PatientCase.id)
            .join(CaseConsent, CaseConsent.case_id == PatientCase.id)
            .where(
                Referral.facility_id == facility.id,
                Referral.status.in_([ReferralStatus.PENDING, ReferralStatus.ACCEPTED]),
                CaseConsent.share_case_details.is_(True),
                CaseConsent.revoked_at.is_(None),
            )
        )
    else:
        raise HTTPException(status_code=403, detail="professional account required")
    cases = list({case.id: case for case in database.scalars(statement)}.values())
    result = []
    for case in cases:
        clinical_urgency = (
            case.assessment.clinical_urgency if case.assessment else ClinicalUrgency.UNASSESSED
        )
        if urgency is not None and clinical_urgency is not urgency:
            continue
        result.append(
            {
                "case_id": str(case.id),
                "assessment_status": case.assessment_status.value,
                "clinical_urgency": clinical_urgency.value,
                "reported_complaint": case.original_patient_complaint,
                "created_at": case.created_at.isoformat(),
                "demonstration": True,
            }
        )
    return sorted(result, key=lambda item: (item["clinical_urgency"], item["created_at"]))


@router.get("/api/v1/professional/cases/{case_id}", tags=["clinical review"])
def professional_case_detail(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> dict:
    """Return source-labelled evidence only to reviewers or a referred facility."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    if consent is None or consent.revoked_at is not None or not consent.share_case_details:
        raise HTTPException(status_code=403, detail="case-detail consent is required")
    if principal.role == "professional":
        case = _professional_case_access(database, case.id, principal)
    elif principal.role != "clinician":
        raise HTTPException(status_code=403, detail="professional review access required")
    assessment = case.assessment
    return {
        "case_id": str(case.id),
        "status": case.assessment_status.value,
        "assessment_status": case.assessment_status.value,
        "reported_complaint": case.original_patient_complaint,
        "suspected_injury_categories": case.suspected_injury_categories,
        "clinical_urgency": assessment.clinical_urgency.value if assessment else "unassessed",
        "summary": assessment.structured_summary if assessment else None,
        "observations": [
            *(assessment.consolidated_symptoms if assessment else []),
            *(assessment.visual_observations if assessment else []),
            *(assessment.injury_history if assessment else []),
        ],
        "missing_information": assessment.missing_information if assessment else [],
        "conflicts": assessment.conflicting_observations if assessment else [],
        "references": assessment.retrieval_references if assessment else [],
        "evidence": [
            {
                "id": str(item.id),
                "modality": item.modality.value,
                "content": item.original_content,
                "source_provenance": item.source_provenance,
                "processing_status": item.processing_status.value,
                "file_available": item.private_file_ref is not None,
            }
            for item in case.evidence_items
        ],
        "events": [
            {
                "id": str(event.id),
                "event_type": event.event_type.value,
                "actor": event.actor,
                "created_at": event.created_at.isoformat(),
            }
            for event in case.events
        ],
        "demonstration": True,
        "created_at": case.created_at.isoformat(),
    }


@router.post(
    "/api/v1/referrals/{referral_id}/accept", response_model=ReferralRead, tags=["referrals"]
)
def accept_referral_route(
    referral_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    if principal.role != "professional" or principal.facility_id is None:
        raise HTTPException(status_code=403, detail="facility professional access required")
    try:
        facility = database.scalar(
            select(Facility).where(Facility.external_id == principal.facility_id)
        )
        if facility is None:
            raise HTTPException(status_code=403, detail="facility account is not configured")
        referral = accept_referral(database, referral_id=referral_id, facility_id=facility.id)
        database.commit()
        database.refresh(referral)
        return referral
    except LookupError as exc:
        database.rollback()
        raise HTTPException(status_code=404, detail="referral not found for this facility") from exc
    except ValueError as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/api/v1/referrals/{referral_id}/decline", response_model=ReferralRead, tags=["referrals"]
)
def decline_referral_route(
    referral_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    if principal.role != "professional" or principal.facility_id is None:
        raise HTTPException(status_code=403, detail="facility professional access required")
    try:
        facility = database.scalar(
            select(Facility).where(Facility.external_id == principal.facility_id)
        )
        if facility is None:
            raise HTTPException(status_code=403, detail="facility account is not configured")
        referral = decline_referral(database, referral_id=referral_id, facility_id=facility.id)
        database.commit()
        database.refresh(referral)
        return referral
    except LookupError as exc:
        database.rollback()
        raise HTTPException(status_code=404, detail="referral not found for this facility") from exc
    except ValueError as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/api/v1/referrals/{referral_id}/cancel", response_model=ReferralRead, tags=["referrals"]
)
def cancel_referral_route(
    referral_id: UUID,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    referral = _authorized_referral(database, referral_id, principal)
    if principal.role != "patient":
        raise HTTPException(status_code=403, detail="only the patient may cancel a referral")
    try:
        cancel_referral(database, referral_id=referral.id, actor_id=principal.subject)
        database.commit()
        database.refresh(referral)
        return referral
    except LookupError as exc:
        database.rollback()
        raise HTTPException(status_code=404, detail="referral not found") from exc
    except ValueError as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch(
    "/api/v1/referrals/{referral_id}/journey", response_model=ReferralRead, tags=["referrals"]
)
def update_journey_route(
    referral_id: UUID,
    request: JourneyUpdate,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> Referral:
    referral = _authorized_referral(database, referral_id, principal)
    if principal.role == "professional":
        facility = database.get(Facility, referral.facility_id)
        if facility is None:
            raise HTTPException(status_code=404, detail="facility not found")
        require_facility(principal, facility.external_id)
    try:
        update_journey(
            database,
            referral=referral,
            target=request.journey_status,
            actor_id=principal.subject,
            actor_role=principal.role,
        )
        database.commit()
        database.refresh(referral)
        return referral
    except PermissionError as exc:
        database.rollback()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/api/v1/cases/{case_id}/clinical-review",
    response_model=ClinicianReviewResponse,
    tags=["clinical review"],
)
def clinician_review(
    case_id: UUID,
    request: ClinicianReviewRequest,
    database: Annotated[Session, Depends(get_db)],
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
) -> ClinicianReviewResponse:
    require_role(principal, "clinician")
    case = database.get(PatientCase, case_id)
    if case is None or case.assessment is None:
        raise HTTPException(status_code=404, detail="case not found")
    try:
        assessment = assign_clinical_urgency(
            database,
            case_id=case.id,
            urgency=request.clinical_urgency,
            actor_id=principal.subject,
            actor_role="clinician",
            evidence_ids=tuple(request.evidence_ids),
            override_reason=request.override_reason,
        )
        database.add(
            CaseEvent(
                case_id=case.id,
                event_type=CaseEventType.CLINICIAN_REVIEWED,
                actor=principal.subject,
            )
        )
        alerts = 0
        consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
        facility_ids: list[UUID] = []
        if (
            assessment.clinical_urgency in {ClinicalUrgency.IMMEDIATE, ClinicalUrgency.URGENT}
            and consent is not None
            and consent.revoked_at is None
            and consent.share_case_details
            and consent.share_location
            and consent.latitude is not None
            and consent.longitude is not None
        ):
            matches = match_facilities(
                database,
                origin=(consent.longitude, consent.latitude),
                required_capabilities=set(),
                consented=True,
                synthetic_location=True,
                requirements_authorized=True,
                radius_meters=25_000,
            )
            facility_ids = [match.facility.id for match in matches if match.facility.is_simulated]
            alerts = create_urgent_demo_alerts(
                database,
                case_id=case.id,
                urgency=assessment.clinical_urgency,
                facility_ids=facility_ids,
            )
        database.commit()
        return ClinicianReviewResponse(
            case_id=case.id,
            clinical_urgency=assessment.clinical_urgency,
            protocol_version="no-rules-v1",
            alerts_created=alerts,
        )
    except PermissionError as exc:
        database.rollback()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (LookupError, ValueError) as exc:
        database.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/api/v1/notifications", tags=["notifications"])
def list_notifications(
    after_sequence: int = 0,
    database: Session = Depends(get_db),
    principal: DemoPrincipal = Depends(get_demo_principal),
) -> list[dict]:
    """Return replayable notifications scoped to the signed-in demo account."""
    if principal.role == "patient":
        role, recipient = "patient", principal.subject
    elif principal.role == "clinician":
        role, recipient = "clinician", principal.subject
    elif principal.role == "professional" and principal.facility_id:
        role, recipient = "facility", principal.facility_id
    else:
        return []
    materialize_outbox(database)
    database.commit()
    rows = database.scalars(
        select(NotificationRecord)
        .where(
            NotificationRecord.recipient_role == role,
            NotificationRecord.recipient_id == recipient,
            NotificationRecord.sequence > after_sequence,
        )
        .order_by(NotificationRecord.sequence)
        .limit(100)
    )
    return [
        {
            "id": row.sequence,
            "event_id": str(row.event_id),
            "event_type": row.event_type,
            "payload": row.payload,
            "simulated": row.simulated,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.get("/api/v1/notifications/events", tags=["notifications"])
def notification_events(
    principal: Annotated[DemoPrincipal, Depends(get_demo_principal)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    """Stream scoped notifications and recover events after Last-Event-ID."""
    if principal.role == "patient":
        role, recipient = "patient", principal.subject
    elif principal.role == "clinician":
        role, recipient = "clinician", principal.subject
    elif principal.role == "professional" and principal.facility_id:
        role, recipient = "facility", principal.facility_id
    else:
        raise HTTPException(status_code=403, detail="notification stream is not available")
    try:
        cursor = int(last_event_id or "0")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Last-Event-ID must be an integer") from exc

    def stream():
        nonlocal cursor
        while True:
            with SessionLocal() as session:
                materialize_outbox(session)
                session.commit()
                rows = list(
                    session.scalars(
                        select(NotificationRecord)
                        .where(
                            NotificationRecord.recipient_role == role,
                            NotificationRecord.recipient_id == recipient,
                            NotificationRecord.sequence > cursor,
                        )
                        .order_by(NotificationRecord.sequence)
                        .limit(100)
                    )
                )
                payloads = [(row.sequence, row.event_type, row.payload) for row in rows]
            if not payloads:
                yield ": keep-alive\n\n"
                time.sleep(1)
                continue
            for sequence, event_type, payload in payloads:
                cursor = sequence
                yield f"id: {sequence}\nevent: {event_type}\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
