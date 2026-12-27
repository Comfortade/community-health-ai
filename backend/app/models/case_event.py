"""Auditable patient-case events."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import CaseEventType, CaseStatus
from app.models.patient import enum_values

if TYPE_CHECKING:
    from app.models.patient_case import PatientCase


class CaseEvent(Base):
    """A timestamped workflow event with an optional status transition."""

    __tablename__ = "case_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patient_cases.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[CaseEventType] = mapped_column(
        Enum(
            CaseEventType,
            name="case_event_type",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
    )
    previous_status: Mapped[CaseStatus | None] = mapped_column(
        Enum(
            CaseStatus,
            name="case_event_previous_status",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=True,
    )
    new_status: Mapped[CaseStatus | None] = mapped_column(
        Enum(
            CaseStatus,
            name="case_event_new_status",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=True,
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False, default="patient")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    case: Mapped["PatientCase"] = relationship(back_populates="events")
