"""Versioned knowledge-source and section metadata with pgvector support."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class KnowledgeSourceRecord(Base):
    """Document-level source, version, license and integrity metadata."""

    __tablename__ = "knowledge_sources"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    source_version: Mapped[str] = mapped_column(String(100), nullable=False)
    license_identifier: Mapped[str] = mapped_column(String(200), nullable=False)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    synthetic_fixture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    sections: Mapped[list[KnowledgeSectionRecord]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_knowledge_sources_sha256", "source_sha256"),
    )


class KnowledgeSectionRecord(Base):
    """A source excerpt kept with section provenance and optional embedding."""

    __tablename__ = "knowledge_sections"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    heading: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384).with_variant(JSON(), "sqlite"), nullable=True
    )
    source: Mapped[KnowledgeSourceRecord] = relationship(back_populates="sections")
