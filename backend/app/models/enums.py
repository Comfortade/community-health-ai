"""Controlled values shared by persistence models and API schemas."""

from enum import StrEnum


class PreferredLanguage(StrEnum):
    """Languages supported by the initial intake workflow."""

    ENGLISH = "en"
    NIGERIAN_PIDGIN = "pcm"


class AgeGroup(StrEnum):
    """Age ranges collected at guest onboarding, plus legacy stored bands."""

    CHILD = "child"
    ADOLESCENT = "adolescent"
    AGE_18_29 = "age_18_29"
    AGE_30_39 = "age_30_39"
    AGE_40_49 = "age_40_49"
    AGE_50_59 = "age_50_59"
    AGE_60_69 = "age_60_69"
    AGE_70_PLUS = "age_70_plus"
    # Keep previous values readable for existing local records and clients.
    ADULT = "adult"
    OLDER_ADULT = "older_adult"


class SuspectedInjuryCategory(StrEnum):
    """Patient-reported or later reviewed injury categories."""

    CUTS_AND_WOUNDS = "cuts_and_wounds"
    SUSPECTED_FRACTURES_AND_DISLOCATIONS = "suspected_fractures_and_dislocations"
    SPRAINS_AND_STRAINS = "sprains_and_strains"
    BURNS = "burns"
    BRUISES_AND_SOFT_TISSUE = "bruises_and_soft_tissue"
    POSSIBLE_HEAD_AND_NECK = "possible_head_and_neck"
    MULTIPLE_OR_UNCLASSIFIED = "multiple_or_unclassified"


class CaseStatus(StrEnum):
    """Workflow status, independent of clinical urgency."""

    INTAKE = "intake"
    IN_PROGRESS = "in_progress"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    READY_FOR_PROFESSIONAL_REVIEW = "ready_for_professional_review"
    REVIEWED = "reviewed"
    CLOSED = "closed"


class EvidenceModality(StrEnum):
    """Supported evidence input modalities."""

    TEXT = "text"
    AUDIO = "audio"
    IMAGE = "image"


class ProcessingStatus(StrEnum):
    """Evidence processing lifecycle."""

    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    FAILED = "failed"


class AssessmentReviewStatus(StrEnum):
    """Review lifecycle; this does not encode a clinical decision."""

    PENDING = "pending"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    REQUIRES_PROFESSIONAL_REVIEW = "requires_professional_review"
    REVIEWED = "reviewed"


class ClinicalUrgency(StrEnum):
    """Human assigned urgency, independent of injury category and workflow state."""

    UNASSESSED = "unassessed"
    IMMEDIATE = "immediate"
    URGENT = "urgent"
    LOWER_ASSESSED_URGENCY = "lower_assessed_urgency"
    UNCERTAIN = "uncertain"


class FacilityAvailability(StrEnum):
    """Reported facility availability; unknown does not mean unavailable."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class ReferralStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class PatientJourneyStatus(StrEnum):
    AWAITING_REFERRAL = "awaiting_referral"
    EN_ROUTE = "en_route"
    ARRIVED = "arrived"
    ADMITTED = "admitted"
    RECEIVING_CARE = "receiving_care"
    COMPLETED = "completed"


class CaseEventType(StrEnum):
    """Auditable event types for a patient case."""

    CASE_CREATED = "case_created"
    EVIDENCE_ADDED = "evidence_added"
    STATUS_CHANGED = "status_changed"
    ASSESSMENT_UPDATED = "assessment_updated"
    CLARIFICATION_REQUESTED = "clarification_requested"
    PATIENT_RESPONSE_RECEIVED = "patient_response_received"
    REFERRAL_CREATED = "referral_created"
    REFERRAL_ACCEPTED = "referral_accepted"
    REFERRAL_DECLINED = "referral_declined"
    PATIENT_JOURNEY_UPDATED = "patient_journey_updated"
    CLINICIAN_REVIEWED = "clinician_reviewed"
    PROFESSIONAL_REVIEW_FLAGGED = "professional_review_flagged"
