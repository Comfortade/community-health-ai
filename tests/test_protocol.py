import pytest
from app.models import ClinicalUrgency
from app.services.triage.protocol import ProtocolConfiguration, ProtocolEngine


def test_protocol_is_versioned_but_does_not_invent_rules() -> None:
    engine = ProtocolEngine(
        ProtocolConfiguration(version="demo-v1", required_evidence=("mechanism",))
    )
    result = engine.assess({})
    assert result.urgency is ClinicalUrgency.UNASSESSED
    assert result.protocol_version == "demo-v1"
    assert result.matched_rule_ids == ()
    assert result.missing_evidence == ("mechanism",)


def test_protocol_requires_a_version() -> None:
    with pytest.raises(ValueError):
        ProtocolEngine(ProtocolConfiguration(version=" "))
