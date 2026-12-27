"""Versioned API routes."""

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import (
    Assessment,
    AssessmentReviewStatus,
    CaseEvent,
    CaseEventType,
    CaseStatus,
    EvidenceItem,
    EvidenceModality,
    Patient,
    PatientCase,
    ProcessingStatus,
    ProvisionalUrgency,
)
from app.schemas.case import PatientCaseCreate, PatientCaseRead
from app.schemas.event import CaseEventRead
from app.schemas.evidence import EvidenceRead, EvidenceTextCreate
from app.schemas.patient import PatientCreate, PatientRead
from app.schemas.status import HealthResponse, StatusResponse
from app.schemas.workflow import (
    AssessmentResponse,
    CaseStatusResponse,
    CaseWorkflowRequest,
    CaseWorkflowResponse,
)
from app.services.multimodal.fusion import EvidenceObservation
from app.services.orchestration.workflow import run_case_workflow
from app.services.retrieval.search import RetrievalResult
from app.services.storage import (
    PrivateFileStorage,
    UploadTooLargeError,
    UploadValidationError,
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Return a lightweight liveness response without touching the database."""
    return HealthResponse(status="ok")


@router.get("/api/v1/status", response_model=StatusResponse, tags=["status"])
def application_status() -> StatusResponse:
    """Expose non-sensitive application configuration for local verification."""
    settings = get_settings()
    return StatusResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        version="0.1.0",
        database_configured=bool(settings.database_url),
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
) -> Patient:
    """Create a synthetic patient with a generated demonstration identifier."""
    patient = Patient(
        anonymized_demo_identifier=f"demo-{uuid4().hex[:12]}",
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
) -> PatientCase:
    """Create a case, its default unassessed record and initial audit event."""
    patient = database.get(Patient, case_data.patient_id)
    if patient is None:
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
) -> PatientCase:
    """Return a case while preserving the original patient complaint."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    return case


def _process_case_observations(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Session,
    settings: Settings,
) -> CaseWorkflowResponse:
    """Run validated synthetic evidence through the resumable workflow."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    try:
        state = run_case_workflow(
            case_id=case_id,
            incoming_observations=[item.model_dump(mode="json") for item in request.observations],
            database_url=settings.database_url,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="case workflow could not run; verify local workflow and database configuration",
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
        item
        for item in observation_data
        if item["normalized_concept"] in history_concepts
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
    assessment.provisional_urgency = ProvisionalUrgency.UNASSESSED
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
        provisional_urgency="unassessed",
    )


@router.post(
    "/api/v1/cases/{case_id}/process",
    response_model=CaseWorkflowResponse,
    tags=["workflow"],
)
def process_case(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseWorkflowResponse:
    """Validate and process synthetic structured evidence for a case."""
    return _process_case_observations(case_id, request, database, settings)


@router.post(
    "/api/v1/cases/{case_id}/clarifications",
    response_model=CaseWorkflowResponse,
    tags=["workflow"],
)
def submit_case_clarification(
    case_id: UUID,
    request: CaseWorkflowRequest,
    database: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseWorkflowResponse:
    """Resume a paused case with new validated synthetic evidence."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
    if case.assessment_status is not CaseStatus.AWAITING_CLARIFICATION:
        raise HTTPException(status_code=409, detail="case is not awaiting clarification")
    return _process_case_observations(case_id, request, database, settings)


@router.get(
    "/api/v1/cases/{case_id}/assessment",
    response_model=AssessmentResponse,
    tags=["assessments"],
)
def get_case_assessment(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
) -> AssessmentResponse:
    """Return the consolidated evidence and review requirements."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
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
        EvidenceObservation.model_validate(item)
        for item in observations_by_id.values()
    ]
    references = [
        RetrievalResult.model_validate(item)
        for item in assessment.retrieval_references
    ]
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
        provisional_urgency="unassessed",
    )


@router.get(
    "/api/v1/cases/{case_id}/status",
    response_model=CaseStatusResponse,
    tags=["cases"],
)
def get_case_status(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
) -> CaseStatusResponse:
    """Return workflow status separately from unassessed clinical urgency."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")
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
        provisional_urgency="unassessed",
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
    content: Annotated[str | None, Form()] = None,
    upload: Annotated[UploadFile | None, File()] = None,
) -> EvidenceRead:
    """Add text, audio or image evidence using multipart form data."""
    case = database.get(PatientCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")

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
) -> list[EvidenceRead]:
    """List case evidence without exposing private filesystem paths."""
    if database.get(PatientCase, case_id) is None:
        raise HTTPException(status_code=404, detail="case not found")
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


@router.get(
    "/api/v1/cases/{case_id}/events",
    response_model=list[CaseEventRead],
    tags=["cases"],
)
def list_case_events(
    case_id: UUID,
    database: Annotated[Session, Depends(get_db)],
) -> list[CaseEventRead]:
    """List chronological audit events for a case."""
    if database.get(PatientCase, case_id) is None:
        raise HTTPException(status_code=404, detail="case not found")
    statement = (
        select(CaseEvent)
        .where(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at, CaseEvent.id)
    )
    return list(database.scalars(statement))
