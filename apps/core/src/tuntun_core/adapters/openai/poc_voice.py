"""Turn-scoped OpenAI transport ownership for the supervised voice POC."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from inspect import isawaitable
from types import MappingProxyType
from typing import Any, cast
from uuid import UUID, uuid4

from tuntun_contracts.poc.framing import (
    MAX_DIRECTION_BYTES,
    PttInputMode,
    PttSessionOutcome,
)
from tuntun_core.adapters.openai.sol import OpenAISol
from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
from tuntun_core.adapters.openai.tts import OPENAI_TTS_SOURCE_FORMAT, OpenAITTS
from tuntun_core.adapters.poc.fake_voice import ScriptedPttInput, SimulatedEdgeBridge
from tuntun_core.adapters.poc.pcm16_converter import Pcm16Converter
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLivePttSafetyBridge,
    ReachyLiveVoiceTurn,
    ReachyLiveVoiceTurnFactory,
    _add_cleanup_note,
    _close_live_voice_execution,
)
from tuntun_core.services.poc.deadlines import _capture_asyncio_future
from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
from tuntun_core.services.poc.ports import CorePttEvent, MonotonicClock
from tuntun_core.services.poc.production_live_attempts import (
    LiveVoicePolicySnapshot,
    ProductionLiveVoiceAttemptFactory,
)
from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    OperationAttachments,
    PrivacyOperationTracker,
)
from tuntun_core.services.providers.attempts import AttemptRunner
from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
from tuntun_core.services.providers.output_pipeline import (
    BoundedSentenceSegmenter,
    OutputContext,
    OutputPipeline,
)
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.resilience import ProductionResilienceRuntime, ProviderCircuitKey

_LIVE_TURN_FAILED = "live_cloud_turn_failed"
_LIVE_OPEN_FAILED = "live_cloud_open_failed"
_STT_CIRCUIT_KEY = ProviderCircuitKey(provider="openai", purpose="cloud_stt")
_REASONING_CIRCUIT_KEY = ProviderCircuitKey(provider="openai", purpose="cloud_reasoning")
_TTS_CIRCUIT_KEY = ProviderCircuitKey(provider="openai", purpose="cloud_tts")


class LiveCloudSimulatedTurnError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("live-cloud-simulated-turn-rejected")

    def __repr__(self) -> str:
        return "LiveCloudSimulatedTurnError()"


class _LoopMonotonicClock:
    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()

    def now(self) -> float:
        return self._loop.time()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class OpenAITurnTransport:
    """Close exactly the OpenAI client owned by one voice turn."""

    __slots__ = (
        "_close",
        "_close_future",
        "_closed",
        "_lock",
        "_operation_attachments",
        "_turn_id",
    )

    def __init__(
        self,
        client: Any,
        *,
        turn_id: UUID,
        operation_attachments: OperationAttachments | None = None,
    ) -> None:
        close = getattr(client, "close", None)
        if not callable(close):
            raise TypeError("openai_turn_client_close_required")
        if type(turn_id) is not UUID or turn_id.int == 0:
            raise ValueError("openai_turn_id_invalid")
        self._close = cast(Callable[[], object], close)
        self._turn_id = turn_id
        self._lock = asyncio.Lock()
        self._closed = False
        self._operation_attachments = operation_attachments
        self._close_future: asyncio.Future[object] | None = None

    async def close_active_transport(self, *, turn_id: UUID) -> None:
        if type(turn_id) is not UUID or turn_id != self._turn_id:
            raise PermissionError("openai_turn_transport_mismatch")
        await self._close_once()

    async def aclose(self) -> None:
        await self._close_once()

    async def _close_once(self) -> None:
        async with self._lock:
            if self._closed:
                return
            candidate = self._close_future if self._close_future is not None else self._close()
            if not isawaitable(candidate):
                raise TypeError("openai_turn_client_close_invalid")
            if self._operation_attachments is not None and isinstance(candidate, asyncio.Future):
                # Keep the borrowed original across observer cancellation and
                # retries; wrapper completion cannot prove client closure.
                if self._close_future is None:
                    self._close_future = candidate
                    try:
                        self._operation_attachments.retain(candidate)
                    except BaseException:
                        self._operation_attachments.coverage_failed(
                            code=CoverageFaultCode.ATTACHMENT_FAILED
                        )
                outcome = await _capture_asyncio_future(candidate)
                if outcome.error is not None:
                    raise outcome.error
                result = outcome.value
            else:
                result = await candidate
            if result is not None:
                raise RuntimeError("openai_turn_client_close_invalid")
            self._closed = True

    def __repr__(self) -> str:
        return "OpenAITurnTransport()"


class _OpenAITurnFinalizer:
    __slots__ = ("_done", "_execution", "_lock", "_sessions", "_transport", "_turn_id")

    def __init__(
        self,
        *,
        transport: OpenAITurnTransport,
        sessions: Any,
        turn_id: UUID,
        execution: PttExecutionPhase | None = None,
    ) -> None:
        self._transport = transport
        self._execution = execution
        self._sessions = sessions
        self._turn_id = turn_id
        self._lock = asyncio.Lock()
        self._done = False

    async def finalize(self, outcome: PttSessionOutcome | None) -> None:
        if outcome is not None and type(outcome) is not PttSessionOutcome:
            raise ValueError("openai_turn_outcome_invalid")
        async with self._lock:
            if self._done:
                return
            primary: BaseException | None = None
            if self._execution is None:
                try:
                    await self._transport.aclose()
                except BaseException as error:
                    primary = error
                successful = outcome is PttSessionOutcome.COMPLETED and primary is None
            else:
                report = self._execution.require_closed()
                primary = report.cancellation if report.cancellation is not None else report.error
                successful = (
                    outcome is PttSessionOutcome.COMPLETED
                    and report.complete
                    and not report.seal_requested
                    and primary is None
                )
            try:
                if successful:
                    finished = await self._sessions.finish(self._turn_id)
                    if finished is not True:
                        raise RuntimeError("openai_turn_finish_incomplete")
                else:
                    cancelled = await self._sessions.cancel(
                        self._turn_id,
                        _LIVE_TURN_FAILED,
                    )
                    if cancelled is not None:
                        raise RuntimeError("openai_turn_cancel_invalid")
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _add_cleanup_note(primary, "additional live session finalization failure")
            if primary is not None:
                raise primary from None
            self._done = True


class OpenAILiveVoiceTurnFactory:
    """Compose one real, governed OpenAI voice pipeline after session admission."""

    def __init__(
        self,
        *,
        household_id: UUID,
        subject_id: UUID | None,
        context_session_id: UUID,
        sessions: Any,
        client_factory: Callable[[], object],
        gateway: Any,
        authority: Any,
        budget: Any,
        turn_attempts: Any,
        wall_clock: Any,
        consent: Any,
        contexts: Any,
        redactor: Redactor,
        redaction_receipts: Any,
        privacy_receipts: Any,
        response_receipts: Any,
        proposal_handler: Any,
        templates: ProductionReasoningTemplateFactory,
        stt_activation_gate: Any,
        tts_activation_gate: Any,
        commitment_root: bytes,
        commitment_key_id: str,
        policy: LiveVoicePolicySnapshot,
        resilience: ProductionResilienceRuntime,
        ptt_safety_authority: ReachyLivePttSafetyAuthority | None = None,
        operations: PrivacyOperationTracker | None = None,
    ) -> None:
        if type(household_id) is not UUID or household_id.int == 0:
            raise ValueError("openai_live_household_invalid")
        if subject_id is not None and (type(subject_id) is not UUID or subject_id.int == 0):
            raise ValueError("openai_live_subject_invalid")
        if type(context_session_id) is not UUID or context_session_id.int == 0:
            raise ValueError("openai_live_session_invalid")
        for dependency, names, message in (
            (sessions, ("open", "finish", "cancel"), "openai_live_sessions_required"),
            (gateway, ("send", "open_stream"), "openai_live_gateway_required"),
            (authority, ("authorize",), "openai_live_authority_required"),
            (budget, ("reserve",), "openai_live_budget_required"),
            (
                turn_attempts,
                ("track_reservation", "complete_reservation"),
                "openai_live_turn_attempts_required",
            ),
            (wall_clock, ("now",), "openai_live_wall_clock_required"),
            (consent, ("require",), "openai_live_consent_required"),
            (contexts, ("prepare",), "openai_live_contexts_required"),
            (
                redaction_receipts,
                ("record",),
                "openai_live_redaction_receipts_required",
            ),
            (
                privacy_receipts,
                ("record_once",),
                "openai_live_privacy_receipts_required",
            ),
            (
                response_receipts,
                ("record", "require_exact"),
                "openai_live_response_receipts_required",
            ),
            (proposal_handler, ("stage",), "openai_live_proposal_handler_required"),
            (
                stt_activation_gate,
                ("require_cloud_transcription",),
                "openai_live_stt_activation_required",
            ),
            (
                tts_activation_gate,
                ("require_family_voice",),
                "openai_live_tts_activation_required",
            ),
        ):
            if any(not callable(getattr(dependency, name, None)) for name in names):
                raise TypeError(message)
        if not callable(client_factory):
            raise TypeError("openai_live_client_factory_required")
        if type(redactor) is not Redactor:
            raise TypeError("openai_live_redactor_required")
        if type(templates) is not ProductionReasoningTemplateFactory:
            raise TypeError("openai_live_templates_required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("openai_live_commitment_root_invalid")
        if (
            type(commitment_key_id) is not str
            or not 1 <= len(commitment_key_id.encode("utf-8")) <= 128
        ):
            raise ValueError("openai_live_commitment_key_invalid")
        if type(policy) is not LiveVoicePolicySnapshot:
            raise TypeError("openai_live_policy_required")
        if type(resilience) is not ProductionResilienceRuntime:
            raise TypeError("openai_live_resilience_required")
        if operations is not None and type(operations) is not PrivacyOperationTracker:
            raise TypeError("openai_live_operations_required")
        if (
            ptt_safety_authority is not None
            and type(ptt_safety_authority) is not ReachyLivePttSafetyAuthority
        ):
            raise TypeError("openai_live_ptt_safety_required")
        self._household_id = household_id
        self._subject_id = subject_id
        self._context_session_id = context_session_id
        self._sessions = sessions
        self._client_factory = client_factory
        self._gateway = gateway
        self._authority = authority
        self._budget = budget
        self._turn_attempts = turn_attempts
        self._operations = operations
        self._wall_clock = wall_clock
        self._consent = consent
        self._contexts = contexts
        self._redactor = redactor
        self._redaction_receipts = redaction_receipts
        self._privacy_receipts = privacy_receipts
        self._response_receipts = response_receipts
        self._proposal_handler = proposal_handler
        self._templates = templates
        self._stt_activation_gate = stt_activation_gate
        self._tts_activation_gate = tts_activation_gate
        self._root = commitment_root
        self._key_id = commitment_key_id
        self._policy = policy
        self._stt_circuit_breaker = resilience.provider_circuit_breakers[_STT_CIRCUIT_KEY]
        self._attempt_circuit_breakers = MappingProxyType(
            {
                _REASONING_CIRCUIT_KEY: resilience.provider_circuit_breakers[
                    _REASONING_CIRCUIT_KEY
                ],
                _TTS_CIRCUIT_KEY: resilience.provider_circuit_breakers[_TTS_CIRCUIT_KEY],
            }
        )
        self._ptt_safety_authority = ptt_safety_authority

    def bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> AbstractAsyncContextManager[None]:
        if self._ptt_safety_authority is None:
            raise PermissionError("openai_live_ptt_safety_unavailable")
        return self._ptt_safety_authority.bind(turn_id=turn_id, bridge=bridge)

    async def open(
        self,
        *,
        turn_id: UUID,
        clock: MonotonicClock,
    ) -> ReachyLiveVoiceTurn:
        if type(turn_id) is not UUID or turn_id.int == 0:
            raise ValueError("openai_live_turn_invalid")
        if not isinstance(clock, MonotonicClock):
            raise TypeError("openai_live_monotonic_clock_required")
        admission = await self._sessions.open(
            self._household_id,
            turn_id,
            context_session_id=self._context_session_id,
        )
        if (
            getattr(admission, "household_id", None) != self._household_id
            or getattr(admission, "turn_id", None) != turn_id
            or getattr(admission, "context_session_id", None) != self._context_session_id
        ):
            await self._cancel_open(turn_id)
            raise PermissionError("openai_live_session_binding_invalid")
        transport: OpenAITurnTransport | None = None
        execution: PttExecutionPhase | None = None
        try:
            if self._operations is not None:
                binding = self._operations.require_active_turn(
                    household_id=self._household_id, turn_id=turn_id
                )
                execution = PttExecutionPhase(
                    tracker=self._operations,
                    binding=binding,
                    register_cleanup=lambda request: self._sessions.register_ptt_cleanup(
                        binding, request
                    ),
                )
            client = self._client_factory()
            try:
                transport = OpenAITurnTransport(
                    client,
                    turn_id=turn_id,
                    operation_attachments=execution.attachments if execution is not None else None,
                )
            except BaseException:
                if execution is not None:
                    execution.attachments.coverage_failed(
                        code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
                    )
                raise
            if execution is not None:
                execution.install_transport(transport.aclose)
            context = OutputContext(
                household_id=self._household_id,
                subject_id=self._subject_id,
                session_id=self._context_session_id,
                turn_id=turn_id,
            )
            attempt_runner = AttemptRunner(
                self._authority,
                self._budget,
                self._turn_attempts,
                self._wall_clock,
                provider_circuit_breakers=self._attempt_circuit_breakers,
                operations=self._operations,
            )
            attempts = ProductionLiveVoiceAttemptFactory(
                context=context,
                consent=self._consent,
                contexts=self._contexts,
                redactor=self._redactor,
                redaction_receipts=self._redaction_receipts,
                privacy_receipts=self._privacy_receipts,
                templates=self._templates,
                clock=self._wall_clock,
                commitment_root=self._root,
                commitment_key_id=self._key_id,
                policy=self._policy,
            )
            tts_segments = ProductionTtsSegmentFactory(
                context=context,
                redactor=self._redactor,
                redaction_receipts=self._redaction_receipts,
                privacy_receipts=self._privacy_receipts,
                clock=self._wall_clock,
                commitment_root=self._root,
                commitment_key_id=self._key_id,
                policy=self._policy,
            )
            stt = OpenAITranscriber(
                client,
                self._gateway,
                self._root,
                self._wall_clock,
                self._stt_activation_gate,
                provider_circuit_breaker=self._stt_circuit_breaker,
            )
            llm = OpenAISol(client, self._gateway, self._root, self._wall_clock)
            tts = OpenAITTS(
                client,
                self._gateway,
                self._root,
                self._wall_clock,
                source_format=OPENAI_TTS_SOURCE_FORMAT,
                activation_gate=self._tts_activation_gate,
            )
            output = OutputPipeline(
                tts_segments,
                self._consent,
                attempt_runner,
                BoundedSentenceSegmenter(),
                tts_segments,
                tts,
                self._response_receipts,
                self._wall_clock,
                proposal_handler=self._proposal_handler,
            )
            pipeline = LiveCloudVoiceTurnPipeline(
                stt=stt,
                llm=llm,
                attempt_factory=attempts,
                attempt_runner=attempt_runner,
                output_pipeline=output,
                output_context=context,
                converter=Pcm16Converter(),
                tts_source_format=OPENAI_TTS_SOURCE_FORMAT,
                clock=clock,
                operation_attachments=execution.attachments if execution is not None else None,
            )
            finalizer = _OpenAITurnFinalizer(
                transport=transport,
                sessions=self._sessions,
                turn_id=turn_id,
                execution=execution,
            )
            if execution is not None:
                execution.ready()
            return ReachyLiveVoiceTurn(
                pipeline=pipeline,
                provider_cancellation=transport,
                finalizer=finalizer.finalize,
                execution=execution,
            )
        except BaseException as error:
            if execution is not None:
                try:
                    report = await execution.close_execution()
                    if report.error is not None or report.cancellation is not None:
                        _add_cleanup_note(error, "additional live client cleanup failure")
                except BaseException:
                    _add_cleanup_note(error, "additional live client cleanup failure")
            elif transport is not None:
                try:
                    await transport.aclose()
                except BaseException:
                    _add_cleanup_note(error, "additional live client cleanup failure")
            try:
                await self._cancel_open(turn_id)
            except BaseException:
                _add_cleanup_note(error, "additional live session cleanup failure")
            raise

    async def _cancel_open(self, turn_id: UUID) -> None:
        result = await self._sessions.cancel(turn_id, _LIVE_OPEN_FAILED)
        if result is not None:
            raise RuntimeError("openai_live_open_cancel_invalid")


async def run_live_cloud_simulated_turn(
    factory: ReachyLiveVoiceTurnFactory,
    *,
    capture_pcm: bytes,
    input_events: Sequence[CorePttEvent] = (CorePttEvent.START, CorePttEvent.SUBMIT),
    edge_command: Sequence[str] | None = None,
) -> PttSessionOutcome:
    """Run real providers over the synthetic-only local edge transport."""

    if not isinstance(factory, ReachyLiveVoiceTurnFactory):
        raise TypeError("openai_live_turn_factory_required")
    if (
        type(capture_pcm) is not bytes
        or not 2 <= len(capture_pcm) <= MAX_DIRECTION_BYTES
        or len(capture_pcm) % 2
    ):
        raise ValueError("live_simulated_capture_invalid")
    if (
        type(input_events) not in (tuple, list)
        or not input_events
        or any(type(event) is not CorePttEvent for event in input_events)
    ):
        raise ValueError("live_simulated_input_invalid")
    turn_id = uuid4()
    clock = _LoopMonotonicClock()
    lease: ReachyLiveVoiceTurn | None = None
    bridge: SimulatedEdgeBridge | None = None
    outcome: PttSessionOutcome | None = None
    failure: BaseException | None = None
    try:
        candidate = await factory.open(turn_id=turn_id, clock=clock)
        if type(candidate) is not ReachyLiveVoiceTurn:
            raise LiveCloudSimulatedTurnError
        lease = candidate
        if lease.execution is not None:
            lease.execution.begin_execution()
        if lease.pipeline.clock is not clock:
            raise LiveCloudSimulatedTurnError
        bridge = await SimulatedEdgeBridge.spawn(
            turn_id=turn_id,
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            capture_pcm=capture_pcm,
            edge_command=edge_command,
        )
        supervisor = CorePttSessionSupervisor(
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            input_port=ScriptedPttInput(input_events),
            bridge=bridge,
            pipeline=lease.pipeline,
            provider_cancellation=lease.provider_cancellation,
            clock=clock,
            execution=lease.execution,
        )
        outcome = await supervisor.run(turn_id)
    except asyncio.CancelledError as error:
        failure = error
    except LiveCloudSimulatedTurnError as error:
        failure = error
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        failure = LiveCloudSimulatedTurnError()
    except BaseException as error:
        failure = error
    finally:
        outcome, failure = await _close_live_voice_execution(lease, outcome, failure)
        if lease is not None:
            try:
                await lease.finalize(outcome if failure is None else None)
            except asyncio.CancelledError as error:
                if failure is None:
                    failure = error
                else:
                    _add_cleanup_note(
                        failure, "additional live simulated finalization cancellation"
                    )
            except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                if failure is None:
                    failure = LiveCloudSimulatedTurnError()
                else:
                    _add_cleanup_note(failure, "additional live simulated finalization failure")
            except BaseException as error:
                if failure is None:
                    failure = error
                else:
                    _add_cleanup_note(failure, "additional live simulated finalization failure")
        if bridge is not None:
            try:
                await bridge.close()
            except asyncio.CancelledError as error:
                if failure is None:
                    failure = error
                else:
                    _add_cleanup_note(failure, "additional live simulated bridge cancellation")
            except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                if failure is None:
                    failure = LiveCloudSimulatedTurnError()
                else:
                    _add_cleanup_note(failure, "additional live simulated bridge failure")
            except BaseException as error:
                if failure is None:
                    failure = error
                else:
                    _add_cleanup_note(failure, "additional live simulated bridge failure")
    if failure is not None:
        raise failure from None
    if type(outcome) is not PttSessionOutcome:
        raise LiveCloudSimulatedTurnError
    return outcome


__all__ = [
    "LiveCloudSimulatedTurnError",
    "OpenAILiveVoiceTurnFactory",
    "OpenAITurnTransport",
    "run_live_cloud_simulated_turn",
]
