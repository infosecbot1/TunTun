from __future__ import annotations

from typing import cast
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_core.services.providers.output_pipeline import SanitizedTtsSegment
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request


def test_openai_tts_wire_builder_returns_exact_canonical_request() -> None:
    request, body = build_openai_tts_wire_request(
        text="Hello नमस्ते",
        model="tts-1",
    )

    assert request == {
        "input": "Hello नमस्ते",
        "model": "tts-1",
        "response_format": "pcm",
        "voice": "alloy",
    }
    assert body == canonical_mapping_bytes(request)


@pytest.mark.parametrize(
    ("text", "model"),
    (
        ("", "tts-1"),
        ("x" * 4_097, "tts-1"),
        ("e\N{COMBINING ACUTE ACCENT}", "tts-1"),
        ("safe", "tts-1-hd"),
    ),
)
def test_openai_tts_wire_builder_rejects_unbound_inputs(text: str, model: str) -> None:
    with pytest.raises(ValueError, match="^openai_tts_wire_request_invalid$"):
        build_openai_tts_wire_request(text=text, model=model)


def test_sanitized_tts_segment_rejects_malformed_categories_with_stable_error() -> None:
    with pytest.raises(ValueError, match="^sanitized_tts_segment_invalid$"):
        SanitizedTtsSegment(
            text="safe",
            redaction_receipt_id=uuid4(),
            output_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id="route-hmac-v1",
                value_b64="A" * 43 + "=",
            ),
            removed_categories=cast(tuple[str, ...], (["bad"],)),
            policy_version="test-v1",
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
        )
