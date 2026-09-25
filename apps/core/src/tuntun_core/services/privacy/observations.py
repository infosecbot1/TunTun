"""Bounded, best-effort observations of one native privacy authority."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import UUID

if TYPE_CHECKING:
    from .authority_store import PrivacyAuthorityObservation, PrivacyAuthorityStore
    from .component_reconciliation import PrivacyComponentAckReceipt, PrivacyComponentAckRequest

AuthorityOrigin = Literal["initial_closed", "activation_close", "verified_owner_reopen"]
OperationOrigin = Literal["activation", "startup_recovery", "periodic_recovery"]


class ObservationClock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class PrivacyComponentObservation:
    request: PrivacyComponentAckRequest
    requested_at: datetime | None
    acknowledged_at: datetime | None
    downstream_receipt_id: UUID | None


@dataclass(frozen=True, slots=True)
class PrivacyRuntimeObservation:
    authority: PrivacyAuthorityObservation
    origin: AuthorityOrigin
    authority_observed_at: datetime | None
    observed_at: datetime | None
    revision: int
    clock_healthy: bool
    closed_monotonic_ns: int | None
    tick_failure_code: str | None
    components: tuple[PrivacyComponentObservation | None, ...]


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class PrivacyObservationOperation:
    """Identity capability issued only by a source registration."""

    _issuer: PrivacyObservationStore
    _origin: OperationOrigin
    _job: UUID
    _turn: UUID | None
    _authority: PrivacyAuthorityObservation

    def __init__(self) -> None:
        raise TypeError("privacy_observation_handle_opaque")


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class PrivacyObservationRequestHandle:
    """One invocation's evidence; never retained in a growing source registry."""

    _issuer: PrivacyObservationStore
    _operation: PrivacyObservationOperation
    _request: PrivacyComponentAckRequest
    _stamp: datetime | None
    _identity: PrivacyObservationRequestHandle

    def __init__(self) -> None:
        raise TypeError("privacy_observation_handle_opaque")


class PrivacyObservationStore:
    def __init__(self, authority: PrivacyAuthorityStore, clock: ObservationClock) -> None:
        self._authority = authority
        self._clock = clock
        self._lock = Lock()
        self._current: PrivacyRuntimeObservation | None = None
        self._operations: dict[OperationOrigin, PrivacyObservationOperation] = {}
        self._activation_binding: tuple[UUID, UUID | None] | None = None

    def require_authority(self, authority: PrivacyAuthorityStore) -> None:
        if authority is not self._authority:
            raise ValueError("privacy_observation_authority_mismatch")

    def _sample(self) -> datetime | None:
        try:
            value = self._clock.now()
            if (
                type(value) is datetime
                and value.tzinfo is not None
                and value.utcoffset() == timedelta(0)
            ):
                # Normalize only the UTC tzinfo object, never the observed value.
                # This keeps user-defined tzinfo callbacks outside the lock.
                return value.replace(tzinfo=UTC)
        except BaseException:
            pass
        return None

    def _valid_current(self) -> PrivacyRuntimeObservation | None:
        current = self._current
        if current is None or self._authority.state_snapshot() != current.authority:
            return None
        return current

    @staticmethod
    def _exact_observation(observation: PrivacyAuthorityObservation) -> bool:
        from .authority_store import PrivacyAuthorityObservation

        return (
            type(observation) is PrivacyAuthorityObservation
            and type(observation.process_epoch) is UUID
            and type(observation.closed) is bool
            and type(observation.generation) is int
            and type(observation.raw_word) is int
        )

    def _timed(
        self, current: PrivacyRuntimeObservation, stamp: datetime | None
    ) -> tuple[PrivacyRuntimeObservation, datetime | None]:
        healthy = current.clock_healthy and stamp is not None
        if stamp is not None and current.observed_at is not None and stamp < current.observed_at:
            healthy = False
        valid_stamp = stamp if healthy else None
        return replace(
            current,
            revision=current.revision + 1,
            clock_healthy=healthy,
            observed_at=valid_stamp if valid_stamp is not None else current.observed_at,
        ), valid_stamp

    def record_authority(
        self,
        origin: AuthorityOrigin,
        observation: PrivacyAuthorityObservation,
        *,
        closed_monotonic_ns: int | None = None,
        tick_failure_code: str | None = None,
    ) -> None:
        try:
            if (
                type(origin) is not str
                or origin not in ("initial_closed", "activation_close", "verified_owner_reopen")
                or not self._exact_observation(observation)
            ):
                return
            stamp = self._sample()
            if not self._lock.acquire(blocking=False):
                return
            try:
                if self._authority.state_snapshot() != observation:
                    return
                if observation.closed != (origin != "verified_owner_reopen"):
                    return
                old = self._current
                if old is not None and old.authority == observation:
                    updated, _ = self._timed(old, stamp)
                    # Keep the first authority event, but advance chronology so a
                    # later same-token sample can detect rollback from this event.
                    self._current = updated
                    return
                self._operations.clear()
                self._activation_binding = None
                self._current = PrivacyRuntimeObservation(
                    observation,
                    origin,
                    stamp,
                    stamp,
                    1 if old is None else old.revision + 1,
                    stamp is not None,
                    closed_monotonic_ns,
                    tick_failure_code,
                    (None,) * 9,
                )
            finally:
                self._lock.release()
        except BaseException:
            return

    def register_operation(
        self,
        *,
        origin: OperationOrigin,
        job_id: UUID,
        turn_id: UUID | None,
        observation: PrivacyAuthorityObservation,
    ) -> PrivacyObservationOperation | None:
        try:
            if (
                type(origin) is not str
                or origin not in ("activation", "startup_recovery", "periodic_recovery")
                or type(job_id) is not UUID
                or not self._exact_observation(observation)
            ):
                return None
            if turn_id is not None and type(turn_id) is not UUID:
                return None
            if origin != "activation" and turn_id is not None:
                return None
            if origin == "activation" and job_id != self._authority.job_id_for(
                observation.generation
            ):
                return None
            if not self._lock.acquire(blocking=False):
                return None
            try:
                current = self._valid_current()
                if current is None or not observation.closed or observation != current.authority:
                    return None
                if (
                    origin == "activation"
                    and self._activation_binding is not None
                    and self._activation_binding != (job_id, turn_id)
                ):
                    return None
                old = self._operations.get(origin)
                if old is not None:
                    return old if old._job == job_id and old._turn == turn_id else None
                operation = object.__new__(PrivacyObservationOperation)
                object.__setattr__(operation, "_issuer", self)
                object.__setattr__(operation, "_origin", origin)
                object.__setattr__(operation, "_job", job_id)
                object.__setattr__(operation, "_turn", turn_id)
                object.__setattr__(operation, "_authority", observation)
                self._operations[origin] = operation
                if origin == "activation":
                    self._activation_binding = (job_id, turn_id)
                return operation
            finally:
                self._lock.release()
        except BaseException:
            return None

    def _live(self, operation: PrivacyObservationOperation) -> bool:
        return (
            type(operation) is PrivacyObservationOperation
            and operation._issuer is self
            and self._operations.get(operation._origin) is operation
            and self._valid_current() is not None
        )

    def operation_for_activation(
        self, *, job_id: UUID, generation: int, turn_id: UUID | None
    ) -> PrivacyObservationOperation | None:
        try:
            if (
                type(job_id) is not UUID
                or type(generation) is not int
                or (turn_id is not None and type(turn_id) is not UUID)
            ):
                return None
            if not self._lock.acquire(blocking=False):
                return None
            try:
                operation = self._operations.get("activation")
                if (
                    operation is not None
                    and self._live(operation)
                    and operation._job == job_id
                    and operation._turn == turn_id
                    and operation._authority.generation == generation
                ):
                    return operation
                return None
            finally:
                self._lock.release()
        except BaseException:
            return None

    def request_started(
        self, operation: PrivacyObservationOperation, request: PrivacyComponentAckRequest
    ) -> PrivacyObservationRequestHandle | None:
        from .component_reconciliation import ACK_NAMES, PrivacyComponentAckRequest

        try:
            stamp = self._sample()
            if not self._lock.acquire(blocking=False):
                return None
            try:
                if not self._live(operation) or type(request) is not PrivacyComponentAckRequest:
                    return None
                if (
                    request.job_id != operation._job
                    or request.turn_id != operation._turn
                    or request.authority_generation != operation._authority.generation
                ):
                    return None
                current = self._current
                assert current is not None
                updated, stamp = self._timed(current, stamp)
                handle = object.__new__(PrivacyObservationRequestHandle)
                object.__setattr__(handle, "_issuer", self)
                object.__setattr__(handle, "_operation", operation)
                object.__setattr__(handle, "_request", request)
                object.__setattr__(handle, "_stamp", stamp)
                object.__setattr__(handle, "_identity", handle)
                components = list(updated.components)
                index = ACK_NAMES.index(request.component_code)
                if components[index] is None:
                    components[index] = PrivacyComponentObservation(request, stamp, None, None)
                self._current = replace(updated, components=tuple(components))
                return handle
            finally:
                self._lock.release()
        except BaseException:
            return None

    def acknowledgement_received(
        self,
        handle: PrivacyObservationRequestHandle,
        request: PrivacyComponentAckRequest,
        receipt: PrivacyComponentAckReceipt,
    ) -> None:
        from .component_reconciliation import ACK_NAMES, require_component_receipt_matches_request

        try:
            if (
                type(handle) is not PrivacyObservationRequestHandle
                or handle._identity is not handle
                or handle._issuer is not self
                or handle._request != request
            ):
                return
            require_component_receipt_matches_request(request, receipt)
            stamp = self._sample()
            if not self._lock.acquire(blocking=False):
                return
            try:
                if not self._live(handle._operation):
                    return
                current = self._current
                assert current is not None
                updated, stamp = self._timed(current, stamp)
                components = list(updated.components)
                index = ACK_NAMES.index(request.component_code)
                old = components[index]
                if old is None or old.downstream_receipt_id is None:
                    components[index] = PrivacyComponentObservation(
                        request, handle._stamp, stamp, receipt.downstream_receipt_id
                    )
                self._current = replace(updated, components=tuple(components))
            finally:
                self._lock.release()
        except BaseException:
            return

    def finish_operation(self, operation: PrivacyObservationOperation) -> None:
        try:
            if not self._lock.acquire(blocking=False):
                return
            try:
                if self._live(operation):
                    del self._operations[operation._origin]
            finally:
                self._lock.release()
        except BaseException:
            return

    def snapshot(self) -> PrivacyRuntimeObservation:
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("privacy_observation_unavailable")
        try:
            current = self._valid_current()
            if current is None or self._authority.state_snapshot() != current.authority:
                raise RuntimeError("privacy_observation_unavailable")
            return current
        finally:
            self._lock.release()

    def revalidate(self, snapshot: PrivacyRuntimeObservation) -> None:
        if self.snapshot() is not snapshot:
            raise RuntimeError("privacy_observation_unavailable")
