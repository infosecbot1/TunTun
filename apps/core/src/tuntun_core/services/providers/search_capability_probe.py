from __future__ import annotations

import asyncio
import hmac
import inspect
import math
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Final, Literal, Protocol, cast
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator
from tuntun_contracts.base import Commitment, ContractModel, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.ports import ClockPort
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    RuntimeProviderIdentityReader,
)
from tuntun_core.services.providers.search_output_validator import (
    SearchOutputRejected,
    SearchOutputValidator,
)
from tuntun_core.services.search.citation_compliance import (
    CitationPresentationComplianceRequired,
    CitationPresentationComplianceStore,
    CitationPresentationReviewRecord,
)

_PROVIDER = "openai"
_MODEL = "gpt-5.6-sol"
_PURPOSE = "web_search"
_PROBE_VALIDITY = timedelta(hours=24)
_MAX_PROBE_TIMEOUT_SECONDS = 60.0
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REQUEST_CONTRACT_VERSION: Final[Literal["openai-responses-web-search-request-v1"]] = (
    "openai-responses-web-search-request-v1"
)
_RESPONSE_CONTRACT_VERSION: Final[Literal["openai-responses-web-search-response-v1"]] = (
    "openai-responses-web-search-response-v1"
)

SearchCapabilityProbeReason = Literal[
    "exact_search_contract_available",
    "provider_review_not_current",
    "citation_presentation_compliance_not_current",
    "runtime_project_identity_unavailable",
    "runtime_project_identity_changed",
    "unsupported_request_control",
    "provider_probe_unavailable",
    "provider_probe_execution_unsettled",
    "required_search_action_unavailable",
    "source_inclusion_or_url_citation_unavailable",
    "provider_usage_schema_unavailable",
    "provider_response_contract_invalid",
]


class SearchRegistrationDenied(PermissionError):
    """Controlled search remains disabled because its registration gate failed."""


class _UnsupportedRequestControl(TypeError):
    """The provider rejected the frozen capability-probe request shape."""


class _InvalidProviderResponse(ValueError):
    """The provider response cannot satisfy the frozen mapping contract."""


class SearchCapabilityProbeRecord(ContractModel):
    """Content-safe result of probing the exact configured search surface."""

    schema_version: Literal["tuntun.search-capability-probe.v1"]
    provider: Literal["openai"]
    model: Literal["gpt-5.6-sol"]
    project_id_commitment_sha256: Annotated[
        str | None,
        Field(pattern=r"^[0-9a-f]{64}$"),
    ]
    provider_review_version: Annotated[str, Field(min_length=1, max_length=128)]
    citation_review_version: Annotated[str, Field(min_length=1, max_length=128)]
    request_contract_version: Literal["openai-responses-web-search-request-v1"]
    response_contract_version: Literal["openai-responses-web-search-response-v1"]
    decision: Literal["accepted", "rejected"]
    reason_code: SearchCapabilityProbeReason
    measured_at: AwareDatetime
    valid_until: AwareDatetime
    attestation: Commitment

    @model_validator(mode="after")
    def coherent_result(self) -> SearchCapabilityProbeRecord:
        if self.valid_until <= self.measured_at:
            raise ValueError("search capability probe validity must be positive")
        if self.valid_until - self.measured_at > _PROBE_VALIDITY:
            raise ValueError("search capability probe validity exceeds twenty-four hours")
        accepted = self.decision == "accepted"
        if accepted != (self.reason_code == "exact_search_contract_available"):
            raise ValueError("search capability probe decision and reason disagree")
        if accepted and (
            self.project_id_commitment_sha256 is None
            or self.project_id_commitment_sha256 == "0" * 64
        ):
            raise ValueError("accepted search capability probe requires project binding")
        return self


class CurrentProviderReviewPort(Protocol):
    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object: ...


class SearchCapabilityProbeExecutionPort(Protocol):
    async def execute(
        self,
        *,
        provider: str,
        model: str,
        project_id_commitment_sha256: str,
        request_body: bytes,
        invoke: Callable[[], Awaitable[dict[str, Any]]],
        observe: Callable[[dict[str, Any]], ProviderUsageObservation],
    ) -> GatewayResult[dict[str, Any]]: ...


@dataclass(frozen=True, slots=True)
class SearchAdapterRegistration:
    provider: Literal["openai"]
    model: Literal["gpt-5.6-sol"]
    project_id_commitment_sha256: str
    provider_review_version: str
    citation_review_version: str
    capability_request_contract_version: str
    capability_response_contract_version: str
    registered_at: datetime
    capability_valid_until: datetime


def _trusted_now(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("search_capability_probe_clock_untrusted")
    return value.astimezone(UTC)


def _clock_now(clock: ClockPort) -> datetime:
    try:
        value = clock.now()
    except Exception:
        raise PermissionError("search_capability_probe_clock_untrusted") from None
    return _trusted_now(value)


def _bounded_version(value: object) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value.encode("utf-8", errors="strict")) <= 128
        or any(ord(character) < 0x20 or ord(character) == 0x7F for character in value)
    ):
        raise ValueError("search capability provider review version invalid")
    return value


def _provider_review_version(value: object) -> str:
    if type(value) is int and 1 <= value <= 2**53 - 1:
        return str(value)
    return _bounded_version(value)


def _attestation_inputs(root: object, key_id: object) -> tuple[bytes, str]:
    if type(root) is not bytes or len(root) != 32:
        raise ValueError("search capability attestation root must be 32 bytes")
    if (
        type(key_id) is not str
        or not 8 <= len(key_id) <= 128
        or re.fullmatch(r"[A-Za-z0-9_.:-]+", key_id) is None
    ):
        raise ValueError("search capability attestation key id invalid")
    return root, key_id


def _attest_probe_projection(
    projection: dict[str, object],
    *,
    root: bytes,
    key_id: str,
) -> Commitment:
    return commit_private(
        root,
        key_id,
        "search.capability.probe",
        canonical_mapping_bytes(projection),
    )


def _probe_attestation(
    record: SearchCapabilityProbeRecord,
    *,
    root: bytes,
    key_id: str,
) -> Commitment:
    return _attest_probe_projection(
        record.model_dump(mode="python", exclude={"attestation"}),
        root=root,
        key_id=key_id,
    )


def _current_runtime_identity(
    reader: RuntimeProviderIdentityReader,
) -> RuntimeProviderIdentity:
    try:
        identity = reader.require_current(_PROVIDER)
    except Exception:
        raise PermissionError("runtime_project_identity_unavailable") from None
    if (
        type(identity) is not RuntimeProviderIdentity
        or type(identity.project_id_commitment_sha256) is not str
        or _HEX_SHA256.fullmatch(identity.project_id_commitment_sha256) is None
        or identity.project_id_commitment_sha256 == "0" * 64
        or identity.credential_kind != "project_service_account"
        or identity.admin_key_present is not False
        or identity.credential_keychain_service != "tuntun.provider.openai"
        or identity.credential_keychain_account != "api-v1"
    ):
        raise PermissionError("runtime_project_identity_unavailable")
    return identity


def _response_reason(error: SearchOutputRejected) -> SearchCapabilityProbeReason:
    reason = str(error)
    if reason in {"search_action_invalid", "search_call_count_invalid"}:
        return "required_search_action_unavailable"
    if reason.startswith(("source_", "citation_")) or reason in {
        "message_content_invalid",
        "message_content_type_invalid",
    }:
        return "source_inclusion_or_url_citation_unavailable"
    return "provider_response_contract_invalid"


class OpenAISearchCapabilityProbe:
    """One content-safe deployment probe for the frozen OpenAI search contract."""

    def __init__(
        self,
        *,
        client: Any,
        validator: SearchOutputValidator,
        runtime_identities: RuntimeProviderIdentityReader,
        provider_reviews: CurrentProviderReviewPort,
        citation_reviews: CitationPresentationComplianceStore,
        execution: SearchCapabilityProbeExecutionPort,
        request_builder: Callable[[], dict[str, object]],
        usage_observer: Callable[[dict[str, Any]], ProviderUsageObservation],
        timeout_seconds: float,
        clock: ClockPort,
        attestation_root: bytes,
        attestation_key_id: str,
    ) -> None:
        with_options = getattr(client, "with_options", None)
        if not callable(with_options):
            raise TypeError("OpenAI client with retry controls required")
        configured = with_options(max_retries=0)
        responses = getattr(configured, "responses", None)
        if not callable(getattr(responses, "create", None)):
            raise TypeError("OpenAI Responses client required")
        if type(validator) is not SearchOutputValidator:
            raise TypeError("exact search output validator required")
        if not callable(getattr(runtime_identities, "require_current", None)):
            raise TypeError("runtime provider identity reader required")
        if not callable(getattr(provider_reviews, "require_current", None)):
            raise TypeError("current provider review reader required")
        if type(citation_reviews) is not CitationPresentationComplianceStore:
            raise TypeError("exact citation compliance store required")
        if not callable(getattr(execution, "execute", None)):
            raise TypeError("search capability probe execution authority required")
        if not callable(request_builder):
            raise TypeError("search capability request builder required")
        if not callable(usage_observer):
            raise TypeError("search capability usage observer required")
        if (
            type(timeout_seconds) not in {int, float}
            or not math.isfinite(timeout_seconds)
            or not 0.0 < timeout_seconds <= _MAX_PROBE_TIMEOUT_SECONDS
        ):
            raise TypeError("search capability timeout invalid")
        if not isinstance(clock, ClockPort):
            raise TypeError("clock port required")
        self._client = configured
        self._validator = validator
        self._runtime_identities = runtime_identities
        self._provider_reviews = provider_reviews
        self._citation_reviews = citation_reviews
        self._execution = execution
        self._request_builder = request_builder
        self._usage_observer = usage_observer
        self._timeout_seconds = float(timeout_seconds)
        self._clock = clock
        self._attestation_root, self._attestation_key_id = _attestation_inputs(
            attestation_root,
            attestation_key_id,
        )

    async def run(self) -> SearchCapabilityProbeRecord:
        measured_at = _clock_now(self._clock)
        try:
            current_provider_review = self._provider_reviews.require_current(
                _PROVIDER,
                _MODEL,
                _PURPOSE,
                measured_at,
            )
            version = _provider_review_version(
                getattr(current_provider_review, "review_version", None)
            )
        except Exception:
            return self._record(
                version="unavailable",
                citation_version="unavailable",
                measured_at=measured_at,
                project_commitment=None,
                decision="rejected",
                reason="provider_review_not_current",
            )
        try:
            current_citation_review = self._citation_reviews.require_current(
                _PROVIDER,
                _PURPOSE,
                measured_at,
            )
            citation_version = _bounded_version(current_citation_review.review_version)
        except Exception:
            return self._record(
                version=version,
                citation_version="unavailable",
                measured_at=measured_at,
                project_commitment=None,
                decision="rejected",
                reason="citation_presentation_compliance_not_current",
            )
        try:
            before = _current_runtime_identity(self._runtime_identities)
        except PermissionError:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=None,
                decision="rejected",
                reason="runtime_project_identity_unavailable",
            )

        try:
            payload = self._request_builder()
            if type(payload) is not dict:
                raise TypeError
            request_body = canonical_mapping_bytes(payload)
            if not request_body:
                raise ValueError
        except Exception:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_probe_unavailable",
            )

        async def invoke() -> dict[str, Any]:
            async with asyncio.timeout(self._timeout_seconds):
                try:
                    raw_response = await self._client.responses.create(
                        **payload,
                        timeout=self._timeout_seconds,
                    )
                except TypeError:
                    raise _UnsupportedRequestControl from None
            return self._provider_mapping(raw_response)

        try:
            gateway_result = await self._execution.execute(
                provider=_PROVIDER,
                model=_MODEL,
                project_id_commitment_sha256=before.project_id_commitment_sha256,
                request_body=request_body,
                invoke=invoke,
                observe=self._usage_observer,
            )
        except asyncio.CancelledError:
            raise
        except _UnsupportedRequestControl:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="unsupported_request_control",
            )
        except _InvalidProviderResponse:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_response_contract_invalid",
            )
        except Exception:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_probe_unavailable",
            )
        if (
            type(gateway_result) is not GatewayResult
            or type(gateway_result.value) is not dict
            or type(gateway_result.provider_usage_receipt_id) is not UUID
            or gateway_result.provider_usage_receipt_id.int == 0
        ):
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_probe_execution_unsettled",
            )

        try:
            after = _current_runtime_identity(self._runtime_identities)
        except PermissionError:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="runtime_project_identity_changed",
            )
        if after != before:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="runtime_project_identity_changed",
            )

        try:
            response = gateway_result.value
            result = self._validator.validate(
                response,
                turn_id=self._probe_id(1),
                route_authorization_id=self._probe_id(2),
                result_cap=1,
            )
        except SearchOutputRejected as error:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason=_response_reason(error),
            )
        except Exception:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_response_contract_invalid",
            )

        if not any(source.title and source.cited_text for source in result.sources):
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="source_inclusion_or_url_citation_unavailable",
            )
        try:
            usage = self._usage_observer(response)
        except Exception:
            usage = None
        if usage is None or usage.evidence_state != "exact" or usage.reported_usage is None:
            return self._record(
                version=version,
                citation_version=citation_version,
                measured_at=measured_at,
                project_commitment=before.project_id_commitment_sha256,
                decision="rejected",
                reason="provider_usage_schema_unavailable",
            )
        return self._record(
            version=version,
            citation_version=citation_version,
            measured_at=measured_at,
            project_commitment=before.project_id_commitment_sha256,
            decision="accepted",
            reason="exact_search_contract_available",
        )

    @staticmethod
    def _probe_id(value: int) -> UUID:
        return UUID(int=value)

    @staticmethod
    def _provider_mapping(response: object) -> dict[str, Any]:
        if type(response) is dict:
            return cast(dict[str, Any], response)
        try:
            dump = getattr(response, "model_dump", None)
            if not callable(dump):
                raise TypeError
            mapped = dump(mode="python")
        except Exception:
            raise _InvalidProviderResponse from None
        if type(mapped) is not dict:
            raise _InvalidProviderResponse
        return cast(dict[str, Any], mapped)

    def _record(
        self,
        *,
        version: str,
        citation_version: str,
        measured_at: datetime,
        project_commitment: str | None,
        decision: Literal["accepted", "rejected"],
        reason: SearchCapabilityProbeReason,
    ) -> SearchCapabilityProbeRecord:
        valid_until = measured_at + _PROBE_VALIDITY
        projection: dict[str, object] = {
            "schema_version": "tuntun.search-capability-probe.v1",
            "provider": "openai",
            "model": "gpt-5.6-sol",
            "project_id_commitment_sha256": project_commitment,
            "provider_review_version": version,
            "citation_review_version": citation_version,
            "request_contract_version": _REQUEST_CONTRACT_VERSION,
            "response_contract_version": _RESPONSE_CONTRACT_VERSION,
            "decision": decision,
            "reason_code": reason,
            "measured_at": measured_at,
            "valid_until": valid_until,
        }
        attestation = _attest_probe_projection(
            projection,
            root=self._attestation_root,
            key_id=self._attestation_key_id,
        )
        return SearchCapabilityProbeRecord(
            schema_version="tuntun.search-capability-probe.v1",
            provider="openai",
            model="gpt-5.6-sol",
            project_id_commitment_sha256=project_commitment,
            provider_review_version=version,
            citation_review_version=citation_version,
            request_contract_version=_REQUEST_CONTRACT_VERSION,
            response_contract_version=_RESPONSE_CONTRACT_VERSION,
            decision=decision,
            reason_code=reason,
            measured_at=measured_at,
            valid_until=valid_until,
            attestation=attestation,
        )


class SearchAdapterRegistry:
    """Fail-closed registry: an adapter is unreachable until all reviews match."""

    def __init__(
        self,
        *,
        runtime_identities: RuntimeProviderIdentityReader,
        provider_reviews: CurrentProviderReviewPort,
        citation_reviews: CitationPresentationComplianceStore,
        clock: ClockPort,
        attestation_root: bytes,
        attestation_key_id: str,
    ) -> None:
        if not callable(getattr(runtime_identities, "require_current", None)):
            raise TypeError("runtime provider identity reader required")
        if not callable(getattr(provider_reviews, "require_current", None)):
            raise TypeError("current provider review reader required")
        if type(citation_reviews) is not CitationPresentationComplianceStore:
            raise TypeError("exact citation compliance store required")
        if not isinstance(clock, ClockPort):
            raise TypeError("clock port required")
        self._runtime_identities = runtime_identities
        self._provider_reviews = provider_reviews
        self._citation_reviews = citation_reviews
        self._clock = clock
        self._attestation_root, self._attestation_key_id = _attestation_inputs(
            attestation_root,
            attestation_key_id,
        )
        self._adapter: object | None = None
        self._registration: SearchAdapterRegistration | None = None

    def register_openai(
        self,
        probe: SearchCapabilityProbeRecord,
        adapter: object,
    ) -> SearchAdapterRegistration:
        if self._adapter is not None:
            raise SearchRegistrationDenied("search_adapter_already_registered")
        if type(probe) is not SearchCapabilityProbeRecord:
            raise SearchRegistrationDenied("search_capability_probe_mismatch")
        try:
            probe = SearchCapabilityProbeRecord.model_validate(
                probe.model_dump(mode="python", warnings=False),
                strict=True,
            )
        except (TypeError, ValueError):
            raise SearchRegistrationDenied("search_capability_probe_mismatch") from None
        if probe.provider != _PROVIDER or probe.model != _MODEL:
            raise SearchRegistrationDenied("search_capability_probe_mismatch")
        if (
            probe.request_contract_version != _REQUEST_CONTRACT_VERSION
            or probe.response_contract_version != _RESPONSE_CONTRACT_VERSION
        ):
            raise SearchRegistrationDenied("search_capability_probe_mismatch")
        if probe.decision != "accepted" or probe.reason_code != "exact_search_contract_available":
            raise SearchRegistrationDenied(probe.reason_code)
        try:
            now = _clock_now(self._clock)
        except PermissionError:
            raise SearchRegistrationDenied("search_adapter_registration_not_current") from None
        if not probe.measured_at <= now < probe.valid_until:
            raise SearchRegistrationDenied("search_capability_probe_not_current")
        expected_attestation = _probe_attestation(
            probe,
            root=self._attestation_root,
            key_id=self._attestation_key_id,
        )
        if (
            probe.attestation.algorithm != expected_attestation.algorithm
            or probe.attestation.key_id != expected_attestation.key_id
            or not hmac.compare_digest(
                probe.attestation.value_b64,
                expected_attestation.value_b64,
            )
        ):
            raise SearchRegistrationDenied("search_capability_probe_attestation_invalid")

        try:
            identity = _current_runtime_identity(self._runtime_identities)
        except PermissionError as error:
            raise SearchRegistrationDenied(str(error)) from None
        if probe.project_id_commitment_sha256 != identity.project_id_commitment_sha256:
            raise SearchRegistrationDenied("search_capability_project_mismatch")

        try:
            provider_review = self._provider_reviews.require_current(
                _PROVIDER,
                _MODEL,
                _PURPOSE,
                now,
            )
            current_provider_version = _provider_review_version(
                getattr(provider_review, "review_version", None)
            )
        except Exception:
            raise SearchRegistrationDenied("search_capability_review_not_current") from None
        if probe.provider_review_version != current_provider_version:
            raise SearchRegistrationDenied("search_capability_review_mismatch")

        try:
            citation_review = self._citation_reviews.require_current(
                _PROVIDER,
                _PURPOSE,
                now,
            )
        except CitationPresentationComplianceRequired as error:
            raise SearchRegistrationDenied(str(error)) from None
        if type(citation_review) is not CitationPresentationReviewRecord:
            raise SearchRegistrationDenied("citation_presentation_compliance_required:invalid")
        if probe.citation_review_version != citation_review.review_version:
            raise SearchRegistrationDenied("search_capability_citation_review_mismatch")

        try:
            search = getattr(adapter, "search", None)
            adapter_contract_valid = (
                getattr(adapter, "provider", None) == _PROVIDER
                and getattr(adapter, "model", None) == _MODEL
                and callable(search)
                and inspect.iscoroutinefunction(search)
            )
        except Exception:
            adapter_contract_valid = False
        if not adapter_contract_valid:
            raise SearchRegistrationDenied("search_adapter_contract_mismatch")

        registration = SearchAdapterRegistration(
            provider="openai",
            model="gpt-5.6-sol",
            project_id_commitment_sha256=identity.project_id_commitment_sha256,
            provider_review_version=current_provider_version,
            citation_review_version=citation_review.review_version,
            capability_request_contract_version=probe.request_contract_version,
            capability_response_contract_version=probe.response_contract_version,
            registered_at=now,
            capability_valid_until=probe.valid_until,
        )
        self._adapter = adapter
        self._registration = registration
        return registration

    def get(self, provider: str) -> object:
        if (
            type(provider) is not str
            or provider != _PROVIDER
            or self._adapter is None
            or self._registration is None
        ):
            raise SearchRegistrationDenied("search_adapter_not_registered")
        try:
            self._require_registration_current(self._registration)
        except SearchRegistrationDenied:
            self._adapter = None
            self._registration = None
            raise
        return self._adapter

    def _require_registration_current(
        self,
        registration: SearchAdapterRegistration,
    ) -> None:
        try:
            now = _clock_now(self._clock)
        except PermissionError:
            raise SearchRegistrationDenied("search_adapter_registration_not_current") from None
        if now >= registration.capability_valid_until:
            raise SearchRegistrationDenied("search_capability_probe_not_current")
        try:
            identity = _current_runtime_identity(self._runtime_identities)
        except PermissionError as error:
            raise SearchRegistrationDenied(str(error)) from None
        if identity.project_id_commitment_sha256 != registration.project_id_commitment_sha256:
            raise SearchRegistrationDenied("search_capability_project_mismatch")
        try:
            provider_review = self._provider_reviews.require_current(
                _PROVIDER,
                _MODEL,
                _PURPOSE,
                now,
            )
            current_provider_version = _provider_review_version(
                getattr(provider_review, "review_version", None)
            )
        except Exception:
            raise SearchRegistrationDenied("search_capability_review_not_current") from None
        if current_provider_version != registration.provider_review_version:
            raise SearchRegistrationDenied("search_capability_review_mismatch")
        try:
            citation_review = self._citation_reviews.require_current(
                _PROVIDER,
                _PURPOSE,
                now,
            )
        except CitationPresentationComplianceRequired as error:
            raise SearchRegistrationDenied(str(error)) from None
        if (
            type(citation_review) is not CitationPresentationReviewRecord
            or citation_review.review_version != registration.citation_review_version
        ):
            raise SearchRegistrationDenied("search_capability_citation_review_mismatch")

    @property
    def registration(self) -> SearchAdapterRegistration | None:
        return self._registration


__all__ = (
    "OpenAISearchCapabilityProbe",
    "SearchAdapterRegistration",
    "SearchAdapterRegistry",
    "SearchCapabilityProbeExecutionPort",
    "SearchCapabilityProbeRecord",
    "SearchRegistrationDenied",
)
