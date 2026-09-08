from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError
from tuntun_contracts.base import ContractParseError, parse_bounded_json_value
from tuntun_contracts.budget import (
    LlmUsageUnits,
    SttUsageUnits,
    UsageUnits,
    WebSearchUsageUnits,
)

_ADAPTER: TypeAdapter[UsageUnits] = TypeAdapter(UsageUnits)


@given(data=st.binary(max_size=262_144))
@settings(max_examples=80, deadline=None)
def test_provider_usage_is_nonnegative_bounded_or_typed_reject(data: bytes) -> None:
    try:
        parse_bounded_json_value(data, max_bytes=262_144)
        value = _ADAPTER.validate_json(data, strict=True)
    except (ContractParseError, ValidationError, TypeError, ValueError, UnicodeError):
        return

    if isinstance(value, (LlmUsageUnits, WebSearchUsageUnits)):
        assert 0 <= value.input_tokens <= 1_000_000
        assert 0 <= value.output_tokens <= 1_000_000
    if isinstance(value, SttUsageUnits):
        assert 0 <= value.audio_millis <= 90_000


@pytest.mark.parametrize(
    "payload",
    [
        {"category": "llm", "input_tokens": 1_000_001, "output_tokens": 0},
        {"category": "llm", "input_tokens": 0, "output_tokens": 1_000_001},
        {"category": "stt", "audio_millis": 90_001},
        {
            "category": "web_search",
            "input_tokens": 1_000_001,
            "output_tokens": 0,
            "web_search_calls": 1,
        },
    ],
)
def test_phase1_provider_usage_caps_are_fixed(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        _ADAPTER.validate_python(payload)
