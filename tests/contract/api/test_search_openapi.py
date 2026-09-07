from __future__ import annotations

import json

import yaml
from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1

from scripts import generate_openapi


def test_search_status_owner_dtos_are_content_minimal_and_closed() -> None:
    assert set(SearchModeSummaryV1.model_fields) == {
        "schema_version",
        "web_mode",
        "reason_code",
        "controlled_available",
        "experimental_available",
        "source_cap",
        "pass_cap",
        "experimental_expires_at",
    }
    assert set(SearchStatusV1.model_fields) == {
        "schema_version",
        "cloud_state",
        "mode",
        "health",
        "provider_review_version",
        "provider_review_age_seconds",
        "pricing_version",
        "search_tool_version",
        "reserved_cost_micro_sgd",
        "actual_cost_micro_sgd",
        "citation_status",
        "latest_receipt_id",
        "observed_at",
        "valid_until",
    }
    schema = json.dumps(SearchStatusV1.model_json_schema(), sort_keys=True)
    for forbidden in (
        "answer_text",
        "citation_registry",
        "excerpt",
        "page_body",
        "provider_body",
        "query_fragment",
        "redirect",
        "source_url",
    ):
        assert forbidden not in schema


def test_search_status_is_an_authenticated_owner_read_contract() -> None:
    matching = tuple(
        route for route in OWNER_API_V1_ROUTES if route.path == "/api/v1/search/status"
    )

    assert len(matching) == 1
    assert matching[0].method == "GET"
    assert matching[0].request == "Empty"
    assert matching[0].response == "SearchStatusV1"

    document = yaml.safe_load(generate_openapi.render())
    operation = document["paths"]["/api/v1/search/status"]["get"]
    assert operation["security"]
    assert operation["x-tuntun-request-dto"] == "Empty"
    assert operation["x-tuntun-response-dto"] == "SearchStatusV1"
    assert "requestBody" not in operation
