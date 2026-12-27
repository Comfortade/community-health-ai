"""Evidence API schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import EvidenceModality, ProcessingStatus


class EvidenceTextCreate(BaseModel):
    """Text evidence request body; file evidence is validated by upload storage."""

    modality: Literal[EvidenceModality.TEXT] = EvidenceModality.TEXT
    content: str = Field(min_length=1, max_length=100_000)
    source_provenance: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def content_must_contain_non_whitespace(cls, value: str) -> str:
        """Reject empty text without changing the patient's original wording."""
        if not value.strip():
            raise ValueError("content must contain non-whitespace text")
        return value


class EvidenceRead(BaseModel):
    """Evidence response that does not expose private filesystem paths."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    modality: EvidenceModality
    original_content: str | None
    extracted_information: dict[str, Any]
    source_provenance: dict[str, Any]
    processing_status: ProcessingStatus
    model_identifier: str | None
    model_version: str | None
    recorded_uncertainty: str | None
    created_at: datetime
    private_file_available: bool = False
