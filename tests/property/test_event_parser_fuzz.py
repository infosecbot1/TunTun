from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st
from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_contracts.reachy_wire import MAX_CONTROL_FRAME_JSON_BYTES, SignedControlFrameV1


@given(data=st.binary(max_size=131_072))
@settings(max_examples=80, deadline=None)
def test_reachy_control_event_parser_returns_exact_contract_or_typed_reject(
    data: bytes,
) -> None:
    try:
        value = parse_contract_json(
            SignedControlFrameV1,
            data,
            max_bytes=MAX_CONTROL_FRAME_JSON_BYTES,
            require_canonical=False,
        )
    except (ContractParseError, TypeError, ValueError, UnicodeError):
        return

    assert type(value) is SignedControlFrameV1
