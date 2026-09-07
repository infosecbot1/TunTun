from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_core.adapters.openai.search import (
    OPENAI_SEARCH_TIMEOUT_SECONDS,
    OpenAISearch,
    build_openai_search_capability_probe_wire_request,
    observe_search_accounting,
)
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.providers.search_capability_probe import (
    OpenAISearchCapabilityProbe,
    SearchAdapterRegistry,
    SearchCapabilityProbeRecord,
    SearchRegistrationDenied,
)
from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
from tuntun_core.services.search.citation_compliance import (
    CitationPresentationComplianceStore,
    CitationPresentationReviewRecord,
)
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 6, 12, 0, tzinfo=UTC)
PROJECT_COMMITMENT = "a" * 64
ATTESTATION_ROOT = b"p" * 32
ATTESTATION_KEY_ID = "search-capability-probe-v1"
PROBE_USAGE_RECEIPT_ID = UUID(int=99)


def _provider_response() -> dict[str, object]:
    text = "Synthetic fact"
    return {
        "id": "resp_probe_1",
        "status": "completed",
        "usage": {"input_tokens": 17, "output_tokens": 11},
        "output": [
            {
                "type": "web_search_call",
                "id": "ws_probe_1",
                "status": "completed",
                "action": {
                    "type": "search",
                    "sources": [
                        {
                            "type": "url",
                            "url": "https://public.example.test/source",
                        }
                    ],
                },
            },
            {
                "type": "message",
                "id": "msg_probe_1",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://public.example.test/source",
                                "title": "Synthetic title",
                                "start_index": 0,
                                "end_index": len(text),
                            }
                        ],
                        "logprobs": None,
                    }
                ],
            },
        ],
    }


class _Responses:
    def __init__(
        self,
        response: dict[str, object] | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.response = _provider_response() if response is None else response
        self.error = error
        self.calls: list[dict[str, object]] = []

    async def create(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(dict(kwargs))
        if self.error is not None:
            raise self.error
        return self.response


class _Client:
    def __init__(self, responses: _Responses) -> None:
        self.responses = responses
        self.retry_settings: list[int] = []

    def with_options(self, *, max_retries: int) -> _Client:
        self.retry_settings.append(max_retries)
        return self


class _ProbeExecution:
    def __init__(self, receipt_id: UUID | None = PROBE_USAGE_RECEIPT_ID) -> None:
        self.receipt_id = receipt_id
        self.calls: list[dict[str, object]] = []

    async def execute(
        self,
        *,
        provider: str,
        model: str,
        project_id_commitment_sha256: str,
        request_body: bytes,
        invoke: Callable[[], Awaitable[dict[str, Any]]],
        observe: Callable[[dict[str, Any]], ProviderUsageObservation],
    ) -> GatewayResult[dict[str, Any]]:
        self.calls.append(
            {
                "provider": provider,
                "model": model,
                "project_id_commitment_sha256": project_id_commitment_sha256,
                "request_body": request_body,
            }
        )
        value = await invoke()
        observe(value)
        return GatewayResult(value=value, provider_usage_receipt_id=self.receipt_id)


class _RuntimeIdentities:
    def __init__(self, commitment: str = PROJECT_COMMITMENT) -> None:
        self.commitment = commitment
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        self.calls += 1
        return RuntimeProviderIdentity(
            project_id_commitment_sha256=self.commitment,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


class _ProviderReviews:
    def __init__(self, version: int = 7, *, fail: bool = False) -> None:
        self.version = version
        self.fail = fail

    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object:
        if self.fail:
            raise PermissionError("provider review contains private diagnostics")
        assert (provider, model, purpose) == (
            "openai",
            "gpt-5.6-sol",
            "web_search",
        )
        assert now.tzinfo is not None and now.utcoffset() is not None
        return SimpleNamespace(review_version=self.version)


class _Adapter:
    provider = "openai"
    model = "gpt-5.6-sol"

    async def search(self, request: object) -> None:
        raise AssertionError(f"not called: {request!r}")


def _citation_reviews(
    *,
    decision: str = "accepted_copy_only_compliant",
    expires_at: datetime = NOW + timedelta(days=1),
    review_version: str = "citation-review-v1",
) -> CitationPresentationComplianceStore:
    store = CitationPresentationComplianceStore()
    store.replace(
        CitationPresentationReviewRecord(
            provider="openai",
            purpose="web_search",
            documentation_sha256="d" * 64,
            terms_sha256="e" * 64,
            behavior="visible_local_inspection_copy_only",
            decision=decision,
            accepted_at=NOW - timedelta(hours=1),
            expires_at=expires_at,
            review_version=review_version,
        )
    )
    return store


def _validator(clock: FakeClock) -> SearchOutputValidator:
    return SearchOutputValidator(
        clock=clock,
        commitment_root=b"s" * 32,
        commitment_key_id="search-capability-probe-v1",
    )


def _probe(
    *,
    response: dict[str, object] | None = None,
    error: BaseException | None = None,
    identities: _RuntimeIdentities | None = None,
    provider_reviews: _ProviderReviews | None = None,
    citation_reviews: CitationPresentationComplianceStore | None = None,
    execution: _ProbeExecution | None = None,
    request_builder: Callable[[], dict[str, object]] = (
        build_openai_search_capability_probe_wire_request
    ),
    usage_observer: Callable[[dict[str, Any]], ProviderUsageObservation] = (
        observe_search_accounting
    ),
    timeout_seconds: float = OPENAI_SEARCH_TIMEOUT_SECONDS,
) -> tuple[OpenAISearchCapabilityProbe, _Client, _RuntimeIdentities, FakeClock]:
    clock = FakeClock(NOW)
    resolved_identities = identities or _RuntimeIdentities()
    client = _Client(_Responses(response, error))
    return (
        OpenAISearchCapabilityProbe(
            client=client,
            validator=_validator(clock),
            runtime_identities=resolved_identities,
            provider_reviews=provider_reviews or _ProviderReviews(),
            citation_reviews=citation_reviews or _citation_reviews(),
            execution=execution or _ProbeExecution(),
            request_builder=request_builder,
            usage_observer=usage_observer,
            timeout_seconds=timeout_seconds,
            clock=clock,
            attestation_root=ATTESTATION_ROOT,
            attestation_key_id=ATTESTATION_KEY_ID,
        ),
        client,
        resolved_identities,
        clock,
    )


def _registry(
    *,
    identities: object | None = None,
    provider_reviews: object | None = None,
    citation_reviews: CitationPresentationComplianceStore | None = None,
    clock: object | None = None,
) -> SearchAdapterRegistry:
    return SearchAdapterRegistry(
        runtime_identities=identities or _RuntimeIdentities(),  # type: ignore[arg-type]
        provider_reviews=provider_reviews or _ProviderReviews(),  # type: ignore[arg-type]
        citation_reviews=citation_reviews or _citation_reviews(),
        clock=clock or FakeClock(NOW),  # type: ignore[arg-type]
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )


def _record_fields(**updates: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "schema_version": "tuntun.search-capability-probe.v1",
        "provider": "openai",
        "model": "gpt-5.6-sol",
        "project_id_commitment_sha256": PROJECT_COMMITMENT,
        "provider_review_version": "7",
        "citation_review_version": "citation-review-v1",
        "request_contract_version": "openai-responses-web-search-request-v1",
        "response_contract_version": "openai-responses-web-search-response-v1",
        "decision": "accepted",
        "reason_code": "exact_search_contract_available",
        "measured_at": NOW,
        "valid_until": NOW + timedelta(hours=24),
        "attestation": Commitment(
            algorithm="HMAC-SHA-256",
            key_id=ATTESTATION_KEY_ID,
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
    }
    fields.update(updates)
    return fields


def test_openai_search_adapter_declares_the_exact_registration_identity() -> None:
    assert OpenAISearch.provider == "openai"
    assert OpenAISearch.model == "gpt-5.6-sol"


@pytest.mark.parametrize(
    ("updates", "message"),
    (
        ({"valid_until": NOW}, "validity must be positive"),
        (
            {"valid_until": NOW + timedelta(hours=24, microseconds=1)},
            "validity exceeds twenty-four hours",
        ),
        (
            {"reason_code": "provider_probe_unavailable"},
            "decision and reason disagree",
        ),
        (
            {
                "decision": "rejected",
                "reason_code": "exact_search_contract_available",
            },
            "decision and reason disagree",
        ),
        ({"project_id_commitment_sha256": None}, "requires project binding"),
        ({"project_id_commitment_sha256": "0" * 64}, "requires project binding"),
    ),
)
def test_probe_record_rejects_incoherent_security_state(
    updates: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        SearchCapabilityProbeRecord.model_validate(_record_fields(**updates), strict=True)


@pytest.mark.parametrize(
    ("case", "message"),
    (
        ("client", "OpenAI client with retry controls required"),
        ("responses", "OpenAI Responses client required"),
        ("validator", "exact search output validator required"),
        ("identities", "runtime provider identity reader required"),
        ("reviews", "current provider review reader required"),
        ("citations", "exact citation compliance store required"),
        ("execution", "search capability probe execution authority required"),
        ("request_builder", "search capability request builder required"),
        ("usage_observer", "search capability usage observer required"),
        ("timeout_seconds", "search capability timeout invalid"),
        ("clock", "clock port required"),
    ),
)
def test_probe_constructor_rejects_untrusted_dependencies(case: str, message: str) -> None:
    clock = FakeClock(NOW)
    kwargs: dict[str, Any] = {
        "client": _Client(_Responses()),
        "validator": _validator(clock),
        "runtime_identities": _RuntimeIdentities(),
        "provider_reviews": _ProviderReviews(),
        "citation_reviews": _citation_reviews(),
        "execution": _ProbeExecution(),
        "request_builder": build_openai_search_capability_probe_wire_request,
        "usage_observer": observe_search_accounting,
        "timeout_seconds": OPENAI_SEARCH_TIMEOUT_SECONDS,
        "clock": clock,
        "attestation_root": ATTESTATION_ROOT,
        "attestation_key_id": ATTESTATION_KEY_ID,
    }
    if case == "client":
        kwargs["client"] = object()
    elif case == "responses":
        kwargs["client"] = SimpleNamespace(with_options=lambda **_kwargs: object())
    elif case == "validator":
        kwargs["validator"] = object()
    elif case == "identities":
        kwargs["runtime_identities"] = object()
    elif case == "reviews":
        kwargs["provider_reviews"] = object()
    elif case == "citations":
        kwargs["citation_reviews"] = object()
    elif case == "execution":
        kwargs["execution"] = object()
    elif case == "request_builder":
        kwargs["request_builder"] = object()
    elif case == "usage_observer":
        kwargs["usage_observer"] = object()
    elif case == "timeout_seconds":
        kwargs["timeout_seconds"] = float("nan")
    else:
        kwargs["clock"] = object()

    with pytest.raises(TypeError, match=message):
        OpenAISearchCapabilityProbe(**kwargs)


@pytest.mark.parametrize(
    ("root", "key_id", "message"),
    (
        (b"short", ATTESTATION_KEY_ID, "root must be 32 bytes"),
        ("p" * 32, ATTESTATION_KEY_ID, "root must be 32 bytes"),
        (ATTESTATION_ROOT, "short", "key id invalid"),
        (ATTESTATION_ROOT, "invalid key id", "key id invalid"),
        (ATTESTATION_ROOT, 7, "key id invalid"),
    ),
)
def test_probe_constructor_rejects_invalid_attestation_inputs(
    root: object,
    key_id: object,
    message: str,
) -> None:
    clock = FakeClock(NOW)
    with pytest.raises(ValueError, match=message):
        OpenAISearchCapabilityProbe(
            client=_Client(_Responses()),
            validator=_validator(clock),
            runtime_identities=_RuntimeIdentities(),
            provider_reviews=_ProviderReviews(),
            citation_reviews=_citation_reviews(),
            execution=_ProbeExecution(),
            request_builder=build_openai_search_capability_probe_wire_request,
            usage_observer=observe_search_accounting,
            timeout_seconds=OPENAI_SEARCH_TIMEOUT_SECONDS,
            clock=clock,
            attestation_root=root,  # type: ignore[arg-type]
            attestation_key_id=key_id,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("case", "message"),
    (
        ("identities", "runtime provider identity reader required"),
        ("reviews", "current provider review reader required"),
        ("citations", "exact citation compliance store required"),
        ("clock", "clock port required"),
    ),
)
def test_registry_constructor_rejects_untrusted_dependencies(case: str, message: str) -> None:
    kwargs: dict[str, Any] = {
        "runtime_identities": _RuntimeIdentities(),
        "provider_reviews": _ProviderReviews(),
        "citation_reviews": _citation_reviews(),
        "clock": FakeClock(NOW),
        "attestation_root": ATTESTATION_ROOT,
        "attestation_key_id": ATTESTATION_KEY_ID,
    }
    if case == "identities":
        kwargs["runtime_identities"] = object()
    elif case == "reviews":
        kwargs["provider_reviews"] = object()
    elif case == "citations":
        kwargs["citation_reviews"] = object()
    else:
        kwargs["clock"] = object()

    with pytest.raises(TypeError, match=message):
        SearchAdapterRegistry(**kwargs)


@pytest.mark.asyncio
async def test_probe_uses_exact_search_controls_and_records_no_probe_content() -> None:
    execution = _ProbeExecution()
    probe, client, identities, _clock = _probe(execution=execution)

    result = await probe.run()

    assert result.decision == "accepted"
    assert result.reason_code == "exact_search_contract_available"
    assert result.provider == "openai"
    assert result.model == "gpt-5.6-sol"
    assert result.project_id_commitment_sha256 == PROJECT_COMMITMENT
    assert result.provider_review_version == "7"
    assert result.citation_review_version == "citation-review-v1"
    assert result.request_contract_version == "openai-responses-web-search-request-v1"
    assert result.response_contract_version == "openai-responses-web-search-response-v1"
    assert result.measured_at == NOW
    assert result.valid_until == NOW + timedelta(hours=24)
    assert client.retry_settings == [0]
    assert identities.calls == 2
    assert len(client.responses.calls) == 1
    assert len(execution.calls) == 1
    assert execution.calls[0]["provider"] == "openai"
    assert execution.calls[0]["model"] == "gpt-5.6-sol"
    assert execution.calls[0]["project_id_commitment_sha256"] == PROJECT_COMMITMENT
    assert execution.calls[0]["request_body"] == canonical_mapping_bytes(
        {key: value for key, value in client.responses.calls[0].items() if key != "timeout"}
    )
    request = client.responses.calls[0]
    assert request["model"] == "gpt-5.6-sol"
    assert request["store"] is False
    assert request["tools"] == [{"search_context_size": "low", "type": "web_search"}]
    assert request["tool_choice"] == "required"
    assert request["max_tool_calls"] == 1
    assert request["include"] == ["web_search_call.action.sources"]
    assert request["timeout"] == 20.0
    assert set(SearchCapabilityProbeRecord.model_fields) == {
        "schema_version",
        "provider",
        "model",
        "project_id_commitment_sha256",
        "provider_review_version",
        "citation_review_version",
        "request_contract_version",
        "response_contract_version",
        "decision",
        "reason_code",
        "measured_at",
        "valid_until",
        "attestation",
    }
    durable = canonical_mapping_bytes(result.model_dump(mode="python"))
    for forbidden in (
        b"Synthetic fact",
        b"Synthetic title",
        b"public.example.test",
        b"capability contract probe",
    ):
        assert forbidden not in durable


@pytest.mark.asyncio
async def test_probe_request_builder_failure_stays_closed_before_execution() -> None:
    execution = _ProbeExecution()

    def failing_builder() -> dict[str, object]:
        raise RuntimeError("builder emitted private diagnostic")

    probe, client, identities, _clock = _probe(
        execution=execution,
        request_builder=failing_builder,
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_probe_unavailable"
    assert identities.calls == 1
    assert execution.calls == []
    assert client.responses.calls == []
    assert b"private diagnostic" not in canonical_mapping_bytes(result.model_dump(mode="python"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("open_page", "required_search_action_unavailable"),
        ("find_in_page", "required_search_action_unavailable"),
        ("missing_sources", "source_inclusion_or_url_citation_unavailable"),
        ("missing_annotations", "source_inclusion_or_url_citation_unavailable"),
        ("invalid_annotation_location", "source_inclusion_or_url_citation_unavailable"),
        ("missing_usage", "provider_usage_schema_unavailable"),
    ),
)
async def test_probe_rejects_missing_required_search_capabilities(
    mutation: str,
    reason: str,
) -> None:
    response = _provider_response()
    action = response["output"][0]["action"]  # type: ignore[index]
    message = response["output"][1]["content"][0]  # type: ignore[index]
    if mutation in {"open_page", "find_in_page"}:
        action["type"] = mutation
    elif mutation == "missing_sources":
        action.pop("sources")
    elif mutation == "missing_annotations":
        message["annotations"] = []
    elif mutation == "missing_usage":
        response.pop("usage")
    else:
        message["annotations"][0]["end_index"] = 10_000
    probe, client, _identities, _clock = _probe(response=response)

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == reason
    assert len(client.responses.calls) == 1


@pytest.mark.asyncio
async def test_probe_classifies_unsupported_request_controls_without_error_content() -> None:
    probe, _client, _identities, _clock = _probe(
        error=TypeError("query and provider-secret must never be retained")
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "unsupported_request_control"
    encoded = canonical_mapping_bytes(result.model_dump(mode="python"))
    assert b"provider-secret" not in encoded
    assert b"query" not in encoded


@pytest.mark.asyncio
async def test_probe_does_not_misclassify_execution_fault_as_unsupported_control() -> None:
    class FailingExecution:
        async def execute(self, **_kwargs: object) -> GatewayResult[dict[str, Any]]:
            raise TypeError("execution authority emitted private diagnostic")

    probe, _client, _identities, _clock = _probe(
        execution=FailingExecution(),  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_probe_unavailable"
    encoded = canonical_mapping_bytes(result.model_dump(mode="python"))
    assert b"private diagnostic" not in encoded


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    (
        object(),
        SimpleNamespace(model_dump=lambda **_kwargs: []),
        SimpleNamespace(
            model_dump=lambda **_kwargs: (_ for _ in ()).throw(
                RuntimeError("model dump emitted private diagnostic")
            )
        ),
    ),
)
async def test_probe_classifies_unmappable_provider_response_as_invalid_contract(
    response: object,
) -> None:
    probe, client, _identities, _clock = _probe()
    client.responses.response = response  # type: ignore[assignment]

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_response_contract_invalid"


@pytest.mark.asyncio
async def test_probe_reduces_clock_failure_to_a_closed_error() -> None:
    class FailingClock:
        def now(self) -> datetime:
            raise RuntimeError("clock backend emitted private diagnostic")

        def monotonic(self) -> float:
            return 0.0

    clock = FailingClock()
    probe = OpenAISearchCapabilityProbe(
        client=_Client(_Responses()),
        validator=_validator(FakeClock(NOW)),
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        execution=_ProbeExecution(),
        request_builder=build_openai_search_capability_probe_wire_request,
        usage_observer=observe_search_accounting,
        timeout_seconds=OPENAI_SEARCH_TIMEOUT_SECONDS,
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(PermissionError, match="search_capability_probe_clock_untrusted"):
        await probe.run()


@pytest.mark.asyncio
async def test_probe_rejects_naive_clock_value() -> None:
    class NaiveClock:
        def now(self) -> datetime:
            return datetime(2026, 9, 6, 12, 0)

        def monotonic(self) -> float:
            return 0.0

    probe = OpenAISearchCapabilityProbe(
        client=_Client(_Responses()),
        validator=_validator(FakeClock(NOW)),
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        execution=_ProbeExecution(),
        request_builder=build_openai_search_capability_probe_wire_request,
        usage_observer=observe_search_accounting,
        timeout_seconds=OPENAI_SEARCH_TIMEOUT_SECONDS,
        clock=NaiveClock(),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(PermissionError, match="search_capability_probe_clock_untrusted"):
        await probe.run()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "review_version",
    (None, 0, "", "v" * 129, "review\nversion", "\ud800"),
)
async def test_probe_rejects_malformed_provider_review_version(
    review_version: object,
) -> None:
    reviews = _ProviderReviews()
    reviews.version = review_version  # type: ignore[assignment]
    probe, client, identities, _clock = _probe(provider_reviews=reviews)

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_review_not_current"
    assert client.responses.calls == []
    assert identities.calls == 0


@pytest.mark.asyncio
async def test_probe_accepts_bounded_string_provider_review_version() -> None:
    reviews = _ProviderReviews()
    reviews.version = "provider-review-v7"  # type: ignore[assignment]
    probe, _client, _identities, _clock = _probe(provider_reviews=reviews)

    result = await probe.run()

    assert result.decision == "accepted"
    assert result.provider_review_version == "provider-review-v7"


@pytest.mark.asyncio
async def test_probe_propagates_cancellation() -> None:
    probe, _client, _identities, _clock = _probe(error=asyncio.CancelledError())

    with pytest.raises(asyncio.CancelledError):
        await probe.run()


@pytest.mark.asyncio
async def test_probe_rejects_runtime_project_identity_drift() -> None:
    identities = _RuntimeIdentities()
    probe, client, _identities, _clock = _probe(identities=identities)

    original_create = client.responses.create

    async def drift_after_response(**kwargs: object) -> dict[str, object]:
        result = await original_create(**kwargs)
        identities.commitment = "b" * 64
        return result

    client.responses.create = drift_after_response  # type: ignore[method-assign]

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "runtime_project_identity_changed"
    assert result.project_id_commitment_sha256 == PROJECT_COMMITMENT


@pytest.mark.asyncio
async def test_probe_rejects_runtime_identity_loss_after_execution() -> None:
    class SequenceIdentities:
        def __init__(self) -> None:
            self.calls = 0

        def require_current(self, _provider: str) -> RuntimeProviderIdentity:
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("identity backend emitted private diagnostic")
            return RuntimeProviderIdentity(
                project_id_commitment_sha256=PROJECT_COMMITMENT,
                credential_kind="project_service_account",
                admin_key_present=False,
            )

    identities = SequenceIdentities()
    probe, client, _resolved, _clock = _probe(
        identities=identities,  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "runtime_project_identity_changed"
    assert identities.calls == 2
    assert len(client.responses.calls) == 1


@pytest.mark.asyncio
async def test_probe_accepts_sdk_model_response_mapping() -> None:
    class SDKResponse:
        def model_dump(self, *, mode: str) -> dict[str, object]:
            assert mode == "python"
            return _provider_response()

    probe, client, _identities, _clock = _probe()
    client.responses.response = SDKResponse()  # type: ignore[assignment]

    result = await probe.run()

    assert result.decision == "accepted"
    assert result.reason_code == "exact_search_contract_available"


@pytest.mark.asyncio
async def test_probe_maps_other_validator_rejections_to_invalid_response_contract() -> None:
    response = _provider_response()
    response["status"] = "failed"
    probe, _client, _identities, _clock = _probe(response=response)

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_response_contract_invalid"


@pytest.mark.asyncio
async def test_probe_reduces_unexpected_validator_failure_to_invalid_contract() -> None:
    class FailingClock:
        def now(self) -> datetime:
            raise RuntimeError("validator clock emitted private diagnostic")

        def monotonic(self) -> float:
            return 0.0

    probe_clock = FakeClock(NOW)
    probe = OpenAISearchCapabilityProbe(
        client=_Client(_Responses()),
        validator=SearchOutputValidator(
            clock=FailingClock(),
            commitment_root=b"s" * 32,
            commitment_key_id="search-capability-probe-v1",
        ),
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        execution=_ProbeExecution(),
        request_builder=build_openai_search_capability_probe_wire_request,
        usage_observer=observe_search_accounting,
        timeout_seconds=OPENAI_SEARCH_TIMEOUT_SECONDS,
        clock=probe_clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_response_contract_invalid"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "gateway_result",
    (
        object(),
        GatewayResult(value=[], provider_usage_receipt_id=PROBE_USAGE_RECEIPT_ID),
        GatewayResult(value=_provider_response(), provider_usage_receipt_id="receipt"),
        GatewayResult(value=_provider_response(), provider_usage_receipt_id=UUID(int=0)),
    ),
)
async def test_probe_rejects_structurally_unsettled_execution_result(
    gateway_result: object,
) -> None:
    class StaticExecution:
        async def execute(self, **_kwargs: object) -> object:
            return gateway_result

    probe, client, _identities, _clock = _probe(
        execution=StaticExecution(),  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_probe_execution_unsettled"
    assert client.responses.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "identity",
    (
        object(),
        RuntimeProviderIdentity(
            project_id_commitment_sha256=7,  # type: ignore[arg-type]
            credential_kind="project_service_account",
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256="g" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256="0" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256=PROJECT_COMMITMENT,
            credential_kind="user_api_key",
            admin_key_present=False,
        ),
        RuntimeProviderIdentity(
            project_id_commitment_sha256=PROJECT_COMMITMENT,
            credential_kind="project_service_account",
            admin_key_present=True,
        ),
    ),
)
async def test_probe_rejects_malformed_runtime_project_identity(identity: object) -> None:
    identities = SimpleNamespace(require_current=lambda _provider: identity)
    probe, client, _resolved, _clock = _probe(
        identities=identities,  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "runtime_project_identity_unavailable"
    assert client.responses.calls == []


@pytest.mark.asyncio
async def test_probe_reduces_runtime_identity_reader_failure_to_closed_reason() -> None:
    def fail(_provider: str) -> RuntimeProviderIdentity:
        raise RuntimeError("identity reader emitted private diagnostic")

    identities = SimpleNamespace(require_current=fail)
    probe, client, _resolved, _clock = _probe(
        identities=identities,  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "runtime_project_identity_unavailable"
    assert client.responses.calls == []


@pytest.mark.asyncio
async def test_registration_requires_exact_current_probe_project_and_reviews() -> None:
    probe, _client, identities, clock = _probe()
    result = await probe.run()
    adapter = _Adapter()
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    registration = registry.register_openai(result, adapter)

    assert registry.get("openai") is adapter
    assert registration.provider == "openai"
    assert registration.model == "gpt-5.6-sol"
    assert registration.project_id_commitment_sha256 == PROJECT_COMMITMENT
    assert registration.provider_review_version == "7"
    assert registration.citation_review_version == "citation-review-v1"


@pytest.mark.asyncio
async def test_registration_rejects_duplicate_or_non_probe_registration() -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    registry = _registry()
    registry.register_openai(accepted, _Adapter())

    with pytest.raises(SearchRegistrationDenied, match="search_adapter_already_registered"):
        registry.register_openai(accepted, _Adapter())

    empty_registry = _registry()
    with pytest.raises(SearchRegistrationDenied, match="search_capability_probe_mismatch"):
        empty_registry.register_openai(object(), _Adapter())  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("registry_kwargs", "reason"),
    (
        (
            {
                "identities": SimpleNamespace(
                    require_current=lambda _provider: (_ for _ in ()).throw(
                        RuntimeError("identity reader emitted private diagnostic")
                    )
                )
            },
            "runtime_project_identity_unavailable",
        ),
        (
            {"identities": _RuntimeIdentities("b" * 64)},
            "search_capability_project_mismatch",
        ),
        (
            {"provider_reviews": _ProviderReviews(version=8)},
            "search_capability_review_mismatch",
        ),
        (
            {"citation_reviews": _citation_reviews(review_version="citation-review-v2")},
            "search_capability_citation_review_mismatch",
        ),
    ),
)
@pytest.mark.asyncio
async def test_registration_rejects_current_authority_drift(
    registry_kwargs: dict[str, object],
    reason: str,
) -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    registry = _registry(**registry_kwargs)

    with pytest.raises(SearchRegistrationDenied, match=reason):
        registry.register_openai(accepted, _Adapter())

    assert registry.registration is None


@pytest.mark.asyncio
async def test_registration_rejects_unexpected_citation_review_type(monkeypatch) -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    citation_reviews = _citation_reviews()
    monkeypatch.setattr(
        CitationPresentationComplianceStore,
        "require_current",
        lambda self, provider, purpose, now: SimpleNamespace(
            provider=provider,
            purpose=purpose,
            review_version="citation-review-v1",
            observed_at=now,
        ),
    )
    registry = _registry(citation_reviews=citation_reviews)

    with pytest.raises(
        SearchRegistrationDenied,
        match="citation_presentation_compliance_required:invalid",
    ):
        registry.register_openai(accepted, _Adapter())


@pytest.mark.asyncio
async def test_registration_reduces_clock_failure_to_closed_denial() -> None:
    class FailingClock:
        def now(self) -> datetime:
            raise RuntimeError("clock backend emitted private diagnostic")

        def monotonic(self) -> float:
            return 0.0

    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FailingClock(),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(
        SearchRegistrationDenied,
        match="search_adapter_registration_not_current",
    ):
        registry.register_openai(accepted, _Adapter())


@pytest.mark.asyncio
async def test_registration_reduces_malformed_review_version_to_closed_denial() -> None:
    class PrivateVersion:
        def __str__(self) -> str:
            raise RuntimeError("provider review emitted private diagnostic")

    class MalformedProviderReviews(_ProviderReviews):
        def require_current(
            self,
            provider: str,
            model: str,
            purpose: str,
            now: datetime,
        ) -> object:
            super().require_current(provider, model, purpose, now)
            return SimpleNamespace(review_version=PrivateVersion())

    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=MalformedProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(
        SearchRegistrationDenied,
        match="search_capability_review_not_current",
    ):
        registry.register_openai(accepted, _Adapter())


@pytest.mark.asyncio
async def test_registration_reduces_hostile_adapter_properties_to_closed_denial() -> None:
    class HostileAdapter:
        @property
        def provider(self) -> str:
            raise RuntimeError("adapter emitted private diagnostic")

        model = "gpt-5.6-sol"

        async def search(self, request: object) -> None:
            raise AssertionError(f"not called: {request!r}")

    runner, _client, identities, clock = _probe()
    accepted = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match="search_adapter_contract_mismatch"):
        registry.register_openai(accepted, HostileAdapter())


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ({"model": "different-model"}, "search_capability_probe_mismatch"),
        (
            {"project_id_commitment_sha256": "b" * 64},
            "search_capability_probe_attestation_invalid",
        ),
        ({"provider_review_version": "8"}, "search_capability_probe_attestation_invalid"),
    ),
)
@pytest.mark.asyncio
async def test_registration_rejects_failed_or_drifted_probe_atomically(
    mutation: dict[str, Any],
    reason: str,
) -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    candidate = accepted.model_copy(update=mutation)
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match=reason):
        registry.register_openai(candidate, _Adapter())

    with pytest.raises(SearchRegistrationDenied, match="search_adapter_not_registered"):
        registry.get("openai")


@pytest.mark.asyncio
async def test_registration_rejects_an_authentic_failed_probe_reason() -> None:
    runner, _client, _identities, _clock = _probe(error=TypeError("unsupported"))
    failed = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match="unsupported_request_control"):
        registry.register_openai(failed, _Adapter())


@pytest.mark.asyncio
async def test_registration_rejects_an_authentic_probe_at_its_expiry() -> None:
    runner, _client, identities, clock = _probe()
    accepted = await runner.run()
    clock.advance(timedelta(hours=24))
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match="search_capability_probe_not_current"):
        registry.register_openai(accepted, _Adapter())


@pytest.mark.parametrize(
    ("citation_reviews", "reason"),
    (
        (_citation_reviews(decision="unclear"), "unclear"),
        (
            _citation_reviews(expires_at=NOW - timedelta(seconds=1)),
            "expired",
        ),
    ),
)
@pytest.mark.asyncio
async def test_registration_requires_current_accepted_copy_only_review(
    citation_reviews: CitationPresentationComplianceStore,
    reason: str,
) -> None:
    runner, _client, _identities, _clock = _probe()
    probe = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=citation_reviews,
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match=reason):
        registry.register_openai(probe, _Adapter())

    with pytest.raises(SearchRegistrationDenied, match="search_adapter_not_registered"):
        registry.get("openai")


@pytest.mark.asyncio
async def test_registration_rejects_a_forged_probe_attestation() -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    forged = accepted.model_copy(
        update={
            "attestation": Commitment(
                algorithm="HMAC-SHA-256",
                key_id=ATTESTATION_KEY_ID,
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
        }
    )
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(
        SearchRegistrationDenied,
        match="search_capability_probe_attestation_invalid",
    ):
        registry.register_openai(forged, _Adapter())


@pytest.mark.asyncio
async def test_registration_fails_closed_for_a_structurally_mutated_probe() -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    malformed = accepted.model_copy(update={"measured_at": "2026-09-06T12:00:00Z"})
    registry = SearchAdapterRegistry(
        runtime_identities=_RuntimeIdentities(),
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=FakeClock(NOW),
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )

    with pytest.raises(SearchRegistrationDenied, match="search_capability_probe_mismatch"):
        registry.register_openai(malformed, _Adapter())


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_copy_only_review_changes() -> None:
    runner, _client, identities, clock = _probe()
    accepted = await runner.run()
    citation_reviews = _citation_reviews()
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=citation_reviews,
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )
    registry.register_openai(accepted, _Adapter())
    citation_reviews.replace(
        CitationPresentationReviewRecord(
            provider="openai",
            purpose="web_search",
            documentation_sha256="d" * 64,
            terms_sha256="e" * 64,
            behavior="visible_local_inspection_copy_only",
            decision="changed",
            accepted_at=NOW,
            expires_at=NOW + timedelta(days=1),
            review_version="citation-review-v2",
        )
    )

    with pytest.raises(SearchRegistrationDenied, match="changed"):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_probe_expires() -> None:
    runner, _client, identities, clock = _probe()
    accepted = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )
    adapter = _Adapter()
    registry.register_openai(accepted, adapter)
    clock.advance(timedelta(minutes=10))

    assert registry.get("openai") is adapter

    clock.advance(timedelta(hours=23, minutes=50))
    with pytest.raises(SearchRegistrationDenied, match="search_capability_probe_not_current"):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_clock_becomes_untrusted() -> None:
    class MutableClock:
        fail = False

        def now(self) -> datetime:
            if self.fail:
                raise RuntimeError("clock backend emitted private diagnostic")
            return NOW

        def monotonic(self) -> float:
            return 0.0

    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    clock = MutableClock()
    registry = _registry(clock=clock)
    registry.register_openai(accepted, _Adapter())
    clock.fail = True

    with pytest.raises(
        SearchRegistrationDenied,
        match="search_adapter_registration_not_current",
    ):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_identity_reader_fails() -> None:
    class MutableIdentities(_RuntimeIdentities):
        fail = False

        def require_current(self, provider: str) -> RuntimeProviderIdentity:
            if self.fail:
                raise RuntimeError("identity reader emitted private diagnostic")
            return super().require_current(provider)

    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    identities = MutableIdentities()
    registry = _registry(identities=identities)
    registry.register_openai(accepted, _Adapter())
    identities.fail = True

    with pytest.raises(SearchRegistrationDenied, match="runtime_project_identity_unavailable"):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.parametrize(
    ("fail", "version", "reason"),
    (
        (True, 7, "search_capability_review_not_current"),
        (False, 8, "search_capability_review_mismatch"),
    ),
)
@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_provider_review_drifts(
    fail: bool,
    version: int,
    reason: str,
) -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    reviews = _ProviderReviews()
    registry = _registry(provider_reviews=reviews)
    registry.register_openai(accepted, _Adapter())
    reviews.fail = fail
    reviews.version = version

    with pytest.raises(SearchRegistrationDenied, match=reason):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_when_citation_review_version_drifts() -> None:
    runner, _client, _identities, _clock = _probe()
    accepted = await runner.run()
    citation_reviews = _citation_reviews()
    registry = _registry(citation_reviews=citation_reviews)
    registry.register_openai(accepted, _Adapter())
    citation_reviews.replace(
        CitationPresentationReviewRecord(
            provider="openai",
            purpose="web_search",
            documentation_sha256="d" * 64,
            terms_sha256="e" * 64,
            behavior="visible_local_inspection_copy_only",
            decision="accepted_copy_only_compliant",
            accepted_at=NOW,
            expires_at=NOW + timedelta(days=1),
            review_version="citation-review-v2",
        )
    )

    with pytest.raises(
        SearchRegistrationDenied,
        match="search_capability_citation_review_mismatch",
    ):
        registry.get("openai")
    assert registry.registration is None


@pytest.mark.asyncio
async def test_probe_requires_current_provider_review_before_network() -> None:
    probe, client, identities, _clock = _probe(provider_reviews=_ProviderReviews(fail=True))

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_review_not_current"
    assert result.provider_review_version == "unavailable"
    assert client.responses.calls == []
    assert identities.calls == 0


@pytest.mark.asyncio
async def test_probe_requires_current_copy_only_review_before_network() -> None:
    probe, client, identities, _clock = _probe(
        citation_reviews=_citation_reviews(decision="unclear")
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "citation_presentation_compliance_not_current"
    assert result.citation_review_version == "unavailable"
    assert client.responses.calls == []
    assert identities.calls == 0


@pytest.mark.asyncio
async def test_probe_rejects_an_execution_without_a_usage_receipt() -> None:
    execution = _ProbeExecution(receipt_id=None)
    probe, client, _identities, _clock = _probe(execution=execution)

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_probe_execution_unsettled"
    assert len(execution.calls) == 1
    assert len(client.responses.calls) == 1


@pytest.mark.asyncio
async def test_probe_rejects_post_execution_accounting_observer_failure() -> None:
    class NoObserveExecution:
        async def execute(
            self,
            *,
            invoke: Callable[[], Awaitable[dict[str, Any]]],
            **_kwargs: object,
        ) -> GatewayResult[dict[str, Any]]:
            return GatewayResult(
                value=await invoke(),
                provider_usage_receipt_id=PROBE_USAGE_RECEIPT_ID,
            )

    def fail_observer(_response: object) -> ProviderUsageObservation:
        raise RuntimeError("observer emitted private diagnostic")

    probe, _client, _identities, _clock = _probe(
        execution=NoObserveExecution(),  # type: ignore[arg-type]
        usage_observer=fail_observer,  # type: ignore[arg-type]
    )

    result = await probe.run()

    assert result.decision == "rejected"
    assert result.reason_code == "provider_usage_schema_unavailable"


@pytest.mark.asyncio
async def test_registered_adapter_is_withdrawn_on_runtime_project_drift() -> None:
    runner, _client, identities, clock = _probe()
    accepted = await runner.run()
    registry = SearchAdapterRegistry(
        runtime_identities=identities,
        provider_reviews=_ProviderReviews(),
        citation_reviews=_citation_reviews(),
        clock=clock,
        attestation_root=ATTESTATION_ROOT,
        attestation_key_id=ATTESTATION_KEY_ID,
    )
    registry.register_openai(accepted, _Adapter())
    identities.commitment = "b" * 64

    with pytest.raises(SearchRegistrationDenied, match="search_capability_project_mismatch"):
        registry.get("openai")
    assert registry.registration is None
