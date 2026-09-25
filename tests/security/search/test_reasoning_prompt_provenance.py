from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.openai.search import build_openai_search_reasoning_wire_request
from tuntun_core.services.search import reasoning_controls as controls

from tests.security.search.test_answer_schema_absence import _reasoning_input


def test_manifest_matches_actual_static_wire_controls() -> None:
    payload, _ = build_openai_search_reasoning_wire_request(_reasoning_input())
    assert [message["role"] for message in payload["input"]] == ["system", "user"]
    payload["input"] = payload["input"][:1]
    expected = canonical_mapping_bytes(
        {"schema_version": "tuntun.search.reasoning-prompt.v1", "wire_template": payload}
    )
    assert controls.search_reasoning_prompt_manifest_bytes() == expected
    assert controls.search_reasoning_prompt_sha256() == hashlib.sha256(expected).hexdigest()


def test_private_input_does_not_enter_public_manifest() -> None:
    original = _reasoning_input()
    changed_excerpts = tuple(
        excerpt.model_copy(
            update={
                "citation_id": f"changed-{index}",
                "normalized_text": f"SYNTHETIC_PRIVATE_EXCERPT_{index}",
            }
        )
        for index, excerpt in enumerate(original.excerpts, start=1)
    )
    changed = replace(
        original,
        turn_id=UUID("40000000-0000-4000-8000-000000000404"),
        session_id=UUID("50000000-0000-4000-8000-000000000505"),
        current_question="SYNTHETIC_PRIVATE_QUESTION",
        locale="en",
        excerpts=changed_excerpts,
    )
    before = controls.search_reasoning_prompt_manifest_bytes()
    assert (
        build_openai_search_reasoning_wire_request(original)[1]
        != (build_openai_search_reasoning_wire_request(changed)[1])
    )
    assert controls.search_reasoning_prompt_manifest_bytes() == before
    private_values = (
        original.current_question,
        str(original.turn_id),
        str(original.session_id),
        changed.current_question,
        str(changed.turn_id),
        str(changed.session_id),
        *(excerpt.citation_id for excerpt in original.excerpts),
        *(excerpt.normalized_text for excerpt in original.excerpts),
        *(excerpt.citation_id for excerpt in changed.excerpts),
        *(excerpt.normalized_text for excerpt in changed.excerpts),
    )
    assert all(value.encode() not in before for value in private_values)


@pytest.mark.parametrize("value", [None, b"text", 42, object()])
def test_control_builder_rejects_non_text_input(value: object) -> None:
    with pytest.raises(TypeError, match="exact search reasoning provider input text required"):
        controls.build_search_reasoning_wire_request(value)  # type: ignore[arg-type]


def test_returned_mutable_payloads_do_not_poison_controls() -> None:
    expected = controls.search_reasoning_prompt_manifest_bytes()
    manifest = json.loads(expected)
    manifest["wire_template"]["input"][0]["content"] = "mutated"
    payload, body = build_openai_search_reasoning_wire_request(_reasoning_input())
    payload["input"][0]["content"] = "mutated"
    payload["text"]["format"]["schema"]["properties"].clear()
    assert controls.search_reasoning_prompt_manifest_bytes() == expected
    assert build_openai_search_reasoning_wire_request(_reasoning_input())[1] == body


@pytest.mark.parametrize(
    ("attribute", "changed_value"),
    [
        (
            "_SEARCH_REASONING_SYSTEM_TEXT",
            controls._SEARCH_REASONING_SYSTEM_TEXT + " Public control revision.",
        ),
        ("_SEARCH_REASONING_MAX_OUTPUT_TOKENS", 4_095),
    ],
)
def test_public_control_change_updates_real_wire_and_digest(
    monkeypatch: pytest.MonkeyPatch,
    attribute: str,
    changed_value: object,
) -> None:
    before_wire = build_openai_search_reasoning_wire_request(_reasoning_input())[1]
    before_digest = controls.search_reasoning_prompt_sha256()

    monkeypatch.setattr(controls, attribute, changed_value)

    assert build_openai_search_reasoning_wire_request(_reasoning_input())[1] != before_wire
    assert controls.search_reasoning_prompt_sha256() != before_digest


def test_schema_change_updates_real_wire_and_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    before_wire = build_openai_search_reasoning_wire_request(_reasoning_input())[1]
    before_digest = controls.search_reasoning_prompt_sha256()
    original_schema = controls.SearchAnswer.model_json_schema()

    def schema_with_public_description(cls: type[object]) -> dict[str, Any]:
        del cls
        changed = copy.deepcopy(original_schema)
        changed["description"] = "Public search-answer control revision."
        return changed

    monkeypatch.setattr(
        controls.SearchAnswer,
        "model_json_schema",
        classmethod(schema_with_public_description),
    )

    assert build_openai_search_reasoning_wire_request(_reasoning_input())[1] != before_wire
    assert controls.search_reasoning_prompt_sha256() != before_digest


@pytest.mark.parametrize(
    ("field", "changed_value"),
    [("reasoning.effort", "medium"), ("service_tier", "priority")],
)
def test_generic_wire_control_change_updates_real_wire_and_manifest(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    changed_value: str,
) -> None:
    before_wire = build_openai_search_reasoning_wire_request(_reasoning_input())[1]
    before_manifest = controls.search_reasoning_prompt_manifest_bytes()
    original_builder = controls.build_openai_reasoning_wire_request

    def changed_builder(**kwargs: Any) -> tuple[dict[str, Any], bytes]:
        payload, _ = original_builder(**kwargs)
        if field == "reasoning.effort":
            payload["reasoning"]["effort"] = changed_value
        else:
            payload[field] = changed_value
        return payload, canonical_mapping_bytes(payload)

    monkeypatch.setattr(controls, "build_openai_reasoning_wire_request", changed_builder)

    assert build_openai_search_reasoning_wire_request(_reasoning_input())[1] != before_wire
    assert controls.search_reasoning_prompt_manifest_bytes() != before_manifest
