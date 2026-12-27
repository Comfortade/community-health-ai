"""Offline LangGraph transitions, resumption and safety invariants."""

from uuid import uuid4

import pytest
from app.models.enums import EvidenceModality
from app.services.multimodal.fusion import EvidenceObservation, ObservationState
from app.services.orchestration.workflow import build_case_workflow
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import ValidationError


def make_observation(concept: str, value: str) -> dict:
    return EvidenceObservation(
        evidence_id=uuid4(),
        modality=EvidenceModality.TEXT,
        observation_type="patient_reported",
        value=value,
        normalized_concept=concept,
        state=ObservationState.POSITIVE,
        supporting_source=value,
        model_identifier="synthetic-fixture",
        model_revision="fixture-v1",
        limitations=["Synthetic test evidence."],
    ).model_dump(mode="json")


def test_graph_pauses_for_missing_information_then_resumes_by_case_id() -> None:
    checkpointer = InMemorySaver()
    graph = build_case_workflow(checkpointer=checkpointer)
    case_id = str(uuid4())
    config = {"configurable": {"thread_id": case_id}}
    first = graph.invoke(
        {
            "case_id": case_id,
            "incoming_observations": [make_observation("body_location", "right hand")],
        },
        config,
    )

    assert first["workflow_status"] == "awaiting_clarification"
    assert first["clarification_attempts"] == 1
    assert first["provisional_urgency"] == "unassessed"

    resumed = graph.invoke(
        {
            "incoming_observations": [
                make_observation("mechanism", "fell while walking"),
                make_observation("onset", "this morning"),
            ]
        },
        config,
    )

    assert resumed["workflow_status"] == "ready_for_professional_review"
    assert len(resumed["observations"]) == 3
    assert resumed["missing_information"] == []
    assert resumed["professional_review_required"] is True
    assert resumed["provisional_urgency"] == "unassessed"


def test_graph_bounds_clarification_loops_and_routes_to_review() -> None:
    graph = build_case_workflow(checkpointer=InMemorySaver(), max_clarification_attempts=2)
    case_id = str(uuid4())
    config = {"configurable": {"thread_id": case_id}}
    state = graph.invoke(
        {
            "case_id": case_id,
            "incoming_observations": [make_observation("body_location", "left ankle")],
        },
        config,
    )
    assert state["clarification_attempts"] == 1

    state = graph.invoke({"incoming_observations": []}, config)
    assert state["clarification_attempts"] == 2
    assert state["workflow_status"] == "awaiting_clarification"

    state = graph.invoke({"incoming_observations": []}, config)
    assert state["workflow_status"] == "ready_for_professional_review"
    assert state["professional_review_required"] is True
    assert state["provisional_urgency"] == "unassessed"


def test_graph_routes_conflicting_observations_to_clarification() -> None:
    graph = build_case_workflow(checkpointer=InMemorySaver())
    case_id = str(uuid4())
    positive = EvidenceObservation.model_validate(
        make_observation("body_location", "right hand")
    )
    negative = positive.model_copy(
        update={"state": ObservationState.NEGATIVE, "value": "no hand concern reported"}
    )
    state = graph.invoke(
        {
            "case_id": case_id,
            "incoming_observations": [
                positive.model_dump(mode="json"),
                negative.model_dump(mode="json"),
                make_observation("mechanism", "synthetic fall"),
                make_observation("onset", "synthetic morning"),
            ],
        },
        {"configurable": {"thread_id": case_id}},
    )

    assert state["workflow_status"] == "awaiting_clarification"
    assert len(state["conflicts"]) == 1
    assert any("conflicting reports" in item for item in state["clarification_questions"])


def test_graph_rejects_invalid_model_evidence() -> None:
    graph = build_case_workflow(checkpointer=InMemorySaver())
    case_id = str(uuid4())
    invalid = {"evidence_id": str(uuid4()), "modality": "text"}

    with pytest.raises(ValidationError):
        graph.invoke(
            {"case_id": case_id, "incoming_observations": [invalid]},
            {"configurable": {"thread_id": case_id}},
        )
