from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1

_NOW = datetime(2026, 9, 7, 12, 0, tzinfo=UTC)
_FORBIDDEN_CONTENT_KEYS = (
    "answer_text",
    "citation_registry",
    "excerpt",
    "page_body",
    "provider_body",
    "query_fragment",
    "redirect",
    "source_url",
)


def _status() -> SearchStatusV1:
    return SearchStatusV1(
        schema_version="1.0",
        cloud_state="ONLINE_ALLOWED",
        mode=SearchModeSummaryV1(
            schema_version="1.0",
            web_mode="no_web",
            reason_code="web_search_adult_self_consent_required",
            controlled_available=False,
            experimental_available=False,
            source_cap=0,
            pass_cap=0,
            experimental_expires_at=None,
        ),
        health="disabled",
        provider_review_version=None,
        provider_review_age_seconds=None,
        pricing_version=None,
        search_tool_version=None,
        reserved_cost_micro_sgd=0,
        actual_cost_micro_sgd=0,
        citation_status="not_started",
        latest_receipt_id=None,
        observed_at=_NOW,
        valid_until=_NOW + timedelta(seconds=30),
    )


def test_search_console_status_serializes_only_content_minimal_metadata() -> None:
    serialized = _status().model_dump_json()

    assert all(key not in serialized for key in _FORBIDDEN_CONTENT_KEYS)
    assert len(serialized.encode("utf-8")) <= 2_048


@pytest.mark.parametrize("forbidden", _FORBIDDEN_CONTENT_KEYS)
def test_search_console_status_rejects_content_fields(forbidden: str) -> None:
    payload = json.loads(_status().model_dump_json())
    payload[forbidden] = "private-sentinel"

    with pytest.raises(ValidationError):
        SearchStatusV1.model_validate(payload)
