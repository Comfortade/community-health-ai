"""Versioned protocol boundary. No clinical rules are bundled with this prototype."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Assessment, ClinicalUrgency, ProtocolTrace


@dataclass(frozen=True)
class ProtocolConfiguration:
    """Immutable protocol metadata; rule content must be supplied by reviewers."""

    version: str
    rule_ids: tuple[str, ...] = ()
    required_evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProtocolResult:
    """Traceable protocol response without model-generated clinical decisions."""

    urgency: ClinicalUrgency
    protocol_version: str
    matched_rule_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    explanation: str


class ProtocolEngine:
    """Interface implementation that deliberately makes no rule decisions."""

    def __init__(self, configuration: ProtocolConfiguration) -> None:
        if not configuration.version.strip():
            raise ValueError("protocol version must be explicit")
        self.configuration = configuration

    def assess(self, evidence: dict[str, object]) -> ProtocolResult:
        missing = tuple(key for key in self.configuration.required_evidence if key not in evidence)
        return ProtocolResult(
            urgency=ClinicalUrgency.UNASSESSED,
            protocol_version=self.configuration.version,
            matched_rule_ids=(),
            missing_evidence=missing,
            explanation="No clinically authored and validated rules are configured.",
        )


def assign_clinical_urgency(
    database: Session,
    *,
    case_id: UUID,
    urgency: ClinicalUrgency,
    actor_id: str,
    actor_role: str,
    synthetic_fixture: bool = False,
    protocol_version: str = "no-rules-v1",
    evidence_ids: tuple[str, ...] = (),
    override_reason: str | None = None,
) -> Assessment:
    """Persist explicit clinician/demo assignment with a traceable audit record."""
    if not actor_id.strip() or (actor_role != "clinician" and not synthetic_fixture):
        raise PermissionError("urgency assignment requires a clinician or labeled fixture")
    if actor_role != "clinician" and not synthetic_fixture:
        raise PermissionError("synthetic fixture assignment must be explicitly labeled")
    assessment = database.get(Assessment, case_id)
    if assessment is None:
        raise LookupError("assessment not found")
    previous = assessment.clinical_urgency
    if previous is not ClinicalUrgency.UNASSESSED and not override_reason:
        raise ValueError("changing an assessed urgency requires an override reason")
    assessment.clinical_urgency = urgency
    database.add(
        ProtocolTrace(
            case_id=case_id,
            protocol_version=protocol_version,
            rule_ids=[],
            evidence_ids=list(evidence_ids),
            outcome=urgency.value,
            actor_id=actor_id,
            override_reason=override_reason,
        )
    )
    database.flush()
    return assessment
