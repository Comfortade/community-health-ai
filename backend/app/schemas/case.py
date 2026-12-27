"""Patient case and assessment API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    AssessmentReviewStatus,
    CaseStatus,
    PreferredLanguage,
    ProvisionalUrgency,
    SuspectedInjuryCategory,
)


class PatientCaseCreate(BaseModel):
    """Patient-reported intake fields accepted when creating a case."""

    patient_id: UUID
    original_patient_complaint: str = Field(min_length=1, max_length=10_000)
    language: PreferredLanguage
    reported_injury_mechanism: str | None = Field(default=None, max_length=10_000)
    reported_onset: str | None = Field(default=None, max_length=500)
    reported_duration: str | None = Field(default=None, max_length=500)
    suspected_injury_categories: list[SuspectedInjuryCategory] = Field(
        default_factory=list, max_length=7
    )

    @field_validator("original_patient_complaint")
    @classmethod
    def complaint_must_contain_non_whitespace(cls, value: str) -> str:
        """Reject an empty complaint while preserving the submitted wording."""
        if not value.strip():
            raise ValueError("complaint must contain non-whitespace text")
        return value

    @field_validator("suspected_injury_categories")
    @classmethod
    def categories_must_be_unique(
        cls, values: list[SuspectedInjuryCategory]
    ) -> list[SuspectedInjuryCategory]:
        """Avoid duplicate category entries without reclassifying the complaint."""
        if len(values) != len(set(values)):
            raise ValueError("suspected injury categories must be unique")
        return values


class PatientCaseRead(BaseModel):
    """Case response preserving the original patient complaint."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    original_patient_complaint: str
    language: PreferredLanguage
    reported_injury_mechanism: str | None
    reported_onset: str | None
    reported_duration: str | None
    suspected_injury_categories: list[SuspectedInjuryCategory]
    assessment_status: CaseStatus
    created_at: datetime
    updated_at: datetime


class AssessmentRead(BaseModel):
    """Structured assessment evidence and review state."""

    model_config = ConfigDict(from_attributes=True)

    case_id: UUID
    consolidated_symptoms: list[dict[str, object]]
    visual_observations: list[dict[str, object]]
    injury_history: list[dict[str, object]]
    missing_information: list[str]
    conflicting_observations: list[dict[str, object]]
    clarification_questions: list[str]
    retrieval_references: list[dict[str, object]]
    structured_summary: str | None
    review_status: AssessmentReviewStatus
    provisional_urgency: ProvisionalUrgency
    updated_at: datetime
