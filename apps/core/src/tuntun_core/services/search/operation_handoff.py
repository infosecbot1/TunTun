"""Workflow-private ownership of an admitted search body and its cleanup."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    OperationLease,
    PrivacyOperationTracker,
    TurnBinding,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _Ack,
    _AsyncOutcomeUoW,
    _cause,
    _CleanupCloseSuperseded,
    _Permit,
    _RouteOriginalUoW,
    _RouteRemovalAck,
    _RouteRemovalToken,
    _SearchStatusBridge,
    _SourceIds,
    _StatusSlot,
    _WriteEvent,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch, SearchCloseReason


class _CitationLifecycle(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...


class _RouteLifecycle(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None: ...


class _HandoffStatusOriginalUoW(_RouteOriginalUoW, Protocol):
    async def __aenter__(self) -> Self:
        raise NotImplementedError

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError


class _HandoffStatusUoWFactory(Protocol):
    def __call__(self) -> _HandoffStatusOriginalUoW:
        raise NotImplementedError


class _HandoffStatusWriter(Protocol):
    def mark_cleanup_complete_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
    ) -> int:
        raise NotImplementedError

    def transition_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        phase: SearchOperationPhase,
        validation_entered: bool,
        event: Literal["close_requested"],
        ownership: SearchStatusMutationPermit,
    ) -> int:
        raise NotImplementedError

    def capture_route_removal_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        preparation: _RouteRemovalToken,
    ) -> None:
        raise NotImplementedError

    def remove_route_source_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        ownership: SearchStatusMutationPermit,
    ) -> None:
        raise NotImplementedError


class _SearchOperationClosed(RuntimeError):
    """Content-free lifecycle rejection after a close fences publication."""


def _note(primary: BaseException, secondary: BaseException) -> None:
    with contextlib.suppress(BaseException):
        BaseException.add_note(
            primary, f"additional search cleanup failure: {type(secondary).__name__}"
        )


def _combine(primary: BaseException | None, error: BaseException) -> BaseException:
    if primary is None:
        return error
    _note(primary, error)
    return primary


async def _join_terminal[T](future: asyncio.Future[T]) -> asyncio.CancelledError | None:
    """Observe base-Future terminal state while preserving the first waiter cancellation."""
    cancellation: asyncio.CancelledError | None = None
    wake: asyncio.Future[None] = asyncio.get_running_loop().create_future()

    def terminal(_done: asyncio.Future[T]) -> None:
        if not wake.done():
            wake.set_result(None)

    asyncio.Future.add_done_callback(future, terminal)
    try:
        while not asyncio.Future.done(future):
            try:
                await asyncio.shield(wake)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
        try:
            await asyncio.sleep(0)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
    finally:
        asyncio.Future.remove_done_callback(future, terminal)
    return cancellation


@dataclass(frozen=True, slots=True)
class _Result:
    error: BaseException | None = None


@dataclass(slots=True)
class _Cleanup:
    settlement: asyncio.Future[_Result]
    scopes: dict[bool, SearchCloseReason] = field(default_factory=dict)
    owner: asyncio.Task[_Result] | None = None
    started: bool = False
    setup_error: BaseException | None = None
    fallback_started: bool = False
    fallback_driver: asyncio.Task[object] | None = None
    causes: set[SearchCloseReason] = field(default_factory=set)
    cause_generation: int = 0
    acknowledged_cause_generation: int = 0
    applied_scopes: set[bool] = field(default_factory=set)


@dataclass(slots=True)
class _Record:
    binding: TurnBinding
    admission: SessionAdmission
    lease: OperationLease | None
    producer_quiescent: asyncio.Future[None] | None
    phase: str = "DECIDING"
    closing: bool = False
    plan: ControlledSearchPlannedBranch | None = None
    cleanup: _Cleanup | None = None
    status: _StatusSlot | None = None


class _OperationHandoff:
    def __init__(
        self,
        operations: PrivacyOperationTracker,
        resolve_admission: Callable[[UUID], SessionAdmission],
        routes: _RouteLifecycle,
        citations: _CitationLifecycle,
        *,
        status: _SearchStatusBridge,
        uow_factory: _HandoffStatusUoWFactory,
        status_repository: _HandoffStatusWriter,
    ) -> None:
        self.operations = operations
        self.resolve_admission = resolve_admission
        self.routes = routes
        self.citations = citations
        self.current: _Record | None = None
        self.status = status
        self._uow_factory = uow_factory
        self._status_repository = status_repository

    def status_start(self, record: _Record) -> SearchStatusStartPermit:
        self.check(record)
        assert record.status is not None and record.status.start is not None
        return record.status.start

    def _status_committed_start(
        self, record: _Record, permit: SearchStatusStartPermit
    ) -> tuple[UUID, UUID, UUID, UUID, datetime, SearchOperationKey]:
        self.check(record)
        assert record.status is not None
        return self.status._committed_start(record.status, permit)

    def status_mutation(
        self, record: _Record, *, event: _WriteEvent, sources: _SourceIds
    ) -> SearchStatusMutationPermit:
        self.check(record)
        assert record.status is not None
        return self.status._mutation(record.status, event=event, sources=sources)

    def status_reservation(
        self, record: _Record, *, reservation_id: UUID, prepared_input: bytes
    ) -> SearchStatusMutationPermit:
        self.check(record)
        if record.phase != "DECIDING" or record.plan is not None:
            raise PermissionError("search_reservation_owner")
        assert record.status is not None
        return self.status._reservation(
            record.status, reservation_id=reservation_id, prepared_input=prepared_input
        )

    def _status_reservation_attempt(
        self, record: _Record
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        self.check(record)
        if record.phase != "DECIDING" or record.plan is not None:
            raise PermissionError("search_reservation_owner")
        assert record.status is not None
        return self.status._reservation_attempt(record.status)

    def status_route(
        self,
        record: _Record,
        *,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        route_input: bytes,
    ) -> SearchStatusMutationPermit:
        # Primitive bounds precede every slot lock; decoding stays on the owning loop.
        if type(route_input) is not bytes:
            raise TypeError("search_status_route_input")
        if not 1 <= len(route_input) <= 65_536:
            raise ValueError("search_status_route_input")
        self.check(record)
        if record.phase != "DECIDING" or record.plan is not None:
            raise PermissionError("search_route_owner")
        from .route_authorization import parse_persisted_search_route_authorization

        route = parse_persisted_search_route_authorization(route_input.decode("utf-8"))
        if (
            route.route_authorization_id != route_authorization_id
            or route.budget_reservation_id != budget_reservation_id
            or route.household_id != record.admission.household_id
            or route.turn_id != record.admission.turn_id
            or route.session_id != record.admission.context_session_id
        ):
            raise PermissionError("search_route_issuance_mismatch")
        assert record.status is not None
        return self.status._route(
            record.status,
            route_authorization_id=route_authorization_id,
            budget_reservation_id=budget_reservation_id,
            route_input=route_input,
        )

    def _status_route_attempt(
        self, record: _Record
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        self.check(record)
        if record.phase != "DECIDING" or record.plan is not None:
            raise PermissionError("search_route_owner")
        assert record.status is not None
        return self.status._route_attempt(record.status)

    def status_receipt(
        self, record: _Record, *, sources: _SourceIds, receipt_input: bytes
    ) -> SearchStatusMutationPermit:
        if type(receipt_input) is not bytes:
            raise TypeError("search_status_receipt_input")
        if not 1 <= len(receipt_input) <= 1_048_576:
            raise ValueError("search_status_receipt_input")
        self.check(record)
        if record.phase != "ANSWERING" or record.plan is not None:
            raise PermissionError("search_receipt_owner")
        from .receipts import _receipt_from_input

        prepared = _receipt_from_input(receipt_input)
        route, expected = prepared.draft.route, prepared.expected_receipt
        if (
            route.household_id != record.admission.household_id
            or route.turn_id != record.admission.turn_id
            or route.session_id != record.admission.context_session_id
            or sources
            != _SourceIds(
                reservation_id=route.budget_reservation_id,
                route_authorization_id=route.route_authorization_id,
                receipt_id=expected.receipt_id,
                provider_call_id=prepared.provider_call_id,
                cost_ledger_id=expected.budget_settlement_ids[0],
            )
        ):
            raise PermissionError("search_receipt_issuance_mismatch")
        assert record.status is not None
        return self.status._receipt(record.status, sources=sources, receipt_input=receipt_input)

    def _status_receipt_attempt(
        self, record: _Record
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        self.check(record)
        if record.phase != "ANSWERING" or record.plan is not None:
            raise PermissionError("search_receipt_owner")
        assert record.status is not None
        return self.status._receipt_attempt(record.status)

    def _status_cleanup_mutation(
        self, record: _Record, cleanup: _Cleanup, *, event: _WriteEvent, sources: _SourceIds
    ) -> SearchStatusMutationPermit:
        self._cleanup_owner(record, cleanup)
        if event in {"failure_finalized", "interruption_finalized"} and (
            cleanup.setup_error is not None or not set(cleanup.scopes) <= cleanup.applied_scopes
        ):
            raise PermissionError("search_cleanup_resources_pending")
        assert record.status is not None
        return self.status._cleanup_mutation(record.status, event=event, sources=sources)

    def _cleanup_owner(self, record: _Record, cleanup: _Cleanup) -> None:
        owner = asyncio.current_task()
        if (
            self.current is not record
            or record.cleanup is not cleanup
            or owner is None
            or (owner is not cleanup.owner and owner is not cleanup.fallback_driver)
        ):
            raise PermissionError("search_cleanup_owner")

    def _route_status_owner(self, record: _Record, cleanup: _Cleanup) -> _StatusSlot:
        self._cleanup_owner(record, cleanup)
        if record.status is None or not record.closing:
            raise PermissionError("search_cleanup_owner")
        return record.status

    def _status_prepare_route_removal(
        self, record: _Record, cleanup: _Cleanup
    ) -> _RouteRemovalToken:
        slot = self._route_status_owner(record, cleanup)
        return self.status._prepare_route_removal(slot, asyncio.current_task())

    def _status_note_route_original(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
        original: _RouteOriginalUoW,
    ) -> None:
        slot = self._route_status_owner(record, cleanup)
        self.status._note_route_original(slot, token, asyncio.current_task(), original)

    def _status_bind_route_original(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
        original: _RouteOriginalUoW,
    ) -> None:
        slot = self._route_status_owner(record, cleanup)
        self.status._bind_route_original(slot, token, asyncio.current_task(), original)

    def _status_route_entry_failed(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
        original: _RouteOriginalUoW,
    ) -> None:
        slot = self._route_status_owner(record, cleanup)
        self.status._route_entry_failed(slot, token, asyncio.current_task(), original)

    def _status_seal_route_removal(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
    ) -> SearchStatusMutationPermit | None:
        slot = self._route_status_owner(record, cleanup)
        return self.status._seal_route_removal(slot, token, asyncio.current_task())

    def _status_route_effect(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
    ) -> tuple[Literal["unsent", "sent"], UUID, tuple[UUID, ...]]:
        slot = self._route_status_owner(record, cleanup)
        return self.status._route_effect(slot, token, asyncio.current_task())

    def _status_ack_route_original(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
    ) -> _RouteRemovalAck:
        slot = self._route_status_owner(record, cleanup)
        return self.status._ack_route_original(slot, token, asyncio.current_task())

    def _status_abandon_route_preparation(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
    ) -> None:
        slot = self._route_status_owner(record, cleanup)
        self.status._abandon_route_preparation(slot, token, asyncio.current_task())

    def _status_route_recovery_failed(
        self,
        record: _Record,
        cleanup: _Cleanup,
        token: _RouteRemovalToken,
    ) -> None:
        slot = self._route_status_owner(record, cleanup)
        self.status._route_recovery_failed(slot, token, asyncio.current_task())

    def _status_owner(self, record: _Record, permit: _Permit) -> None:
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            raise PermissionError("search_status_write_rejected")
        if self.current is not record or record.status is None:
            raise PermissionError("search_operation_owner")
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "finish":
            self.status._finish_owner(record.status, permit, asyncio.current_task())
        elif type(permit) is SearchStatusMutationPermit and permit._owner_kind == "cleanup":
            if record.cleanup is None:
                raise PermissionError("search_cleanup_owner")
            self._cleanup_owner(record, record.cleanup)
        else:
            # An admitted body must still acknowledge its original after close fences issuance.
            self.status._body(record.status, asyncio.current_task())

    def status_bind_transaction(
        self, record: _Record, permit: _Permit, original: _AsyncOutcomeUoW
    ) -> None:
        self._status_owner(record, permit)
        if isinstance(permit, SearchStatusStartPermit) or permit._owner_kind == "body":
            self.check(record)
        assert record.status is not None
        self.status._bind(record.status, permit, original)

    def status_acknowledge(self, record: _Record, permit: _Permit) -> _Ack:
        self._status_owner(record, permit)
        assert record.status is not None
        result = self.status._ack(record.status, permit)
        if record.cleanup is not None:
            record.cleanup.acknowledged_cause_generation = (
                record.status.acknowledged_cause_generation
            )
        return result

    def status_retry(self, record: _Record, permit: _Permit) -> None:
        self._status_owner(record, permit)
        if not (type(permit) is SearchStatusMutationPermit and permit._owner_kind == "finish"):
            self.check(record)
        assert record.status is not None
        self.status._retry(record.status, permit)

    async def _write_receipt_close(
        self, record: _Record, cleanup: _Cleanup
    ) -> Literal["committed", "superseded"]:
        self._cleanup_owner(record, cleanup)
        slot = record.status
        if slot is None:
            raise PermissionError("search_receipt_close_owner")
        with self.status._lock:
            self.status._current(slot)
            cursor = slot.cursor
            if (
                cursor is None
                or cursor.phase not in {"answered", "rejected"}
                or not cursor.validation_entered
                or cursor.cleanup_complete
                or cursor.terminal_source_kind != "receipt"
                or cursor.sources.receipt_id is None
                or cursor.terminal_source_id != cursor.sources.receipt_id
                or slot.attempt is not None
                or slot.finish_attempted
                or not slot.closing
                or cleanup.cause_generation != slot.cause_generation
                or cleanup.acknowledged_cause_generation != slot.acknowledged_cause_generation
                or slot.cause_generation <= slot.acknowledged_cause_generation
            ):
                raise PermissionError("search_receipt_close_cursor")
        ownership = self._status_cleanup_mutation(
            record, cleanup, event="close_requested", sources=cursor.sources
        )
        generation = ownership._cause_generation
        assert generation is not None
        with self.status._lock:
            self.status._current(slot)
            selected = slot.attempt
            if selected is None or selected.permit is not ownership:
                raise PermissionError("search_receipt_close_selection")

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.transition_in_uow(
                db,
                key=cursor.key,
                expected_revision=cursor.revision,
                phase=cursor.phase,
                validation_entered=True,
                event="close_requested",
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        superseded = False
        acknowledgment: _Ack = "unclaimed"
        try:
            entered_original = await original.__aenter__()
            entered = True
            if entered_original is not original:
                raise PermissionError("search_receipt_close_original")
            self._cleanup_owner(record, cleanup)
            with self.status._lock:
                self.status._current(slot)
                if slot.attempt is not selected:
                    superseded = (
                        slot.attempt is None
                        and selected.permit is ownership
                        and selected.original is None
                        and selected.transaction_id is None
                        and not selected.claimed
                        and selected.revoked
                        and selected.candidate is None
                        and slot.cursor is cursor
                        and not slot.finish_attempted
                        and slot.cause_generation > generation
                        and ownership._causes is not None
                        and ownership._causes <= slot.causes
                        and cleanup.cause_generation == slot.cause_generation
                    )
                    if not superseded:
                        raise PermissionError("search_receipt_close_selection")
            if superseded:
                await original.rollback()
            else:
                self.status_bind_transaction(record, ownership, original)
                bound = True
                await original.run_sync(write)
                await original.commit()
        except BaseException as error:
            if type(error) is _CleanupCloseSuperseded and bound:
                # Only the exact signal with the still-bound authentic attempt
                # can become a selection result after native rollback and ack.
                with self.status._lock:
                    eligible = (
                        self.status._slot is slot
                        and not slot.retired
                        and slot.attempt is selected
                        and selected.permit is ownership
                        and selected.original is original
                        and selected.transaction_id is not None
                        and selected.revoked
                        and not selected.claimed
                        and selected.candidate is None
                        and slot.cursor is cursor
                        and not slot.finish_attempted
                        and slot.cause_generation > generation
                        and ownership._causes is not None
                        and ownership._causes <= slot.causes
                    )
                if eligible:
                    superseded = True
                    try:
                        await original.rollback()
                    except BaseException as rollback_error:
                        primary = rollback_error
                else:
                    primary = error
            else:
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
                    primary = _combine(primary, error)
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    primary = _combine(primary, error)
            if bound:
                try:
                    acknowledgment = self.status_acknowledge(record, ownership)
                except BaseException as error:
                    primary = _combine(primary, error)
        if primary is not None:
            raise primary
        if superseded:
            outcome = original.transaction_outcome
            self._cleanup_owner(record, cleanup)
            with self.status._lock:
                self.status._current(slot)
                unchanged = (
                    slot.cursor is cursor
                    and slot.attempt is None
                    and not slot.finish_attempted
                    and slot.cause_generation > generation
                    and cleanup.cause_generation == slot.cause_generation
                    and (
                        not bound
                        or (slot.acknowledged is ownership and slot.acknowledgment == "rolled_back")
                    )
                )
            if (
                outcome is None
                or outcome.state != "rolled_back"
                or not outcome.exit_complete
                or not unchanged
                or (
                    bound
                    and (
                        acknowledgment != "rolled_back"
                        or outcome.transaction_id != selected.transaction_id
                    )
                )
            ):
                raise PermissionError("search_receipt_close_pending_recovery")
            return "superseded"
        if acknowledgment != "committed":
            raise PermissionError("search_receipt_close_pending_recovery")
        return "committed"

    async def _complete_receipt(self, record: _Record, permit: SearchStatusMutationPermit) -> None:
        ownership = permit
        if (
            type(ownership) is not SearchStatusMutationPermit
            or ownership._owner_kind != "finish"
            or ownership._event != "mark_cleanup_complete"
        ):
            raise PermissionError("search_receipt_completion_owner")
        self._status_owner(record, ownership)
        slot = record.status
        assert slot is not None
        with self.status._lock:
            self.status._current(slot)
            cursor = slot.cursor
            attempt = slot.attempt
            if (
                cursor is None
                or cursor.phase not in {"answered", "rejected"}
                or not cursor.validation_entered
                or cursor.cleanup_complete
                or cursor.terminal_source_kind != "receipt"
                or cursor.sources.receipt_id is None
                or cursor.terminal_source_id != cursor.sources.receipt_id
                or cursor.key != ownership._key
                or cursor.revision != ownership._expected_revision
                or cursor.sources != ownership._sources
                or ownership is not slot.finish_permit
                or not slot.finish_attempted
                or attempt is None
                or attempt.permit is not ownership
                or attempt.original is not None
                or attempt.claimed
                or attempt.revoked
                or attempt.candidate is not None
            ):
                raise PermissionError("search_receipt_completion_attempt")
        key = cursor.key
        revision = cursor.revision

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.mark_cleanup_complete_in_uow(
                db,
                key=key,
                expected_revision=revision,
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment: _Ack = "unclaimed"
        try:
            entered_original = await original.__aenter__()
            entered = True
            if entered_original is not original:
                raise PermissionError("search_receipt_completion_original")
            self.status_bind_transaction(record, ownership, original)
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
                    primary = _combine(primary, error)
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    primary = _combine(primary, error)
            if bound:
                try:
                    acknowledgment = self.status_acknowledge(record, ownership)
                except BaseException as error:
                    primary = _combine(primary, error)
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_receipt_completion_pending_recovery")

    async def _acknowledge_receipt_causes(self, record: _Record, cleanup: _Cleanup) -> None:
        self._cleanup_owner(record, cleanup)
        while True:
            slot = record.status
            if slot is None:
                raise PermissionError("search_receipt_close_owner")
            with self.status._lock:
                self.status._current(slot)
                cursor = slot.cursor
                if cursor is None or cursor.terminal_source_kind != "receipt":
                    return
                if (
                    cursor.phase not in {"answered", "rejected"}
                    or not cursor.validation_entered
                    or cursor.cleanup_complete
                    or cursor.sources.receipt_id is None
                    or cursor.terminal_source_id != cursor.sources.receipt_id
                    or cleanup.cause_generation != slot.cause_generation
                    or cleanup.acknowledged_cause_generation != slot.acknowledged_cause_generation
                ):
                    raise PermissionError("search_cleanup_generation")
                if slot.cause_generation == slot.acknowledged_cause_generation:
                    return
            # Only genuine new generations cause another selection. The close
            # shell returns superseded only after exact affirmative rollback.
            await self._write_receipt_close(record, cleanup)

    async def _status_wait_attempt(self, record: _Record) -> None:
        if record.cleanup is None:
            raise PermissionError("search_cleanup_owner")
        self._cleanup_owner(record, record.cleanup)
        assert record.status is not None
        signal = self.status._pending(record.status, waiting_owner=asyncio.current_task())
        if signal is not None:
            cancellation = await _join_terminal(signal)
            if self.status._pending(record.status) is not None:
                raise PermissionError("search_status_pending_recovery")
            if cancellation is not None:
                raise cancellation

    def _admitted(self, turn_id: UUID) -> tuple[SessionAdmission, TurnBinding]:
        admission = self.resolve_admission(turn_id)
        if type(admission) is not SessionAdmission:
            raise TypeError("exact search session admission required")
        if admission.turn_id != turn_id or admission.context_session_id is None:
            raise PermissionError("search_admission_mismatch")
        binding = self.operations.require_active_turn(
            household_id=admission.household_id, turn_id=turn_id
        )
        return admission, binding

    def begin(
        self, turn_id: UUID, *, provider_context: ProviderTurnContext | None = None
    ) -> _Record:
        admission, binding = self._admitted(turn_id)
        previous = self.current
        if previous is not None and (
            previous.binding is binding
            or previous.lease is not None
            or (previous.status is not None and not previous.status.retired)
        ):
            raise PermissionError("search_operation_already_used")
        lease = self.operations.enter(binding)
        try:
            slot = self.status._begin(
                admission.household_id,
                turn_id,
                admission.context_session_id,
                asyncio.current_task(),
                provider_context=provider_context,
            )
            record = _Record(
                binding, admission, lease, asyncio.get_running_loop().create_future(), status=slot
            )
        except BaseException:
            lease.finish_body()
            raise
        self.current = record
        return record

    def check(self, record: _Record) -> None:
        if self.current is not record or record.status is None or record.lease is None:
            raise PermissionError("search_operation_owner")
        self.status._body(record.status, asyncio.current_task())
        if record.closing:
            raise _SearchOperationClosed("search_operation_closed")
        assert record.lease is not None
        record.lease.require_active()

    def publish_plan(self, record: _Record, plan: ControlledSearchPlannedBranch) -> None:
        self.check(record)
        assert record.status is not None
        self.status._before_suspend(record.status)
        assert record.lease is not None and record.producer_quiescent is not None
        record.lease.suspend_body()
        self.status._suspend(record.status)
        record.plan = plan
        record.phase = "PENDING_PLAN"
        record.producer_quiescent.set_result(None)

    def answer(self, turn_id: UUID, plan: ControlledSearchPlannedBranch) -> _Record:
        record = self.current
        if (
            record is None
            or record.plan is not plan
            or record.phase != "PENDING_PLAN"
            or record.closing
            or record.admission.turn_id != turn_id
        ):
            raise PermissionError("search_plan_unavailable")
        admission, binding = self._admitted(turn_id)
        if binding is not record.binding or admission != record.admission:
            raise PermissionError("search_plan_admission_mismatch")
        assert record.lease is not None
        record.lease.resume_body()
        assert record.status is not None
        self.status._resume(record.status, asyncio.current_task())
        record.plan = None
        record.phase = "ANSWERING"
        record.producer_quiescent = asyncio.get_running_loop().create_future()
        return record

    def finish(self, record: _Record, disposition: str) -> SearchStatusMutationPermit | None:
        if self.current is not record or record.status is None:
            raise PermissionError("search_operation_owner")
        if record.lease is None:
            return None
        if record.cleanup is not None and record.closing:
            self._cleanup_owner(record, record.cleanup)
        else:
            self.status._body(record.status, asyncio.current_task())
        if self.status._pending(record.status) is not None:
            return None
        ready = self.status._prepare_finish(record.status)
        if record.cleanup is not None:
            ready = (
                ready
                and record.cleanup.setup_error is None
                and set(record.cleanup.scopes) <= record.cleanup.applied_scopes
            )
        ready = ready and disposition != "CLEANUP_FAILED"
        record.lease.finish_body()
        permit = self.status._released(record.status, asyncio.current_task(), successful=ready)
        if record.producer_quiescent is not None and not record.producer_quiescent.done():
            record.producer_quiescent.set_result(None)
        record.lease = None
        record.plan = None
        record.producer_quiescent = None
        record.cleanup = None
        record.phase = disposition
        return permit

    async def failed(self, record: _Record, primary: BaseException) -> None:
        cleanup = self._request(
            record, "cancel" if isinstance(primary, asyncio.CancelledError) else "error"
        )
        assert record.lease is not None and record.producer_quiescent is not None
        record.lease.suspend_body()
        assert record.status is not None
        self.status._suspend(record.status)
        record.producer_quiescent.set_result(None)
        try:
            await self._wait(record, cleanup)
        except BaseException as error:
            _note(primary, error)

    async def close(self, turn_id: UUID, reason: SearchCloseReason) -> None:
        _cause(reason)
        record = self.current
        if record is not None and record.admission.turn_id == turn_id and record.lease is not None:
            await self._wait(record, self._request(record, reason))
            return
        # A close before decide fences only an already admitted exact binding.
        try:
            admission, binding = self._admitted(turn_id)
        except (TypeError, ValueError, RuntimeError, PermissionError):
            pass
        else:
            if record is None or (
                record.binding is not binding
                and record.lease is None
                and (record.status is None or record.status.retired)
            ):
                self.current = _Record(binding, admission, None, None, "CLOSED", True)
        # Everything after this point is invocation-local; replacement is legal.
        await self._direct(turn_id, reason)

    async def _direct(self, turn_id: UUID, reason: SearchCloseReason) -> None:
        primary: BaseException | None = None
        try:
            await self.routes.close_turn(turn_id=turn_id, reason=reason)
        except BaseException as error:
            primary = error
        try:
            await self.citations.close_turn(turn_id=turn_id, reason=reason)
        except BaseException as error:
            primary = _combine(primary, error)
        if primary is not None:
            raise primary

    async def _direct_owned(
        self, record: _Record, cleanup: _Cleanup, reason: SearchCloseReason
    ) -> None:
        self._cleanup_owner(record, cleanup)
        primary: BaseException | None = None
        try:
            await self.routes.close_owned_turn(
                handoff=self, record=record, cleanup=cleanup, reason=reason
            )
            if cleanup.setup_error is None:
                await self._acknowledge_receipt_causes(record, cleanup)
        except BaseException as error:
            primary = error
        try:
            await self.citations.close_turn(turn_id=record.admission.turn_id, reason=reason)
            if primary is None and cleanup.setup_error is None:
                await self._acknowledge_receipt_causes(record, cleanup)
        except BaseException as error:
            primary = _combine(primary, error)
        if primary is not None:
            raise primary

    def _fault(self) -> None:
        self.operations.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)

    def _request(self, record: _Record, reason: SearchCloseReason) -> _Cleanup:
        _cause(reason)
        if self.current is not record or record.status is None or record.lease is None:
            raise PermissionError("search_operation_owner")
        wide = reason in {"privacy_shield", "restart", "session_end", "stop"}
        cleanup = record.cleanup
        self.status._close(
            record.status, reason, new_scope=cleanup is None or wide not in cleanup.scopes
        )
        record.closing = True
        record.plan = None
        if cleanup is not None:
            cleanup.scopes.setdefault(wide, reason)
            cleanup.causes = set(record.status.causes)
            cleanup.cause_generation = record.status.cause_generation
            return cleanup
        loop = asyncio.get_running_loop()
        cleanup = _Cleanup(loop.create_future(), {wide: reason})
        cleanup.causes = set(record.status.causes)
        cleanup.cause_generation = record.status.cause_generation
        record.cleanup = cleanup
        gate: asyncio.Future[None] = loop.create_future()
        wrapper = self._capture(record, cleanup, gate)
        try:
            cleanup.owner = asyncio.create_task(wrapper, name="search-operation-cleanup")
        except BaseException as error:
            cleanup.setup_error = error
            self._fault()
            gate.cancel()
            if inspect.getcoroutinestate(wrapper) == inspect.CORO_CREATED:
                wrapper.close()
        else:
            if not gate.done():
                gate.set_result(None)
        return cleanup

    async def _capture(
        self, record: _Record, cleanup: _Cleanup, gate: asyncio.Future[None]
    ) -> _Result:
        try:
            await gate
            cleanup.started = True
            await self._clean(record, cleanup)
        except BaseException as error:
            try:
                self._fault()
            except BaseException as fault_error:
                _note(error, fault_error)
            if not cleanup.started and cleanup.setup_error is None:
                cleanup.setup_error = error
            return _Result(error)
        return _Result()

    async def _wait(self, record: _Record, cleanup: _Cleanup) -> None:
        current = asyncio.current_task()
        if current is not None and (current is cleanup.owner or current is cleanup.fallback_driver):
            self._fault()
            raise RuntimeError("search_cleanup_self_join")
        cancellation: asyncio.CancelledError | None = None
        if cleanup.owner is not None:
            cancellation = await _join_terminal(cleanup.owner)
            if not cleanup.settlement.done():
                try:
                    result = asyncio.Future.result(cleanup.owner)
                except BaseException as error:
                    result = _Result(error)
                if cleanup.started:
                    cleanup.settlement.set_result(result)
                elif cleanup.setup_error is None:
                    cleanup.setup_error = result.error or RuntimeError("search_cleanup_not_started")
                    self._fault()
        if cleanup.setup_error is not None and not cleanup.fallback_started:
            cleanup.fallback_started = True
            cleanup.fallback_driver = current
            try:
                signal = record.producer_quiescent
                assert signal is not None
                waiting_cancellation = await _join_terminal(signal)
                if cancellation is None:
                    cancellation = waiting_cancellation
                await self._clean(record, cleanup)
            except BaseException as error:
                _note(cleanup.setup_error, error)
            finally:
                pending = (
                    self.current is record
                    and record.cleanup is cleanup
                    and record.status is not None
                    and not record.status.retired
                    and self.status._pending(record.status) is not None
                )
                if not pending:
                    cleanup.fallback_driver = None
                if not cleanup.settlement.done():
                    cleanup.settlement.set_result(_Result(cleanup.setup_error))
        later = await _join_terminal(cleanup.settlement)
        if cancellation is not None:
            raise cancellation
        if later is not None:
            raise later
        result = asyncio.Future.result(cleanup.settlement)
        if result.error is not None:
            raise result.error

    async def _clean(self, record: _Record, cleanup: _Cleanup) -> None:
        signal = record.producer_quiescent
        assert signal is not None
        primary: BaseException | None = None
        try:
            await self._status_wait_attempt(record)
            if cleanup.setup_error is None:
                await self._acknowledge_receipt_causes(record, cleanup)
        except BaseException as error:
            primary = error
        drained = primary is None
        if drained and not signal.done():
            try:
                await self.routes.close_owned_turn(
                    handoff=self,
                    record=record,
                    cleanup=cleanup,
                    reason=next(iter(cleanup.scopes.values())),
                )
                if cleanup.setup_error is None:
                    await self._acknowledge_receipt_causes(record, cleanup)
            except BaseException as error:
                primary = _combine(primary, error)
                drained = False
        cancellation = await _join_terminal(signal)
        if cancellation is not None:
            primary = _combine(primary, cancellation)
        if drained and primary is None and cleanup.setup_error is None:
            try:
                await self._acknowledge_receipt_causes(record, cleanup)
            except BaseException as error:
                primary = error
                drained = False
        assert record.lease is not None
        try:
            record.lease.resume_body()
            record.phase = "CLEANING"
        except BaseException as error:
            primary = _combine(primary, error)
            drained = False
        try:
            while drained and (
                scopes := [
                    (wide, reason)
                    for wide, reason in cleanup.scopes.items()
                    if wide not in cleanup.applied_scopes
                ]
            ):
                for wide, reason in scopes:
                    try:
                        await self._direct_owned(record, cleanup, reason)
                    except BaseException as error:
                        primary = _combine(primary, error)
                        drained = False
                        break
                    else:
                        cleanup.applied_scopes.add(wide)
        finally:
            if primary is not None or cleanup.setup_error is not None:
                try:
                    self._fault()
                except BaseException as error:
                    primary = _combine(primary, error)
            completion: SearchStatusMutationPermit | None = None
            try:
                completion = self.finish(
                    record,
                    "CLEANUP_FAILED"
                    if primary is not None or cleanup.setup_error is not None
                    else "CLOSED",
                )
                if completion is not None:
                    await self._complete_receipt(record, completion)
            except BaseException as error:
                primary = _combine(primary, error)
                try:
                    self._fault()
                except BaseException as fault_error:
                    primary = _combine(primary, fault_error)
            if completion is None and primary is None:
                primary = PermissionError("search_status_pending_recovery")
                try:
                    self._fault()
                except BaseException as error:
                    primary = _combine(primary, error)
        if primary is not None:
            raise primary
