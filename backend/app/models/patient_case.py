"""Patient cases and their associated evidence, assessment and event records."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, String, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import CaseStatus, PreferredLanguage
from app.models.patient import enum_values

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.case_event import CaseEvent
    from app.models.evidence import EvidenceItem
    from app.models.patient import Patient


class PatientCase(Base):
    """A patient-reported injury intake case."""

    __tablename__ = "patient_cases"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), index=True
    )
    original_patient_complaint: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[PreferredLanguage] = mapped_column(
        Enum(
            PreferredLanguage,
            name="case_language",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
    )
    reported_injury_mechanism: Mapped[str | None] = mapped_column(Text, nullable=True)
    reported_onset: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reported_duration: Mapped[str | None] = mapped_column(String(500), nullable=True)
    suspected_injury_categories: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default=text("'[]'")
    )
    assessment_status: Mapped[CaseStatus] = mapped_column(
        Enum(
            CaseStatus,
            name="case_status",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
        default=CaseStatus.INTAKE,
        server_default=CaseStatus.INTAKE.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    patient: Mapped["Patient"] = relationship(back_populates="cases")
    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    assessment: Mapped["Assessment"] = relationship(
        back_populates="case", cascade="all, delete-orphan", uselist=False
    )
    events: Mapped[list["CaseEvent"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", order_by="CaseEvent.created_at"
    )
