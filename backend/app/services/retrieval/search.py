"""Traceable keyword, vector and reciprocal-rank hybrid knowledge retrieval."""

from __future__ import annotations

import math
import re
from collections import Counter
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from app.services.multimodal.contracts import EmbeddingInput, EmbeddingProvider


class KnowledgeSection(BaseModel):
    """One versioned source section and optional precomputed vector."""

    document_id: UUID
    section_id: UUID
    title: str = Field(min_length=1, max_length=300)
    heading: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=50_000)
    source_url: HttpUrl | None = None
    version: str = Field(min_length=1, max_length=100)
    license: str = Field(min_length=1, max_length=200)
    sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")
    synthetic_fixture: bool = False
    embedding: list[float] | None = None


class RetrievalResult(BaseModel):
    """Ranked section with the reference metadata needed to review it."""

    document_id: UUID
    section_id: UUID
    title: str
    heading: str
    excerpt: str
    source_url: str | None
    version: str
    license: str
    sha256: str | None
    synthetic_fixture: bool
    keyword_rank: int | None
    vector_rank: int | None
    reciprocal_rank_score: float


class RetrievalResponse(BaseModel):
    """Search result provenance and whether real vector retrieval was used."""

    query: str
    results: list[RetrievalResult]
    vector_search_used: bool
    retrieval_limitations: list[str] = Field(default_factory=list)


class HybridRetriever:
    """Fuse keyword and optional vector ranks without blending raw scores."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider | None = None,
        *,
        rrf_constant: int = 60,
    ) -> None:
        if rrf_constant <= 0:
            raise ValueError("RRF constant must be positive")
        self.embedding_provider = embedding_provider
        self.rrf_constant = rrf_constant

    async def search(
        self,
        query: str,
        sections: list[KnowledgeSection],
        *,
        limit: int = 5,
    ) -> RetrievalResponse:
        """Return reproducibly ranked results with source versions and licenses."""
        if not query.strip():
            raise ValueError("retrieval query must not be empty")
        if not 1 <= limit <= 50:
            raise ValueError("retrieval limit must be between 1 and 50")
        if not sections:
            return RetrievalResponse(
                query=query,
                results=[],
                vector_search_used=False,
                retrieval_limitations=["No guidance sections are currently available."],
            )

        keyword_order = self._keyword_order(query, sections)
        keyword_ranks = {section_id: rank for rank, section_id in enumerate(keyword_order, 1)}
        vector_ranks: dict[UUID, int] = {}
        vector_used = False
        if self.embedding_provider is not None:
            vector_ranks = await self._vector_order(query, sections)
            vector_used = bool(vector_ranks)

        by_id = {section.section_id: section for section in sections}
        ranked_ids = set(keyword_ranks) | set(vector_ranks)
        scores = {
            section_id: self._rrf(
                keyword_ranks.get(section_id), vector_ranks.get(section_id)
            )
            for section_id in ranked_ids
        }
        ordered = sorted(ranked_ids, key=lambda section_id: (-scores[section_id], str(section_id)))
        results = [
            RetrievalResult(
                document_id=by_id[section_id].document_id,
                section_id=section_id,
                title=by_id[section_id].title,
                heading=by_id[section_id].heading,
                excerpt=_excerpt(by_id[section_id].content),
                source_url=(
                    str(by_id[section_id].source_url)
                    if by_id[section_id].source_url is not None
                    else None
                ),
                version=by_id[section_id].version,
                license=by_id[section_id].license,
                sha256=by_id[section_id].sha256,
                synthetic_fixture=by_id[section_id].synthetic_fixture,
                keyword_rank=keyword_ranks.get(section_id),
                vector_rank=vector_ranks.get(section_id),
                reciprocal_rank_score=scores[section_id],
            )
            for section_id in ordered[:limit]
        ]
        limitations = []
        if self.embedding_provider is None:
            limitations.append("No semantic embedding provider is configured; keyword search only.")
        elif not vector_used:
            limitations.append("No compatible section vectors are available; keyword search only.")
        return RetrievalResponse(
            query=query,
            results=results,
            vector_search_used=vector_used,
            retrieval_limitations=limitations,
        )

    def _keyword_order(self, query: str, sections: list[KnowledgeSection]) -> list[UUID]:
        query_terms = set(_terms(query))
        if not query_terms:
            return []
        tokenized = {section.section_id: _terms(section.content) for section in sections}
        document_frequency = Counter(
            term for terms in tokenized.values() for term in set(terms)
        )
        scored: list[tuple[float, str, UUID]] = []
        total = len(sections)
        for section in sections:
            terms = tokenized[section.section_id]
            counts = Counter(terms)
            score = sum(
                math.log(1 + (total + 1) / (document_frequency[term] + 1))
                * counts[term]
                / max(math.sqrt(len(terms)), 1)
                for term in query_terms
                if counts[term]
            )
            if score > 0:
                scored.append((score, str(section.section_id), section.section_id))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [section_id for _score, _stable_id, section_id in scored]

    async def _vector_order(
        self,
        query: str,
        sections: list[KnowledgeSection],
    ) -> dict[UUID, int]:
        if self.embedding_provider is None:
            return {}
        candidates = [section for section in sections if section.embedding]
        if not candidates:
            return {}
        query_result = await self.embedding_provider.embed(
            EmbeddingInput(texts=[query], task="query")
        )
        query_vector = query_result.vectors[0]
        scored: list[tuple[float, str, UUID]] = []
        for section in candidates:
            if section.embedding is None or len(section.embedding) != len(query_vector):
                continue
            similarity = _cosine_similarity(query_vector, section.embedding)
            scored.append((similarity, str(section.section_id), section.section_id))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return {section_id: rank for rank, (_score, _stable_id, section_id) in enumerate(scored, 1)}

    def _rrf(self, keyword_rank: int | None, vector_rank: int | None) -> float:
        score = 0.0
        for rank in (keyword_rank, vector_rank):
            if rank is not None:
                score += 1 / (self.rrf_constant + rank)
        return score


def _terms(text: str) -> list[str]:
    return re.findall(r"[\w']+", text.casefold())


def _cosine_similarity(first: list[float], second: list[float]) -> float:
    dot = sum(left * right for left, right in zip(first, second, strict=True))
    first_norm = math.sqrt(sum(value * value for value in first))
    second_norm = math.sqrt(sum(value * value for value in second))
    if first_norm == 0 or second_norm == 0:
        return 0.0
    return dot / (first_norm * second_norm)


def _excerpt(text: str, limit: int = 600) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[:limit].rsplit(" ", 1)[0] + "…"
