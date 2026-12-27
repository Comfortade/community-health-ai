"""Validated request/response schemas for resumable case processing."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import CaseStatus
from app.services.multimodal.fusion import EvidenceObservation
from app.services.retrieval.search import RetrievalResult


class CaseWorkflowRequest(BaseModel):
    """New validated evidence observations for initial processing or resumption."""

    observations: list[EvidenceObservation] = Field(min_length=1, max_length=100)


class CaseWorkflowResponse(BaseModel):
    """Current workflow state, including any pause and clarification prompt."""

    case_id: UUID
    status: CaseStatus
    observation_count: int = Field(ge=0)
    missing_information: list[str] = Field(default_factory=list)
    conflicts: list[dict]
    clarification_questions: list[str] = Field(default_factory=list)
    clarification_attempts: int = Field(ge=0)
    professional_review_required: bool
    provisional_urgency: Literal["unassessed"] = "unassessed"


class AssessmentResponse(BaseModel):
    """Evidence-only assessment view with provenance and review requirements."""

    case_id: UUID
    status: CaseStatus
    reported_symptoms: list[EvidenceObservation]
    suspected_injury_categories: list[str]
    multimodal_observations: list[EvidenceObservation]
    missing_information: list[str]
    conflicting_observations: list[dict]
    clarification_questions: list[str]
    references: list[RetrievalResult]
    clinician_summary: str
    professional_review_required: bool
    provisional_urgency: Literal["unassessed"] = "unassessed"


class CaseStatusResponse(BaseModel):
    """Workflow status, separated from unassessed clinical urgency."""

    case_id: UUID
    status: CaseStatus
    professional_review_required: bool
    provisional_urgency: Literal["unassessed"] = "unassessed"
