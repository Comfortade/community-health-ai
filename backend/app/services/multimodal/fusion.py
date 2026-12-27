"""Structured late fusion that retains provenance, uncertainty and conflicts."""

from __future__ import annotations

import re
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator

from app.models.enums import EvidenceModality


class ObservationState(StrEnum):
    """Evidence polarity; absence of an observation never means a negative."""

    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    NEGATIVE = "negative"
    POSITIVE = "positive"


class VerificationState(StrEnum):
    """Whether a source statement has been confirmed by a patient or reviewer."""

    UNVERIFIED = "unverified"
    PATIENT_CONFIRMED = "patient_confirmed"
    PROFESSIONAL_REVIEWED = "professional_reviewed"


class EvidenceObservation(BaseModel):
    """One modality-specific observation with a traceable source reference."""

    observation_id: UUID = Field(default_factory=uuid4)
    evidence_id: UUID
    modality: EvidenceModality
    observation_type: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=2000)
    normalized_concept: str = Field(min_length=1, max_length=100)
    state: ObservationState
    supporting_source: str = Field(min_length=1, max_length=2000)
    source_start_offset: int | None = Field(default=None, ge=0)
    source_end_offset: int | None = Field(default=None, gt=0)
    model_identifier: str
    model_revision: str
    limitations: list[str] = Field(default_factory=list)
    verification_state: VerificationState = VerificationState.UNVERIFIED

    @model_validator(mode="after")
    def validate_source_offsets(self) -> EvidenceObservation:
        if (self.source_start_offset is None) != (self.source_end_offset is None):
            raise ValueError("source offsets must be both set or both absent")
        if (
            self.source_start_offset is not None
            and self.source_end_offset is not None
            and self.source_end_offset <= self.source_start_offset
        ):
            raise ValueError("source end offset must be greater than source start")
        if self.source_end_offset is not None and self.source_end_offset > len(
            self.supporting_source
        ):
            raise ValueError("source offsets exceed the supporting source")
        return self


class EvidenceConflict(BaseModel):
    """Explicit incompatible positive/negative observations on one concept."""

    normalized_concept: str
    observation_ids: list[UUID] = Field(min_length=2)
    states: list[ObservationState] = Field(min_length=2)
    clarification_needed: bool = True


class ConsolidatedEvidence(BaseModel):
    """Fused evidence with original observations and source references intact."""

    observations: list[EvidenceObservation]
    duplicate_observation_groups: list[list[UUID]] = Field(default_factory=list)
    conflicts: list[EvidenceConflict] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    source_evidence_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def every_reference_exists(self) -> ConsolidatedEvidence:
        observation_ids = {item.observation_id for item in self.observations}
        for group in self.duplicate_observation_groups:
            if len(group) < 2 or not set(group) <= observation_ids:
                raise ValueError("duplicate groups must reference at least two observations")
        for conflict in self.conflicts:
            if not set(conflict.observation_ids) <= observation_ids:
                raise ValueError("conflicts must reference existing observations")
        evidence_ids = {item.evidence_id for item in self.observations}
        if not set(self.source_evidence_ids) <= evidence_ids:
            raise ValueError("source evidence references must exist in observations")
        return self


class EvidenceFusionService:
    """Normalize equivalent concepts and expose missing/conflicting evidence."""

    REQUIRED_INFORMATION = (
        ("body_location", "Which body part is affected?"),
        ("mechanism", "What happened immediately before the problem began?"),
        ("onset", "When did this begin?"),
    )
    CONCEPT_ALIASES = {
        "swelling": "visible_swelling",
        "visible_swelling_or_shape_change": "visible_swelling",
        "visible swelling": "visible_swelling",
        "bruise": "visible_bruising",
        "bruising": "visible_bruising",
        "visible_bruising": "visible_bruising",
        "pain": "reported_pain",
        "reported pain": "reported_pain",
        "reported_pain": "reported_pain",
    }

    def fuse(self, observations: list[EvidenceObservation]) -> ConsolidatedEvidence:
        """Return deterministic late-fused evidence without combining raw text."""
        preserved = [
            item.model_copy(
                update={
                    "normalized_concept": self.CONCEPT_ALIASES.get(
                        item.normalized_concept.casefold().strip(),
                        item.normalized_concept.casefold().strip(),
                    )
                }
            )
            for item in observations
        ]
        duplicates = self._find_duplicates(preserved)
        conflicts = self._find_conflicts(preserved)
        represented = {item.normalized_concept for item in preserved}
        missing = [
            concept
            for concept, _question in self.REQUIRED_INFORMATION
            if concept not in represented
        ]
        clarifications = [
            question for concept, question in self.REQUIRED_INFORMATION if concept in missing
        ]
        clarifications.extend(
            f"Please clarify the conflicting reports about {conflict.normalized_concept}."
            for conflict in conflicts
        )
        clarifications.extend(
            f"Please clarify what is known about {item.normalized_concept}."
            for item in preserved
            if item.state in {ObservationState.UNKNOWN, ObservationState.UNAVAILABLE}
        )
        return ConsolidatedEvidence(
            observations=preserved,
            duplicate_observation_groups=duplicates,
            conflicts=conflicts,
            missing_information=missing,
            clarification_questions=list(dict.fromkeys(clarifications)),
            source_evidence_ids=list(dict.fromkeys(item.evidence_id for item in preserved)),
        )

    @staticmethod
    def _find_duplicates(
        observations: list[EvidenceObservation],
    ) -> list[list[UUID]]:
        signatures: dict[tuple[str, str, ObservationState], list[UUID]] = {}
        for item in observations:
            signature = (
                item.normalized_concept.casefold().strip(),
                _normalize_text(item.value),
                item.state,
            )
            signatures.setdefault(signature, []).append(item.observation_id)
        return [ids for ids in signatures.values() if len(ids) > 1]

    @staticmethod
    def _find_conflicts(observations: list[EvidenceObservation]) -> list[EvidenceConflict]:
        concepts: dict[str, list[EvidenceObservation]] = {}
        for item in observations:
            concepts.setdefault(item.normalized_concept.casefold().strip(), []).append(item)
        conflicts: list[EvidenceConflict] = []
        for concept, items in concepts.items():
            positive = [item for item in items if item.state is ObservationState.POSITIVE]
            negative = [item for item in items if item.state is ObservationState.NEGATIVE]
            if positive and negative:
                conflicts.append(
                    EvidenceConflict(
                        normalized_concept=concept,
                        observation_ids=[item.observation_id for item in positive + negative],
                        states=[item.state for item in positive + negative],
                    )
                )
        return conflicts


def _normalize_text(value: str) -> str:
    """Collapse spacing and punctuation for exact duplicate detection only."""
    return re.sub(r"[^\w\s]", "", " ".join(value.casefold().split()))
