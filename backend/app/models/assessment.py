"""Consolidated patient evidence and review state."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import AssessmentReviewStatus, ClinicalUrgency
from app.models.patient import enum_values

if TYPE_CHECKING:
    from app.models.patient_case import PatientCase


class Assessment(Base):
    """Evidence summary for one case; no autonomous clinical decision is made."""

    __tablename__ = "assessments"

    case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patient_cases.id", ondelete="CASCADE"), primary_key=True
    )
    consolidated_symptoms: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    visual_observations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    injury_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    missing_information: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    conflicting_observations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    clarification_questions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    retrieval_references: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    structured_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[AssessmentReviewStatus] = mapped_column(
        Enum(
            AssessmentReviewStatus,
            name="assessment_review_status",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
        default=AssessmentReviewStatus.PENDING,
    )
    clinical_urgency: Mapped[ClinicalUrgency] = mapped_column(
        Enum(
            ClinicalUrgency,
            name="clinical_urgency",
            native_enum=False,
            create_constraint=True,
            length=32,
            values_callable=enum_values,
        ),
        nullable=False,
        default=ClinicalUrgency.UNASSESSED,
        server_default=ClinicalUrgency.UNASSESSED.value,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    case: Mapped["PatientCase"] = relationship(back_populates="assessment")
