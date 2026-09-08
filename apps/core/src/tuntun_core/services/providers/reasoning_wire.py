from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, cast

import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value
from tuntun_contracts.provider import (
    SanitizedProviderMessage,
    SanitizedToolReference,
)
from tuntun_contracts.qwen import QWEN_MODEL
from tuntun_core.services.providers.allowlist import ALLOWED_OPENAI_MODELS

_OPENAI_ROLES = {
    "system": "system",
    "user": "user",
    "assistant": "assistant",
    # Memory stays a separately-labelled trusted instruction at the provider
    # boundary; the private internal role is never sent as an unsupported role.
    "memory_data": "developer",
}
_OUTPUT_SCHEMA_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def build_reasoning_sanitized_input_body(
    *,
    messages: tuple[SanitizedProviderMessage, ...],
    allowed_tools: tuple[SanitizedToolReference, ...],
    store: bool,
) -> bytes:
    """Return the provider-independent, already-sanitized reasoning input."""

    if (
        type(messages) is not tuple
        or not 1 <= len(messages) <= 32
        or any(type(message) is not SanitizedProviderMessage for message in messages)
    ):
        raise TypeError("reasoning messages must be an exact non-empty sanitized tuple")
    if type(allowed_tools) is not tuple or allowed_tools:
        raise ValueError("reasoning tools are disabled in Phase 1")
    if store is not False:
        raise ValueError("reasoning store must be false")
    return canonical_mapping_bytes(
        {
            "allowed_tools": [],
            "messages": [message.model_dump(mode="json") for message in messages],
            "store": False,
        }
    )


def build_openai_reasoning_wire_request(
    *,
    model: str,
    messages: tuple[SanitizedProviderMessage, ...],
    allowed_tools: tuple[SanitizedToolReference, ...],
    max_output_tokens: int,
    store: bool,
    output_schema: Mapping[str, Any],
    output_schema_name: str = "assistant_turn",
) -> tuple[dict[str, Any], bytes]:
    """Return one detached payload plus its exact canonical semantic body."""

    if type(model) is not str or model not in ALLOWED_OPENAI_MODELS or model != "gpt-5.6-sol":
        raise ValueError("reasoning model not allowed")
    if (
        type(messages) is not tuple
        or not 1 <= len(messages) <= 32
        or any(type(message) is not SanitizedProviderMessage for message in messages)
    ):
        raise TypeError("reasoning messages must be an exact non-empty sanitized tuple")
    if type(allowed_tools) is not tuple or allowed_tools:
        raise ValueError("reasoning tools are disabled in Phase 1")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16_384:
        raise ValueError("reasoning max output tokens outside bounds")
    if store is not False:
        raise ValueError("reasoning store must be false")
    if not isinstance(output_schema, Mapping):
        raise TypeError("reasoning output schema must be a mapping")
    if (
        type(output_schema_name) is not str
        or _OUTPUT_SCHEMA_NAME.fullmatch(output_schema_name) is None
    ):
        raise ValueError("reasoning output schema name invalid")

    schema_body = canonical_mapping_bytes(output_schema)
    if len(schema_body) > 1_048_576:
        raise ValueError("reasoning output schema outside bounds")
    validated_schema = parse_bounded_json_value(schema_body, max_bytes=1_048_576)
    if type(validated_schema) is not dict:
        raise TypeError("reasoning output schema must be an object")
    # The SDK JSON encoder needs only standard JSON types, not Decimal values
    # returned by the hostile-input parser for numeric schema keywords.
    schema_snapshot = json.loads(schema_body)

    payload = {
        "model": model,
        "input": [
            {"role": _OPENAI_ROLES[message.role], "content": message.content}
            for message in messages
        ],
        "store": False,
        "tools": [],
        "tool_choice": "none",
        "service_tier": "default",
        "max_output_tokens": max_output_tokens,
        "reasoning": {"effort": "low"},
        "text": {
            "format": {
                "type": "json_schema",
                "name": output_schema_name,
                "schema": schema_snapshot,
                "strict": True,
            }
        },
    }
    canonical_body = canonical_mapping_bytes(payload)
    validated_payload = parse_bounded_json_value(canonical_body, max_bytes=8_388_608)
    if type(validated_payload) is not dict:  # Defensive: payload above is an object.
        raise AssertionError("reasoning wire payload must be an object")
    detached = json.loads(canonical_body)
    return detached, canonical_body


def _qwen_messages(messages: tuple[SanitizedProviderMessage, ...]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in messages]


def build_qwen_reasoning_wire_request(
    *,
    model: str,
    messages: tuple[SanitizedProviderMessage, ...],
    allowed_tools: tuple[SanitizedToolReference, ...],
    max_output_tokens: int,
    store: bool,
) -> tuple[dict[str, object], bytes]:
    if model != QWEN_MODEL:
        raise ValueError("qwen_model_not_allowed")
    if (
        type(messages) is not tuple
        or not 1 <= len(messages) <= 32
        or any(type(message) is not SanitizedProviderMessage for message in messages)
    ):
        raise TypeError("qwen messages must be an exact non-empty sanitized tuple")
    if any(message.role == "memory_data" for message in messages):
        raise PermissionError("qwen_memory_data_forbidden")
    if type(allowed_tools) is not tuple or allowed_tools:
        raise ValueError("qwen tools are disabled in Phase 1")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16_384:
        raise ValueError("qwen max output tokens outside bounds")
    if store is not False:
        raise ValueError("qwen store must be false")
    payload: dict[str, object] = {
        "max_tokens": max_output_tokens,
        "messages": _qwen_messages(messages),
        "model": model,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    return payload, rfc8785.dumps(cast(Rfc8785Value, payload))
