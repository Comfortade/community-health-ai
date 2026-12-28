"""Patient demonstration records."""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import AgeGroup, PreferredLanguage

if TYPE_CHECKING:
    from app.models.patient_case import PatientCase


def enum_values(enum_type: type[StrEnum]) -> list[str]:
    """Store stable enum values instead of Python member names."""
    return [member.value for member in enum_type]


class Patient(Base):
    """An anonymized patient record for synthetic demonstrations."""

    __tablename__ = "patients"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    anonymized_demo_identifier: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    demo_account_id: Mapped[str] = mapped_column(
        String(100), nullable=False, default="patient-demo"
    )
    preferred_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    preferred_language: Mapped[PreferredLanguage] = mapped_column(
        Enum(
            PreferredLanguage,
            name="preferred_language",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=False,
    )
    age_group: Mapped[AgeGroup | None] = mapped_column(
        Enum(
            AgeGroup,
            name="patient_age_group",
            native_enum=False,
            create_constraint=True,
            values_callable=enum_values,
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    cases: Mapped[list["PatientCase"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
