"""Persistence and vector-nearest-neighbor operations for knowledge sections."""

from __future__ import annotations

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeSectionRecord, KnowledgeSourceRecord


class PostgresKnowledgeRepository:
    """Store versioned synthetic/approved text and query normalized E5 vectors."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add_source(
        self,
        *,
        title: str,
        source_version: str,
        license_identifier: str,
        synthetic_fixture: bool,
        source_url: str | None = None,
        source_sha256: str | None = None,
    ) -> KnowledgeSourceRecord:
        source = KnowledgeSourceRecord(
            title=title,
            source_version=source_version,
            license_identifier=license_identifier,
            synthetic_fixture=synthetic_fixture,
            source_url=source_url,
            source_sha256=source_sha256,
        )
        self.session.add(source)
        self.session.flush()
        return source

    def add_section(
        self,
        *,
        source: KnowledgeSourceRecord,
        heading: str,
        content: str,
        embedding: list[float],
    ) -> KnowledgeSectionRecord:
        _validate_embedding(embedding)
        section = KnowledgeSectionRecord(
            source=source,
            heading=heading,
            content=content,
            embedding=embedding,
        )
        self.session.add(section)
        self.session.flush()
        return section

    def nearest_sections(
        self, query_embedding: list[float], *, limit: int = 5
    ) -> list[KnowledgeSectionRecord]:
        _validate_embedding(query_embedding)
        if not 1 <= limit <= 50:
            raise ValueError("vector retrieval limit must be between 1 and 50")
        distance = KnowledgeSectionRecord.embedding.cosine_distance(query_embedding)
        statement = (
            select(KnowledgeSectionRecord)
            .where(KnowledgeSectionRecord.embedding.is_not(None))
            .order_by(distance, KnowledgeSectionRecord.id)
            .limit(limit)
        )
        return list(self.session.scalars(statement))


def _validate_embedding(vector: list[float]) -> None:
    if len(vector) != 384 or any(not math.isfinite(value) for value in vector):
        raise ValueError("embedding must contain 384 finite values")
    norm = math.sqrt(sum(value * value for value in vector))
    if abs(norm - 1) > 1e-4:
        raise ValueError("embedding must be L2-normalized")
