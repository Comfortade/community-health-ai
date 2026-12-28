"""Validated Stage 8 consent, facility search and referral contracts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ClinicalUrgency, PatientJourneyStatus, ReferralStatus


class ConsentRequest(BaseModel):
    share_case_details: bool
    share_location: bool = False
    location_is_synthetic: bool = False
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_location_pair(self):
        coordinates_present = self.latitude is not None and self.longitude is not None
        if self.share_location != coordinates_present:
            raise ValueError("location consent requires both coordinates")
        if not self.share_location and (self.latitude is not None or self.longitude is not None):
            raise ValueError("coordinates require location consent")
        if self.location_is_synthetic and not self.share_location:
            raise ValueError("a synthetic location must be shared for matching")
        return self


class FacilitySearchRequest(BaseModel):
    case_id: UUID
    required_capabilities: set[str] = Field(default_factory=set, max_length=30)
    requirements_source: str = Field(pattern="^(synthetic_scenario|clinician_confirmed)$")
    radius_meters: int = Field(default=25_000, gt=0, le=100_000)


class FacilityMatchRead(BaseModel):
    facility_id: UUID
    name: str
    facility_type: str
    latitude: float
    longitude: float
    address: str
    capabilities: dict[str, str]
    emergency_services: str
    availability: str
    data_source: str
    last_verified_at: datetime | None
    simulated: bool
    straight_line_meters: float
    route_distance_meters: float | None
    route_duration_seconds: float | None
    reasons: list[str]
    limitations: list[str]


class ReferralCreate(BaseModel):
    facility_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=160)


class ReferralRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    facility_id: UUID
    status: ReferralStatus
    journey_status: PatientJourneyStatus
    created_at: datetime
    accepted_at: datetime | None
    emergency_advice: str = (
        "If this may be an emergency, seek emergency care now; do not wait for digital acceptance."
    )


class JourneyUpdate(BaseModel):
    journey_status: PatientJourneyStatus


class ClinicianReviewRequest(BaseModel):
    clinical_urgency: ClinicalUrgency
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    override_reason: str | None = Field(default=None, max_length=2000)


class ClinicianReviewResponse(BaseModel):
    case_id: UUID
    clinical_urgency: ClinicalUrgency
    protocol_version: str
    alerts_created: int
    demonstration: bool = True
