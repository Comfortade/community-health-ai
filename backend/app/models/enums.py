"""Controlled values shared by persistence models and API schemas."""

from enum import StrEnum


class PreferredLanguage(StrEnum):
    """Languages supported by the initial intake workflow."""

    ENGLISH = "en"
    NIGERIAN_PIDGIN = "pcm"


class AgeGroup(StrEnum):
    """Optional coarse age bands for demonstration records."""

    CHILD = "child"
    ADOLESCENT = "adolescent"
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


class ProvisionalUrgency(StrEnum):
    """A field for explicitly labeled synthetic fixtures; default is unassessed."""

    UNASSESSED = "unassessed"
    ROUTINE = "routine"
    PROMPT = "prompt"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class CaseEventType(StrEnum):
    """Auditable event types for a patient case."""

    CASE_CREATED = "case_created"
    EVIDENCE_ADDED = "evidence_added"
    STATUS_CHANGED = "status_changed"
    ASSESSMENT_UPDATED = "assessment_updated"
    CLARIFICATION_REQUESTED = "clarification_requested"
    PATIENT_RESPONSE_RECEIVED = "patient_response_received"
    PROFESSIONAL_REVIEW_FLAGGED = "professional_review_flagged"
