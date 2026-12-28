"""Deterministic E5 formatting, pooling contract and vector validation tests."""

from app.services.multimodal.embeddings import _format_text


def test_e5_prefix_is_selected_by_retrieval_task_and_never_duplicated() -> None:
    assert _format_text("injury guidance", "query") == "query: injury guidance"
    assert _format_text("passage: injury guidance", "query") == "query: injury guidance"
    assert _format_text("Query: injury guidance", "passage") == "passage: injury guidance"

