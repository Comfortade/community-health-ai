"""Facility directory records, including clearly flagged fictional facilities."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.enums import FacilityAvailability
from app.models.patient import enum_values


class Facility(Base):
    """Source-labelled facility information; capacity is never asserted as real."""

    __tablename__ = "facilities"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    external_id: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    capabilities: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    emergency_services: Mapped[str] = mapped_column(String(500), nullable=False, default="unknown")
    availability: Mapped[FacilityAvailability] = mapped_column(
        Enum(
            FacilityAvailability,
            name="facility_availability",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
        default=FacilityAvailability.UNKNOWN,
    )
    data_source: Mapped[str] = mapped_column(String(500), nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ProtocolTrace(Base):
    """Versioned record of which evidence and rule identifiers were considered."""

    __tablename__ = "protocol_traces"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    protocol_version: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    outcome: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(200), nullable=False)
    override_reason: Mapped[str | None] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
