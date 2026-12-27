"""Patient API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import AgeGroup, PreferredLanguage


class PatientCreate(BaseModel):
    """Fields accepted when creating a synthetic demonstration patient."""

    preferred_language: PreferredLanguage
    age_group: AgeGroup | None = None


class PatientRead(BaseModel):
    """Patient response without any direct personal identifiers."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    anonymized_demo_identifier: str
    preferred_language: PreferredLanguage
    age_group: AgeGroup | None
    created_at: datetime
