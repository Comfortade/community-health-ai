"""Transactional referral, journey, consent and simulated notification services."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CaseConsent,
    CaseEvent,
    CaseEventType,
    ClinicalUrgency,
    Facility,
    NotificationRecord,
    PatientCase,
    PatientJourneyStatus,
    Referral,
    ReferralStatus,
    TransactionalOutbox,
)

JOURNEY_TRANSITIONS = {
    PatientJourneyStatus.AWAITING_REFERRAL: {PatientJourneyStatus.EN_ROUTE},
    PatientJourneyStatus.EN_ROUTE: {PatientJourneyStatus.ARRIVED},
    PatientJourneyStatus.ARRIVED: {PatientJourneyStatus.ADMITTED},
    PatientJourneyStatus.ADMITTED: {PatientJourneyStatus.RECEIVING_CARE},
    PatientJourneyStatus.RECEIVING_CARE: {PatientJourneyStatus.COMPLETED},
    PatientJourneyStatus.COMPLETED: set(),
}


def write_outbox(
    database: Session,
    *,
    case_id: UUID,
    idempotency_key: str,
    event_type: str,
    recipient_role: str,
    recipient_id: str,
    payload: dict,
) -> TransactionalOutbox:
    current = database.scalar(
        select(TransactionalOutbox).where(TransactionalOutbox.idempotency_key == idempotency_key)
    )
    if current is not None:
        return current
    record = TransactionalOutbox(
        case_id=case_id,
        idempotency_key=idempotency_key,
        event_type=event_type,
        recipient_role=recipient_role,
        recipient_id=recipient_id,
        payload=payload,
    )
    database.add(record)
    database.flush()
    return record


def materialize_outbox(database: Session, *, limit: int = 100) -> int:
    """Idempotently convert pending rows into persisted simulated notifications."""
    records = list(
        database.scalars(
            select(TransactionalOutbox)
            .where(TransactionalOutbox.processed_at.is_(None))
            .order_by(TransactionalOutbox.created_at, TransactionalOutbox.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for record in records:
        notification = database.scalar(
            select(NotificationRecord).where(NotificationRecord.event_id == record.id)
        )
        if notification is None:
            database.add(
                NotificationRecord(
                    event_id=record.id,
                    recipient_role=record.recipient_role,
                    recipient_id=record.recipient_id,
                    event_type=record.event_type,
                    payload=record.payload,
                    simulated=True,
                )
            )
        record.attempts += 1
        record.processed_at = datetime.now(UTC)
    database.flush()
    return len(records)


def create_consent(
    database: Session,
    *,
    case_id: UUID,
    patient_account_id: str,
    share_case_details: bool,
    share_location: bool,
    location_is_synthetic: bool = False,
    latitude: float | None,
    longitude: float | None,
) -> CaseConsent:
    if share_location and (latitude is None or longitude is None):
        raise ValueError("coordinates are required when location sharing is enabled")
    if not share_location and (latitude is not None or longitude is not None):
        raise ValueError("coordinates cannot be stored without location consent")
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case_id))
    if consent is None:
        consent = CaseConsent(case_id=case_id, patient_account_id=patient_account_id)
    consent.patient_account_id = patient_account_id
    consent.share_case_details = share_case_details
    consent.share_location = share_location
    consent.location_is_synthetic = location_is_synthetic
    consent.latitude = latitude
    consent.longitude = longitude
    consent.revoked_at = None
    database.add(consent)
    database.flush()
    return consent


def create_referral(
    database: Session,
    *,
    case: PatientCase,
    facility: Facility,
    actor_id: str,
    idempotency_key: str,
) -> Referral:
    if not idempotency_key.strip():
        raise ValueError("idempotency key is required")
    existing = database.scalar(select(Referral).where(Referral.idempotency_key == idempotency_key))
    if existing is not None:
        if existing.case_id != case.id or existing.facility_id != facility.id:
            raise ValueError("idempotency key was already used for a different referral")
        return existing
    if case.assessment is None or case.assessment.clinical_urgency.value not in {
        "immediate",
        "urgent",
    }:
        raise PermissionError(
            "a healthcare professional must confirm urgent or immediate urgency before referral"
        )
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    if consent is None or consent.revoked_at is not None or not consent.share_case_details:
        raise PermissionError("case-detail sharing consent is required")
    if facility.availability.value == "unavailable":
        raise ValueError("facility is reported unavailable")
    referral = Referral(
        case_id=case.id,
        facility_id=facility.id,
        status=ReferralStatus.PENDING,
        journey_status=PatientJourneyStatus.AWAITING_REFERRAL,
        idempotency_key=idempotency_key,
        created_by=actor_id,
    )
    database.add(referral)
    database.add(
        CaseEvent(case_id=case.id, event_type=CaseEventType.REFERRAL_CREATED, actor=actor_id)
    )
    database.flush()
    write_outbox(
        database,
        case_id=case.id,
        idempotency_key=f"referral-created:{referral.id}",
        event_type="referral_pending",
        recipient_role="facility",
        recipient_id=facility.external_id,
        payload={
            "referral_id": str(referral.id),
            "demonstration": True,
            "emergency_advice": (
                "If this may be an emergency, seek emergency care now; "
                "do not wait for digital acceptance."
            ),
        },
    )
    materialize_outbox(database)
    return referral


def accept_referral(database: Session, *, referral_id: UUID, facility_id: UUID) -> Referral:
    referral = database.scalar(select(Referral).where(Referral.id == referral_id).with_for_update())
    if referral is None or referral.facility_id != facility_id:
        raise LookupError("referral not found for this facility")
    case = database.scalar(
        select(PatientCase).where(PatientCase.id == referral.case_id).with_for_update()
    )
    if case is None:
        raise LookupError("case not found")
    accepted = database.scalar(
        select(Referral)
        .where(Referral.case_id == referral.case_id, Referral.status == ReferralStatus.ACCEPTED)
        .with_for_update()
    )
    if accepted is not None and accepted.id != referral.id:
        raise ValueError("another facility already accepted this referral")
    if referral.status is ReferralStatus.ACCEPTED:
        return referral
    if referral.status is not ReferralStatus.PENDING:
        raise ValueError("only pending referrals may be accepted")
    referral.status = ReferralStatus.ACCEPTED
    referral.accepted_at = datetime.now(UTC)
    database.add(
        CaseEvent(
            case_id=case.id,
            event_type=CaseEventType.REFERRAL_ACCEPTED,
            actor=f"facility:{facility_id}",
        )
    )
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case.id))
    if consent and consent.revoked_at is None:
        write_outbox(
            database,
            case_id=case.id,
            idempotency_key=f"accepted-patient:{referral.id}",
            event_type="referral_accepted",
            recipient_role="patient",
            recipient_id=consent.patient_account_id,
            payload={
                "referral_id": str(referral.id),
                "demonstration": True,
                "emergency_advice": (
                    "If this may be an emergency, seek emergency care now; "
                    "do not wait for digital acceptance."
                ),
            },
        )
    materialize_outbox(database)
    return referral


def decline_referral(database: Session, *, referral_id: UUID, facility_id: UUID) -> Referral:
    referral = database.scalar(select(Referral).where(Referral.id == referral_id).with_for_update())
    if referral is None or referral.facility_id != facility_id:
        raise LookupError("referral not found for this facility")
    if referral.status is not ReferralStatus.PENDING:
        raise ValueError("only pending referrals may be declined")
    referral.status = ReferralStatus.DECLINED
    database.add(
        CaseEvent(
            case_id=referral.case_id,
            event_type=CaseEventType.REFERRAL_DECLINED,
            actor=f"facility:{facility_id}",
        )
    )
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == referral.case_id))
    if consent is not None and consent.revoked_at is None:
        write_outbox(
            database,
            case_id=referral.case_id,
            idempotency_key=f"declined:{referral.id}",
            event_type="referral_declined",
            recipient_role="patient",
            recipient_id=consent.patient_account_id,
            payload={"referral_id": str(referral.id), "demonstration": True},
        )
        materialize_outbox(database)
    database.flush()
    return referral


def cancel_referral(database: Session, *, referral_id: UUID, actor_id: str) -> Referral:
    referral = database.scalar(select(Referral).where(Referral.id == referral_id).with_for_update())
    if referral is None:
        raise LookupError("referral not found")
    if referral.status is not ReferralStatus.PENDING:
        raise ValueError("only pending referrals may be cancelled")
    referral.status = ReferralStatus.CANCELLED
    database.add(
        CaseEvent(case_id=referral.case_id, event_type=CaseEventType.STATUS_CHANGED, actor=actor_id)
    )
    facility = database.get(Facility, referral.facility_id)
    if facility is not None:
        write_outbox(
            database,
            case_id=referral.case_id,
            idempotency_key=f"cancelled:{referral.id}",
            event_type="referral_cancelled",
            recipient_role="facility",
            recipient_id=facility.external_id,
            payload={"referral_id": str(referral.id), "demonstration": True},
        )
        materialize_outbox(database)
    database.flush()
    return referral


def expire_pending_referrals(database: Session, *, before: datetime) -> int:
    """Expire pending demo referrals older than an explicit UTC cutoff."""
    rows = list(
        database.scalars(
            select(Referral)
            .where(Referral.status == ReferralStatus.PENDING, Referral.created_at < before)
            .with_for_update(skip_locked=True)
        )
    )
    for referral in rows:
        referral.status = ReferralStatus.EXPIRED
        database.add(
            CaseEvent(
                case_id=referral.case_id,
                event_type=CaseEventType.STATUS_CHANGED,
                actor="system:demo-expiry",
            )
        )
        consent = database.scalar(
            select(CaseConsent).where(CaseConsent.case_id == referral.case_id)
        )
        if consent is not None and consent.revoked_at is None:
            write_outbox(
                database,
                case_id=referral.case_id,
                idempotency_key=f"expired:{referral.id}",
                event_type="referral_expired",
                recipient_role="patient",
                recipient_id=consent.patient_account_id,
                payload={"referral_id": str(referral.id), "demonstration": True},
            )
    materialize_outbox(database)
    database.flush()
    return len(rows)


def update_journey(
    database: Session,
    *,
    referral: Referral,
    target: PatientJourneyStatus,
    actor_id: str,
    actor_role: str,
) -> Referral:
    allowed = JOURNEY_TRANSITIONS[referral.journey_status]
    if target not in allowed:
        raise ValueError("invalid patient journey transition")
    if target is PatientJourneyStatus.EN_ROUTE and actor_role != "patient":
        raise PermissionError("only the patient may confirm en route")
    if target is not PatientJourneyStatus.EN_ROUTE and actor_role != "professional":
        raise PermissionError("a facility professional must confirm care milestones")
    if referral.status is not ReferralStatus.ACCEPTED:
        raise ValueError("patient journey begins after facility acceptance")
    referral.journey_status = target
    database.add(
        CaseEvent(
            case_id=referral.case_id,
            event_type=CaseEventType.PATIENT_JOURNEY_UPDATED,
            actor=actor_id,
        )
    )
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == referral.case_id))
    recipient_role = "facility" if target is PatientJourneyStatus.EN_ROUTE else "patient"
    recipient_id = None
    if recipient_role == "facility":
        facility = database.get(Facility, referral.facility_id)
        recipient_id = facility.external_id if facility else None
    elif consent is not None and consent.revoked_at is None:
        recipient_id = consent.patient_account_id
    if recipient_id is not None:
        write_outbox(
            database,
            case_id=referral.case_id,
            idempotency_key=f"journey:{referral.id}:{target.value}",
            event_type="patient_journey_updated",
            recipient_role=recipient_role,
            recipient_id=recipient_id,
            payload={
                "referral_id": str(referral.id),
                "journey_status": target.value,
                "demonstration": True,
            },
        )
        materialize_outbox(database)
    database.flush()
    return referral


def create_urgent_demo_alerts(
    database: Session,
    *,
    case_id: UUID,
    urgency: ClinicalUrgency,
    facility_ids: list[UUID],
) -> int:
    if urgency not in (ClinicalUrgency.IMMEDIATE, ClinicalUrgency.URGENT):
        return 0
    consent = database.scalar(select(CaseConsent).where(CaseConsent.case_id == case_id))
    if consent is None or consent.revoked_at is not None or not consent.share_case_details:
        return 0
    count = 0
    for facility_id in facility_ids:
        facility = database.get(Facility, facility_id)
        if facility is None or not facility.is_simulated:
            continue
        write_outbox(
            database,
            case_id=case_id,
            idempotency_key=f"synthetic-alert:{case_id}:{facility_id}:{urgency.value}",
            event_type="synthetic_urgent_case_alert",
            recipient_role="facility",
            recipient_id=facility.external_id,
            payload={
                "case_id": str(case_id),
                "clinical_urgency": urgency.value,
                "demonstration": True,
                "message": "Simulation only. Patients must not wait for digital acceptance.",
            },
        )
        count += 1
    materialize_outbox(database)
    return count


def notify_reviewer_case_ready(database: Session, *, case_id: UUID) -> None:
    """Create one replayable, explicitly simulated reviewer queue event."""
    write_outbox(
        database,
        case_id=case_id,
        idempotency_key=f"review-ready:{case_id}",
        event_type="synthetic_case_ready_for_review",
        recipient_role="clinician",
        recipient_id="professional:reviewer",
        payload={"case_id": str(case_id), "demonstration": True},
    )
    materialize_outbox(database)
