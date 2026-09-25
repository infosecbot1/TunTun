from __future__ import annotations

import asyncio
import math
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol, TypeVar
from uuid import UUID

from tuntun_contracts.budget import BudgetReconciliationRequest, TransportProof
from tuntun_contracts.ports import BudgetPort, ClockPort, ReachyPort
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
    TurnBinding,
    TurnDrain,
    _require_exact_closed_observation,
)
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit

_TaskResultT = TypeVar("_TaskResultT")
_MAX_TRACKED_ATTEMPTS = 8
_CONSENT_RESPONSE_REQUIRED = "active_consent_challenge_response_required"
_PTT_CLEANUP_KEY = object()
_CANCELLATION_REASONS = frozenset(
    {
        "cancel",
        "disconnect",
        "physical_stop",
        "privacy",
        "privacy_shield",
        "shutdown",
        "stop",
        "timeout",
        "watchdog",
        "workflow_cancelled",
        "workflow_cancelled_during_finish",
        "workflow_observed_external_cancel",
        "workflow_timeout",
    }
)


class CoordinatorState(StrEnum):
    IDLE = "idle"
    ACTIVE = "active"
    CANCELLING = "cancelling"
    SAFETY_BLOCKED = "safety_blocked"


@dataclass(frozen=True, slots=True)
class SafetyBlockedRecord:
    turn_id: UUID
    reason: str
    attempts: int
    failure_codes: tuple[str, ...]
    observed_at: datetime | None


class SafetyBlockedError(RuntimeError):
    """The active turn cannot be released without a verified safety recovery."""


class PttCleanupRegistration:
    """Identity-bound synchronous request; disposal never ends an operation body."""

    def __init__(
        self,
        key: object,
        coordinator: TurnCoordinator,
        binding: TurnBinding,
        turn_id: UUID,
        request: Callable[[float], None],
    ) -> None:
        if key is not _PTT_CLEANUP_KEY:
            raise TypeError("ptt_cleanup_private_registration")
        self._coordinator = coordinator
        self._binding = binding
        self._turn_id = turn_id
        self._request: Callable[[float], None] | None = request
        self._loop = asyncio.get_running_loop()
        self._sealed = False
        self._delivered = False
        self._disposed = False

    @property
    def binding(self) -> TurnBinding:
        return self._binding

    @property
    def turn_id(self) -> UUID:
        return self._turn_id

    def _affinity(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("ptt_cleanup_affinity")

    def dispose(self) -> bool:
        self._affinity()
        if self._coordinator._ptt_cleanup is self:
            self._coordinator._ptt_cleanup = None
        self._disposed = True
        self._request = None
        return self._sealed

    def _deliver(self, *, triggered_at: float) -> None:
        self._affinity()
        if self._disposed or self._delivered:
            return
        if not self._sealed or self._coordinator._ptt_cleanup is not self:
            raise RuntimeError("ptt_cleanup_binding")
        self._delivered = True
        request, self._request = self._request, None
        if request is None or request(triggered_at) is not None:
            raise RuntimeError("ptt_cleanup_request_invalid")


@dataclass(frozen=True, slots=True)
class OfflineCompleted:
    turn_id: UUID
    local_outcome: object


@dataclass(frozen=True, slots=True)
class CloudCandidate:
    turn_id: UUID
    wav_bytes: bytes


class PostWakeTurn(Protocol):
    @property
    def turn_id(self) -> UUID: ...

    @property
    def wav_bytes(self) -> bytes: ...

    @property
    def action_context(self) -> object | None: ...

    @property
    def consent_challenge(self) -> ConsentChallenge | None: ...


class OfflineRecognizerPort(Protocol):
    async def recognize(
        self,
        turn_id: UUID,
        audio: AsyncIterator[bytes],
        consent_challenge: ConsentChallenge | None = None,
    ) -> OfflineMatch: ...


class OfflineActionRouterPort(Protocol):
    async def execute(self, match: OfflineMatch, context: object) -> object: ...


async def _single_audio_chunk(payload: bytes) -> AsyncIterator[bytes]:
    yield payload


async def route_post_wake(
    turn: PostWakeTurn,
    offline_recognizer: OfflineRecognizerPort | None,
    offline_actions: OfflineActionRouterPort | None,
) -> OfflineCompleted | CloudCandidate:
    """Run exact offline commands before any cloud speech or provider authorization."""

    if type(turn.turn_id) is not UUID or type(turn.wav_bytes) is not bytes:
        raise TypeError("post-wake turn must carry exact turn id and bytes")
    challenge = turn.consent_challenge
    if challenge is not None and type(challenge) is not ConsentChallenge:
        raise TypeError("consent_challenge must be an exact ConsentChallenge")
    if offline_recognizer is None and offline_actions is None:
        if challenge is not None:
            raise PermissionError(_CONSENT_RESPONSE_REQUIRED)
        return CloudCandidate(turn_id=turn.turn_id, wav_bytes=turn.wav_bytes)
    if offline_recognizer is None or offline_actions is None:
        raise TypeError("offline router requires recognizer and actions")
    match = await offline_recognizer.recognize(
        turn.turn_id,
        _single_audio_chunk(turn.wav_bytes),
        challenge,
    )
    if type(match) is not OfflineMatch:
        raise TypeError("offline recognizer returned invalid match")
    if match.intent == "no_match":
        if challenge is not None:
            raise PermissionError(_CONSENT_RESPONSE_REQUIRED)
        return CloudCandidate(turn_id=turn.turn_id, wav_bytes=turn.wav_bytes)
    if challenge is not None and not _matches_active_consent_challenge(match, challenge):
        raise PermissionError(_CONSENT_RESPONSE_REQUIRED)
    if turn.action_context is None:
        raise RuntimeError("offline_action_context_required")
    outcome = await offline_actions.execute(match, turn.action_context)
    return OfflineCompleted(turn_id=turn.turn_id, local_outcome=outcome)


def _matches_active_consent_challenge(match: OfflineMatch, challenge: ConsentChallenge) -> bool:
    return match.challenge_id == challenge.challenge_id and match.intent in {
        f"{challenge.purpose}_consent_yes",
        f"{challenge.purpose}_consent_no",
    }


class OwnerRecoveryPort(Protocol):
    async def require_fresh_local_owner(
        self,
        proof: object,
        *,
        action: str,
        turn_id: UUID,
    ) -> None: ...


class CancellationHealthRecorder:
    """Bounded, content-free cancellation diagnostics for readiness and tests."""

    def __init__(self, *, capacity: int = 32) -> None:
        if type(capacity) is not int or not 1 <= capacity <= 256:
            raise ValueError("invalid cancellation health capacity")
        self._blocked: deque[SafetyBlockedRecord] = deque(maxlen=capacity)
        self._barrier_errors: deque[str] = deque(maxlen=capacity)
        self._task_factory_failures: deque[str] = deque(maxlen=capacity)

    def record_safety_blocked(self, record: SafetyBlockedRecord) -> None:
        if type(record) is not SafetyBlockedRecord:
            raise TypeError("record must be an exact SafetyBlockedRecord")
        self._blocked.append(record)

    def record_barrier_exception(self, error: BaseException) -> None:
        self._barrier_errors.append(type(error).__name__)

    def record_task_factory_failure(self, name: str, error: BaseException) -> None:
        del error
        self._task_factory_failures.append(name)

    @property
    def safety_blocks(self) -> tuple[SafetyBlockedRecord, ...]:
        return tuple(self._blocked)

    @property
    def detached_barrier_errors(self) -> tuple[str, ...]:
        return tuple(self._barrier_errors)

    @property
    def task_factory_failure_points(self) -> tuple[str, ...]:
        return tuple(self._task_factory_failures)


class TurnCoordinator:
    """Own exactly one household turn through its complete safety barrier."""

    def __init__(
        self,
        budget: BudgetPort,
        reachy: ReachyPort,
        clock: ClockPort,
        *,
        privacy_authority: PrivacyAuthorityStore | None = None,
        operations: PrivacyOperationTracker | None = None,
        health: CancellationHealthRecorder | None = None,
        owner_recovery: OwnerRecoveryPort | None = None,
        safety_retry_limit: int = 3,
        safety_attempt_timeout: float = 0.250,
        tracked_join_timeout: float = 1.0,
        reconciliation_timeout: float = 2.0,
    ) -> None:
        if type(safety_retry_limit) is not int or not 1 <= safety_retry_limit <= 3:
            raise ValueError("invalid safety retry boundary")
        if not _valid_timeout(safety_attempt_timeout, maximum=0.500):
            raise ValueError("invalid safety attempt timeout")
        if not _valid_timeout(tracked_join_timeout, maximum=5.0):
            raise ValueError("invalid tracked join timeout")
        if not _valid_timeout(reconciliation_timeout, maximum=10.0):
            raise ValueError("invalid reconciliation timeout")
        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
            raise TypeError("privacy_authority must be an exact PrivacyAuthorityStore")
        if operations is not None and (
            type(operations) is not PrivacyOperationTracker
            or operations.authority is not privacy_authority
        ):
            raise TypeError("operation_privacy_authority_mismatch")
        self._budget = budget
        self._reachy = reachy
        self._clock = clock
        self._privacy_authority = privacy_authority
        self._operations = operations
        self._operation_binding: TurnBinding | None = None
        self._operation_drain: TurnDrain | None = None
        self._ptt_cleanup: PttCleanupRegistration | None = None
        self._sealed_ptt_cleanup: PttCleanupRegistration | None = None
        self._health = health or CancellationHealthRecorder()
        self._owner_recovery = owner_recovery
        self._safety_retry_limit = safety_retry_limit
        self._safety_attempt_timeout = float(safety_attempt_timeout)
        self._tracked_join_timeout = float(tracked_join_timeout)
        self._reconciliation_timeout = float(reconciliation_timeout)

        self._active: UUID | None = None
        self._state = CoordinatorState.IDLE
        self._tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
        self._attempts: dict[UUID, set[tuple[UUID, UUID]]] = defaultdict(set)
        self._reconciliation_proofs: dict[UUID, tuple[TransportProof, ...]] = {}
        self._reconciliation_tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
        self._safety_blocked_record: SafetyBlockedRecord | None = None
        self._process_restart_required = False
        self._background: set[asyncio.Task[Any]] = set()
        self._lock = asyncio.Lock()
        self._cancelling: dict[UUID, asyncio.Task[None]] = {}
        self.cancel_started = asyncio.Event()

    @property
    def state(self) -> CoordinatorState:
        return self._state

    @property
    def safety_blocked_record(self) -> SafetyBlockedRecord | None:
        return self._safety_blocked_record

    @property
    def health(self) -> CancellationHealthRecorder:
        return self._health

    @property
    def privacy_authority(self) -> PrivacyAuthorityStore | None:
        return self._privacy_authority

    @property
    def operations(self) -> PrivacyOperationTracker | None:
        return self._operations

    def require_closed_cleanup_idle(self, observed: PrivacyAuthorityObservation) -> None:
        authority = self._privacy_authority
        if type(authority) is not PrivacyAuthorityStore:
            raise RuntimeError("privacy_transport_cleanup_pending")
        _require_exact_closed_observation(authority, observed)
        live = any(not asyncio.Future.done(task) for task in self._background)
        live |= any(
            not asyncio.Future.done(task) for tasks in self._tasks.values() for task in tasks
        )
        live |= any(not asyncio.Future.done(task) for task in self._cancelling.values())
        live |= any(
            not asyncio.Future.done(task)
            for tasks in self._reconciliation_tasks.values()
            for task in tasks
        )
        pending = (
            live
            or self._active is not None
            or self._state is not CoordinatorState.IDLE
            or self._process_restart_required
        )
        _require_exact_closed_observation(authority, observed)
        if pending:
            raise RuntimeError("privacy_transport_cleanup_pending")

    def require_operation_join_allowed(self, turn_id: UUID) -> None:
        """Check the original requester before any owned-task indirection."""

        _require_uuid(turn_id, name="turn_id")
        if turn_id == self._active and self._operations is not None:
            binding = self._operation_binding
            if binding is None:
                raise RuntimeError("operation_turn_binding_missing")
            self._operations.require_not_joining(binding, asyncio.current_task())

    @property
    def requires_process_restart(self) -> bool:
        return self._process_restart_required

    async def start(
        self,
        turn_id: UUID,
        *,
        household_id: UUID | None = None,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        _require_uuid(turn_id, name="turn_id")
        async with self._lock:
            if self._state is CoordinatorState.SAFETY_BLOCKED:
                raise RuntimeError("household safety blocked; owner recovery required")
            if self._state is not CoordinatorState.IDLE or self._active is not None:
                raise RuntimeError("household conversation busy")
            if self._privacy_authority is None:
                if privacy_permit is not None:
                    raise PermissionError("route_invalidated:privacy")
            else:
                if (
                    type(privacy_permit) is not RoutePrivacyPermit
                    or privacy_permit.authority is not self._privacy_authority
                ):
                    raise PermissionError("route_invalidated:privacy")
                privacy_permit.require_current()
            if self._operations is not None:
                _require_uuid(household_id, name="household_id")
                assert household_id is not None
                self._operation_binding = self._operations.admit_turn(
                    household_id=household_id,
                    turn_id=turn_id,
                    permit=privacy_permit,
                )
            self._active = turn_id
            self._state = CoordinatorState.ACTIVE
            self.cancel_started.clear()

    def track_task(self, turn_id: UUID, task: asyncio.Task[Any]) -> None:
        _require_uuid(turn_id, name="turn_id")
        if not isinstance(task, asyncio.Task):
            raise TypeError("task must be an asyncio.Task")
        self._require_registration_open(turn_id)
        self._tasks[turn_id].add(task)

    def untrack_task(self, turn_id: UUID, task: asyncio.Task[Any]) -> None:
        _require_uuid(turn_id, name="turn_id")
        if not isinstance(task, asyncio.Task):
            raise TypeError("task must be an asyncio.Task")
        if not task.done():
            raise RuntimeError("cannot untrack live task")
        tracked = self._tasks.get(turn_id)
        if tracked is None:
            return
        tracked.discard(task)
        if not tracked:
            self._tasks.pop(turn_id, None)

    def track_reservation(
        self,
        turn_id: UUID,
        reservation_id: UUID,
        attempt_id: UUID,
    ) -> None:
        _require_uuid(turn_id, name="turn_id")
        _require_uuid(reservation_id, name="reservation_id")
        _require_uuid(attempt_id, name="attempt_id")
        self._require_registration_open(turn_id)
        attempts = self._attempts[turn_id]
        pair = (reservation_id, attempt_id)
        if pair in attempts:
            raise RuntimeError("duplicate tracked reservation")
        if len(attempts) >= _MAX_TRACKED_ATTEMPTS:
            raise RuntimeError("turn_budget_attempt_limit")
        attempts.add(pair)

    def complete_reservation(
        self,
        turn_id: UUID,
        reservation_id: UUID,
        attempt_id: UUID,
    ) -> None:
        """Forget a pair only after its exact durable settle/release commit."""

        _require_uuid(turn_id, name="turn_id")
        _require_uuid(reservation_id, name="reservation_id")
        _require_uuid(attempt_id, name="attempt_id")
        if turn_id != self._active or self._state is not CoordinatorState.ACTIVE:
            raise RuntimeError("stale turn")
        attempts = self._attempts.get(turn_id)
        pair = (reservation_id, attempt_id)
        if attempts is None or pair not in attempts:
            raise RuntimeError("unknown tracked reservation")
        attempts.remove(pair)
        if not attempts:
            self._attempts.pop(turn_id, None)

    def is_current(self, turn_id: UUID) -> bool:
        """Return whether this turn still owns cleanup and release responsibility."""

        _require_uuid(turn_id, name="turn_id")
        return self._active == turn_id

    def accepts_results(self, turn_id: UUID) -> bool:
        """Reject late provider/workflow results once cancellation is published."""

        _require_uuid(turn_id, name="turn_id")
        return self._active == turn_id and self._state is CoordinatorState.ACTIVE

    def active_turn_id(self) -> UUID | None:
        """Return only the opaque identifier needed by the safety stop loop."""

        return self._active

    def tracked_attempts(self, turn_id: UUID) -> frozenset[tuple[UUID, UUID]]:
        """Return a content-free health projection of attempt identifiers."""

        _require_uuid(turn_id, name="turn_id")
        return frozenset(self._attempts.get(turn_id, ()))

    async def finish(self, turn_id: UUID) -> bool:
        """Run the normal full safety barrier and release exactly once."""

        _require_uuid(turn_id, name="turn_id")
        self.require_operation_join_allowed(turn_id)
        async with self._lock:
            if turn_id != self._active or self._state is not CoordinatorState.ACTIVE:
                return False
            if self._attempts.get(turn_id):
                raise RuntimeError("turn_has_unsettled_budget_attempts")
            self._seal_operations()
            self._state = CoordinatorState.CANCELLING
            barrier = self._create_barrier(turn_id, "normal_finish")
        await asyncio.shield(barrier)
        return True

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        _require_uuid(turn_id, name="turn_id")
        self.require_operation_join_allowed(turn_id)
        async with self._lock:
            if turn_id != self._active:
                return
            safe_reason = _safe_cancellation_reason(reason)
            if self._state is CoordinatorState.SAFETY_BLOCKED:
                raise SafetyBlockedError("turn_safety_blocked:owner_recovery_required")
            barrier = self._cancelling.get(turn_id)
            if barrier is None:
                if self._state is not CoordinatorState.ACTIVE:
                    raise RuntimeError("turn cancellation owner missing")
                self._seal_operations()
                self._state = CoordinatorState.CANCELLING
                barrier = self._create_barrier(turn_id, safe_reason)
                self.cancel_started.set()
        await asyncio.shield(barrier)

    async def recover_safety_block(self, turn_id: UUID, proof: object) -> None:
        _require_uuid(turn_id, name="turn_id")
        self.require_operation_join_allowed(turn_id)
        async with self._lock:
            if self._process_restart_required:
                raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
            if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                raise RuntimeError("turn is not safety blocked")
            if self._owner_recovery is None:
                raise PermissionError("fresh_local_owner_recovery_required")
        await self._owner_recovery.require_fresh_local_owner(
            proof,
            action="turn.safety_recover",
            turn_id=turn_id,
        )
        async with self._lock:
            if self._process_restart_required:
                raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
            if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                raise RuntimeError("turn is not safety blocked")
            self._state = CoordinatorState.CANCELLING
            barrier = self._create_barrier(turn_id, "verified_owner_recovery")
        await asyncio.shield(barrier)

    def register_ptt_cleanup(
        self, binding: TurnBinding, request: Callable[[float], None]
    ) -> PttCleanupRegistration:
        if (
            self._operations is None
            or type(binding) is not TurnBinding
            or binding is not self._operation_binding
            or self._active is None
            or self._state is not CoordinatorState.ACTIVE
            or self._operation_drain is not None
        ):
            raise RuntimeError("ptt_cleanup_binding")
        if not callable(request):
            raise TypeError("ptt_cleanup_request_required")
        # Validate the opaque binding and owner loop without joining any requester.
        self._operations.require_not_joining(binding, None)
        if self._ptt_cleanup is not None:
            raise RuntimeError("ptt_cleanup_registered")
        registration = PttCleanupRegistration(
            _PTT_CLEANUP_KEY, self, binding, self._active, request
        )
        self._ptt_cleanup = registration
        return registration

    def _seal_operations(self) -> None:
        if self._operations is None:
            return
        binding = self._operation_binding
        if binding is None:
            raise RuntimeError("operation_turn_binding_missing")
        self._operation_drain = self._operations.seal_turn(binding)
        self._sealed_ptt_cleanup = self._ptt_cleanup
        if self._sealed_ptt_cleanup is not None:
            self._sealed_ptt_cleanup._sealed = True

    def _require_registration_open(self, turn_id: UUID) -> None:
        if turn_id != self._active or self._state is CoordinatorState.IDLE:
            raise RuntimeError("stale turn")
        if self._state is not CoordinatorState.ACTIVE or turn_id in self._cancelling:
            raise RuntimeError("turn cancellation in progress")

    def _create_barrier(self, turn_id: UUID, reason: str) -> asyncio.Task[None]:
        try:
            barrier = self._spawn_owned(
                lambda: self._run_cancellation_barrier(turn_id, reason),
                name=f"outer_barrier:{turn_id}",
            )
        except BaseException as error:
            self._latch_factory_failure(turn_id, reason)
            raise SafetyBlockedError("turn_safety_blocked:process_restart_required") from error
        self._cancelling[turn_id] = barrier
        barrier.add_done_callback(lambda completed: self._observe_barrier_done(turn_id, completed))
        return barrier

    def _spawn_owned(
        self,
        factory: Callable[[], Coroutine[Any, Any, _TaskResultT]],
        *,
        name: str,
    ) -> asyncio.Task[_TaskResultT]:
        coroutine = factory()
        try:
            return asyncio.create_task(coroutine, name=name)
        except BaseException as error:
            self._health.record_task_factory_failure(name.split(":", 1)[0], error)
            coroutine.close()
            fallback = factory()
            try:
                return asyncio.Task(
                    fallback,
                    loop=asyncio.get_running_loop(),
                    name=name,
                )
            except BaseException:
                fallback.close()
                raise

    def _latch_factory_failure(self, turn_id: UUID, reason: str) -> None:
        self._state = CoordinatorState.SAFETY_BLOCKED
        record = SafetyBlockedRecord(
            turn_id=turn_id,
            reason=reason,
            attempts=0,
            failure_codes=("outer_barrier_factory_unavailable",),
            observed_at=self._safe_now(),
        )
        self._safety_blocked_record = record
        self._process_restart_required = True
        self._health.record_safety_blocked(record)

    def _observe_barrier_done(self, turn_id: UUID, task: asyncio.Task[None]) -> None:
        if self._cancelling.get(turn_id) is task:
            self._cancelling.pop(turn_id, None)
        try:
            task.result()
        except asyncio.CancelledError as error:
            self._health.record_barrier_exception(error)
        except BaseException as error:
            self._health.record_barrier_exception(error)

    def _retain_background(
        self,
        task: asyncio.Task[_TaskResultT],
    ) -> asyncio.Task[_TaskResultT]:
        self._background.add(task)

        def observed(completed: asyncio.Task[_TaskResultT]) -> None:
            self._background.discard(completed)
            try:
                completed.result()
            except asyncio.CancelledError:
                pass
            except BaseException as error:
                self._health.record_barrier_exception(error)

        task.add_done_callback(observed)
        return task

    async def _run_cancellation_barrier(self, turn_id: UUID, reason: str) -> None:
        barrier_verified = False
        failure_codes: tuple[str, ...] = ()
        try:
            self.require_operation_join_allowed(turn_id)
            tasks = tuple(self._tasks.get(turn_id, ()))
            first_reachy_attempt_started = asyncio.get_running_loop().create_future()

            try:
                safety = self._retain_background(
                    self._spawn_owned(
                        lambda: self._retry_reachy_safety(
                            turn_id,
                            first_reachy_attempt_started,
                        ),
                        name=f"reachy_safety:{turn_id}",
                    )
                )
            except BaseException as error:
                self._process_restart_required = True
                failure_codes = ("reachy_safety_factory_unavailable",)
                raise SafetyBlockedError("turn_safety_blocked:process_restart_required") from error
            started_or_safety_done, _ = await asyncio.wait(
                {first_reachy_attempt_started, safety},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if first_reachy_attempt_started not in started_or_safety_done:
                first_reachy_attempt_started.cancel()
                self._process_restart_required = True
                failure_codes = ("reachy_safety_factory_unavailable",)
                with suppress(BaseException):
                    await asyncio.shield(safety)
                raise SafetyBlockedError("turn_safety_blocked:process_restart_required")

            registration = self._sealed_ptt_cleanup
            if registration is not None:
                try:
                    registration._deliver(triggered_at=asyncio.get_running_loop().time())
                except BaseException:
                    assert self._operations is not None
                    self._operations.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
                    failure_codes = (*failure_codes, "ptt_cleanup:request_failed")

            for task in tasks:
                task.cancel()
            task_join = self._retain_background(
                self._spawn_owned(
                    lambda: self._join_tracked(turn_id, tasks),
                    name=f"tracked_task_join:{turn_id}",
                )
            )

            try:
                safety_verified, safety_failures = await asyncio.shield(safety)
                failure_codes = (*failure_codes, *safety_failures)
            except BaseException as error:
                safety_verified = False
                failure_codes = (*failure_codes, f"reachy_safety:{type(error).__name__}")

            join_failed = False
            try:
                stubborn_tasks = await asyncio.shield(task_join)
            except BaseException as error:
                join_failed = True
                stubborn_tasks = tasks
                failure_codes = (*failure_codes, f"tracked_tasks:{type(error).__name__}")

            reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
            reconciliation_error: BaseException | None = None
            operation_error: BaseException | None = None
            if not join_failed and not stubborn_tasks and self._operation_drain is not None:
                try:
                    await self._operation_drain.wait(
                        deadline=asyncio.get_running_loop().time() + self._tracked_join_timeout
                    )
                    self._operation_drain.require_drained()
                except BaseException as error:
                    operation_error = error
            if not join_failed and not stubborn_tasks and operation_error is None:
                if self._live_reconciliation_tasks(turn_id):
                    reconciliation_error = SafetyBlockedError(
                        "turn_safety_blocked:prior_reconciliation_live"
                    )
                else:
                    try:
                        if self._operation_drain is not None:
                            self._operation_drain.require_drained()
                        request = self._reconciliation_request(turn_id, reason)
                        reconciliation = self._retain_reconciliation(
                            turn_id,
                            self._retain_background(
                                self._spawn_owned(
                                    lambda: self._budget.reconcile_turn(request),
                                    name=f"budget_reconciliation:{turn_id}",
                                )
                            ),
                        )
                    except BaseException as error:
                        reconciliation_error = error

            if reconciliation is not None:
                done, pending = await asyncio.wait(
                    {reconciliation},
                    timeout=self._reconciliation_timeout,
                )
                if pending:
                    reconciliation.cancel()
                    reconciliation_error = TimeoutError("budget_reconciliation_timeout")
                else:
                    try:
                        reconciliation.result()
                    except BaseException as error:
                        reconciliation_error = error

            if not safety_verified:
                raise SafetyBlockedError("turn_safety_blocked:owner_recovery_required")
            if join_failed:
                raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
            if stubborn_tasks:
                failure_codes = (*failure_codes, "tracked_tasks:timeout")
                raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
            if operation_error is not None:
                failure_codes = (*failure_codes, "provider_operations:unproven")
                raise SafetyBlockedError(
                    "turn_safety_blocked:provider_operations_unproven"
                ) from operation_error
            if reconciliation_error is not None:
                failure_codes = (
                    *failure_codes,
                    f"reconciliation:{type(reconciliation_error).__name__}",
                )
                if isinstance(reconciliation_error, TimeoutError):
                    raise SafetyBlockedError(
                        "turn_safety_blocked:reconciliation_timeout"
                    ) from reconciliation_error
                if isinstance(reconciliation_error, asyncio.CancelledError):
                    raise SafetyBlockedError(
                        "turn_safety_blocked:reconciliation_cancelled"
                    ) from reconciliation_error
                raise reconciliation_error
            if self._live_reconciliation_tasks(turn_id):
                failure_codes = (*failure_codes, "reconciliation:still_live")
                raise SafetyBlockedError("turn_safety_blocked:prior_reconciliation_live")
            barrier_verified = True
        finally:
            async with self._lock:
                if self._cancelling.get(turn_id) is asyncio.current_task():
                    self._cancelling.pop(turn_id, None)
                if barrier_verified:
                    try:
                        self._release_turn(turn_id)
                    except BaseException:
                        self._latch_barrier_failure(
                            turn_id, reason, ("provider_operations:release_unproven",)
                        )
                        raise
                else:
                    self._latch_barrier_failure(turn_id, reason, failure_codes)

    def _reconciliation_request(
        self,
        turn_id: UUID,
        reason: str,
    ) -> BudgetReconciliationRequest:
        proofs = self._reconciliation_proofs.get(turn_id)
        if proofs is None:
            observed_at = self._clock.now()
            proofs = tuple(
                TransportProof(
                    reservation_id=reservation_id,
                    attempt_id=attempt_id,
                    disposition="unknown",
                    evidence_code=f"turn_cancelled:{reason}",
                    observed_at=observed_at,
                )
                for reservation_id, attempt_id in sorted(
                    self._attempts.get(turn_id, ()),
                    key=lambda item: (str(item[0]), str(item[1])),
                )
            )
            self._reconciliation_proofs[turn_id] = proofs
        return BudgetReconciliationRequest(turn_id=turn_id, proofs=proofs)

    def _retain_reconciliation(
        self,
        turn_id: UUID,
        task: asyncio.Task[_TaskResultT],
    ) -> asyncio.Task[_TaskResultT]:
        self._reconciliation_tasks[turn_id].add(task)

        def discard(completed: asyncio.Task[_TaskResultT]) -> None:
            tracked = self._reconciliation_tasks.get(turn_id)
            if tracked is None:
                return
            tracked.discard(completed)
            if not tracked:
                self._reconciliation_tasks.pop(turn_id, None)

        task.add_done_callback(discard)
        return task

    def _live_reconciliation_tasks(self, turn_id: UUID) -> tuple[asyncio.Task[Any], ...]:
        tracked = self._reconciliation_tasks.get(turn_id)
        if not tracked:
            return ()
        live = tuple(task for task in tracked if not task.done())
        if not live:
            self._reconciliation_tasks.pop(turn_id, None)
        return live

    async def _join_tracked(
        self,
        turn_id: UUID,
        tasks: tuple[asyncio.Task[Any], ...],
    ) -> tuple[asyncio.Task[Any], ...]:
        if not tasks:
            self._tasks.pop(turn_id, None)
            return ()
        done, pending = await asyncio.wait(
            set(tasks),
            timeout=self._tracked_join_timeout,
        )
        if done:
            await asyncio.gather(*done, return_exceptions=True)
        if pending:
            self._tasks[turn_id] = set(pending)
            for task in pending:
                task.cancel()
                self._retain_background(task)
        else:
            self._tasks.pop(turn_id, None)
        return tuple(pending)

    async def _retry_reachy_safety(
        self,
        turn_id: UUID,
        first_attempt_started: asyncio.Future[None],
    ) -> tuple[bool, tuple[str, ...]]:
        failures: list[str] = []
        for attempt in range(1, self._safety_retry_limit + 1):
            operation = self._retain_background(
                self._spawn_owned(
                    lambda: self._invoke_reachy_stop(
                        turn_id,
                        first_attempt_started,
                    ),
                    name=f"reachy_attempt:{turn_id}",
                )
            )
            done, pending = await asyncio.wait(
                {operation},
                timeout=self._safety_attempt_timeout,
            )
            for task in pending:
                task.cancel()
            if operation not in done:
                failures.append(f"reachy:timeout:{attempt}")
                continue
            try:
                receipt = operation.result()
            except BaseException as error:
                failures.append(f"reachy:error:{type(error).__name__}:{attempt}")
                continue
            if type(receipt) is not SafetyReceipt:
                failures.append(f"reachy:malformed_receipt:{attempt}")
                continue
            if receipt.turn_id != turn_id:
                failures.append(f"reachy:wrong_turn:{attempt}")
                continue
            false_fields = tuple(
                field
                for field in ("playback_stopped", "motion_stopped", "buffers_cleared")
                if getattr(receipt, field) is not True
            )
            if false_fields:
                failures.extend(f"reachy:{field}_false:{attempt}" for field in false_fields)
                continue
            return True, tuple(failures)
        return False, tuple(failures)

    async def _invoke_reachy_stop(
        self,
        turn_id: UUID,
        first_attempt_started: asyncio.Future[None],
    ) -> SafetyReceipt:
        if not first_attempt_started.done():
            first_attempt_started.set_result(None)
        return await self._reachy.stop_all(turn_id)

    def _release_turn(self, turn_id: UUID) -> None:
        if self._operations is not None:
            binding = self._operation_binding
            if binding is None:
                raise RuntimeError("operation_turn_binding_missing")
            self._operations.retire_turn(binding)
            self._operation_binding = None
            self._operation_drain = None
        if self._ptt_cleanup is not None:
            self._ptt_cleanup.dispose()
        self._sealed_ptt_cleanup = None
        self._active = None
        self._state = CoordinatorState.IDLE
        self._safety_blocked_record = None
        self._process_restart_required = False
        self._tasks.pop(turn_id, None)
        self._attempts.pop(turn_id, None)
        self._reconciliation_proofs.pop(turn_id, None)
        self._reconciliation_tasks.pop(turn_id, None)

    def _latch_barrier_failure(
        self,
        turn_id: UUID,
        reason: str,
        failure_codes: tuple[str, ...],
    ) -> None:
        self._state = CoordinatorState.SAFETY_BLOCKED
        record = SafetyBlockedRecord(
            turn_id=turn_id,
            reason=reason,
            attempts=self._safety_retry_limit,
            failure_codes=failure_codes or ("barrier_interrupted",),
            observed_at=self._safe_now(),
        )
        self._safety_blocked_record = record
        self._health.record_safety_blocked(record)

    def _safe_now(self) -> datetime | None:
        try:
            return self._clock.now()
        except BaseException:
            return None


def _valid_timeout(value: object, *, maximum: float) -> bool:
    if type(value) is int:
        numeric = float(value)
    elif type(value) is float:
        numeric = value
    else:
        return False
    return math.isfinite(numeric) and 0 < numeric <= maximum


def _require_uuid(value: object, *, name: str) -> None:
    if type(value) is not UUID:
        raise TypeError(f"{name} must be an exact UUID")


def _safe_cancellation_reason(reason: object) -> str:
    if type(reason) is str and reason in _CANCELLATION_REASONS:
        return reason
    return "invalid_reason"
