from __future__ import annotations

import contextlib
import hmac
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import TYPE_CHECKING, Any, Literal, Protocol, Self, cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RedactionReceipt
from tuntun_contracts.search import (
    CitationInspection,
    FreshnessNeed,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchRouteAuthorization,
    WebModeDecision,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.attempts import AttemptRunner
from tuntun_core.services.search.citation_inspection import (
    CitationInspectionPresenter,
    CitationLinkSafety,
    PinnedHeadPort,
)
from tuntun_core.services.search.citation_registry import CitationRegistry
from tuntun_core.services.search.mode_policy import CloudPreflight, SearchDenied, SearchModeContext
from tuntun_core.services.search.normalizer import SourceNormalizer
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
from tuntun_core.services.search.query_minimizer import QueryMinimizer
from tuntun_core.services.search.reasoning_execution import (
    SearchReasoningAttemptContext,
    SearchReasoningAttemptExecutionAuthority,
    SearchReasoningGatewayPort,
)
from tuntun_core.services.search.receipts import _BudgetEvidence, _Clock
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _RouteOriginalUoW,
    _SearchStatusBridge,
    _SourceIds,
)
from tuntun_core.services.search.two_pass import (
    SearchReasoningInput,
    SearchReceiptWriterPort,
    TwoPassSearchOrchestrator,
    TwoPassSearchOutcome,
    _ValidationStatusWriter,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import (
    BaselineNoWebBranch,
    ControlledSearchAnswerBranch,
    ControlledSearchPlannedBranch,
    OfflineOnlyBranch,
    SearchBranchDecision,
    SearchCloseReason,
)

if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _Cleanup
    from tuntun_core.services.search.status_lifecycle import SearchStatusTransitionEvent
    from tuntun_core.services.search.status_writes import _RouteRemovalToken


class _StatusOriginalUoW(_RouteOriginalUoW, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...

    async def aclose(self) -> None: ...


class _StatusUoWFactory(Protocol):
    def __call__(self) -> _StatusOriginalUoW: ...


class _WorkflowStatusWriter(Protocol):
    def mark_cleanup_complete_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
    ) -> int:
        raise NotImplementedError

    def start_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        operation_id: UUID,
        turn_id: UUID,
        context_session_id: UUID,
        admitted_at: datetime,
        ownership: SearchStatusStartPermit,
    ) -> SearchOperationKey: ...

    def transition_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        phase: SearchOperationPhase,
        validation_entered: bool,
        event: SearchStatusTransitionEvent,
        ownership: SearchStatusMutationPermit,
    ) -> int: ...

    def verify_started_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        household_id: UUID,
        operation_id: UUID,
        turn_id: UUID,
        context_session_id: UUID,
        admitted_at: datetime,
    ) -> None: ...

    def capture_route_removal_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        preparation: _RouteRemovalToken,
    ) -> None: ...

    def remove_route_source_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        ownership: SearchStatusMutationPermit,
    ) -> None: ...


def _status_note(primary: BaseException, note: str) -> None:
    with contextlib.suppress(BaseException):
        BaseException.add_note(primary, note)


_MAX_FIRST_PASS_QUERY_CHARS = 512
_MAX_SEARCH_RESULTS = 8
_MAX_WIRE_BYTES = 8_388_608
_SEARCH_MODEL = "gpt-5.6-sol"
_VALID_LOCALES = frozenset({"en", "hi", "hinglish"})
_VALID_FRESHNESS = frozenset({"none", "recent", "current", "source_attribution"})
_VALID_MONTH_DIGITS = frozenset("0123456789")
_CITATION_CLOSE_REASONS = frozenset({"cancel", "privacy_shield", "restart", "session_end", "stop"})
_REPLY_MODE_LOCALE = {
    "en": "en",
    "hi": "hi",
    "hi_romanized": "hinglish",
    "hinglish": "hinglish",
}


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
        turn_id: UUID,
        provider_context: ProviderTurnContext,
    ) -> SearchTurnAuthorityContext: ...


class SearchIntentBuilderPort(Protocol):
    def build(
        self,
        *,
        provider_context: ProviderTurnContext,
        authority: SearchTurnAuthorityContext,
    ) -> SearchRequestIntent: ...


class SearchFirstPassWireBodyBuilderPort(Protocol):
    def __call__(self, intent: SearchRequestIntent) -> bytes: ...


class SearchModePolicyPort(Protocol):
    async def decide(
        self,
        preflight: CloudPreflight,
        context: SearchModeContext,
        *,
        handoff: _OperationHandoff,
        record: _Record,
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
        handoff: _OperationHandoff,
        record: _Record,
        first_pass_key: SearchOperationKey,
        first_pass_revision: int,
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


class SearchRouteTurnLifecyclePort(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None: ...


class SearchReasoningAttemptContextFactoryPort(Protocol):
    def build(
        self,
        request: SearchReasoningInput,
        *,
        request_id: UUID,
        request_commitment: Commitment,
        input_bytes: int,
        input_units: int,
        redaction_receipt_id: UUID | None = None,
    ) -> SearchReasoningAttemptContext: ...


class SearchAdapterRegistryPort(Protocol):
    def get(self, provider: str) -> object: ...


class SearchReasoningRedactionReceiptPort(Protocol):
    async def record(
        self,
        *,
        request: SearchReasoningInput,
        request_body: bytes,
        request_commitment: Commitment,
    ) -> UUID: ...


class SearchReasoningWireRequestBuilderPort(Protocol):
    def __call__(
        self,
        request: SearchReasoningInput,
    ) -> tuple[dict[str, Any], bytes]: ...


class SearchReasonerPort(Protocol):
    async def answer(self, request: SearchReasoningInput) -> SearchAnswer: ...


class SearchReasonerBuilderPort(Protocol):
    def __call__(
        self,
        execution: SearchReasoningAttemptExecutionAuthority,
    ) -> SearchReasonerPort: ...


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


def _fail_closed_no_web(reason_code: str) -> BaselineNoWebBranch:
    return BaselineNoWebBranch(
        decision=WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="no_web",
            reason_code=reason_code,
            reasoning_route_allowed=True,
            search_authorization=None,
        )
    )


def _fail_closed_offline(reason_code: str) -> OfflineOnlyBranch:
    return OfflineOnlyBranch(
        decision=WebModeDecision(
            schema_version="1.0",
            cloud_state="OFFLINE_ONLY",
            web_mode="no_web",
            reason_code=reason_code,
            reasoning_route_allowed=False,
            search_authorization=None,
        )
    )


class ProviderContextSearchIntentBuilder:
    """Build the minimized first-pass query from the current provider-visible utterance only."""

    def __init__(
        self,
        *,
        query_minimizer: QueryMinimizer | None = None,
        freshness_need: FreshnessNeed = "current",
        result_cap: int = _MAX_SEARCH_RESULTS,
    ) -> None:
        if query_minimizer is not None and type(query_minimizer) is not QueryMinimizer:
            raise TypeError("exact search query minimizer required")
        if freshness_need not in _VALID_FRESHNESS:
            raise ValueError("search intent freshness invalid")
        if type(result_cap) is not int or not 1 <= result_cap <= _MAX_SEARCH_RESULTS:
            raise ValueError("search intent result cap invalid")
        self._query_minimizer = query_minimizer or QueryMinimizer(
            allowed_household_terms=frozenset()
        )
        self._freshness_need = freshness_need
        self._result_cap = result_cap

    def build(
        self,
        *,
        provider_context: ProviderTurnContext,
        authority: SearchTurnAuthorityContext,
    ) -> SearchRequestIntent:
        if type(provider_context) is not ProviderTurnContext:
            raise TypeError("exact provider turn context required")
        if type(authority) is not SearchTurnAuthorityContext:
            raise TypeError("exact search turn authority context required")
        current_message = provider_context.messages[-1]
        if current_message["role"] != "user":
            raise ValueError("search query source message invalid")
        query_fragment = self._query_minimizer.minimize(
            current_question=current_message["content"],
            previous_turn_text="",
            private_memory_fragments=(),
            stable_identifiers=(),
            secrets=(),
        )
        selected_locale = _REPLY_MODE_LOCALE.get(provider_context.reply_mode)
        if selected_locale is None:
            raise ValueError("search intent locale invalid")
        locale = cast(Literal["en", "hi", "hinglish"], selected_locale)
        return SearchRequestIntent(
            turn_id=authority.turn_id,
            query_fragment=query_fragment,
            locale=locale,
            freshness_need=self._freshness_need,
            result_cap=self._result_cap,
        )


class InMemoryCitationRegistryManager:
    """Process-local citation registry and copy-only inspection router."""

    def __init__(
        self,
        *,
        source_gate: SourceGate,
        head_transport: PinnedHeadPort,
        clock: Any,
        timeout_seconds: float = 2.0,
    ) -> None:
        if type(source_gate) is not SourceGate:
            raise TypeError("exact source gate required")
        if not callable(getattr(head_transport, "head", None)):
            raise TypeError("pinned citation head transport required")
        if not callable(getattr(clock, "now", None)) or not callable(
            getattr(clock, "monotonic", None)
        ):
            raise TypeError("citation registry manager clock required")
        self._source_gate = source_gate
        self._head_transport = head_transport
        self._clock = clock
        self._timeout_seconds = timeout_seconds
        self._registries: dict[UUID, CitationRegistry] = {}
        self._versions: dict[UUID, tuple[str, str]] = {}

    def registry_for(
        self,
        *,
        session_id: UUID,
        turn_id: UUID,
        provider_review_version: str,
        policy_version: str,
    ) -> CitationRegistry:
        del turn_id
        registry = self._registries.get(session_id)
        versions = (provider_review_version, policy_version)
        if registry is None or self._versions.get(session_id) != versions:
            registry = CitationRegistry(
                session_id=session_id,
                clock=self._clock,
                provider_review_version=provider_review_version,
                policy_version=policy_version,
            )
            self._registries[session_id] = registry
            self._versions[session_id] = versions
        return registry

    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None:
        close_reason = reason if reason in _CITATION_CLOSE_REASONS else None
        for session_id, registry in tuple(self._registries.items()):
            if close_reason in {"privacy_shield", "restart", "session_end", "stop"}:
                registry.close(reason=close_reason)
                self._registries.pop(session_id, None)
                self._versions.pop(session_id, None)
            else:
                registry.dismiss(turn_id=turn_id)

    async def inspect(
        self,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationInspection:
        registry = self._registries.get(session_id)
        if registry is None:
            raise PermissionError("citation_registry_unavailable")
        return await CitationInspectionPresenter(
            safety=CitationLinkSafety(
                registry=registry,
                source_gate=self._source_gate,
                transport=self._head_transport,
                clock=self._clock,
                timeout_seconds=self._timeout_seconds,
            )
        ).inspect(citation_id, turn_id, session_id)


class SearchReasoningAuthorityContextFactory:
    def __init__(self, authority: SearchReasoningAuthorityMaterial) -> None:
        if type(authority) is not SearchReasoningAuthorityMaterial:
            raise TypeError("exact search reasoning authority material required")
        self._authority = authority

    def build(
        self,
        request: SearchReasoningInput,
        *,
        request_id: UUID,
        request_commitment: Commitment,
        input_bytes: int,
        input_units: int,
        redaction_receipt_id: UUID | None = None,
    ) -> SearchReasoningAttemptContext:
        if (
            request.turn_id != self._authority.turn_id
            or request.session_id != self._authority.session_id
        ):
            raise PermissionError("search_reasoning_authority_mismatch")
        effective_redaction_receipt_id = (
            self._authority.redaction_receipt_id
            if redaction_receipt_id is None
            else redaction_receipt_id
        )
        if (
            type(effective_redaction_receipt_id) is not UUID
            or effective_redaction_receipt_id.int == 0
        ):
            raise TypeError("search reasoning redaction receipt invalid")
        return SearchReasoningAttemptContext(
            request_id=request_id,
            household_id=self._authority.household_id,
            subject_id=self._authority.subject_id,
            session_id=self._authority.session_id,
            turn_id=self._authority.turn_id,
            request_commitment=request_commitment,
            max_input_bytes=self._authority.max_input_bytes,
            max_input_units=self._authority.max_input_units,
            input_units=input_units,
            privacy_receipt_id=self._authority.privacy_receipt_id,
            consent_receipt_ids=self._authority.consent_receipt_ids,
            redaction_receipt_id=effective_redaction_receipt_id,
            maximum_sensitivity=self._authority.maximum_sensitivity,
            month_key=self._authority.month_key,
            usage_ceiling=self._authority.usage_ceiling,
        )


class ExactBodySearchReasoningRedactionReceipts:
    """Record a body-bound no-removal receipt for the already minimized search reasoning body."""

    def __init__(
        self,
        *,
        repository: Any,
        commitment_root: bytes,
        commitment_key_id: str,
        policy_version: str,
        maximum_sensitivity: Sensitivity,
        id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(getattr(repository, "record", None)):
            raise TypeError("search reasoning redaction receipt repository required")
        if type(policy_version) is not str or not 1 <= len(policy_version) <= 128:
            raise ValueError("search reasoning redaction policy version invalid")
        if not isinstance(maximum_sensitivity, Sensitivity):
            raise TypeError("search reasoning redaction sensitivity invalid")
        if not callable(id_factory):
            raise TypeError("search reasoning redaction receipt id factory required")
        self._repository = repository
        self._commitment_root = _require_commitment_root(commitment_root)
        self._commitment_key_id = _require_key_id(commitment_key_id)
        self._policy_version = policy_version
        self._maximum_sensitivity = maximum_sensitivity
        self._id_factory = id_factory

    async def record(
        self,
        *,
        request: SearchReasoningInput,
        request_body: bytes,
        request_commitment: Commitment,
    ) -> UUID:
        if type(request) is not SearchReasoningInput:
            raise TypeError("exact search reasoning input required")
        if (
            type(request_body) is not bytes
            or not request_body
            or len(request_body) > _MAX_WIRE_BYTES
        ):
            raise ValueError("search reasoning redaction body invalid")
        expected_commitment = _request_commitment(
            commitment_root=self._commitment_root,
            key_id=self._commitment_key_id,
            material="provider.request.cloud_reasoning",
            body=request_body,
        )
        if not _commitments_equal(expected_commitment, request_commitment):
            raise PermissionError("search reasoning redaction commitment mismatch")
        receipt_id = self._id_factory()
        if type(receipt_id) is not UUID or receipt_id.int == 0:
            raise TypeError("search reasoning redaction receipt id invalid")
        await self._repository.record(
            RedactionReceipt(
                receipt_id=receipt_id,
                purpose="cloud_reasoning",
                input_commitment=commit_private(
                    self._commitment_root,
                    self._commitment_key_id,
                    "redaction.input.cloud_reasoning",
                    request_body,
                ),
                output_commitment=request_commitment,
                removed_categories=(),
                removed_count=0,
                policy_version=self._policy_version,
                maximum_sensitivity=self._maximum_sensitivity,
            )
        )
        return receipt_id


class AttemptBackedSearchOrchestratorFactory:
    def __init__(
        self,
        *,
        search: SearchAdapterRegistryPort,
        source_gate: SourceGate,
        normalizer: SourceNormalizer,
        receipts: SearchReceiptWriterPort,
        uow_factory: _StatusUoWFactory,
        budget_evidence: _BudgetEvidence,
        clock: _Clock,
        status_repository: _ValidationStatusWriter,
        wire_request_builder: SearchReasoningWireRequestBuilderPort,
        reasoner_builder: SearchReasonerBuilderPort,
        attempt_runner: AttemptRunner,
        gateway: SearchReasoningGatewayPort,
        commitment_root: bytes,
        request_commitment_key_id: str,
        redaction_receipts: SearchReasoningRedactionReceiptPort | None = None,
    ) -> None:
        if not callable(getattr(search, "get", None)):
            raise TypeError("search adapter registry required")
        if type(source_gate) is not SourceGate:
            raise TypeError("exact source gate required")
        if type(normalizer) is not SourceNormalizer:
            raise TypeError("exact source normalizer required")
        if not callable(getattr(receipts, "record", None)):
            raise TypeError("search receipt writer required")
        if not callable(wire_request_builder):
            raise TypeError("search reasoning wire request builder required")
        if not callable(reasoner_builder):
            raise TypeError("search reasoner builder required")
        if type(attempt_runner) is not AttemptRunner:
            raise TypeError("exact attempt runner required")
        if not callable(getattr(gateway, "send", None)):
            raise TypeError("search reasoning gateway required")
        if redaction_receipts is not None and not callable(
            getattr(redaction_receipts, "record", None)
        ):
            raise TypeError("search reasoning redaction receipts required")
        self._search = search
        self._source_gate = source_gate
        self._normalizer = normalizer
        self._receipts = receipts
        self._uow_factory = uow_factory
        self._budget_evidence = budget_evidence
        self._clock = clock
        self._status_repository = status_repository
        self._wire_request_builder = wire_request_builder
        self._reasoner_builder = reasoner_builder
        self._attempt_runner = attempt_runner
        self._gateway = gateway
        self._commitment_root = _require_commitment_root(commitment_root)
        self._request_commitment_key_id = _require_key_id(request_commitment_key_id)
        self._redaction_receipts = redaction_receipts

    def build_for(
        self,
        *,
        planned: ControlledSearchPlannedBranch,
        citations: CitationRegistry,
    ) -> TwoPassSearchOrchestrator:
        authority = planned.authority_context
        if type(authority) is not SearchTurnAuthorityContext:
            raise TypeError("exact planned search authority context required")
        return TwoPassSearchOrchestrator(
            search=cast(Any, self._search.get(planned.route.provider)),
            source_gate=self._source_gate,
            normalizer=self._normalizer,
            citations=citations,
            reasoner=AttemptBackedSearchReasoner(
                wire_request_builder=self._wire_request_builder,
                reasoner_builder=self._reasoner_builder,
                attempt_runner=self._attempt_runner,
                gateway=self._gateway,
                context_factory=SearchReasoningAuthorityContextFactory(authority.reasoning),
                redaction_receipts=self._redaction_receipts,
                commitment_root=self._commitment_root,
                request_commitment_key_id=self._request_commitment_key_id,
            ),
            receipts=self._receipts,
            uow_factory=self._uow_factory,
            budget_evidence=self._budget_evidence,
            clock=self._clock,
            status_repository=self._status_repository,
        )


class ControlledSearchWorkflow:
    """Private production façade for one controlled-search branch."""

    def __init__(
        self,
        *,
        operations: PrivacyOperationTracker,
        resolve_admission: Callable[[UUID], SessionAdmission],
        authority_provider: SearchTurnAuthorityProviderPort,
        intent_builder: SearchIntentBuilderPort,
        mode_policy: SearchModePolicyPort,
        adapter_authorizer: SearchRouteAdapterAuthorizerPort,
        orchestrator_factory: SearchOrchestratorFactoryPort,
        citation_registries: CitationRegistryManagerPort,
        route_lifecycle: SearchRouteTurnLifecyclePort,
        first_pass_wire_body_builder: SearchFirstPassWireBodyBuilderPort,
        commitment_root: bytes,
        request_commitment_key_id: str,
        uow_factory: _StatusUoWFactory,
        status: _SearchStatusBridge,
        status_repository: _WorkflowStatusWriter,
    ) -> None:
        if type(operations) is not PrivacyOperationTracker:
            raise TypeError("exact search operation tracker required")
        if not callable(resolve_admission):
            raise TypeError("search admission resolver required")
        self._operations = operations
        self._resolve_admission = resolve_admission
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
        if not callable(getattr(route_lifecycle, "close_turn", None)) or not callable(
            getattr(route_lifecycle, "close_owned_turn", None)
        ):
            raise TypeError("search route turn lifecycle required")
        if not callable(first_pass_wire_body_builder):
            raise TypeError("search first-pass wire body builder required")
        self._authority_provider = authority_provider
        self._intent_builder = intent_builder
        self._mode_policy = mode_policy
        self._adapter_authorizer = adapter_authorizer
        self._orchestrator_factory = orchestrator_factory
        self._citation_registries = citation_registries
        self._route_lifecycle = route_lifecycle
        self._handoff = _OperationHandoff(
            operations,
            resolve_admission,
            route_lifecycle,
            citation_registries,
            status=status,
            uow_factory=uow_factory,
            status_repository=status_repository,
        )
        self._uow_factory = uow_factory
        self._status_repository = status_repository
        self._first_pass_wire_body_builder = first_pass_wire_body_builder
        self._commitment_root = _require_commitment_root(commitment_root)
        self._request_commitment_key_id = _require_key_id(request_commitment_key_id)

    async def decide(self, turn_id: UUID, context: ProviderTurnContext) -> SearchBranchDecision:
        checked_turn_id = _require_turn_id(turn_id)
        if type(context) is not ProviderTurnContext:
            raise TypeError("exact provider turn context required")
        try:
            # Preserve actual admission before any authority/provider read, but
            # always retire this exact preparation if admission was withdrawn.
            admission, _binding = self._handoff._admitted(checked_turn_id)
            try:
                subject = self._handoff.status._subject_for_context(checked_turn_id, context)
                authority = await self._authority_provider.prepare(
                    turn_id=checked_turn_id, provider_context=context
                )
            except PermissionError:
                return _fail_closed_offline("search_authority_unavailable")
            except (TypeError, ValueError, RuntimeError):
                return _fail_closed_no_web("search_authority_unavailable")
            if type(authority) is not SearchTurnAuthorityContext:
                raise TypeError("exact search turn authority context required")
            if (
                authority.turn_id != checked_turn_id
                or authority.household_id != admission.household_id
                or authority.session_id != admission.context_session_id
            ):
                raise PermissionError("search_authority_admission_mismatch")
            if subject is not None and (
                authority.subject_id != subject.subject_id
                or authority.profile_class is not subject.profile_class
                or authority.subject_authority_generation
                != (
                    1
                    if subject.subject_authority_generation is None
                    else subject.subject_authority_generation
                )
                or authority.identity_state
                != ("guest" if subject.kind == "guest" else "identified")
            ):
                raise PermissionError("search_authority_subject_mismatch")
            record = self._handoff.begin(checked_turn_id, provider_context=context)
            try:
                ownership = self._handoff.status_start(record)
                await self._start_status(record, ownership=ownership)
                await self._enter_decision(record)
                branch = await self._decide(checked_turn_id, context, record, authority)
                self._handoff.check(record)
                if type(branch) is ControlledSearchPlannedBranch:
                    self._handoff.publish_plan(record, branch)
                else:
                    self._handoff.finish(record, "NO_WEB")
                return branch
            except BaseException as error:
                await self._handoff.failed(record, error)
                raise
        finally:
            self._handoff.status._release_subject_context(checked_turn_id, context)

    async def _start_status(self, record: _Record, *, ownership: SearchStatusStartPermit) -> None:
        self._handoff.check(record)
        if self._handoff.status_start(record) is not ownership:
            raise PermissionError("search_start_ownership_mismatch")
        household_id = ownership._household_id
        operation_id = ownership._operation_id
        turn_id = ownership._turn_id
        context_session_id = ownership._context_session_id
        admitted_at = ownership._admitted_at

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.start_in_uow(
                db,
                household_id=household_id,
                operation_id=operation_id,
                turn_id=turn_id,
                context_session_id=context_session_id,
                admitted_at=admitted_at,
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            self._handoff.status_bind_transaction(record, ownership, original)
            bound = True
            await original.run_sync(write)
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search start original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search start original close also failed")
            if bound:
                try:
                    acknowledgment = self._handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search start acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_start_pending_recovery")

    async def _enter_decision(self, record: _Record) -> None:
        self._handoff.check(record)
        ownership = self._handoff.status_mutation(
            record, event="decision_entered", sources=_SourceIds()
        )
        key = ownership._key
        assert key is not None
        revision = ownership._expected_revision

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.transition_in_uow(
                db,
                key=key,
                expected_revision=revision,
                phase="deciding",
                validation_entered=False,
                event="decision_entered",
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            self._handoff.status_bind_transaction(record, ownership, original)
            bound = True
            await original.run_sync(write)
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search decision original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search decision original close also failed")
            if bound:
                try:
                    acknowledgment = self._handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search decision acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_decision_pending_recovery")

    async def _enter_first_pass(
        self, record: _Record, *, route: SearchRouteAuthorization
    ) -> tuple[SearchOperationKey, int]:
        self._handoff.check(record)
        ownership = self._handoff.status_mutation(
            record,
            event="first_pass_entered",
            sources=_SourceIds(
                reservation_id=route.budget_reservation_id,
                route_authorization_id=route.route_authorization_id,
            ),
        )
        key = ownership._key
        assert key is not None
        revision = ownership._expected_revision

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.transition_in_uow(
                db,
                key=key,
                expected_revision=revision,
                phase="first_pass",
                validation_entered=False,
                event="first_pass_entered",
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            self._handoff.status_bind_transaction(record, ownership, original)
            bound = True
            await original.run_sync(write)
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search first-pass original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search first-pass original close also failed")
            if bound:
                try:
                    acknowledgment = self._handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search first-pass acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_first_pass_pending_recovery")
        return key, revision + 1

    async def _read_committed_start(
        self, record: _Record, *, ownership: SearchStatusStartPermit
    ) -> None:
        retained = self._handoff._status_committed_start(record, ownership)
        household_id, operation_id, turn_id, context_session_id, admitted_at, key = retained

        def read(db: UnitOfWorkProtocol) -> None:
            self._status_repository.verify_started_in_uow(
                db,
                key=key,
                household_id=household_id,
                operation_id=operation_id,
                turn_id=turn_id,
                context_session_id=context_session_id,
                admitted_at=admitted_at,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        try:
            await original.__aenter__()
            entered = True
            await original.run_sync(read)
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search start read exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search start read close also failed")
        if primary is not None:
            raise primary
        outcome = original.transaction_outcome
        if outcome is None or not outcome.exit_complete:
            raise PermissionError("search_start_read_incomplete")
        if self._handoff._status_committed_start(record, ownership) != retained:
            raise PermissionError("search_start_ownership_mismatch")

    async def _decide(
        self,
        checked_turn_id: UUID,
        context: ProviderTurnContext,
        record: _Record,
        authority: SearchTurnAuthorityContext,
    ) -> SearchBranchDecision:
        self._handoff.check(record)
        try:
            intent = self._intent_builder.build(provider_context=context, authority=authority)
        except (TypeError, ValueError, RuntimeError, PermissionError):
            return _fail_closed_no_web("search_intent_unavailable")
        if type(intent) is not SearchRequestIntent:
            raise TypeError("exact search request intent required")
        if intent.turn_id != checked_turn_id:
            raise PermissionError("search_intent_turn_mismatch")
        try:
            body = self._first_pass_wire_body_builder(intent)
        except Exception:
            return _fail_closed_no_web("search_wire_body_unavailable")
        if type(body) is not bytes or not body or len(body) > _MAX_WIRE_BYTES:
            return _fail_closed_no_web("search_wire_body_unavailable")
        request_commitment = _request_commitment(
            commitment_root=self._commitment_root,
            key_id=self._request_commitment_key_id,
            material="provider.request.web_search",
            body=body,
        )
        try:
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
                handoff=self._handoff,
                record=record,
            )
        except SearchDenied as error:
            return _fail_closed_no_web(str(error) or "search_denied")
        self._handoff.check(record)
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
            or route.household_id != record.admission.household_id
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
            authority_context=authority,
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
        record = self._handoff.answer(checked_turn_id, plan)
        try:
            self._handoff.check(record)
            answer = await self._answer(checked_turn_id, plan, intent, record)
            self._handoff.check(record)
        except BaseException as error:
            await self._handoff.failed(record, error)
            raise
        try:
            completion = self._handoff.finish(record, "SUCCEEDED")
            if type(completion) is not SearchStatusMutationPermit:
                raise PermissionError("search_receipt_completion_missing")
            await self._handoff._complete_receipt(record, completion)
        except BaseException as error:
            try:
                self._handoff._fault()
            except BaseException:
                _status_note(error, "search finish coverage reporting also failed")
            raise
        return answer

    async def _answer(
        self,
        checked_turn_id: UUID,
        plan: ControlledSearchPlannedBranch,
        intent: SearchRequestIntent,
        record: _Record,
    ) -> ControlledSearchAnswerBranch:
        request = await self._adapter_authorizer.authorize(
            route_authorization_id=plan.route.route_authorization_id,
            turn_id=checked_turn_id,
            query_fragment=intent.query_fragment,
            locale=intent.locale,
            freshness_need=intent.freshness_need,
            result_cap=intent.result_cap,
            pass_number=plan.route.pass_number,
        )
        self._handoff.check(record)
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        from .two_pass import _require_route_binding

        _require_route_binding(request, plan.route, plan.route.session_id)
        citations = self._citation_registries.registry_for(
            session_id=plan.route.session_id,
            turn_id=checked_turn_id,
            provider_review_version=plan.route.provider_review_version,
            policy_version=plan.route.policy_version,
        )
        orchestrator = self._orchestrator_factory.build_for(planned=plan, citations=citations)
        if not callable(getattr(orchestrator, "run", None)):
            raise TypeError("search orchestrator required")
        first_pass_key, first_pass_revision = await self._enter_first_pass(record, route=plan.route)
        outcome = await orchestrator.run(
            request=request,
            route=plan.route,
            session_id=plan.route.session_id,
            handoff=self._handoff,
            record=record,
            first_pass_key=first_pass_key,
            first_pass_revision=first_pass_revision,
        )
        self._handoff.check(record)
        if type(outcome) is not TwoPassSearchOutcome:
            raise TypeError("exact two-pass search outcome required")
        return ControlledSearchAnswerBranch(
            decision=plan.decision,
            answer_text=outcome.answer.answer_text,
            citation_ids=outcome.answer.citation_ids,
            decision_code=outcome.decision_code,
            accepted_source_count=outcome.accepted_source_count,
            first_pass_response_commitment=outcome.first_pass_response_commitment,
        )

    async def close_turn(self, turn_id: UUID, reason: SearchCloseReason) -> None:
        checked_turn_id = _require_turn_id(turn_id)
        await self._handoff.close(checked_turn_id, reason)


class AttemptBackedSearchReasoner:
    """Build per-call second-pass attempt authority from the exact provider body."""

    provider = "openai"
    model = _SEARCH_MODEL

    def __init__(
        self,
        *,
        wire_request_builder: SearchReasoningWireRequestBuilderPort,
        reasoner_builder: SearchReasonerBuilderPort,
        attempt_runner: AttemptRunner,
        gateway: SearchReasoningGatewayPort,
        context_factory: SearchReasoningAttemptContextFactoryPort,
        redaction_receipts: SearchReasoningRedactionReceiptPort | None = None,
        commitment_root: bytes,
        request_commitment_key_id: str,
        id_factory: Callable[[], UUID] = uuid4,
        input_unit_counter: Callable[[SearchReasoningInput], int] | None = None,
    ) -> None:
        if not callable(wire_request_builder):
            raise TypeError("search reasoning wire request builder required")
        if not callable(reasoner_builder):
            raise TypeError("search reasoner builder required")
        if type(attempt_runner) is not AttemptRunner:
            raise TypeError("exact attempt runner required")
        if not callable(getattr(gateway, "send", None)):
            raise TypeError("search reasoning gateway required")
        if not callable(getattr(context_factory, "build", None)):
            raise TypeError("search reasoning context factory required")
        if redaction_receipts is not None and not callable(
            getattr(redaction_receipts, "record", None)
        ):
            raise TypeError("search reasoning redaction receipts required")
        if not callable(id_factory):
            raise TypeError("search reasoning id factory required")
        if input_unit_counter is not None and not callable(input_unit_counter):
            raise TypeError("search reasoning input unit counter required")
        self._wire_request_builder = wire_request_builder
        self._reasoner_builder = reasoner_builder
        self._attempt_runner = attempt_runner
        self._gateway = gateway
        self._context_factory = context_factory
        self._redaction_receipts = redaction_receipts
        self._commitment_root = _require_commitment_root(commitment_root)
        self._request_commitment_key_id = _require_key_id(request_commitment_key_id)
        self._id_factory = id_factory
        self._input_unit_counter = input_unit_counter

    async def answer(self, request: SearchReasoningInput) -> SearchAnswer:
        if type(request) is not SearchReasoningInput:
            raise TypeError("exact search reasoning input required")
        wire_request: object = self._wire_request_builder(request)
        if type(wire_request) is not tuple or len(wire_request) != 2:
            raise TypeError("search reasoning wire request invalid")
        payload, body = wire_request
        if (
            type(payload) is not dict
            or type(body) is not bytes
            or not body
            or len(body) > _MAX_WIRE_BYTES
        ):
            raise ValueError("search reasoning wire request invalid")
        try:
            canonical_body = canonical_mapping_bytes(payload)
        except (TypeError, ValueError, UnicodeError):
            raise ValueError("search reasoning wire request invalid") from None
        if not hmac.compare_digest(canonical_body, body):
            raise PermissionError("search_reasoning_wire_body_mismatch")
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
        redaction_receipt_id = None
        if self._redaction_receipts is not None:
            redaction_receipt_id = await self._redaction_receipts.record(
                request=request,
                request_body=body,
                request_commitment=request_commitment,
            )
            if type(redaction_receipt_id) is not UUID or redaction_receipt_id.int == 0:
                raise TypeError("search reasoning redaction receipt invalid")
        context = self._context_factory.build(
            request,
            request_id=self._id_factory(),
            request_commitment=request_commitment,
            input_bytes=len(body),
            input_units=input_units,
            redaction_receipt_id=redaction_receipt_id,
        )
        if type(context) is not SearchReasoningAttemptContext:
            raise TypeError("exact search reasoning context required")
        execution = SearchReasoningAttemptExecutionAuthority(
            runner=self._attempt_runner,
            gateway=self._gateway,
            context=context,
            commitment_root=self._commitment_root,
        )
        reasoner = self._reasoner_builder(execution)
        if not callable(getattr(reasoner, "answer", None)):
            raise TypeError("search reasoner invalid")
        answer = await reasoner.answer(request)
        if type(answer) is not SearchAnswer:
            raise TypeError("exact search answer required")
        return answer


__all__ = (
    "AttemptBackedSearchReasoner",
    "AttemptBackedSearchOrchestratorFactory",
    "CitationRegistryManagerPort",
    "ControlledSearchWorkflow",
    "ExactBodySearchReasoningRedactionReceipts",
    "InMemoryCitationRegistryManager",
    "ProviderContextSearchIntentBuilder",
    "SearchIntentBuilderPort",
    "SearchFirstPassWireBodyBuilderPort",
    "SearchModePolicyPort",
    "SearchOrchestratorFactoryPort",
    "SearchOrchestratorPort",
    "SearchReasoningAuthorityContextFactory",
    "SearchReasoningAttemptContextFactoryPort",
    "SearchReasoningAuthorityMaterial",
    "SearchReasoningRedactionReceiptPort",
    "SearchReasoningWireRequestBuilderPort",
    "SearchReasonerBuilderPort",
    "SearchReasonerPort",
    "SearchRequestIntent",
    "SearchRouteAdapterAuthorizerPort",
    "SearchRouteTurnLifecyclePort",
    "SearchTurnAuthorityContext",
    "SearchTurnAuthorityProviderPort",
)
