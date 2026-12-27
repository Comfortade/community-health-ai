"""Hybrid retrieval ranking and provenance checks using synthetic sections."""

import asyncio
from uuid import uuid4

import pytest
from app.services.multimodal.contracts import EmbeddingInput
from app.services.multimodal.mock import MockEmbeddingProvider
from app.services.retrieval.search import HybridRetriever, KnowledgeSection


def section(content: str, *, embedding: list[float] | None = None) -> KnowledgeSection:
    return KnowledgeSection(
        document_id=uuid4(),
        section_id=uuid4(),
        title="Synthetic injury guide",
        heading="Example section",
        content=content,
        source_url="https://example.invalid/synthetic-guide",
        version="fixture-v1",
        license="synthetic-test-only",
        synthetic_fixture=True,
        embedding=embedding,
    )


def test_keyword_search_returns_traceable_synthetic_sections() -> None:
    relevant = section("A synthetic note about a swollen ankle.")
    other = section("Synthetic notes about a hand cut.")

    result = asyncio.run(HybridRetriever().search("swollen ankle", [other, relevant]))

    assert result.vector_search_used is False
    assert result.results[0].section_id == relevant.section_id
    assert result.results[0].document_id == relevant.document_id
    assert result.results[0].synthetic_fixture is True
    assert str(result.results[0].source_url) == "https://example.invalid/synthetic-guide"
    assert result.results[0].version == "fixture-v1"
    assert result.results[0].license == "synthetic-test-only"
    assert result.results[0].keyword_rank == 1


def test_hybrid_retrieval_combines_keyword_and_vector_ranks() -> None:
    async def scenario():
        embedder = MockEmbeddingProvider(dimensions=64)
        texts = ["ankle swelling", "hand cut"]
        vectors = (await embedder.embed(EmbeddingInput(texts=texts))).vectors
        matching = section("Ankle swelling is reported.", embedding=vectors[0])
        other = section("A synthetic hand cut report.", embedding=vectors[1])

        result = await HybridRetriever(embedder).search("ankle swelling", [other, matching])
        return result, matching

    result, matching = asyncio.run(scenario())

    assert result.vector_search_used is True
    assert result.results[0].section_id == matching.section_id
    assert result.results[0].keyword_rank == 1
    assert result.results[0].vector_rank == 1
    assert result.results[0].reciprocal_rank_score > 0


def test_empty_retrieval_and_empty_query_are_explicit() -> None:
    empty = asyncio.run(HybridRetriever().search("synthetic query", []))
    assert empty.results == []
    assert empty.vector_search_used is False
    assert empty.retrieval_limitations


def test_empty_query_is_rejected() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        asyncio.run(HybridRetriever().search(" ", [section("synthetic")]))
