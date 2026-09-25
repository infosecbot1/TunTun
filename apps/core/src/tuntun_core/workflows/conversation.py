from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal, Protocol, cast
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization, WebModeDecision
from tuntun_core.domain.offline import ConsentChallenge
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    ProviderTurnContext,
    TranscribedTurn,
)
from tuntun_core.services.providers.route_authorization import (
    ConsentEvidenceReader,
    ConsentReceiptAttachable,
    attach_current_consent_receipts,
)
from tuntun_core.services.sessions.turn_coordinator import (
    OfflineActionRouterPort,
    OfflineCompleted,
    OfflineRecognizerPort,
    route_post_wake,
)
from tuntun_core.workflows.ephemeral_turn_context import EphemeralTurnContext


def _release_context_preparation(provider: object, turn_id: UUID) -> None:
    if type(provider) is PersonalizedTurnContextProvider:
        provider.on_turn_ended(turn_id)


@dataclass(frozen=True, slots=True)
class TurnRequest:
    turn_id: UUID
    wav_bytes: bytes
    action_context: object | None = None
    consent_challenge: ConsentChallenge | None = None

    def __post_init__(self) -> None:
        if type(self.turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if type(self.wav_bytes) is not bytes:
            raise TypeError("wav_bytes must be exact bytes")
        if (
            self.consent_challenge is not None
            and type(self.consent_challenge) is not ConsentChallenge
        ):
            raise TypeError("consent_challenge must be an exact ConsentChallenge")


@dataclass(frozen=True, slots=True)
class TurnRequestContext:
    action_context: object | None = None
    consent_challenge: ConsentChallenge | None = None

    def __post_init__(self) -> None:
        if (
            self.consent_challenge is not None
            and type(self.consent_challenge) is not ConsentChallenge
        ):
            raise TypeError("consent_challenge must be an exact ConsentChallenge")


@dataclass(frozen=True, slots=True)
class TurnOutcome:
    spoken: bool
    route: Literal["cloud", "offline"] = "cloud"
    local_outcome: object | None = None
    citation_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if type(self.spoken) is not bool:
            raise TypeError("spoken must be an exact bool")
        if self.route not in {"cloud", "offline"}:
            raise ValueError("turn outcome route is invalid")
        if self.route == "cloud" and self.local_outcome is not None:
            raise ValueError("cloud turn outcome cannot carry a local result")
        if (
            type(self.citation_ids) is not tuple
            or any(type(citation_id) is not str for citation_id in self.citation_ids)
            or len(set(self.citation_ids)) != len(self.citation_ids)
        ):
            raise TypeError("turn outcome citation ids must be a unique exact tuple")
        if self.route == "offline" and self.citation_ids:
            raise ValueError("offline turn outcome cannot carry citation ids")


class WorkflowPorts(Protocol):
    async def start(self, turn_id: UUID) -> None: ...

    async def transcribe(self, wav_bytes: bytes) -> TranscribedTurn: ...

    async def generate(self, context: ProviderTurnContext) -> str: ...

    async def synthesize(self, answer: str) -> bytes: ...

    async def play(self, turn_id: UUID, pcm: bytes) -> None: ...

    async def finish(self, turn_id: UUID) -> None: ...


class ContextWorkflowPorts(Protocol):
    async def start(self, turn_id: UUID) -> None: ...

    async def transcribe(self, wav_bytes: bytes) -> object: ...

    async def guest_identity(self) -> str: ...

    async def generate(self, context: Any) -> str: ...

    async def synthesize(self, answer: str) -> bytes: ...

    async def play(self, turn_id: UUID, pcm: bytes) -> None: ...

    async def finish(self, turn_id: UUID) -> None: ...


class LegacyWorkflowPorts(Protocol):
    async def start(self, turn_id: UUID) -> None: ...

    async def transcribe(self, wav_bytes: bytes) -> object: ...

    async def guest_identity(self) -> str: ...

    async def generate(self, transcript: Any, identity: str) -> str: ...

    async def synthesize(self, answer: str) -> bytes: ...

    async def play(self, turn_id: UUID, pcm: bytes) -> None: ...

    async def finish(self, turn_id: UUID) -> None: ...


class ProviderRouteDraft(ConsentReceiptAttachable, Protocol):
    def to_route_authorization_request(self) -> object: ...


class ProviderRouteDraftSource(Protocol):
    async def provider_route_draft(self, context: ProviderTurnContext) -> ProviderRouteDraft: ...


class ProviderRouteAuthorizer(Protocol):
    async def authorize(self, request: object) -> object: ...


class ProviderRouteAuthorizationBinder(Protocol):
    async def bind_route_authorization(
        self,
        context: ProviderTurnContext,
        authorization: object,
    ) -> ProviderTurnContext: ...


class ProviderEgressClock(Protocol):
    def now(self) -> datetime: ...


SearchCloseReason = Literal["cancel", "privacy_shield", "restart", "session_end", "stop", "error"]


@dataclass(frozen=True, slots=True)
class BaselineNoWebBranch:
    """Content-free branch marker for the existing reasoning path."""

    decision: WebModeDecision

    def __post_init__(self) -> None:
        if type(self.decision) is not WebModeDecision:
            raise TypeError("exact web-mode decision required")
        if self.decision.web_mode != "no_web" or self.decision.search_authorization is not None:
            raise ValueError("baseline branch must carry a no-web decision only")


@dataclass(frozen=True, slots=True)
class OfflineOnlyBranch:
    """Content-free decision plus an optional local result."""

    decision: WebModeDecision
    local_outcome: object | None = None

    def __post_init__(self) -> None:
        if type(self.decision) is not WebModeDecision:
            raise TypeError("exact web-mode decision required")
        if (
            self.decision.cloud_state != "OFFLINE_ONLY"
            or self.decision.web_mode != "no_web"
            or self.decision.search_authorization is not None
        ):
            raise ValueError("offline branch must carry an offline no-web decision")


@dataclass(frozen=True, slots=True)
class ControlledSearchPlannedBranch:
    """Opaque turn-scoped capability for one controlled search answer."""

    decision: WebModeDecision
    route: SearchRouteAuthorization
    request_intent: object
    authority_context: object | None = None

    def __post_init__(self) -> None:
        if type(self.decision) is not WebModeDecision:
            raise TypeError("exact web-mode decision required")
        if type(self.route) is not SearchRouteAuthorization:
            raise TypeError("exact search route authorization required")
        if (
            self.decision.web_mode != "controlled"
            or self.decision.search_authorization != self.route
        ):
            raise ValueError("controlled search plan must carry its controlled route")


@dataclass(frozen=True, slots=True)
class ControlledSearchAnswerBranch:
    """Content-free controlled-search answer ready for synthesis."""

    decision: WebModeDecision
    answer_text: str
    citation_ids: tuple[str, ...]
    decision_code: Literal["answered_with_citations", "no_accepted_public_sources"]
    accepted_source_count: int
    first_pass_response_commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.decision) is not WebModeDecision:
            raise TypeError("exact web-mode decision required")
        if type(self.answer_text) is not str:
            raise TypeError("controlled search answer text must be exact str")
        if (
            type(self.citation_ids) is not tuple
            or any(
                type(citation_id) is not str or not 16 <= len(citation_id) <= 128
                for citation_id in self.citation_ids
            )
            or len(set(self.citation_ids)) != len(self.citation_ids)
        ):
            raise TypeError("controlled search citation ids must be a unique exact tuple")
        if self.decision_code == "answered_with_citations" and not self.citation_ids:
            raise ValueError("answered controlled search requires citation ids")
        if self.decision_code == "no_accepted_public_sources" and self.citation_ids:
            raise ValueError("limitation controlled search cannot carry citation ids")
        if self.decision_code not in {"answered_with_citations", "no_accepted_public_sources"}:
            raise ValueError("controlled search answer decision code invalid")
        if type(self.accepted_source_count) is not int or not 0 <= self.accepted_source_count <= 8:
            raise ValueError("controlled search accepted source count invalid")
        if type(self.first_pass_response_commitment) is not Commitment:
            raise TypeError("exact first-pass response commitment required")


SearchBranchDecision = BaselineNoWebBranch | OfflineOnlyBranch | ControlledSearchPlannedBranch
SearchBranchResult = BaselineNoWebBranch | OfflineOnlyBranch | ControlledSearchAnswerBranch


class ControlledSearchWorkflowPort(Protocol):
    async def decide(
        self,
        turn_id: UUID,
        context: ProviderTurnContext,
    ) -> SearchBranchDecision: ...

    async def answer(
        self,
        turn_id: UUID,
        plan: ControlledSearchPlannedBranch,
    ) -> ControlledSearchAnswerBranch: ...

    async def close_turn(self, turn_id: UUID, reason: SearchCloseReason) -> None: ...


def _require_search_branch(value: object) -> SearchBranchDecision:
    if type(value) in {BaselineNoWebBranch, OfflineOnlyBranch, ControlledSearchPlannedBranch}:
        return cast(SearchBranchDecision, value)
    raise TypeError("controlled search branch result required")


def _require_search_answer(value: object) -> ControlledSearchAnswerBranch:
    if type(value) is ControlledSearchAnswerBranch:
        return value
    raise TypeError("controlled search answer branch required")


def _require_controlled_search(
    value: ControlledSearchWorkflowPort | None,
) -> ControlledSearchWorkflowPort | None:
    if value is None:
        return None
    if all(callable(getattr(value, name, None)) for name in ("decide", "answer", "close_turn")):
        return value
    raise TypeError("controlled search workflow port required")


@dataclass(frozen=True, slots=True)
class SyntheticNoProviderTransport:
    mode: Literal["synthetic_no_provider_transport"] = "synthetic_no_provider_transport"


@dataclass(frozen=True, slots=True)
class ProviderEgressAuthorizer:
    route_drafts: ProviderRouteDraftSource
    consent_evidence: ConsentEvidenceReader
    route_authorizer: ProviderRouteAuthorizer
    binder: ProviderRouteAuthorizationBinder
    clock: ProviderEgressClock

    async def authorize(self, context: ProviderTurnContext) -> ProviderTurnContext:
        draft = await self.route_drafts.provider_route_draft(context)
        if draft is None:
            raise PermissionError("provider_route_draft_required")
        draft_with_consent = cast(
            ProviderRouteDraft,
            await attach_current_consent_receipts(
                draft,
                self.consent_evidence,
                self.clock.now(),
            ),
        )
        authorization = await self.route_authorizer.authorize(
            draft_with_consent.to_route_authorization_request()
        )
        return await self.binder.bind_route_authorization(context, authorization)


ProviderEgressBoundary = ProviderEgressAuthorizer | SyntheticNoProviderTransport
SYNTHETIC_NO_PROVIDER_TRANSPORT: Final = SyntheticNoProviderTransport()


def _require_provider_egress(value: object) -> ProviderEgressBoundary:
    if type(value) in {ProviderEgressAuthorizer, SyntheticNoProviderTransport}:
        return cast(ProviderEgressBoundary, value)
    raise TypeError("provider egress boundary required")


async def authorize_provider_egress(
    provider_egress: ProviderEgressBoundary,
    context: ProviderTurnContext,
) -> ProviderTurnContext:
    if type(provider_egress) is SyntheticNoProviderTransport:
        return context
    if type(provider_egress) is ProviderEgressAuthorizer:
        return await provider_egress.authorize(context)
    raise TypeError("provider egress boundary required")


def _always_accepts_results(turn_id: UUID) -> bool:
    del turn_id
    return True


async def _await_owned_cleanup(
    operation: Awaitable[None],
) -> tuple[BaseException | None, bool]:
    task = asyncio.ensure_future(operation)
    cancellation_observed = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancellation_observed = True
        except BaseException as error:
            return error, cancellation_observed
    try:
        await asyncio.shield(task)
    except BaseException as error:
        return error, cancellation_observed
    return None, cancellation_observed


class LinearConversationEngine:
    """Private deterministic orchestrator for the simulated Guest slice."""

    def __init__(
        self,
        ports: Any,
        *,
        context_provider: Any | None = None,
        provider_egress: ProviderEgressBoundary | None = None,
        offline_recognizer: OfflineRecognizerPort | None = None,
        offline_actions: OfflineActionRouterPort | None = None,
        controlled_search: ControlledSearchWorkflowPort | None = None,
        allow_legacy_guest_identity: bool = False,
        accepts_results: Callable[[UUID], bool] = _always_accepts_results,
    ) -> None:
        if context_provider is None and allow_legacy_guest_identity is not True:
            raise TypeError("personalized context_provider required")
        if (offline_recognizer is None) != (offline_actions is None):
            raise TypeError("offline router requires recognizer and actions")
        self._ports = ports
        self._context_provider = context_provider
        self._provider_egress = _require_provider_egress(provider_egress)
        self._offline_recognizer = offline_recognizer
        self._offline_actions = offline_actions
        self._controlled_search = _require_controlled_search(controlled_search)
        self._allow_legacy_guest_identity = allow_legacy_guest_identity
        self._accepts_results = accepts_results
        self.ephemeral: EphemeralTurnContext[dict[str, object]] = EphemeralTurnContext()
        self.cleanup_reason_codes: list[str] = []

    @property
    def context_provider(self) -> Any | None:
        return self._context_provider

    def _accepts_turn_results(self, turn_id: UUID) -> bool:
        return self._accepts_results(turn_id)

    async def run(self, turn: TurnRequest) -> TurnOutcome:
        if type(turn) is not TurnRequest:
            raise TypeError("turn must be an exact TurnRequest")
        start_attempted = False
        primary_error: BaseException | None = None
        search_decision_started = False
        search_branch: SearchBranchDecision | None = None
        controlled_answer_presented = False
        citation_ids: tuple[str, ...] = ()
        controlled_search = self._controlled_search
        self.ephemeral.put(turn.turn_id, {"wav": turn.wav_bytes})
        try:
            start_attempted = True
            await self._ports.start(turn.turn_id)
            if not self._accepts_turn_results(turn.turn_id):
                return TurnOutcome(spoken=False)
            offline_route = await route_post_wake(
                turn,
                self._offline_recognizer,
                self._offline_actions,
            )
            if type(offline_route) is OfflineCompleted:
                self.ephemeral.get(turn.turn_id).pop("wav", None)
                return TurnOutcome(
                    spoken=False,
                    route="offline",
                    local_outcome=offline_route.local_outcome,
                )
            transcript = await self._ports.transcribe(turn.wav_bytes)
            if not self._accepts_turn_results(turn.turn_id):
                return TurnOutcome(spoken=False)
            self.ephemeral.put(turn.turn_id, {"transcript": transcript})
            if self._context_provider is None:
                if self._allow_legacy_guest_identity is not True:
                    raise RuntimeError("personalized context_provider required")
                identity = await self._ports.guest_identity()
                if not self._accepts_turn_results(turn.turn_id):
                    return TurnOutcome(spoken=False)
                answer = await self._ports.generate(transcript, identity)
            else:
                context = await self._context_provider.prepare(turn.turn_id, transcript)
                if not self._accepts_turn_results(turn.turn_id):
                    return TurnOutcome(spoken=False)
                if controlled_search is not None:
                    search_decision_started = True
                    search_branch = _require_search_branch(
                        await controlled_search.decide(turn.turn_id, context)
                    )
                    if not self._accepts_turn_results(turn.turn_id):
                        return TurnOutcome(spoken=False)
                    if type(search_branch) is OfflineOnlyBranch:
                        return TurnOutcome(
                            spoken=False,
                            route="offline",
                            local_outcome=search_branch.local_outcome,
                        )
                if type(search_branch) is ControlledSearchPlannedBranch:
                    assert controlled_search is not None
                    search_answer = _require_search_answer(
                        await controlled_search.answer(turn.turn_id, search_branch)
                    )
                    answer = search_answer.answer_text
                    citation_ids = search_answer.citation_ids
                else:
                    context = await authorize_provider_egress(self._provider_egress, context)
                    if not self._accepts_turn_results(turn.turn_id):
                        return TurnOutcome(spoken=False)
                    answer = await self._ports.generate(context)
            if not self._accepts_turn_results(turn.turn_id):
                return TurnOutcome(spoken=False)
            self.ephemeral.put(turn.turn_id, {"answer": answer})
            pcm = await self._ports.synthesize(answer)
            if not self._accepts_turn_results(turn.turn_id):
                return TurnOutcome(spoken=False)
            await self._ports.play(turn.turn_id, pcm)
            controlled_answer_presented = type(search_branch) is ControlledSearchPlannedBranch
            return TurnOutcome(spoken=True, citation_ids=citation_ids)
        except BaseException as error:
            primary_error = error
            raise
        finally:
            cleanup_error: BaseException | None = None
            try:
                _release_context_preparation(self._context_provider, turn.turn_id)
            except BaseException as error:
                cleanup_error = error
            decision_failed_before_branch = (
                primary_error is not None and search_decision_started and search_branch is None
            )
            should_close_search = controlled_search is not None and (
                decision_failed_before_branch
                or (
                    type(search_branch) is ControlledSearchPlannedBranch
                    and not controlled_answer_presented
                )
            )
            if should_close_search:
                assert controlled_search is not None
                reason: SearchCloseReason = (
                    "cancel"
                    if isinstance(primary_error, asyncio.CancelledError)
                    or not self._accepts_turn_results(turn.turn_id)
                    else "error"
                )
                close_error, cancellation_observed = await _await_owned_cleanup(
                    controlled_search.close_turn(turn.turn_id, reason)
                )
                if close_error is not None:
                    if cleanup_error is None:
                        cleanup_error = close_error
                    else:
                        cleanup_error.add_note("additional controlled search close failure")
                elif cancellation_observed and primary_error is None and cleanup_error is None:
                    cleanup_error = asyncio.CancelledError()
            try:
                self.ephemeral.clear(turn.turn_id)
            except BaseException as error:
                if cleanup_error is None:
                    cleanup_error = error
            if start_attempted:
                try:
                    await self._ports.finish(turn.turn_id)
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
            if cleanup_error is not None:
                self.cleanup_reason_codes.append("turn_cleanup_failed")
                if primary_error is None:
                    raise cleanup_error
