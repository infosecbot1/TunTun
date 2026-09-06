from __future__ import annotations

import hmac
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteAuthorization, RouteConsumption
from tuntun_core.services.providers.attempts import AttemptRunner, AttemptTemplate, RetryPolicy
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.search.two_pass import SearchReasoningInput

_SEARCH_REASONING_MODEL = "gpt-5.6-sol"
_MAX_WIRE_BYTES = 8_388_608
_MONTH_KEY = re.compile(r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")


class SearchReasoningGatewayPort(Protocol):
    async def send(
        self,
        route: RouteAuthorization,
        consumption: RouteConsumption,
        redaction_receipt_id: UUID | None,
        invoke: Callable[[], Awaitable[Any]],
        observe: Callable[[Any], Awaitable[ProviderUsageObservation]],
    ) -> GatewayResult[Any]: ...


@dataclass(frozen=True, slots=True)
class SearchReasoningAttemptContext:
    request_id: UUID
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    request_commitment: Commitment
    max_input_bytes: int
    max_input_units: int
    input_units: int
    privacy_receipt_id: UUID
    consent_receipt_ids: tuple[UUID, ...]
    redaction_receipt_id: UUID
    maximum_sensitivity: Sensitivity
    month_key: str
    usage_ceiling: LlmUsageUnits

    def __post_init__(self) -> None:
        for value in (
            self.request_id,
            self.household_id,
            self.session_id,
            self.turn_id,
            self.privacy_receipt_id,
            self.redaction_receipt_id,
        ):
            if type(value) is not UUID or value.int == 0:
                raise TypeError("search reasoning context uuid invalid")
        if self.subject_id is not None and (
            type(self.subject_id) is not UUID or self.subject_id.int == 0
        ):
            raise TypeError("search reasoning context subject invalid")
        if type(self.request_commitment) is not Commitment:
            raise TypeError("search reasoning request commitment required")
        if (
            type(self.max_input_bytes) is not int
            or not 1 <= self.max_input_bytes <= _MAX_WIRE_BYTES
            or type(self.max_input_units) is not int
            or self.max_input_units < 1
            or type(self.input_units) is not int
            or not 0 <= self.input_units <= self.max_input_units
        ):
            raise ValueError("search reasoning input bounds invalid")
        if (
            type(self.consent_receipt_ids) is not tuple
            or not 1 <= len(self.consent_receipt_ids) <= 8
            or any(
                type(receipt_id) is not UUID or receipt_id.int == 0
                for receipt_id in self.consent_receipt_ids
            )
            or len(set(self.consent_receipt_ids)) != len(self.consent_receipt_ids)
        ):
            raise TypeError("search reasoning consent receipts invalid")
        if not isinstance(self.maximum_sensitivity, Sensitivity):
            raise TypeError("search reasoning maximum sensitivity invalid")
        if type(self.month_key) is not str or _MONTH_KEY.fullmatch(self.month_key) is None:
            raise ValueError("search reasoning month key invalid")
        if type(self.usage_ceiling) is not LlmUsageUnits:
            raise TypeError("search reasoning llm usage ceiling required")
        if self.usage_ceiling.input_tokens + self.usage_ceiling.output_tokens <= 0:
            raise ValueError("search reasoning llm usage ceiling invalid")


def _commitments_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _require_exact_context(
    request: SearchReasoningInput,
    context: SearchReasoningAttemptContext,
) -> None:
    if request.session_id != context.session_id or request.turn_id != context.turn_id:
        raise PermissionError("search_reasoning_context_mismatch")


def _require_exact_commitment(
    *,
    commitment_root: bytes,
    expected: Commitment,
    request_body: bytes,
) -> None:
    actual = commit_private(
        commitment_root,
        expected.key_id,
        "provider.request.cloud_reasoning",
        request_body,
    )
    if not _commitments_equal(actual, expected):
        raise PermissionError("search_reasoning_wire_commitment_mismatch")


def _require_route_binding(
    route: RouteAuthorization,
    consumption: RouteConsumption,
    context: SearchReasoningAttemptContext,
) -> None:
    if type(route) is not RouteAuthorization or type(consumption) is not RouteConsumption:
        raise TypeError("search reasoning route binding type invalid")
    if (
        route.request_id != context.request_id
        or route.purpose != "cloud_reasoning"
        or route.household_id != context.household_id
        or route.subject_id != context.subject_id
        or route.session_id != context.session_id
        or route.turn_id != context.turn_id
        or route.provider != "openai"
        or route.model != _SEARCH_REASONING_MODEL
        or not _commitments_equal(route.request_commitment, context.request_commitment)
        or route.max_input_bytes != context.max_input_bytes
        or route.max_input_units != context.max_input_units
        or route.privacy_receipt_id != context.privacy_receipt_id
        or route.consent_receipt_ids != context.consent_receipt_ids
        or route.maximum_sensitivity != context.maximum_sensitivity
        or consumption.request_id != route.request_id
        or consumption.attempt_id != route.attempt_id
        or consumption.purpose != "cloud_reasoning"
        or consumption.household_id != route.household_id
        or consumption.subject_id != route.subject_id
        or consumption.session_id != route.session_id
        or consumption.turn_id != route.turn_id
        or consumption.provider != "openai"
        or consumption.model != _SEARCH_REASONING_MODEL
        or not _commitments_equal(consumption.request_commitment, context.request_commitment)
        or consumption.input_units != context.input_units
    ):
        raise PermissionError("search_reasoning_route_binding_mismatch")


class SearchReasoningAttemptExecutionAuthority:
    """Runs second-pass search reasoning through the standard cloud attempt authority."""

    def __init__(
        self,
        *,
        runner: AttemptRunner,
        gateway: SearchReasoningGatewayPort,
        context: SearchReasoningAttemptContext,
        commitment_root: bytes,
    ) -> None:
        if type(runner) is not AttemptRunner:
            raise TypeError("exact attempt runner required")
        if not callable(getattr(gateway, "send", None)):
            raise TypeError("search reasoning gateway required")
        if type(context) is not SearchReasoningAttemptContext:
            raise TypeError("exact search reasoning context required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("search reasoning commitment root must be 32 bytes")
        self._runner = runner
        self._gateway = gateway
        self._context = context
        self._root = commitment_root

    async def execute(
        self,
        request: SearchReasoningInput,
        *,
        request_body: bytes,
        invoke: Callable[[], Awaitable[Any]],
        observe: Callable[[Any], ProviderUsageObservation],
    ) -> GatewayResult[Any]:
        if type(request) is not SearchReasoningInput:
            raise TypeError("exact search reasoning input required")
        if (
            type(request_body) is not bytes
            or not request_body
            or len(request_body) > self._context.max_input_bytes
        ):
            raise ValueError("search reasoning wire body invalid")
        if not callable(invoke) or not callable(observe):
            raise TypeError("search reasoning invocation and observer required")
        _require_exact_context(request, self._context)
        _require_exact_commitment(
            commitment_root=self._root,
            expected=self._context.request_commitment,
            request_body=request_body,
        )
        template = AttemptTemplate(
            request_id=self._context.request_id,
            purpose="cloud_reasoning",
            household_id=self._context.household_id,
            subject_id=self._context.subject_id,
            session_id=self._context.session_id,
            turn_id=self._context.turn_id,
            provider="openai",
            model=_SEARCH_REASONING_MODEL,
            request_commitment=self._context.request_commitment,
            max_input_bytes=self._context.max_input_bytes,
            max_input_units=self._context.max_input_units,
            input_bytes=len(request_body),
            input_units=self._context.input_units,
            privacy_receipt_id=self._context.privacy_receipt_id,
            consent_receipt_ids=self._context.consent_receipt_ids,
            maximum_sensitivity=self._context.maximum_sensitivity,
            month_key=self._context.month_key,
            category="llm",
            usage_ceiling=self._context.usage_ceiling,
        )

        async def send(
            route: RouteAuthorization,
            consumption: RouteConsumption,
        ) -> GatewayResult[Any]:
            _require_route_binding(route, consumption, self._context)
            if consumption.input_bytes != len(request_body):
                raise PermissionError("search_reasoning_route_binding_mismatch")

            async def observe_async(value: Any) -> ProviderUsageObservation:
                observation = observe(value)
                if type(observation) is not ProviderUsageObservation:
                    raise TypeError("exact provider usage observation required")
                if (
                    observation.reported_usage is not None
                    and observation.reported_usage.category != "llm"
                ):
                    raise PermissionError("search_reasoning_usage_mismatch")
                return observation

            result = await self._gateway.send(
                route,
                consumption,
                self._context.redaction_receipt_id,
                invoke,
                observe_async,
            )
            if (
                type(result) is not GatewayResult
                or type(result.provider_usage_receipt_id) is not UUID
                or result.provider_usage_receipt_id.int == 0
            ):
                raise RuntimeError("search_reasoning_provider_usage_receipt_required")
            return result

        try:
            result = await self._runner.run(
                template,
                RetryPolicy(max_attempts=1, base_delay_ms=0),
                send,
            )
        except PermissionError as error:
            if str(error) == "route_authorization_mismatch":
                raise PermissionError("search_reasoning_route_binding_mismatch") from None
            raise
        if type(result) is not GatewayResult:
            raise RuntimeError("search_reasoning_gateway_result_invalid")
        return result


__all__ = (
    "SearchReasoningAttemptContext",
    "SearchReasoningAttemptExecutionAuthority",
    "SearchReasoningGatewayPort",
)
