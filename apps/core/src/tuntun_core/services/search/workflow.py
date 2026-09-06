from __future__ import annotations

import hmac
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    FreshnessNeed,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchRouteAuthorization,
    WebModeDecision,
)
from tuntun_core.adapters.openai.search import (
    OpenAISearchReasoner,
    OpenAISearchWireIntent,
    build_openai_search_reasoning_wire_request,
    build_openai_search_wire_body_for_intent,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.providers.attempts import AttemptRunner
from tuntun_core.services.search.citation_registry import CitationRegistry
from tuntun_core.services.search.mode_policy import CloudPreflight, SearchModeContext
from tuntun_core.services.search.reasoning_execution import (
    SearchReasoningAttemptContext,
    SearchReasoningAttemptExecutionAuthority,
    SearchReasoningGatewayPort,
)
from tuntun_core.services.search.two_pass import (
    SearchReasoningInput,
    TwoPassSearchOutcome,
)
from tuntun_core.workflows.conversation import (
    BaselineNoWebBranch,
    ControlledSearchAnswerBranch,
    ControlledSearchPlannedBranch,
    OfflineOnlyBranch,
    SearchBranchDecision,
    SearchCloseReason,
)

_MAX_FIRST_PASS_QUERY_CHARS = 512
_MAX_SEARCH_RESULTS = 8
_MAX_WIRE_BYTES = 8_388_608
_SEARCH_MODEL = "gpt-5.6-sol"
_VALID_LOCALES = frozenset({"en", "hi", "hinglish"})
_VALID_FRESHNESS = frozenset({"none", "recent", "current", "source_attribution"})
_VALID_MONTH_DIGITS = frozenset("0123456789")


@dataclass(frozen=True, slots=True)
class SearchRequestIntent:
    turn_id: UUID
    query_fragment: str
    locale: Literal["en", "hi", "hinglish"]
    freshness_need: FreshnessNeed
    result_cap: int

    def __post_init__(self) -> None:
        if type(self.turn_id) is not UUID or self.turn_id.int == 0:
            raise TypeError("search request intent turn id invalid")
        if (
            type(self.query_fragment) is not str
            or self.query_fragment != self.query_fragment.strip()
            or not 1 <= len(self.query_fragment) <= _MAX_FIRST_PASS_QUERY_CHARS
            or unicodedata.normalize("NFC", self.query_fragment) != self.query_fragment
            or any(
                unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                for character in self.query_fragment
            )
        ):
            raise ValueError("search request intent query invalid")
        if self.locale not in _VALID_LOCALES:
            raise ValueError("search request intent locale invalid")
        if self.freshness_need not in _VALID_FRESHNESS:
            raise ValueError("search request intent freshness invalid")
        if type(self.result_cap) is not int or not 1 <= self.result_cap <= _MAX_SEARCH_RESULTS:
            raise ValueError("search request intent result cap invalid")


@dataclass(frozen=True, slots=True)
class SearchReasoningAuthorityMaterial:
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    max_input_bytes: int
    max_input_units: int
    privacy_receipt_id: UUID
    consent_receipt_ids: tuple[UUID, ...]
    redaction_receipt_id: UUID
    maximum_sensitivity: Sensitivity
    month_key: str
    usage_ceiling: LlmUsageUnits

    def __post_init__(self) -> None:
        for value in (
            self.household_id,
            self.session_id,
            self.turn_id,
            self.privacy_receipt_id,
            self.redaction_receipt_id,
        ):
            if type(value) is not UUID or value.int == 0:
                raise TypeError("search reasoning authority uuid invalid")
        if self.subject_id is not None and (
            type(self.subject_id) is not UUID or self.subject_id.int == 0
        ):
            raise TypeError("search reasoning authority subject invalid")
        if (
            type(self.max_input_bytes) is not int
            or not 1 <= self.max_input_bytes <= _MAX_WIRE_BYTES
            or type(self.max_input_units) is not int
            or self.max_input_units < 1
        ):
            raise ValueError("search reasoning authority input bounds invalid")
        if (
            type(self.consent_receipt_ids) is not tuple
            or not 1 <= len(self.consent_receipt_ids) <= _MAX_SEARCH_RESULTS
            or any(
                type(receipt_id) is not UUID or receipt_id.int == 0
                for receipt_id in self.consent_receipt_ids
            )
            or len(set(self.consent_receipt_ids)) != len(self.consent_receipt_ids)
        ):
            raise TypeError("search reasoning authority consent receipts invalid")
        if not isinstance(self.maximum_sensitivity, Sensitivity):
            raise TypeError("search reasoning authority sensitivity invalid")
        if (
            type(self.month_key) is not str
            or len(self.month_key) != 7
            or self.month_key[4] != "-"
            or any(character not in _VALID_MONTH_DIGITS for character in self.month_key[:4])
            or any(character not in _VALID_MONTH_DIGITS for character in self.month_key[5:])
            or not 1 <= int(self.month_key[5:]) <= 12
        ):
            raise ValueError("search reasoning authority month key invalid")
        if type(self.usage_ceiling) is not LlmUsageUnits:
            raise TypeError("search reasoning authority llm usage ceiling required")


@dataclass(frozen=True, slots=True)
class SearchTurnAuthorityContext:
    profile_class: ProfileClass
    identity_state: str
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    subject_authority_generation: int
    privacy_generation: int
    provider: Literal["openai"]
    model: str
    no_web_requested: bool
    cloud_preflight: CloudPreflight
    first_pass_input_token_ceiling: int
    first_pass_output_token_ceiling: int
    reasoning: SearchReasoningAuthorityMaterial

    def __post_init__(self) -> None:
        if not isinstance(self.profile_class, ProfileClass):
            raise TypeError("search authority profile class invalid")
        if type(self.identity_state) is not str or not self.identity_state.strip():
            raise ValueError("search authority identity state invalid")
        for value in (self.household_id, self.session_id, self.turn_id):
            if type(value) is not UUID or value.int == 0:
                raise TypeError("search authority uuid invalid")
        if self.subject_id is not None and (
            type(self.subject_id) is not UUID or self.subject_id.int == 0
        ):
            raise TypeError("search authority subject invalid")
        if (
            type(self.subject_authority_generation) is not int
            or self.subject_authority_generation < 1
            or type(self.privacy_generation) is not int
            or self.privacy_generation < 1
        ):
            raise ValueError("search authority generation invalid")
        if self.provider != "openai" or type(self.model) is not str or not self.model.strip():
            raise ValueError("search authority provider/model invalid")
        if type(self.no_web_requested) is not bool:
            raise TypeError("search authority no-web flag invalid")
        if type(self.cloud_preflight) is not CloudPreflight:
            raise TypeError("exact cloud preflight required")
        if (
            type(self.first_pass_input_token_ceiling) is not int
            or self.first_pass_input_token_ceiling < 1
            or type(self.first_pass_output_token_ceiling) is not int
            or self.first_pass_output_token_ceiling < 1
        ):
            raise ValueError("search authority first-pass ceilings invalid")
        if type(self.reasoning) is not SearchReasoningAuthorityMaterial:
            raise TypeError("exact search reasoning authority material required")
        if (
            self.reasoning.household_id != self.household_id
            or self.reasoning.subject_id != self.subject_id
            or self.reasoning.session_id != self.session_id
            or self.reasoning.turn_id != self.turn_id
        ):
            raise ValueError("search authority reasoning material mismatch")


class SearchTurnAuthorityProviderPort(Protocol):
    async def prepare(
        self,
        *,
        provider_context: ProviderTurnContext,
    ) -> SearchTurnAuthorityContext: ...


class SearchIntentBuilderPort(Protocol):
    def build(
        self,
        *,
        provider_context: ProviderTurnContext,
        authority: SearchTurnAuthorityContext,
    ) -> SearchRequestIntent: ...


class SearchModePolicyPort(Protocol):
    async def decide(
        self,
        preflight: CloudPreflight,
        context: SearchModeContext,
    ) -> WebModeDecision: ...


class SearchRouteAdapterAuthorizerPort(Protocol):
    async def authorize(
        self,
        *,
        route_authorization_id: UUID,
        turn_id: UUID,
        query_fragment: str,
        locale: Literal["en", "hi", "hinglish"],
        freshness_need: FreshnessNeed,
        result_cap: int,
        pass_number: int,
    ) -> SanitizedSearchRequest: ...


class SearchOrchestratorPort(Protocol):
    async def run(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        session_id: UUID,
    ) -> TwoPassSearchOutcome: ...


class SearchOrchestratorFactoryPort(Protocol):
    def build_for(
        self,
        *,
        planned: ControlledSearchPlannedBranch,
        citations: CitationRegistry,
    ) -> SearchOrchestratorPort: ...


class CitationRegistryManagerPort(Protocol):
    def registry_for(
        self,
        *,
        session_id: UUID,
        turn_id: UUID,
        provider_review_version: str,
        policy_version: str,
    ) -> CitationRegistry: ...

    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...


class SearchReasoningAttemptContextFactoryPort(Protocol):
    def build(
        self,
        request: SearchReasoningInput,
        *,
        request_id: UUID,
        request_commitment: Commitment,
        input_bytes: int,
        input_units: int,
    ) -> SearchReasoningAttemptContext: ...


def _commitments_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _request_commitment(
    *,
    commitment_root: bytes,
    key_id: str,
    material: Literal["provider.request.web_search", "provider.request.cloud_reasoning"],
    body: bytes,
) -> Commitment:
    return commit_private(commitment_root, key_id, material, body)


def _require_commitment_root(value: bytes) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError("search workflow commitment root must be 32 bytes")
    return value


def _require_key_id(value: str) -> str:
    if type(value) is not str or value != value.strip() or not 1 <= len(value) <= 128:
        raise ValueError("search workflow commitment key id invalid")
    return value


def _require_turn_id(value: UUID) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise TypeError("search workflow turn id invalid")
    return value


class ControlledSearchWorkflow:
    """Private production façade for one controlled-search branch."""

    def __init__(
        self,
        *,
        authority_provider: SearchTurnAuthorityProviderPort,
        intent_builder: SearchIntentBuilderPort,
        mode_policy: SearchModePolicyPort,
        adapter_authorizer: SearchRouteAdapterAuthorizerPort,
        orchestrator_factory: SearchOrchestratorFactoryPort,
        citation_registries: CitationRegistryManagerPort,
        commitment_root: bytes,
        request_commitment_key_id: str,
    ) -> None:
        if not callable(getattr(authority_provider, "prepare", None)):
            raise TypeError("search authority provider required")
        if not callable(getattr(intent_builder, "build", None)):
            raise TypeError("search intent builder required")
        if not callable(getattr(mode_policy, "decide", None)):
            raise TypeError("search mode policy required")
        if not callable(getattr(adapter_authorizer, "authorize", None)):
            raise TypeError("search adapter authorizer required")
        if not callable(getattr(orchestrator_factory, "build_for", None)):
            raise TypeError("search orchestrator factory required")
        if not callable(getattr(citation_registries, "registry_for", None)) or not callable(
            getattr(citation_registries, "close_turn", None)
        ):
            raise TypeError("citation registry manager required")
        self._authority_provider = authority_provider
        self._intent_builder = intent_builder
        self._mode_policy = mode_policy
        self._adapter_authorizer = adapter_authorizer
        self._orchestrator_factory = orchestrator_factory
        self._citation_registries = citation_registries
        self._commitment_root = _require_commitment_root(commitment_root)
        self._request_commitment_key_id = _require_key_id(request_commitment_key_id)

    async def decide(
        self,
        turn_id: UUID,
        context: ProviderTurnContext,
    ) -> SearchBranchDecision:
        checked_turn_id = _require_turn_id(turn_id)
        if type(context) is not ProviderTurnContext:
            raise TypeError("exact provider turn context required")
        authority = await self._authority_provider.prepare(provider_context=context)
        if type(authority) is not SearchTurnAuthorityContext:
            raise TypeError("exact search turn authority context required")
        if authority.turn_id != checked_turn_id:
            raise PermissionError("search_authority_turn_mismatch")
        intent = self._intent_builder.build(provider_context=context, authority=authority)
        if type(intent) is not SearchRequestIntent:
            raise TypeError("exact search request intent required")
        if intent.turn_id != checked_turn_id:
            raise PermissionError("search_intent_turn_mismatch")
        body = build_openai_search_wire_body_for_intent(
            OpenAISearchWireIntent(
                query_fragment=intent.query_fragment,
                locale=intent.locale,
                freshness_need=intent.freshness_need,
                result_cap=intent.result_cap,
            )
        )
        request_commitment = _request_commitment(
            commitment_root=self._commitment_root,
            key_id=self._request_commitment_key_id,
            material="provider.request.web_search",
            body=body,
        )
        decision = await self._mode_policy.decide(
            authority.cloud_preflight,
            SearchModeContext(
                profile_class=authority.profile_class,
                identity_state=authority.identity_state,
                subject_id=authority.subject_id,
                household_id=authority.household_id,
                session_id=authority.session_id,
                turn_id=authority.turn_id,
                subject_authority_generation=authority.subject_authority_generation,
                privacy_generation=authority.privacy_generation,
                provider=authority.provider,
                model=authority.model,
                request_commitment=request_commitment,
                no_web_requested=authority.no_web_requested,
                input_token_ceiling=authority.first_pass_input_token_ceiling,
                output_token_ceiling=authority.first_pass_output_token_ceiling,
            ),
        )
        if type(decision) is not WebModeDecision:
            raise TypeError("exact web-mode decision required")
        if decision.cloud_state == "OFFLINE_ONLY":
            return OfflineOnlyBranch(decision=decision)
        if decision.web_mode == "no_web":
            return BaselineNoWebBranch(decision=decision)
        if decision.web_mode != "controlled":
            raise PermissionError("search_mode_unsupported")
        route = decision.search_authorization
        if type(route) is not SearchRouteAuthorization:
            raise TypeError("controlled search route authorization required")
        if (
            route.turn_id != checked_turn_id
            or route.session_id != authority.session_id
            or route.provider != authority.provider
            or route.model != authority.model
            or not _commitments_equal(route.request_commitment, request_commitment)
        ):
            raise PermissionError("search_route_authority_mismatch")
        return ControlledSearchPlannedBranch(
            decision=decision,
            route=route,
            request_intent=intent,
        )

    async def answer(
        self,
        turn_id: UUID,
        plan: ControlledSearchPlannedBranch,
    ) -> ControlledSearchAnswerBranch:
        checked_turn_id = _require_turn_id(turn_id)
        if type(plan) is not ControlledSearchPlannedBranch:
            raise TypeError("exact controlled search plan required")
        intent = plan.request_intent
        if type(intent) is not SearchRequestIntent:
            raise TypeError("exact search request intent required")
        if plan.route.turn_id != checked_turn_id or intent.turn_id != checked_turn_id:
            raise PermissionError("search_plan_turn_mismatch")
        request = await self._adapter_authorizer.authorize(
            route_authorization_id=plan.route.route_authorization_id,
            turn_id=checked_turn_id,
            query_fragment=intent.query_fragment,
            locale=intent.locale,
            freshness_need=intent.freshness_need,
            result_cap=intent.result_cap,
            pass_number=plan.route.pass_number,
        )
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        citations = self._citation_registries.registry_for(
            session_id=plan.route.session_id,
            turn_id=checked_turn_id,
            provider_review_version=plan.route.provider_review_version,
            policy_version=plan.route.policy_version,
        )
        orchestrator = self._orchestrator_factory.build_for(planned=plan, citations=citations)
        if not callable(getattr(orchestrator, "run", None)):
            raise TypeError("search orchestrator required")
        outcome = await orchestrator.run(
            request=request,
            route=plan.route,
            session_id=plan.route.session_id,
        )
        if type(outcome) is not TwoPassSearchOutcome:
            raise TypeError("exact two-pass search outcome required")
        return ControlledSearchAnswerBranch(
            decision=plan.decision,
            answer_text=outcome.answer.answer_text,
            decision_code=outcome.decision_code,
            accepted_source_count=outcome.accepted_source_count,
            first_pass_response_commitment=outcome.first_pass_response_commitment,
        )

    async def close_turn(self, turn_id: UUID, reason: SearchCloseReason) -> None:
        checked_turn_id = _require_turn_id(turn_id)
        await self._citation_registries.close_turn(turn_id=checked_turn_id, reason=reason)


class AttemptBackedSearchReasoner:
    """Build per-call second-pass attempt authority from the exact provider body."""

    provider = "openai"
    model = _SEARCH_MODEL

    def __init__(
        self,
        *,
        client: Any,
        attempt_runner: AttemptRunner,
        gateway: SearchReasoningGatewayPort,
        context_factory: SearchReasoningAttemptContextFactoryPort,
        commitment_root: bytes,
        request_commitment_key_id: str,
        id_factory: Callable[[], UUID] = uuid4,
        input_unit_counter: Callable[[SearchReasoningInput], int] | None = None,
    ) -> None:
        if type(attempt_runner) is not AttemptRunner:
            raise TypeError("exact attempt runner required")
        if not callable(getattr(gateway, "send", None)):
            raise TypeError("search reasoning gateway required")
        if not callable(getattr(context_factory, "build", None)):
            raise TypeError("search reasoning context factory required")
        if not callable(id_factory):
            raise TypeError("search reasoning id factory required")
        if input_unit_counter is not None and not callable(input_unit_counter):
            raise TypeError("search reasoning input unit counter required")
        self._client = client
        self._attempt_runner = attempt_runner
        self._gateway = gateway
        self._context_factory = context_factory
        self._commitment_root = _require_commitment_root(commitment_root)
        self._request_commitment_key_id = _require_key_id(request_commitment_key_id)
        self._id_factory = id_factory
        self._input_unit_counter = input_unit_counter

    async def answer(self, request: SearchReasoningInput) -> SearchAnswer:
        if type(request) is not SearchReasoningInput:
            raise TypeError("exact search reasoning input required")
        _payload, body = build_openai_search_reasoning_wire_request(request)
        request_commitment = _request_commitment(
            commitment_root=self._commitment_root,
            key_id=self._request_commitment_key_id,
            material="provider.request.cloud_reasoning",
            body=body,
        )
        input_units = (
            self._input_unit_counter(request) if self._input_unit_counter is not None else len(body)
        )
        if type(input_units) is not int or input_units < 0:
            raise ValueError("search reasoning input units invalid")
        context = self._context_factory.build(
            request,
            request_id=self._id_factory(),
            request_commitment=request_commitment,
            input_bytes=len(body),
            input_units=input_units,
        )
        if type(context) is not SearchReasoningAttemptContext:
            raise TypeError("exact search reasoning context required")
        execution = SearchReasoningAttemptExecutionAuthority(
            runner=self._attempt_runner,
            gateway=self._gateway,
            context=context,
            commitment_root=self._commitment_root,
        )
        return await OpenAISearchReasoner(
            client=self._client,
            execution=execution,
        ).answer(request)


__all__ = (
    "AttemptBackedSearchReasoner",
    "CitationRegistryManagerPort",
    "ControlledSearchWorkflow",
    "SearchIntentBuilderPort",
    "SearchModePolicyPort",
    "SearchOrchestratorFactoryPort",
    "SearchOrchestratorPort",
    "SearchReasoningAttemptContextFactoryPort",
    "SearchReasoningAuthorityMaterial",
    "SearchRequestIntent",
    "SearchRouteAdapterAuthorizerPort",
    "SearchTurnAuthorityContext",
    "SearchTurnAuthorityProviderPort",
)
