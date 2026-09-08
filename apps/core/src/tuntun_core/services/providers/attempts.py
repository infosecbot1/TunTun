from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from inspect import isawaitable
from typing import Any, Literal, TypeVar, cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    TransportProof,
    UsageUnits,
)
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_contracts.speech import SpeechChunk
from tuntun_core.services.providers.gateway import (
    ProviderNotSentCancellation,
    ProviderNotSentError,
)
from tuntun_core.services.providers.route_verifier import (
    authorization_from_request,
    verify_route_consumption,
)
from tuntun_core.services.resilience import CircuitBreaker, CircuitBreakerPermit, ProviderCircuitKey

ResultT = TypeVar("ResultT")
_SUPPORTED_PURPOSES = frozenset({"cloud_stt", "cloud_reasoning", "cloud_tts"})
_RETRYABLE_STATUS = frozenset({408, 409, 429, 500, 502, 503, 504})
_CATEGORY_BY_PURPOSE = {
    "cloud_stt": "stt",
    "cloud_reasoning": "llm",
    "cloud_tts": "tts",
}
_MAX_ATTEMPTS_BY_PURPOSE = {
    "cloud_stt": 1,
    "cloud_reasoning": 2,
    "cloud_tts": 2,
}


class TransientProviderError(RuntimeError):
    def __init__(
        self,
        status_code: int,
        disposition: Literal["never_sent", "sent", "unknown"],
        evidence_code: str,
    ) -> None:
        super().__init__(evidence_code)
        self.status_code = status_code
        self.disposition = disposition
        self.evidence_code = evidence_code


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int
    base_delay_ms: int

    def __post_init__(self) -> None:
        if (
            type(self.max_attempts) is not int
            or not 1 <= self.max_attempts <= 2
            or type(self.base_delay_ms) is not int
            or not 0 <= self.base_delay_ms <= 60_000
        ):
            raise ValueError("invalid retry policy")


@dataclass(frozen=True, slots=True)
class AttemptTemplate:
    request_id: UUID
    purpose: Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    provider: Literal["openai", "qwen"]
    model: str
    request_commitment: Commitment
    max_input_bytes: int
    max_input_units: int
    input_bytes: int
    input_units: int
    privacy_receipt_id: UUID
    consent_receipt_ids: tuple[UUID, ...]
    maximum_sensitivity: Sensitivity
    month_key: str
    category: Literal["stt", "llm", "tts"]
    usage_ceiling: UsageUnits
    sanitized_input_commitment: Commitment | None = None
    qwen_fallback_claim_id: UUID | None = None

    def __post_init__(self) -> None:
        category = _CATEGORY_BY_PURPOSE.get(self.purpose)
        if category is None or category != self.category or self.usage_ceiling.category != category:
            raise ValueError("attempt_budget_purpose_mismatch")
        if (
            self.input_bytes > self.max_input_bytes
            or self.input_units > self.max_input_units
            or self.input_bytes < 0
            or self.input_units < 0
        ):
            raise ValueError("attempt_input_outside_route_bounds")


@dataclass(frozen=True, slots=True)
class AttemptAuthorizationContext:
    """Reservation-bound inputs for durable route prerequisite preparation."""

    template: AttemptTemplate
    attempt_id: UUID
    budget_reservation_id: UUID
    reservation_expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.template) is not AttemptTemplate
            or type(self.attempt_id) is not UUID
            or self.attempt_id.int == 0
            or type(self.budget_reservation_id) is not UUID
            or self.budget_reservation_id.int == 0
            or type(self.reservation_expires_at) is not datetime
            or self.reservation_expires_at.tzinfo is None
            or self.reservation_expires_at.utcoffset() is None
        ):
            raise ValueError("invalid_attempt_authorization_context")


AuthorizationPreparer = Callable[[AttemptAuthorizationContext], Awaitable[UUID]]


@dataclass(slots=True)
class _AttemptState:
    route: RouteAuthorization
    consumption: RouteConsumption
    turn_id: UUID
    reservation_id: UUID
    attempt_id: UUID
    tracked: bool
    terminalized: bool = False


class AttemptRunner:
    def __init__(
        self,
        authority: Any,
        budget: Any,
        turn_attempts: Any,
        clock: Any,
        *,
        pre_reservation_authorizer: Callable[[AttemptTemplate], Awaitable[None]] | None = None,
        provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] | None = None,
    ) -> None:
        if provider_circuit_breakers is not None:
            for key, breaker in provider_circuit_breakers.items():
                if type(key) is not ProviderCircuitKey:
                    raise TypeError("provider circuit key must be exact")
                if type(breaker) is not CircuitBreaker:
                    raise TypeError("provider circuit breaker must be exact")
        self._authority = authority
        self._budget = budget
        self._turn_attempts = turn_attempts
        self._clock = clock
        self._pre_reservation_authorizer = pre_reservation_authorizer
        self._provider_circuit_breakers = provider_circuit_breakers or {}

    async def run(
        self,
        template: AttemptTemplate,
        policy: RetryPolicy,
        invoke: Callable[[RouteAuthorization, RouteConsumption], Awaitable[ResultT]],
        *,
        prepare_authorization: AuthorizationPreparer | None = None,
    ) -> ResultT:
        if type(template) is not AttemptTemplate:
            raise TypeError("template must be an exact AttemptTemplate")
        if type(policy) is not RetryPolicy:
            raise TypeError("policy must be an exact RetryPolicy")
        if prepare_authorization is not None and not callable(prepare_authorization):
            raise TypeError("prepare_authorization must be callable")
        self._validate_policy(template, policy)
        breaker = self._provider_breaker_for(template)
        prepared_receipt_ids: set[UUID] = set()
        for attempt_index in range(policy.max_attempts):
            permit = await self._admit_provider(breaker)
            try:
                state = await self._prepare_attempt(
                    template,
                    prepare_authorization=prepare_authorization,
                    prepared_receipt_ids=prepared_receipt_ids,
                )
            except BaseException:
                await self._record_provider_abort(permit)
                raise
            try:
                result = await invoke(state.route, state.consumption)
            except ProviderNotSentCancellation as error:
                try:
                    await self._handle_not_sent(state, error)
                finally:
                    await self._record_provider_abort(permit)
                raise error.cause from None
            except ProviderNotSentError as error:
                try:
                    await self._handle_not_sent(state, error)
                finally:
                    await self._record_provider_abort(permit)
                raise error.cause from None
            except TransientProviderError as error:
                terminal = await self._terminalize_transient(state, error)
                await self._record_provider_transient_failure(permit)
                if (
                    error.disposition == "never_sent"
                    and terminal == "released"
                    and self._retryable(error)
                    and attempt_index + 1 < policy.max_attempts
                ):
                    await self._delay(policy, attempt_index)
                    continue
                raise
            except asyncio.CancelledError:
                await self._release_or_settle(state, "cancelled_before_success")
                await self._record_provider_abort(permit)
                raise
            except BaseException as error:
                await self._release_or_settle(state, type(error).__name__)
                await self._record_provider_non_transient(permit)
                raise
            await self._settle(state)
            await self._record_provider_success(permit)
            return result
        raise RuntimeError("retry policy exhausted")

    async def stream(
        self,
        template: AttemptTemplate,
        policy: RetryPolicy,
        invoke: Callable[[RouteAuthorization, RouteConsumption], AsyncIterator[SpeechChunk]],
        *,
        prepare_authorization: AuthorizationPreparer | None = None,
    ) -> AsyncIterator[SpeechChunk]:
        if type(template) is not AttemptTemplate:
            raise TypeError("template must be an exact AttemptTemplate")
        if type(policy) is not RetryPolicy:
            raise TypeError("policy must be an exact RetryPolicy")
        if prepare_authorization is not None and not callable(prepare_authorization):
            raise TypeError("prepare_authorization must be callable")
        self._validate_policy(template, policy)
        breaker = self._provider_breaker_for(template)
        attempt_index = 0
        prepared_receipt_ids: set[UUID] = set()
        while attempt_index < policy.max_attempts:
            permit = await self._admit_provider(breaker)
            try:
                state = await self._prepare_attempt(
                    template,
                    prepare_authorization=prepare_authorization,
                    prepared_receipt_ids=prepared_receipt_ids,
                )
            except BaseException:
                await self._record_provider_abort(permit)
                raise
            first_payload_sent = False
            expected_sequence = 0
            try:
                stream = invoke(state.route, state.consumption)
            except ProviderNotSentCancellation as error:
                try:
                    await self._handle_not_sent(state, error)
                finally:
                    await self._record_provider_abort(permit)
                raise error.cause from None
            except ProviderNotSentError as error:
                try:
                    await self._handle_not_sent(state, error)
                finally:
                    await self._record_provider_abort(permit)
                raise error.cause from None
            except TransientProviderError as error:
                terminal = await self._terminalize_transient(state, error)
                await self._record_provider_transient_failure(permit)
                if (
                    error.disposition == "never_sent"
                    and terminal == "released"
                    and self._retryable(error)
                    and attempt_index + 1 < policy.max_attempts
                ):
                    await self._delay(policy, attempt_index)
                    attempt_index += 1
                    continue
                raise
            except BaseException as error:
                await self._release_or_settle(state, type(error).__name__)
                await self._record_provider_non_transient(permit)
                raise

            iterator = stream.__aiter__()
            while True:
                try:
                    chunk = await iterator.__anext__()
                except StopAsyncIteration as error:
                    await self._aclose(iterator)
                    await self._release_or_settle(state, "stream_closed_without_terminal")
                    await self._record_provider_non_transient(permit)
                    raise RuntimeError("provider_stream_missing_terminal_chunk") from error
                except ProviderNotSentCancellation as error:
                    try:
                        await self._handle_not_sent(state, error)
                    finally:
                        await self._record_provider_abort(permit)
                    raise error.cause from None
                except ProviderNotSentError as error:
                    try:
                        await self._handle_not_sent(state, error)
                    finally:
                        await self._record_provider_abort(permit)
                    raise error.cause from None
                except TransientProviderError as error:
                    terminal = await self._terminalize_transient(state, error)
                    await self._record_provider_transient_failure(permit)
                    if (
                        not first_payload_sent
                        and error.disposition == "never_sent"
                        and terminal == "released"
                        and self._retryable(error)
                        and attempt_index + 1 < policy.max_attempts
                    ):
                        await self._aclose(iterator)
                        await self._delay(policy, attempt_index)
                        attempt_index += 1
                        break
                    raise
                except (asyncio.CancelledError, GeneratorExit):
                    await self._release_or_settle(state, "stream_cancelled")
                    await self._record_provider_abort(permit)
                    raise
                except BaseException as error:
                    await self._release_or_settle(state, type(error).__name__)
                    await self._record_provider_non_transient(permit)
                    raise

                if type(chunk) is not SpeechChunk:
                    await self._release_or_settle(state, "invalid_speech_chunk")
                    await self._record_provider_non_transient(permit)
                    raise TypeError("invalid speech chunk")
                if chunk.request_id != template.request_id or chunk.sequence != expected_sequence:
                    await self._release_or_settle(state, "speech_chunk_sequence_mismatch")
                    await self._record_provider_non_transient(permit)
                    raise ValueError("speech chunk sequence mismatch")
                expected_sequence += 1
                if chunk.final:
                    if chunk.pcm or not first_payload_sent:
                        await self._aclose(iterator)
                        await self._release_or_settle(state, "invalid_terminal_speech_chunk")
                        await self._record_provider_non_transient(permit)
                        raise ValueError("invalid terminal speech chunk")
                    try:
                        extra = await iterator.__anext__()
                    except StopAsyncIteration:
                        pass
                    else:
                        del extra
                        await self._aclose(iterator)
                        await self._release_or_settle(state, "duplicate_terminal_speech_chunk")
                        await self._record_provider_non_transient(permit)
                        raise RuntimeError("provider_stream_extra_after_terminal")
                    await self._settle(state)
                    await self._record_provider_success(permit)
                    try:
                        yield chunk
                    finally:
                        await self._aclose(iterator)
                    return
                if not chunk.pcm:
                    await self._release_or_settle(state, "empty_nonterminal_speech_chunk")
                    await self._record_provider_non_transient(permit)
                    raise ValueError("empty nonterminal speech chunk")
                first_payload_sent = True
                try:
                    yield chunk
                except (asyncio.CancelledError, GeneratorExit):
                    await self._aclose(iterator)
                    await self._release_or_settle(state, "stream_cancelled_after_payload")
                    await self._record_provider_abort(permit)
                    raise
            else:
                return
            continue
        raise RuntimeError("retry policy exhausted")

    async def _prepare_attempt(
        self,
        template: AttemptTemplate,
        *,
        prepare_authorization: AuthorizationPreparer | None,
        prepared_receipt_ids: set[UUID],
    ) -> _AttemptState:
        if self._pre_reservation_authorizer is not None:
            await self._pre_reservation_authorizer(template)
        attempt_id = uuid4()
        reservation = await self._budget.reserve(
            BudgetReservationRequest(
                household_id=template.household_id,
                turn_id=template.turn_id,
                request_id=template.request_id,
                attempt_id=attempt_id,
                provider=template.provider,
                model=template.model,
                category=template.category,
                usage_ceiling=template.usage_ceiling,
                month_key=template.month_key,
            )
        )
        if reservation.outcome not in {"allow", "allow_soft_warning"}:
            raise PermissionError(reservation.outcome)
        tracked = False
        effective_template = template
        try:
            self._turn_attempts.track_reservation(
                template.turn_id,
                reservation.reservation_id,
                attempt_id,
            )
            tracked = True
            if prepare_authorization is not None:
                privacy_receipt_id = await prepare_authorization(
                    AttemptAuthorizationContext(
                        template=template,
                        attempt_id=attempt_id,
                        budget_reservation_id=reservation.reservation_id,
                        reservation_expires_at=reservation.expires_at,
                    )
                )
                if (
                    type(privacy_receipt_id) is not UUID
                    or privacy_receipt_id.int == 0
                    or privacy_receipt_id in prepared_receipt_ids
                ):
                    raise PermissionError("attempt_authorization_preparation_invalid")
                prepared_receipt_ids.add(privacy_receipt_id)
                effective_template = replace(
                    template,
                    privacy_receipt_id=privacy_receipt_id,
                )
            authorization_request = RouteAuthorizationRequest(
                request_id=effective_template.request_id,
                attempt_id=attempt_id,
                purpose=effective_template.purpose,
                household_id=effective_template.household_id,
                subject_id=effective_template.subject_id,
                session_id=effective_template.session_id,
                turn_id=effective_template.turn_id,
                provider=effective_template.provider,
                model=effective_template.model,
                request_commitment=effective_template.request_commitment,
                max_input_bytes=effective_template.max_input_bytes,
                max_input_units=effective_template.max_input_units,
                privacy_receipt_id=effective_template.privacy_receipt_id,
                consent_receipt_ids=effective_template.consent_receipt_ids,
                budget_reservation_id=reservation.reservation_id,
                maximum_sensitivity=effective_template.maximum_sensitivity,
                sanitized_input_commitment=effective_template.sanitized_input_commitment,
                qwen_fallback_claim_id=effective_template.qwen_fallback_claim_id,
            )
            route = await self._authority.authorize(authorization_request)
            self._require_authorization_binding(
                authorization_request,
                route,
                reservation_expires_at=reservation.expires_at,
            )
            consumption = RouteConsumption(
                request_id=effective_template.request_id,
                attempt_id=attempt_id,
                purpose=effective_template.purpose,
                household_id=effective_template.household_id,
                subject_id=effective_template.subject_id,
                session_id=effective_template.session_id,
                turn_id=effective_template.turn_id,
                provider=effective_template.provider,
                model=effective_template.model,
                request_commitment=effective_template.request_commitment,
                input_bytes=effective_template.input_bytes,
                input_units=effective_template.input_units,
                consumed_at=self._clock.now(),
                sanitized_input_commitment=effective_template.sanitized_input_commitment,
                qwen_fallback_claim_id=effective_template.qwen_fallback_claim_id,
            )
            verify_route_consumption(route, consumption, now=self._clock.now())
            return _AttemptState(
                route=route,
                consumption=consumption,
                turn_id=template.turn_id,
                reservation_id=reservation.reservation_id,
                attempt_id=attempt_id,
                tracked=True,
            )
        except BaseException:
            fallback = _AttemptState(
                route=RouteAuthorization(
                    authorization_id=uuid4(),
                    request_id=effective_template.request_id,
                    attempt_id=attempt_id,
                    purpose=effective_template.purpose,
                    household_id=effective_template.household_id,
                    subject_id=effective_template.subject_id,
                    session_id=effective_template.session_id,
                    turn_id=effective_template.turn_id,
                    provider=effective_template.provider,
                    model=effective_template.model,
                    request_commitment=effective_template.request_commitment,
                    max_input_bytes=effective_template.max_input_bytes,
                    max_input_units=effective_template.max_input_units,
                    privacy_receipt_id=effective_template.privacy_receipt_id,
                    consent_receipt_ids=effective_template.consent_receipt_ids,
                    budget_reservation_id=reservation.reservation_id,
                    maximum_sensitivity=effective_template.maximum_sensitivity,
                    expires_at=reservation.expires_at,
                    sanitized_input_commitment=effective_template.sanitized_input_commitment,
                    qwen_fallback_claim_id=effective_template.qwen_fallback_claim_id,
                ),
                consumption=RouteConsumption(
                    request_id=effective_template.request_id,
                    attempt_id=attempt_id,
                    purpose=effective_template.purpose,
                    household_id=effective_template.household_id,
                    subject_id=effective_template.subject_id,
                    session_id=effective_template.session_id,
                    turn_id=effective_template.turn_id,
                    provider=effective_template.provider,
                    model=effective_template.model,
                    request_commitment=effective_template.request_commitment,
                    input_bytes=effective_template.input_bytes,
                    input_units=effective_template.input_units,
                    consumed_at=self._clock.now(),
                    sanitized_input_commitment=effective_template.sanitized_input_commitment,
                    qwen_fallback_claim_id=effective_template.qwen_fallback_claim_id,
                ),
                turn_id=effective_template.turn_id,
                reservation_id=reservation.reservation_id,
                attempt_id=attempt_id,
                tracked=tracked,
            )
            await self._release_or_settle(fallback, "attempt_prepare_failed")
            raise

    async def _settle(self, state: _AttemptState) -> None:
        if state.terminalized:
            return

        async def terminal() -> None:
            await self._budget.settle(
                BudgetSettlementRequest(
                    reservation_id=state.reservation_id,
                    attempt_id=state.attempt_id,
                )
            )
            self._complete(state)
            state.terminalized = True

        await self._shield_terminal(terminal())

    async def _release_or_settle(self, state: _AttemptState, evidence_code: str) -> str:
        if state.terminalized:
            return "already_terminal"

        async def release() -> None:
            await self._budget.release_unsent(
                state.reservation_id,
                state.attempt_id,
                TransportProof(
                    reservation_id=state.reservation_id,
                    attempt_id=state.attempt_id,
                    disposition="never_sent",
                    evidence_code=evidence_code,
                    observed_at=self._clock.now(),
                ),
            )
            self._complete(state)
            state.terminalized = True

        try:
            await self._shield_terminal(release())
            return "released"
        except PermissionError:
            await self._settle(state)
            return "settled_after_unsent"

    async def _handle_not_sent(
        self,
        state: _AttemptState,
        error: ProviderNotSentCancellation | ProviderNotSentError,
    ) -> None:
        if error.reservation_id != state.reservation_id or error.attempt_id != state.attempt_id:
            await self._settle(state)
            raise PermissionError("provider_unsent_scope_mismatch") from None
        await self._release_or_settle(state, error.evidence_code)

    async def _terminalize_transient(
        self,
        state: _AttemptState,
        error: TransientProviderError,
    ) -> str:
        if error.disposition == "never_sent":
            return await self._release_or_settle(state, error.evidence_code)
        await self._settle(state)
        return "settled"

    def _complete(self, state: _AttemptState) -> None:
        if not state.tracked:
            return
        self._turn_attempts.complete_reservation(
            state.turn_id,
            state.reservation_id,
            state.attempt_id,
        )

    @staticmethod
    def _require_authorization_binding(
        request: RouteAuthorizationRequest,
        route: RouteAuthorization,
        *,
        reservation_expires_at: datetime,
    ) -> None:
        if type(route) is not RouteAuthorization:
            raise PermissionError("route_authorization_mismatch")
        try:
            expected = authorization_from_request(
                request,
                authorization_id=route.authorization_id,
                expires_at=route.expires_at,
            )
        except (TypeError, ValueError):
            raise PermissionError("route_authorization_mismatch") from None
        if route != expected or route.expires_at > reservation_expires_at:
            raise PermissionError("route_authorization_mismatch")

    @staticmethod
    def _retryable(error: TransientProviderError) -> bool:
        return error.status_code in _RETRYABLE_STATUS

    @staticmethod
    def _validate_policy(template: AttemptTemplate, policy: RetryPolicy) -> None:
        if policy.max_attempts > _MAX_ATTEMPTS_BY_PURPOSE[template.purpose]:
            raise ValueError("retry_policy_exceeds_purpose_ceiling")

    def _provider_breaker_for(self, template: AttemptTemplate) -> CircuitBreaker | None:
        return self._provider_circuit_breakers.get(
            ProviderCircuitKey(provider=template.provider, purpose=template.purpose)
        )

    @staticmethod
    async def _admit_provider(breaker: CircuitBreaker | None) -> CircuitBreakerPermit | None:
        if breaker is None:
            return None
        return await breaker.admit()

    @staticmethod
    async def _record_provider_success(permit: CircuitBreakerPermit | None) -> None:
        if permit is not None:
            await permit.record_success()

    @staticmethod
    async def _record_provider_transient_failure(permit: CircuitBreakerPermit | None) -> None:
        if permit is not None:
            await permit.record_transient_failure()

    @staticmethod
    async def _record_provider_non_transient(permit: CircuitBreakerPermit | None) -> None:
        if permit is not None:
            await permit.record_non_transient()

    @staticmethod
    async def _record_provider_abort(permit: CircuitBreakerPermit | None) -> None:
        if permit is not None:
            await permit.record_aborted()

    @staticmethod
    async def _delay(policy: RetryPolicy, attempt_index: int) -> None:
        if policy.base_delay_ms:
            await asyncio.sleep((policy.base_delay_ms / 1_000) * (2**attempt_index))

    @staticmethod
    async def _shield_terminal(awaitable: Coroutine[Any, Any, None]) -> None:
        task: asyncio.Task[None] = asyncio.create_task(awaitable)
        cancellation: asyncio.CancelledError | None = None
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
        task.result()
        if cancellation is not None:
            raise cancellation

    @staticmethod
    async def _aclose(iterator: AsyncIterator[SpeechChunk]) -> None:
        close = getattr(iterator, "aclose", None)
        if close is not None:
            result = close()
            if not isawaitable(result):
                raise TypeError("invalid async close")
            task: asyncio.Future[None] = asyncio.ensure_future(cast(Awaitable[None], result))
            cancellation: asyncio.CancelledError | None = None
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError as error:
                    if cancellation is None:
                        cancellation = error
            task.result()
            if cancellation is not None:
                raise cancellation
