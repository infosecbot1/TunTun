from __future__ import annotations

from tuntun_contracts.provider import ProviderResponse, RouteAuthorization, RouteConsumption
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    AttemptTemplate,
    RetryPolicy,
    TransientProviderError,
)
from tuntun_core.services.providers.evaluation_gate import (
    Clock,
    QwenFallbackEligibility,
    QwenFallbackEvaluationGate,
    QwenFallbackGateState,
)
from tuntun_core.services.providers.fallback import (
    GatewayBackedReasoningClient,
    ReasoningRequestDraft,
    require_gateway_backed_client,
)


class ProviderRouter:
    def __init__(
        self,
        *,
        attempt_runner: AttemptRunner,
        primary_client: GatewayBackedReasoningClient,
        fallback_client: GatewayBackedReasoningClient,
        gate: QwenFallbackEvaluationGate,
        clock: Clock,
    ) -> None:
        self._attempt_runner = attempt_runner
        self._primary_client = require_gateway_backed_client(primary_client)
        self._fallback_client = require_gateway_backed_client(fallback_client)
        if type(gate) is not QwenFallbackEvaluationGate:
            raise TypeError("gate must be an exact QwenFallbackEvaluationGate")
        self._gate = gate
        self._clock = clock

    async def complete_reasoning(
        self,
        *,
        draft: ReasoningRequestDraft,
        primary_template: AttemptTemplate,
        fallback_template: AttemptTemplate,
        eligibility: QwenFallbackEligibility,
        gate_state: QwenFallbackGateState,
    ) -> ProviderResponse:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        if (
            type(primary_template) is not AttemptTemplate
            or type(fallback_template) is not AttemptTemplate
        ):
            raise TypeError("templates must be exact AttemptTemplate")

        async def invoke_primary(
            route: RouteAuthorization,
            _consumption: RouteConsumption,
        ) -> ProviderResponse:
            return await self._primary_client.complete(draft.to_provider_request(route))

        try:
            return await self._attempt_runner.run(
                template=primary_template,
                policy=RetryPolicy(max_attempts=2, base_delay_ms=250),
                invoke=invoke_primary,
            )
        except TransientProviderError as error:
            if error.disposition != "never_sent":
                raise

        decision = self._gate.require(
            draft=draft,
            primary_template=primary_template,
            fallback_template=fallback_template,
            eligibility=eligibility,
            state=gate_state,
        )

        async def invoke_fallback(
            route: RouteAuthorization,
            _consumption: RouteConsumption,
        ) -> ProviderResponse:
            request = draft.to_provider_request(route)
            if request.allowed_tools:
                raise PermissionError("qwen_fallback_tools_forbidden")
            return await self._fallback_client.complete(request)

        return await self._attempt_runner.run(
            template=fallback_template,
            policy=RetryPolicy(max_attempts=decision.max_attempts, base_delay_ms=0),
            invoke=invoke_fallback,
        )
