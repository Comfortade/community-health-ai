"""SQLAlchemy model declarations and shared enums."""

from app.models.assessment import Assessment
from app.models.case_event import CaseEvent
from app.models.enums import (
    AgeGroup,
    AssessmentReviewStatus,
    CaseEventType,
    CaseStatus,
    ClinicalUrgency,
    EvidenceModality,
    FacilityAvailability,
    PatientJourneyStatus,
    PreferredLanguage,
    ProcessingStatus,
    ReferralStatus,
    SuspectedInjuryCategory,
)
from app.models.evidence import EvidenceItem
from app.models.facility import Facility, ProtocolTrace
from app.models.guest_session import GuestSession
from app.models.knowledge import KnowledgeSectionRecord, KnowledgeSourceRecord
from app.models.patient import Patient
from app.models.patient_case import PatientCase
from app.models.referral import CaseConsent, NotificationRecord, Referral, TransactionalOutbox

__all__ = [
    "AgeGroup",
    "Assessment",
    "AssessmentReviewStatus",
    "CaseEvent",
    "CaseConsent",
    "CaseEventType",
    "CaseStatus",
    "ClinicalUrgency",
    "EvidenceItem",
    "EvidenceModality",
    "Facility",
    "GuestSession",
    "KnowledgeSectionRecord",
    "KnowledgeSourceRecord",
    "Patient",
    "PatientCase",
    "PreferredLanguage",
    "ProcessingStatus",
    "ProtocolTrace",
    "NotificationRecord",
    "Referral",
    "TransactionalOutbox",
    "FacilityAvailability",
    "PatientJourneyStatus",
    "ReferralStatus",
    "SuspectedInjuryCategory",
]
