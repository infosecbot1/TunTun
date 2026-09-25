"""Offline diagnostic: existing resource identities omit search control text.

Passing this probe confirms the gap; it does not prove a repaired privacy route.
Only repository public resources and synthetic question/citation fixtures are used.
"""

from pathlib import Path

from tuntun_core.adapters.openai import search
from tuntun_core.resources.live_cloud_bundle import (
    load_live_cloud_poc_resource_bundle_from_paths,
    repository_live_cloud_resource_paths,
)

from tests.security.search.test_answer_schema_absence import _reasoning_input


def test_search_control_change_is_absent_from_existing_resource_identities(monkeypatch):
    paths = repository_live_cloud_resource_paths(Path(__file__).resolve().parents[2])
    before_bundle = load_live_cloud_poc_resource_bundle_from_paths(paths)
    before_payload, before_body = search.build_openai_search_reasoning_wire_request(
        _reasoning_input()
    )
    monkeypatch.setattr(
        search,
        "_SEARCH_REASONING_SYSTEM_TEXT",
        search._SEARCH_REASONING_SYSTEM_TEXT + " Public synthetic control revision.",
    )
    after_bundle = load_live_cloud_poc_resource_bundle_from_paths(paths)
    after_payload, after_body = search.build_openai_search_reasoning_wire_request(
        _reasoning_input()
    )

    assert before_payload["input"][0] != after_payload["input"][0]
    assert before_body != after_body
    assert before_bundle.prompt_bundle_sha256 == after_bundle.prompt_bundle_sha256
    assert before_bundle.bundle_sha256 == after_bundle.bundle_sha256
    assert before_bundle.commitments == after_bundle.commitments
