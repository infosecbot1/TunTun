from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID

import pytest
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from pydantic import TypeAdapter, ValidationError
from pydantic.json_schema import JsonSchemaMode
from pydantic_core import PydanticSerializationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionProposalDraft,
    SearchActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
    registered_contract_models,
)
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


def _search_draft(**updates: Any) -> SearchActionDraft:
    values: dict[str, Any] = {
        "proposal_id": UUID(int=701),
        "schema_version": "1.0",
        "action_name": "search.profile_mode.change",
        "resource_type": "search",
        "resource_id": UUID(int=702),
        "parameters_commitment": commitment(),
        "uncertainty_micros": 0,
        "expires_at": datetime(2026, 9, 22, 12, 5, tzinfo=UTC),
        "idempotency_key": UUID(int=703),
        "subject_id": UUID(int=702),
        "expected_profile_version": 1,
        "mode": "no_web",
    }
    values.update(updates)
    return SearchActionDraft(**values)


def _search_proposal(draft: SearchActionDraft) -> ValidatedActionProposal:
    return ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=UUID(int=710),
            proposal_id=draft.proposal_id,
            turn_id=UUID(int=711),
            idempotency_key=draft.idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            parameter_commitment=draft.parameters_commitment,
            policy_version="phase1-v1",
            session_id=UUID(int=712),
            subject_id=draft.subject_id,
        ),
        resource_scope=f"search:{draft.subject_id}",
        required_assurance="passkey_verified",
    )


def _session_draft(**updates: Any) -> SearchActionDraft:
    values: dict[str, Any] = {
        "scope": "conversation_session",
        "target_context_session_id": UUID(int=720),
        "expected_context_revision": 1,
    }
    values.update(updates)
    return _search_draft(**values)


def _experimental_draft(**updates: Any) -> SearchActionDraft:
    issued = datetime(2026, 9, 22, 12, tzinfo=UTC)
    values: dict[str, Any] = {
        "action_name": "search.experimental.activate",
        "mode": None,
        "expected_web_consent_receipt_id": UUID(int=730),
        "provider_review_version": 1,
        "pricing_version": 1,
        "privacy_generation": 1,
        "feature_generation": 1,
        "activation_issued_at": issued,
        "activation_expires_at": issued + timedelta(minutes=30),
        "max_passes": 4,
        "max_sources": 20,
        "max_duration_seconds": 1800,
        "no_memory": True,
        "no_authenticated_sites": True,
        "no_files": True,
        "no_tools": True,
    }
    values.update(updates)
    return _search_draft(**values)


def _status(**updates: Any) -> SearchStatusV1:
    values: dict[str, Any] = {
        "schema_version": "1.0",
        "cloud_state": "OFFLINE_ONLY",
        "mode": {
            "schema_version": "1.0",
            "web_mode": "no_web",
            "reason_code": "offline_only",
            "controlled_available": False,
            "experimental_available": False,
            "source_cap": 0,
            "pass_cap": 0,
            "experimental_expires_at": None,
        },
        "health": "unavailable",
        "provider_review_version": None,
        "provider_review_age_seconds": None,
        "pricing_version": None,
        "search_tool_version": None,
        "reserved_cost_micro_sgd": 0,
        "actual_cost_micro_sgd": 0,
        "citation_status": "not_started",
        "latest_receipt_id": None,
        "observed_at": datetime(2026, 9, 22, 12, tzinfo=UTC),
        "valid_until": datetime(2026, 9, 22, 12, 0, 30, tzinfo=UTC),
    }
    values.update(updates)
    return SearchStatusV1(**values)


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


def test_search_status_citation_state_can_truthfully_be_unavailable() -> None:
    assert _status().citation_status == "not_started"
    assert _status(citation_status="unavailable").citation_status == "unavailable"


def test_search_action_scope_truth_table_and_strict_revision() -> None:
    assert _search_draft().scope == "profile"
    assert (
        _search_draft(
            scope="profile",
            target_context_session_id=None,
            expected_context_revision=None,
        ).scope
        == "profile"
    )
    assert _session_draft().scope == "conversation_session"

    rejected = (
        {"target_context_session_id": UUID(int=720)},
        {"expected_context_revision": 1},
        {"scope": "conversation_session"},
        {"scope": "conversation_session", "target_context_session_id": UUID(int=720)},
        {"scope": "conversation_session", "expected_context_revision": 1},
        {
            "scope": "conversation_session",
            "target_context_session_id": UUID(int=720),
            "expected_context_revision": 0,
        },
        {
            "scope": "conversation_session",
            "target_context_session_id": UUID(int=720),
            "expected_context_revision": True,
        },
        {
            "scope": "conversation_session",
            "target_context_session_id": UUID(int=720),
            "expected_context_revision": 1.0,
        },
        {
            "scope": "conversation_session",
            "target_context_session_id": UUID(int=720),
            "expected_context_revision": "1",
        },
        {
            "scope": "conversation_session",
            "target_context_session_id": "00000000-0000-0000-0000-000000000720",
            "expected_context_revision": 1,
        },
        {"scope": "unexpected"},
    )
    for updates in rejected:
        with pytest.raises(ValidationError):
            _search_draft(**updates)

    with pytest.raises(ValidationError):
        _experimental_draft(
            scope="conversation_session",
            target_context_session_id=UUID(int=720),
            expected_context_revision=1,
        )

    payload = _session_draft().model_dump_json()
    for revision in ("1.0", '"1"', "true", "0", "-1"):
        with pytest.raises(ValidationError):
            SearchActionDraft.model_validate_json(
                payload.replace(
                    '"expected_context_revision":1',
                    f'"expected_context_revision":{revision}',
                ),
                strict=True,
            )


def test_search_scope_canonical_bytes_preserve_profile_and_bind_session() -> None:
    omitted = _search_draft()
    explicit = _search_draft(
        scope="profile",
        target_context_session_id=None,
        expected_context_revision=None,
    )
    profile_dump = omitted.model_dump(mode="python")
    assert canonical_bytes(omitted) == canonical_bytes(explicit)
    assert {
        "scope",
        "target_context_session_id",
        "expected_context_revision",
    }.isdisjoint(profile_dump)
    old_nullable_fields = {
        "expected_web_consent_receipt_id",
        "provider_review_version",
        "pricing_version",
        "privacy_generation",
        "feature_generation",
        "activation_issued_at",
        "activation_expires_at",
        "max_passes",
        "max_sources",
        "max_duration_seconds",
        "no_memory",
        "no_authenticated_sites",
        "no_files",
        "no_tools",
    }
    assert old_nullable_fields <= set(profile_dump)

    session = _session_draft()
    other_target = _session_draft(target_context_session_id=UUID(int=721))
    other_revision = _session_draft(expected_context_revision=2)
    assert set(session.model_dump(mode="python")) >= {
        "scope",
        "target_context_session_id",
        "expected_context_revision",
    }
    assert (
        len(
            {
                canonical_bytes(omitted),
                canonical_bytes(session),
                canonical_bytes(other_target),
                canonical_bytes(other_revision),
            }
        )
        == 4
    )
    assert (
        len(
            {
                canonical_bytes(_search_proposal(omitted)),
                canonical_bytes(_search_proposal(session)),
                canonical_bytes(_search_proposal(other_target)),
                canonical_bytes(_search_proposal(other_revision)),
            }
        )
        == 4
    )


@pytest.mark.parametrize(
    "draft",
    (
        pytest.param(_search_draft, id="profile-no-web"),
        pytest.param(
            lambda: _search_draft(
                mode="controlled",
                expected_web_consent_receipt_id=UUID(int=731),
            ),
            id="profile-controlled",
        ),
        pytest.param(_experimental_draft, id="experimental"),
        pytest.param(_session_draft, id="session"),
    ),
)
def test_search_scope_round_trips_directly_and_nested(
    draft: Any,
) -> None:
    original = draft()
    proposal = _search_proposal(original)
    assert (
        SearchActionDraft.model_validate(original.model_dump(mode="python"), strict=True)
        == original
    )
    assert (
        SearchActionDraft.model_validate_json(original.model_dump_json(), strict=True) == original
    )
    assert (
        parse_contract_json(
            SearchActionDraft,
            canonical_bytes(original),
            max_bytes=100_000,
            require_canonical=True,
        )
        == original
    )
    assert (
        ValidatedActionProposal.model_validate(proposal.model_dump(mode="python"), strict=True)
        == proposal
    )
    assert (
        ValidatedActionProposal.model_validate_json(proposal.model_dump_json(), strict=True)
        == proposal
    )
    assert (
        parse_contract_json(
            ValidatedActionProposal,
            canonical_bytes(proposal),
            max_bytes=100_000,
            require_canonical=True,
        )
        == proposal
    )


def test_explicit_profile_wire_keys_are_valid_input_but_not_canonical() -> None:
    profile = _search_draft()
    old_mapping = profile.model_dump(mode="python")
    explicit_mapping = old_mapping | {
        "scope": "profile",
        "target_context_session_id": None,
        "expected_context_revision": None,
    }
    explicit_bytes = canonical_mapping_bytes(explicit_mapping)
    assert (
        parse_contract_json(
            SearchActionDraft,
            explicit_bytes,
            max_bytes=100_000,
        )
        == profile
    )
    with pytest.raises(ContractParseError, match="not canonical"):
        parse_contract_json(
            SearchActionDraft,
            explicit_bytes,
            max_bytes=100_000,
            require_canonical=True,
        )

    proposal = _search_proposal(profile)
    proposal_mapping = proposal.model_dump(mode="python")
    proposal_mapping["draft"] = explicit_mapping
    explicit_proposal_bytes = canonical_mapping_bytes(proposal_mapping)
    assert (
        parse_contract_json(
            ValidatedActionProposal,
            explicit_proposal_bytes,
            max_bytes=100_000,
        )
        == proposal
    )
    with pytest.raises(ContractParseError, match="not canonical"):
        parse_contract_json(
            ValidatedActionProposal,
            explicit_proposal_bytes,
            max_bytes=100_000,
            require_canonical=True,
        )


def _forge_search(
    construction: Literal["construct", "copy", "mutate"],
    valid: SearchActionDraft,
    updates: dict[str, Any],
) -> SearchActionDraft:
    if construction == "construct":
        values = {name: getattr(valid, name) for name in SearchActionDraft.model_fields}
        return SearchActionDraft.model_construct(**(values | updates))
    if construction == "copy":
        return valid.model_copy(update=updates)
    forged = valid.model_copy()
    for name, value in updates.items():
        object.__setattr__(forged, name, value)
    return forged


_HOSTILE_SEARCH_UPDATES: tuple[dict[str, Any], ...] = (
    {"scope": "profile", "target_context_session_id": UUID(int=720)},
    {"scope": "profile", "expected_context_revision": 1},
    {"scope": "unexpected"},
    {"scope": True},
    {"action_name": "unexpected"},
    {"action_name": "timer.create"},
    {"action_name": None},
)


def _assert_search_serialization_rejected(
    forged: SearchActionDraft,
    valid: SearchActionDraft,
    *,
    mode: Literal["python", "json"],
    warnings: bool,
) -> None:
    unchecked = _search_proposal(valid).model_copy(update={"draft": forged})
    adapter: TypeAdapter[ActionProposalDraft] = TypeAdapter(ActionProposalDraft)
    with pytest.raises(PydanticSerializationError):
        forged.model_dump(mode=mode, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        adapter.dump_python(forged, mode=mode, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        adapter.dump_json(forged, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        unchecked.model_dump(mode=mode, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        unchecked.model_dump_json(warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(forged)
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(unchecked)


@pytest.mark.parametrize("construction", ("construct", "copy", "mutate"))
@pytest.mark.parametrize("mode", ("python", "json"))
@pytest.mark.parametrize("warnings", (True, False))
@pytest.mark.parametrize("updates", _HOSTILE_SEARCH_UPDATES)
def test_invalid_search_cannot_escape_direct_flat_or_nested_serialization(
    construction: Literal["construct", "copy", "mutate"],
    mode: Literal["python", "json"],
    warnings: bool,
    updates: dict[str, Any],
) -> None:
    valid = _search_draft()
    forged = _forge_search(construction, valid, updates)
    _assert_search_serialization_rejected(
        forged,
        valid,
        mode=mode,
        warnings=warnings,
    )


@pytest.mark.parametrize(
    ("seed", "updates"),
    (
        (_session_draft, {"scope": "profile"}),
        (_session_draft, {"target_context_session_id": None}),
        (_session_draft, {"target_context_session_id": "not-a-uuid"}),
        (_session_draft, {"target_context_session_id": 720}),
        (_session_draft, {"expected_context_revision": None}),
        (_session_draft, {"expected_context_revision": 0}),
        (_session_draft, {"expected_context_revision": -1}),
        (_session_draft, {"expected_context_revision": True}),
        (_session_draft, {"expected_context_revision": "1"}),
        (_session_draft, {"expected_context_revision": 1.0}),
        (_session_draft, {"expected_context_revision": 1.5}),
        (_session_draft, {"scope": "unexpected"}),
        (_session_draft, {"action_name": "search.experimental.activate"}),
        (_experimental_draft, {"target_context_session_id": UUID(int=720)}),
        (_experimental_draft, {"expected_context_revision": 1}),
        (
            _experimental_draft,
            {
                "scope": "conversation_session",
                "target_context_session_id": UUID(int=720),
                "expected_context_revision": 1,
            },
        ),
    ),
)
@pytest.mark.parametrize("construction", ("construct", "copy", "mutate"))
@pytest.mark.parametrize("mode", ("python", "json"))
@pytest.mark.parametrize("warnings", (True, False))
def test_invalid_session_and_experimental_shapes_always_fail_closed(
    seed: Any,
    updates: dict[str, Any],
    construction: Literal["construct", "copy", "mutate"],
    mode: Literal["python", "json"],
    warnings: bool,
) -> None:
    valid = seed()
    forged = _forge_search(construction, valid, updates)
    _assert_search_serialization_rejected(
        forged,
        valid,
        mode=mode,
        warnings=warnings,
    )


def test_search_serializer_guard_precedes_exclusions_and_missing_attributes() -> None:
    malformed = _search_draft().model_copy(update={"target_context_session_id": UUID(int=720)})
    excluded = {"scope", "target_context_session_id", "expected_context_revision"}
    with pytest.raises(PydanticSerializationError):
        malformed.model_dump(mode="python", exclude=excluded)
    with pytest.raises(PydanticSerializationError):
        _search_proposal(_search_draft()).model_copy(update={"draft": malformed}).model_dump(
            mode="python", exclude={"draft": {field: True for field in excluded}}
        )

    missing = _session_draft().model_copy()
    object.__delattr__(missing, "target_context_session_id")
    with pytest.raises(PydanticSerializationError):
        missing.model_dump(mode="python")


def _search_definition(schema: dict[str, Any]) -> dict[str, Any]:
    draft_schema = schema["properties"]["draft"]
    discriminator = draft_schema["discriminator"]
    assert discriminator["propertyName"] == "action_name"
    mapping = discriminator["mapping"]
    ref = mapping["search.profile_mode.change"]
    assert ref == mapping["search.experimental.activate"]
    assert ref.startswith("#/$defs/")
    assert {"$ref": ref} in draft_schema["oneOf"]
    return cast(dict[str, Any], schema["$defs"][ref.removeprefix("#/$defs/")])


@pytest.mark.parametrize("mode", ("validation", "serialization"))
def test_search_schema_remains_closed_in_both_modes(mode: JsonSchemaMode) -> None:
    standalone = SearchActionDraft.model_json_schema(mode=mode)
    envelope = ValidatedActionProposal.model_json_schema(mode=mode)
    for schema in (standalone, _search_definition(envelope)):
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert set(schema["properties"]) == set(SearchActionDraft.model_fields)
        required = {
            name for name, field in SearchActionDraft.model_fields.items() if field.is_required()
        }
        assert set(schema["required"]) == required
        properties = schema["properties"]
        assert properties["action_name"]["enum"] == [
            "search.profile_mode.change",
            "search.experimental.activate",
        ]
        assert properties["scope"]["enum"] == ["profile", "conversation_session"]
        assert properties["scope"]["default"] == "profile"
        assert properties["subject_id"]["format"] == "uuid"
        assert properties["expected_profile_version"]["minimum"] == 1
        assert {"type": "string", "format": "uuid"} in properties["target_context_session_id"][
            "anyOf"
        ]
        assert {"type": "integer", "minimum": 1} in properties["expected_context_revision"]["anyOf"]
        assert properties["parameters_commitment"]["$ref"].startswith("#/$defs/")
        assert len(schema["allOf"][-1]["oneOf"]) == 2
    for schema in (standalone, envelope):
        Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize(
    "modes",
    (("validation", "serialization"), ("serialization", "validation")),
)
def test_search_schema_generation_preserves_runtime_serialization(
    modes: tuple[JsonSchemaMode, JsonSchemaMode],
) -> None:
    draft = _session_draft()
    proposal = _search_proposal(draft)
    draft_before = canonical_bytes(draft)
    proposal_before = canonical_bytes(proposal)
    for mode in modes + modes:
        SearchActionDraft.model_json_schema(mode=mode)
        ValidatedActionProposal.model_json_schema(mode=mode)
        assert canonical_bytes(draft) == draft_before
        assert canonical_bytes(proposal) == proposal_before
    bad = draft.model_copy(update={"scope": "profile"})
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(bad)


@pytest.mark.parametrize("mode", ("validation", "serialization"))
def test_search_schema_enforces_scope_dependencies_standalone_and_nested(
    mode: JsonSchemaMode,
) -> None:
    standalone_schema = SearchActionDraft.model_json_schema(mode=mode)
    proposal_schema = ValidatedActionProposal.model_json_schema(mode=mode)
    standalone = Draft202012Validator(
        standalone_schema,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    nested = Draft202012Validator(
        proposal_schema,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    proposal_payload = _search_proposal(_search_draft()).model_dump(mode="json")

    profile = _search_draft().model_dump(mode="json")
    experimental = _experimental_draft().model_dump(mode="json")
    session = _session_draft().model_dump(mode="json")
    explicit_profile = profile | {
        "scope": "profile",
        "target_context_session_id": None,
        "expected_context_revision": None,
    }
    explicit_experimental = experimental | {
        "scope": "profile",
        "target_context_session_id": None,
        "expected_context_revision": None,
    }

    cases: list[tuple[dict[str, Any], bool, bool]] = [
        (profile, True, True),
        (explicit_profile, True, False),
        (profile | {"scope": "profile"}, True, False),
        (profile | {"target_context_session_id": None}, True, False),
        (profile | {"expected_context_revision": None}, True, False),
        (profile | {"target_context_session_id": str(UUID(int=720))}, False, False),
        (profile | {"expected_context_revision": 1}, False, False),
        (session, True, True),
        (session | {"expected_context_revision": 1.0}, True, True),
        (experimental, True, True),
        (explicit_experimental, True, False),
        (
            experimental
            | {
                "scope": "conversation_session",
                "target_context_session_id": str(UUID(int=720)),
                "expected_context_revision": 1,
            },
            False,
            False,
        ),
    ]
    for field in ("scope", "target_context_session_id", "expected_context_revision"):
        candidate = copy.deepcopy(session)
        candidate.pop(field)
        cases.append((candidate, False, False))
    for revision in (None, 0, -1, True, "1", 1.5):
        cases.append((session | {"expected_context_revision": revision}, False, False))
    cases.extend(
        (
            (session | {"target_context_session_id": None}, False, False),
            (session | {"target_context_session_id": "not-a-uuid"}, False, False),
            (session | {"scope": "unknown"}, False, False),
            (session | {"action_name": "timer.create"}, False, False),
            (session | {"extra": True}, False, False),
        )
    )

    expected_index = 1 if mode == "validation" else 2
    for candidate, validation_expected, serialization_expected in cases:
        expected = (validation_expected, serialization_expected)[expected_index - 1]
        assert standalone.is_valid(candidate) is expected
        nested_payload = copy.deepcopy(proposal_payload)
        nested_payload["draft"] = candidate
        assert nested.is_valid(nested_payload) is expected
