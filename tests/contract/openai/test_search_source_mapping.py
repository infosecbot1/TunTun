from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.providers.search_output_validator import (
    SearchOutputRejected,
    SearchOutputValidator,
)
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 6, 10, 30, tzinfo=UTC)


def response(
    *,
    sources: list[dict[str, object]] | None = None,
    text: str = "First fact [one]. Second fact [two].",
    annotations: list[dict[str, object]] | None = None,
    action_type: str = "search",
    extra_output: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    first_start = text.index("First fact")
    first_end = first_start + len("First fact")
    second_start = text.index("Second fact")
    second_end = second_start + len("Second fact")
    consulted = (
        sources
        if sources is not None
        else [
            {"type": "url", "url": "https://Public.Example.test/a?utm_source=x"},
            {"type": "url", "url": "https://second.example.test/b"},
        ]
    )
    cited = (
        annotations
        if annotations is not None
        else [
            {
                "type": "url_citation",
                "url": "https://public.example.test/a",
                "title": "First source",
                "start_index": first_start,
                "end_index": first_end,
            },
            {
                "type": "url_citation",
                "url": "https://second.example.test/b",
                "title": "Second source",
                "start_index": second_start,
                "end_index": second_end,
            },
        ]
    )
    output = [
        {
            "type": "web_search_call",
            "id": "ws_1",
            "status": "completed",
            "action": {"type": action_type, "sources": consulted},
        },
        {
            "type": "reasoning",
            "id": "rs_1",
            "summary": [],
        },
        {
            "type": "message",
            "id": "msg_1",
            "role": "assistant",
            "status": "completed",
            "content": [
                {
                    "type": "output_text",
                    "text": text,
                    "annotations": cited,
                    "logprobs": None,
                }
            ],
        },
    ]
    if extra_output:
        output.extend(extra_output)
    return {"id": "resp_search_1", "status": "completed", "output": output}


def validator() -> SearchOutputValidator:
    return SearchOutputValidator(
        clock=FakeClock(NOW),
        commitment_root=b"s" * 32,
        commitment_key_id="search-response-v1",
    )


def test_adapter_uses_only_documented_source_and_citation_fields() -> None:
    result = validator().validate(
        response(),
        turn_id=UUID(int=1),
        route_authorization_id=UUID(int=2),
        result_cap=8,
    )

    assert [item.source_url for item in result.sources] == [
        "https://public.example.test/a",
        "https://second.example.test/b",
    ]
    assert [item.title for item in result.sources] == ["First source", "Second source"]
    assert [item.cited_text for item in result.sources] == ["First fact", "Second fact"]
    assert result.observed_at == NOW
    encoded = canonical_bytes(result)
    assert b"final_url" not in encoded
    assert b"redirect_chain" not in encoded
    assert b"page_body" not in encoded
    assert b"query" not in encoded


@pytest.mark.parametrize(
    ("mutate", "reason"),
    (
        (lambda value: value["output"].append({"type": "computer_call"}), "unknown_output"),
        (
            lambda value: value["output"][0].update(
                {"action": {"type": "open_page", "sources": []}}
            ),
            "search_action_invalid",
        ),
        (
            lambda value: value["output"].insert(0, value["output"][0].copy()),
            "search_call_count_invalid",
        ),
        (
            lambda value: value["output"][2]["content"][0]["annotations"][0].update(
                {"url": "https://uncited.example.test/a"}
            ),
            "citation_source_mismatch",
        ),
        (
            lambda value: value["output"][2]["content"][0]["annotations"][0].update(
                {"end_index": 10000}
            ),
            "citation_location_invalid",
        ),
        (
            lambda value: value["output"][2]["content"][0]["annotations"][1].update(
                {"start_index": 1, "end_index": 5}
            ),
            "citation_location_overlap",
        ),
        (
            lambda value: value["output"][2]["content"][0]["annotations"][0].update(
                {"type": "file_citation"}
            ),
            "citation_type_invalid",
        ),
    ),
)
def test_malformed_or_unregistered_provider_output_fails_closed(
    mutate: object,
    reason: str,
) -> None:
    value = response()
    mutate(value)  # type: ignore[operator]

    with pytest.raises(SearchOutputRejected, match=reason):
        validator().validate(
            value,
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


def test_source_cap_is_enforced_before_deduplication() -> None:
    sources = [
        {"type": "url", "url": f"https://source-{index}.example.test/a"} for index in range(9)
    ]
    with pytest.raises(SearchOutputRejected, match="source_count_invalid"):
        validator().validate(
            response(sources=sources),
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


def test_zero_consulted_sources_is_rejected() -> None:
    with pytest.raises(SearchOutputRejected, match="source_count_invalid"):
        validator().validate(
            response(sources=[], annotations=[]),
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


def test_oversized_provider_url_is_rejected_before_tracking_removal() -> None:
    oversized = "https://public.example.test/a?utm_source=" + ("x" * 2_048)

    with pytest.raises(SearchOutputRejected, match="source_url_invalid"):
        validator().validate(
            response(
                sources=[{"type": "url", "url": oversized}],
                annotations=[],
            ),
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


@pytest.mark.parametrize(
    "mutate",
    (
        lambda value: value["output"][0].update({"browser_session": "ambient"}),
        lambda value: value["output"][0]["action"].update({"open_url": True}),
        lambda value: value["output"][0]["action"]["sources"][0].update(
            {"title": "provider-derived"}
        ),
        lambda value: value["output"][2].update({"tool_calls": []}),
        lambda value: value["output"][2]["content"][0].update({"refusal": None}),
        lambda value: value["output"][2]["content"][0]["annotations"][0].update(
            {"final_url": "https://public.example.test/redirected"}
        ),
    ),
)
def test_unregistered_provider_fields_fail_closed(mutate: object) -> None:
    value = response()
    mutate(value)  # type: ignore[operator]

    with pytest.raises(SearchOutputRejected, match="provider_field_unregistered"):
        validator().validate(
            value,
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


def test_annotation_limit_is_global_across_output_text_parts() -> None:
    value = response(
        sources=[{"type": "url", "url": "https://public.example.test/a"}],
        annotations=[],
    )
    parts: list[dict[str, object]] = []
    for _part_index in range(2):
        text = "x " * 40
        parts.append(
            {
                "type": "output_text",
                "text": text,
                "annotations": [
                    {
                        "type": "url_citation",
                        "url": "https://public.example.test/a",
                        "title": "One source",
                        "start_index": index * 2,
                        "end_index": index * 2 + 1,
                    }
                    for index in range(40)
                ],
                "logprobs": None,
            }
        )
    value["output"][2]["content"] = parts

    with pytest.raises(SearchOutputRejected, match="citation_count_invalid"):
        validator().validate(
            value,
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )


def test_uncited_consulted_source_is_retained_only_as_an_ephemeral_candidate() -> None:
    value = response()
    value["output"][2]["content"][0]["annotations"] = value["output"][2]["content"][0][
        "annotations"
    ][:1]

    result = validator().validate(
        value,
        turn_id=UUID(int=1),
        route_authorization_id=UUID(int=2),
        result_cap=8,
    )

    assert result.sources[0].cited_text == "First fact"
    assert result.sources[1].cited_text is None


def test_conflicting_duplicate_citations_for_one_source_are_rejected() -> None:
    value = response()
    duplicate = dict(value["output"][2]["content"][0]["annotations"][0])
    duplicate.update({"start_index": 18, "end_index": 29, "title": "Other title"})
    value["output"][2]["content"][0]["annotations"].append(duplicate)

    with pytest.raises(SearchOutputRejected, match="citation_title_conflict"):
        validator().validate(
            value,
            turn_id=UUID(int=1),
            route_authorization_id=UUID(int=2),
            result_cap=8,
        )
