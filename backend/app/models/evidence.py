"""Original and extracted case evidence."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, CheckConstraint, DateTime, Enum, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import EvidenceModality, ProcessingStatus
from app.models.patient import enum_values

if TYPE_CHECKING:
    from app.models.patient_case import PatientCase


class EvidenceItem(Base):
    """A source-preserving text, audio or image item attached to a case."""

    __tablename__ = "evidence_items"
    __table_args__ = (
        CheckConstraint(
            "(original_content IS NOT NULL AND private_file_ref IS NULL) OR "
            "(original_content IS NULL AND private_file_ref IS NOT NULL)",
            name="ck_evidence_content_or_file_reference",
        ),
        CheckConstraint(
            "original_content IS NULL OR length(trim(original_content)) > 0",
            name="ck_evidence_text_not_blank",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patient_cases.id", ondelete="CASCADE"), index=True
    )
    modality: Mapped[EvidenceModality] = mapped_column(
        Enum(
            EvidenceModality,
            name="evidence_modality",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
    )
    original_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    private_file_ref: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    extracted_information: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    source_provenance: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        Enum(
            ProcessingStatus,
            name="evidence_processing_status",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
        default=ProcessingStatus.PENDING,
    )
    model_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recorded_uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    case: Mapped["PatientCase"] = relationship(back_populates="evidence_items")
