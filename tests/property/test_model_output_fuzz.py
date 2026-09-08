from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st
from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_core.services.providers.output_validator import AssistantTurn


@given(data=st.binary(max_size=1_048_576))
@settings(max_examples=60, deadline=None)
def test_assistant_turn_is_exact_contract_or_typed_reject(data: bytes) -> None:
    try:
        value = parse_contract_json(
            AssistantTurn,
            data,
            max_bytes=1_048_576,
            require_canonical=False,
        )
    except (ContractParseError, TypeError, ValueError, UnicodeError):
        return

    assert type(value) is AssistantTurn
    assert len(value.memory_proposals) <= 8
    assert len(value.action_proposals) <= 8
