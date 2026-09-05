from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import Commitment, ContractModel, registered_contract_models
from tuntun_contracts.ports import SearchPort
from tuntun_contracts.search import (
    CitationInspection,
    NormalizedSearchExcerpt,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchFirstPassResult,
    SearchModeSummaryV1,
    SearchReceipt,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
    SearchSourceCandidate,
    SearchStatusV1,
    WebModeDecision,
)

_DEFAULT_ROUTE_CONSUMPTION_ROUTE_ID = UUID(int=2)
_DEFAULT_PROVIDER_CALL_ID = UUID(int=124)


def canonical_json(value: Any) -> str:
    if isinstance(value, ContractModel):
        value = value.model_dump(mode="json")
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def commitment(seed: str = "A") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="fixture-v1",
        value_b64=seed * 43 + "=",
    )


def route(
    *,
    issued_at: datetime | None = None,
    expires_at: datetime | None = None,
    parent: UUID | None = None,
    pass_number: int = 1,
    pass_cap: int = 1,
) -> SearchRouteAuthorization:
    issued = issued_at or datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=UUID(int=101),
        request_id=UUID(int=110),
        attempt_id=UUID(int=102),
        household_id=UUID(int=103),
        subject_id=UUID(int=104),
        subject_authority_generation=1,
        session_id=UUID(int=105),
        turn_id=UUID(int=106),
        experimental_parent_capability_id=parent,
        pass_number=pass_number,
        consent_receipt_id=UUID(int=107),
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=pass_cap,
        budget_reservation_id=UUID(int=108),
        idempotency_key=UUID(int=109),
        request_commitment=commitment(),
        issued_at=issued,
        expires_at=expires_at or issued + timedelta(seconds=30),
    )


def route_consumption(
    *,
    route_authorization_id: UUID = _DEFAULT_ROUTE_CONSUMPTION_ROUTE_ID,
    provider_call_id: UUID = _DEFAULT_PROVIDER_CALL_ID,
    mode: Literal["controlled", "experimental_multi_pass"] = "controlled",
    parent: UUID | None = None,
    pass_number: int = 1,
    consumed_at: datetime | None = None,
    expires_at: datetime | None = None,
) -> SearchRouteConsumptionClaim:
    consumed = consumed_at or datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC)
    return SearchRouteConsumptionClaim(
        schema_version="1.0",
        route_authorization_id=route_authorization_id,
        consumption_receipt_id=UUID(int=120),
        provider_call_id=provider_call_id,
        request_id=UUID(int=121),
        attempt_id=UUID(int=122),
        budget_reservation_id=UUID(int=123),
        mode=mode,
        experimental_parent_capability_id=parent,
        pass_number=pass_number,
        consumed_at=consumed,
        expires_at=expires_at or consumed + timedelta(seconds=29),
    )


def sanitized_search_request(**overrides: Any) -> SanitizedSearchRequest:
    values: dict[str, Any] = {
        "schema_version": "1.0",
        "turn_id": UUID(int=1),
        "query_fragment": "current weather",
        "locale": "en",
        "freshness_need": "current",
        "result_cap": 8,
        "mode": "controlled",
        "experimental_parent_capability_id": None,
        "pass_number": 1,
        "route_authorization_id": UUID(int=2),
        "route_consumption": route_consumption(),
    }
    values.update(overrides)
    return SanitizedSearchRequest(**values)


def search_receipt(**overrides: Any) -> SearchReceipt:
    values: dict[str, Any] = {
        "schema_version": "1.0",
        "receipt_id": UUID(int=201),
        "route_authorization_ids": (UUID(int=202),),
        "turn_id": UUID(int=203),
        "mode": "controlled",
        "provider_id": "openai",
        "provider_review_version": "provider-review-v1",
        "source_count": 8,
        "citation_count": 8,
        "pass_count": 1,
        "request_commitment": commitment(),
        "source_set_commitment": commitment(),
        "result_commitment": commitment(),
        "budget_reservation_ids": (UUID(int=204),),
        "budget_settlement_ids": (UUID(int=205),),
        "actual_cost_micro_sgd": 1,
        "decision_code": "search_authorized",
        "occurred_at": datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    }
    values.update(overrides)
    return SearchReceipt(**values)


def test_sanitized_search_request_has_only_minimal_fields() -> None:
    assert set(SanitizedSearchRequest.model_fields) == {
        "schema_version",
        "turn_id",
        "query_fragment",
        "locale",
        "freshness_need",
        "result_cap",
        "mode",
        "experimental_parent_capability_id",
        "pass_number",
        "route_authorization_id",
        "route_consumption",
    }
    forbidden = {
        "profile",
        "memory",
        "history",
        "child_id",
        "action",
        "memory_proposal",
        "credential",
    }
    schema_text = canonical_json(SanitizedSearchRequest.model_json_schema())
    assert all(token not in schema_text for token in forbidden)
    with pytest.raises(ValidationError):
        sanitized_search_request(query_fragment="x" * 513)
    with pytest.raises(ValidationError):
        sanitized_search_request(profile="adult")


def test_sanitized_search_request_requires_consumed_authorization_claim() -> None:
    missing_claim = sanitized_search_request().model_dump()
    missing_claim.pop("route_consumption")
    with pytest.raises(ValidationError, match="Field required"):
        SanitizedSearchRequest(**missing_claim)
    with pytest.raises(ValidationError, match="must bind route authorization"):
        sanitized_search_request(
            route_consumption=route_consumption(route_authorization_id=UUID(int=9))
        )
    with pytest.raises(ValidationError, match="must bind route mode"):
        sanitized_search_request(
            route_consumption=route_consumption(mode="experimental_multi_pass")
        )
    with pytest.raises(ValidationError, match="must bind route pass"):
        sanitized_search_request(route_consumption=route_consumption(pass_number=2))
    with pytest.raises(ValidationError, match="must bind route parent"):
        sanitized_search_request(
            route_consumption=route_consumption(parent=UUID(int=9)),
        )
    with pytest.raises(ValidationError, match="must expire after consumption"):
        route_consumption(
            consumed_at=datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
            expires_at=datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
        )


def test_controlled_search_request_rejects_extra_passes() -> None:
    with pytest.raises(ValidationError, match="controlled search request"):
        sanitized_search_request(
            pass_number=2,
            route_consumption=route_consumption(pass_number=2),
        )
    with pytest.raises(ValidationError, match="controlled search request"):
        sanitized_search_request(
            experimental_parent_capability_id=UUID(int=9),
            route_consumption=route_consumption(parent=UUID(int=9)),
        )


def test_search_route_authorization_is_exact_and_short_lived() -> None:
    assert set(SearchRouteAuthorization.model_fields) == {
        "schema_version",
        "route_authorization_id",
        "request_id",
        "attempt_id",
        "household_id",
        "subject_id",
        "session_id",
        "turn_id",
        "subject_authority_generation",
        "experimental_parent_capability_id",
        "pass_number",
        "consent_receipt_id",
        "consent_generation",
        "privacy_generation",
        "purpose",
        "provider",
        "model",
        "provider_review_version",
        "policy_version",
        "pricing_version",
        "citation_review_version",
        "source_cap",
        "pass_cap",
        "budget_reservation_id",
        "idempotency_key",
        "request_commitment",
        "issued_at",
        "expires_at",
    }
    issued = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    with pytest.raises(ValidationError, match="at most 30 seconds"):
        route(issued_at=issued, expires_at=issued + timedelta(seconds=31))
    with pytest.raises(ValidationError, match="controlled search"):
        route(pass_number=2)


def test_search_route_attempt_is_one_closed_persisted_identity() -> None:
    original = route()
    restored = SearchRouteAuthorization.model_validate_json(original.model_dump_json())
    assert restored.attempt_id == original.attempt_id
    assert restored.attempt_id not in {
        restored.route_authorization_id,
        restored.idempotency_key,
        restored.budget_reservation_id,
    }


def test_source_contract_does_not_invent_provider_redirect_metadata() -> None:
    fields = set(SearchSourceCandidate.model_fields)
    assert fields == {"schema_version", "source_url", "title", "cited_text", "observed_at"}
    assert {"provider_source_id", "final_url", "redirect_chain", "page_body"}.isdisjoint(fields)


def test_first_pass_and_durable_receipt_are_content_minimized() -> None:
    assert set(SearchFirstPassResult.model_fields) == {
        "schema_version",
        "turn_id",
        "route_authorization_id",
        "sources",
        "response_commitment",
        "observed_at",
    }
    assert set(SearchReceipt.model_fields) == {
        "schema_version",
        "receipt_id",
        "route_authorization_ids",
        "turn_id",
        "mode",
        "provider_id",
        "provider_review_version",
        "source_count",
        "citation_count",
        "pass_count",
        "request_commitment",
        "source_set_commitment",
        "result_commitment",
        "budget_reservation_ids",
        "budget_settlement_ids",
        "actual_cost_micro_sgd",
        "decision_code",
        "occurred_at",
    }
    receipt_schema = canonical_json(SearchReceipt.model_json_schema())
    for forbidden in (
        "query_fragment",
        "source_url",
        "page_body",
        "normalized_text",
        "answer_text",
    ):
        assert forbidden not in receipt_schema


def test_mode_decision_and_console_models_have_exact_safe_fields() -> None:
    assert set(WebModeDecision.model_fields) == {
        "schema_version",
        "cloud_state",
        "web_mode",
        "reason_code",
        "reasoning_route_allowed",
        "search_authorization",
    }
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
    browser_schema = canonical_json(SearchStatusV1.model_json_schema())
    for forbidden in (
        "query_fragment",
        "source_url",
        "page_body",
        "normalized_text",
        "answer_text",
    ):
        assert forbidden not in browser_schema


def test_controlled_mode_decision_rejects_experimental_child_authorization() -> None:
    with pytest.raises(ValidationError, match="controlled mode requires one parentless pass"):
        WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="controlled",
            reason_code="search_authorized",
            reasoning_route_allowed=True,
            search_authorization=route(parent=UUID(int=301), pass_number=2, pass_cap=2),
        )


def test_experimental_mode_decision_rejects_parentless_controlled_authorization() -> None:
    with pytest.raises(ValidationError, match="experimental mode requires parent capability"):
        WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="experimental_multi_pass",
            reason_code="search_authorized",
            reasoning_route_allowed=True,
            search_authorization=route(),
        )


def test_controlled_search_receipt_rejects_extra_passes_or_sources() -> None:
    with pytest.raises(ValidationError, match="controlled receipt requires one pass"):
        search_receipt(
            route_authorization_ids=(UUID(int=202), UUID(int=206)),
            budget_reservation_ids=(UUID(int=204), UUID(int=207)),
            budget_settlement_ids=(UUID(int=205), UUID(int=208)),
            pass_count=2,
        )
    with pytest.raises(ValidationError, match="controlled receipt source cap"):
        search_receipt(source_count=9, citation_count=9)


def test_controlled_mode_invariants_are_published_in_schema_metadata() -> None:
    constraints: set[object] = set()
    for model in (SanitizedSearchRequest, WebModeDecision, SearchReceipt):
        metadata = model.model_json_schema()["x-tuntun-cross-field-invariants"]
        constraints.update(item["constraint"] for item in metadata)

    assert constraints >= {
        "controlled-search-request-pass-number-is-one",
        "controlled-search-request-carries-consumed-route-claim",
        "controlled-mode-carries-one-parentless-pass",
        "experimental-mode-carries-parent-capability",
        "controlled-search-receipt-has-one-pass",
        "controlled-search-receipt-source-count-at-most-eight",
    }


def test_contract_registry_and_search_port_are_public_contracts() -> None:
    registered = set(registered_contract_models())
    for model in (
        SanitizedSearchRequest,
        SearchRouteAuthorization,
        SearchSourceCandidate,
        SearchFirstPassResult,
        NormalizedSearchExcerpt,
        SearchAnswer,
        CitationInspection,
        SearchRouteConsumptionClaim,
        WebModeDecision,
        SearchReceipt,
        SearchModeSummaryV1,
        SearchStatusV1,
    ):
        assert model in registered
    assert hasattr(SearchPort, "search")
