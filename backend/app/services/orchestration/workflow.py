"""Resumable, bounded case workflow with no autonomous clinical decision step."""

from __future__ import annotations

import asyncio
import operator
from collections.abc import Sequence
from typing import Annotated, Any, TypedDict
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.services.multimodal.fusion import EvidenceFusionService, EvidenceObservation
from app.services.retrieval.search import HybridRetriever, KnowledgeSection


class CaseWorkflowState(TypedDict, total=False):
    """JSON-safe workflow state, checkpointed by case UUID as thread ID."""

    case_id: str
    incoming_observations: list[dict[str, Any]]
    observations: Annotated[list[dict[str, Any]], operator.add]
    validated_observation_count: int
    fused_evidence: dict[str, Any]
    missing_information: list[str]
    conflicts: list[dict[str, Any]]
    clarification_questions: list[str]
    retrieval_results: list[dict[str, Any]]
    retrieval_limitations: list[str]
    clarification_attempts: int
    max_clarification_attempts: int
    workflow_status: str
    assessment: dict[str, Any]
    professional_review_required: bool
    provisional_urgency: str


_LOCAL_CHECKPOINTER = InMemorySaver()


def build_case_workflow(
    *,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    retriever: HybridRetriever | None = None,
    knowledge_sections: Sequence[KnowledgeSection] = (),
    max_clarification_attempts: int = 2,
):
    """Compile the approved deterministic graph with an injectable checkpointer."""
    if not 1 <= max_clarification_attempts <= 5:
        raise ValueError("clarification attempts must be between 1 and 5")
    active_retriever = retriever or HybridRetriever()
    sections = list(knowledge_sections)

    def validate_intake(state: CaseWorkflowState) -> dict[str, Any]:
        case_id = str(UUID(state["case_id"]))
        incoming = [
            EvidenceObservation.model_validate(item)
            for item in state.get("incoming_observations", [])
        ]
        if not incoming and not state.get("observations"):
            raise ValueError("case workflow requires at least one validated evidence observation")
        return {
            "case_id": case_id,
            "observations": [item.model_dump(mode="json") for item in incoming],
            "max_clarification_attempts": state.get(
                "max_clarification_attempts", max_clarification_attempts
            ),
        }

    def process_modalities(state: CaseWorkflowState) -> dict[str, Any]:
        observations = [
            EvidenceObservation.model_validate(item) for item in state.get("observations", [])
        ]
        return {"validated_observation_count": len(observations)}

    def fuse_evidence(state: CaseWorkflowState) -> dict[str, Any]:
        observations = [
            EvidenceObservation.model_validate(item) for item in state.get("observations", [])
        ]
        fused = EvidenceFusionService().fuse(observations)
        return {"fused_evidence": fused.model_dump(mode="json")}

    def detect_missing_information(state: CaseWorkflowState) -> dict[str, Any]:
        fused = state["fused_evidence"]
        return {
            "missing_information": fused["missing_information"],
            "conflicts": fused["conflicts"],
            "clarification_questions": fused["clarification_questions"],
        }

    def retrieve_guidance(state: CaseWorkflowState) -> dict[str, Any]:
        values = [item["value"] for item in state.get("observations", [])]
        query = " ".join(values).strip() or "injury intake"
        result = asyncio.run(active_retriever.search(query, sections, limit=5))
        return {
            "retrieval_results": [item.model_dump(mode="json") for item in result.results],
            "retrieval_limitations": result.retrieval_limitations,
        }

    def route_for_clarification(state: CaseWorkflowState) -> str:
        needs_clarification = bool(state.get("clarification_questions"))
        attempts = state.get("clarification_attempts", 0)
        maximum = state.get("max_clarification_attempts", max_clarification_attempts)
        if needs_clarification and attempts < maximum:
            return "generate_clarification"
        return "consolidate_assessment"

    def generate_clarification(state: CaseWorkflowState) -> dict[str, Any]:
        return {
            "clarification_attempts": state.get("clarification_attempts", 0) + 1,
            "workflow_status": "awaiting_clarification",
        }

    def consolidate_assessment(state: CaseWorkflowState) -> dict[str, Any]:
        observations = state.get("observations", [])
        reported = list(dict.fromkeys(item["value"] for item in observations))
        return {
            "assessment": {
                "reported_evidence": reported,
                "observations": observations,
                "missing_information": state.get("missing_information", []),
                "conflicting_observations": state.get("conflicts", []),
                "clarification_questions": state.get("clarification_questions", []),
                "references": state.get("retrieval_results", []),
                "retrieval_limitations": state.get("retrieval_limitations", []),
                "structured_summary": (
                    "Patient-reported and modality-specific evidence is consolidated for review."
                ),
            },
            "workflow_status": "ready_for_professional_review",
        }

    def flag_professional_review(_state: CaseWorkflowState) -> dict[str, Any]:
        return {
            "professional_review_required": True,
            "provisional_urgency": "unassessed",
        }

    graph = StateGraph(CaseWorkflowState)
    graph.add_node("validate_intake", validate_intake)
    graph.add_node("process_and_validate_modalities", process_modalities)
    graph.add_node("fuse_evidence", fuse_evidence)
    graph.add_node("detect_missing_information", detect_missing_information)
    graph.add_node("retrieve_guidance", retrieve_guidance)
    graph.add_node("generate_clarification", generate_clarification)
    graph.add_node("consolidate_assessment", consolidate_assessment)
    graph.add_node("flag_professional_review", flag_professional_review)
    graph.add_edge(START, "validate_intake")
    graph.add_edge("validate_intake", "process_and_validate_modalities")
    graph.add_edge("process_and_validate_modalities", "fuse_evidence")
    graph.add_edge("fuse_evidence", "detect_missing_information")
    graph.add_edge("detect_missing_information", "retrieve_guidance")
    graph.add_conditional_edges(
        "retrieve_guidance",
        route_for_clarification,
        {
            "generate_clarification": "generate_clarification",
            "consolidate_assessment": "consolidate_assessment",
        },
    )
    graph.add_edge("generate_clarification", "flag_professional_review")
    graph.add_edge("consolidate_assessment", "flag_professional_review")
    graph.add_edge("flag_professional_review", END)
    return graph.compile(checkpointer=checkpointer)


def run_case_workflow(
    *,
    case_id: UUID,
    incoming_observations: list[dict[str, Any]],
    database_url: str,
    max_clarification_attempts: int = 2,
) -> CaseWorkflowState:
    """Invoke the graph under a case-scoped PostgreSQL or local test checkpoint."""
    initial_state: CaseWorkflowState = {
        "case_id": str(case_id),
        "incoming_observations": incoming_observations,
        "max_clarification_attempts": max_clarification_attempts,
    }
    config = {"configurable": {"thread_id": str(case_id)}}
    if database_url.startswith("postgresql+psycopg://"):
        from langgraph.checkpoint.postgres import PostgresSaver

        psycopg_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        with PostgresSaver.from_conn_string(psycopg_url) as checkpointer:
            checkpointer.setup()
            graph = build_case_workflow(
                checkpointer=checkpointer,
                max_clarification_attempts=max_clarification_attempts,
            )
            return graph.invoke(initial_state, config)

    graph = build_case_workflow(
        checkpointer=_LOCAL_CHECKPOINTER,
        max_clarification_attempts=max_clarification_attempts,
    )
    return graph.invoke(initial_state, config)
