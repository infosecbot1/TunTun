from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_contracts.provider import ProviderResponse, RouteAuthorization, RouteConsumption
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    RetryPolicy,
    TransientProviderError,
)
from tuntun_core.services.providers.evaluation_gate import Clock, QwenActivationGate
from tuntun_core.services.providers.fallback import (
    GatewayBackedReasoningClient,
    ProviderRouteClaimStore,
    ReasoningRequestDraft,
    ReasoningTemplateFactory,
    require_gateway_backed_client,
)
from tuntun_core.services.providers.output_validator import AssistantTurn


class ProviderRouter:
    def __init__(
        self,
        *,
        attempt_runner: AttemptRunner,
        primary_client: GatewayBackedReasoningClient,
        fallback_client: GatewayBackedReasoningClient,
        gate: QwenActivationGate,
        route_claims: ProviderRouteClaimStore,
        templates: ReasoningTemplateFactory,
        clock: Clock,
    ) -> None:
        self._attempt_runner = attempt_runner
        self._primary_client = require_gateway_backed_client(primary_client)
        self._fallback_client = require_gateway_backed_client(fallback_client)
        if type(gate) is not QwenActivationGate:
            raise TypeError("gate must be an exact QwenActivationGate")
        self._gate = gate
        self._route_claims = route_claims
        self._templates = templates
        self._clock = clock

    async def route(self, draft: ReasoningRequestDraft) -> AssistantTurn:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        primary_claim = await self._route_claims.begin_or_recover_primary(
            draft.request_id,
            "openai",
        )
        if primary_claim is None:
            raise RuntimeError("primary_outcome_ambiguous_no_fallback")
        primary_template = self._templates.reasoning(
            draft,
            provider="openai",
            model="gpt-5.6-sol",
        )

        async def invoke_primary(
            route: RouteAuthorization,
            _consumption: RouteConsumption,
        ) -> ProviderResponse:
            return await self._primary_client.complete(draft.to_provider_request(route))

        if primary_claim.state == "openai:claimed":
            try:
                primary_response = await self._attempt_runner.run(
                    template=primary_template,
                    policy=RetryPolicy(max_attempts=2, base_delay_ms=250),
                    invoke=invoke_primary,
                )
            except TransientProviderError as error:
                if error.disposition != "never_sent":
                    await self._route_claims.mark_ambiguous(primary_claim.id, "openai")
                    raise
                if not await self._route_claims.mark_primary_proven_unsent(
                    primary_claim.id,
                    "openai",
                ):
                    raise RuntimeError("primary_transition_race") from error
                primary_response = None
        elif primary_claim.state == "openai:proven_unsent":
            primary_response = None
        else:
            raise RuntimeError("provider_route_claim_recovery_state_invalid")

        if primary_response is not None:
            if not await self._route_claims.complete_if_current(primary_claim.id, "openai"):
                raise RuntimeError("stale_primary_output")
            return self._validated_turn(draft, primary_response)

        fallback_template = self._templates.reasoning(
            draft,
            provider="qwen",
            model="qwen3.7-plus",
        )
        decision = await self._gate.require(
            draft=draft,
            primary_template=primary_template,
            fallback_template=fallback_template,
        )
        fallback_claim = await self._route_claims.transition_proven_unsent(
            primary_claim.id,
            from_provider="openai",
            to_provider="qwen",
            fallback_template=fallback_template,
            expires_at=self._clock.now() + timedelta(seconds=30),
        )
        if fallback_claim is None:
            raise RuntimeError("fallback_transition_race")
        if fallback_claim.qwen_fallback_claim_id is None:
            raise RuntimeError("fallback_claim_missing_nonce")
        fallback_template = replace(
            fallback_template,
            qwen_fallback_claim_id=fallback_claim.qwen_fallback_claim_id,
        )

        async def invoke_fallback(
            route: RouteAuthorization,
            _consumption: RouteConsumption,
        ) -> ProviderResponse:
            request = draft.to_provider_request(route)
            if request.allowed_tools:
                raise PermissionError("qwen_fallback_tools_forbidden")
            return await self._fallback_client.complete(request)

        response = await self._attempt_runner.run(
            template=fallback_template,
            policy=RetryPolicy(max_attempts=decision.max_attempts, base_delay_ms=0),
            invoke=invoke_fallback,
        )
        if not await self._route_claims.complete_if_current(fallback_claim.id, "qwen"):
            raise RuntimeError("stale_fallback_output")
        return self._validated_turn(draft, response)

    async def complete_reasoning(self, **_kwargs: object) -> ProviderResponse:
        raise TypeError("caller-supplied qwen eligibility/state is forbidden; use route(draft)")

    @staticmethod
    def _validated_turn(
        draft: ReasoningRequestDraft,
        response: ProviderResponse,
    ) -> AssistantTurn:
        if type(response) is not ProviderResponse:
            raise TypeError("response must be an exact ProviderResponse")
        if response.request_id != draft.request_id:
            raise PermissionError("provider_response_request_mismatch")
        try:
            return parse_contract_json(
                AssistantTurn,
                response.text.encode("utf-8", errors="strict"),
                max_bytes=1_048_576,
                require_canonical=False,
            )
        except (ContractParseError, UnicodeError, ValueError) as error:
            raise PermissionError("provider_response_schema_invalid") from error
