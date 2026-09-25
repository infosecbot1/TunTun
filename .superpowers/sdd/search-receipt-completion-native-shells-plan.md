# Receipt completion native shells implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after the coherent plan review and ROOT test-first release.

**Goal:** Await actual receipt completion in the finishing task, persist each genuine close generation, and preserve native faults and existing owned resource cleanup.
**Architecture:** Two private lexical original-UoW shells on the existing handoff; no new owner, task, dependency or generic callback broker. A receipt-only cause check integrates into the existing cleanup ordering.
**Tech Stack:** Python asyncio, existing native SQLCipher original UoW, private status bridge and repository.

## Global constraints

Binding live-only design is search-receipt-completion-root-design-adjudication.md (4b094dec). This document is plan only, not source/runtime release. No Git writes/install/network/installed DB/native auth/robot/VPN/deletion. ROOT alone runs imports/tests/lint/format with bounded synthetic scratch recipe. Preserve dirty unrelated source. UNKNOWN73 accepted historical checkpoint is not broad current completion evidence. Never fabricate source proof, outcome, finish, permit, cleanup, consent or authority. No automatic arbitrary-native-error retry. Same real finishing task must bind/claim/ack completion; wrong/dead task cannot recover it. Keep real primary even when native commit succeeded but cancellation delivery failed.

## Owned paths and beforeimages

- apps/core/src/tuntun_core/services/search/operation_handoff.py: 14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc
- apps/core/src/tuntun_core/services/search/workflow.py: 7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de
- tests/integration/search/test_search_receipts.py: 348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25

Existing constructor/factory/repository dependencies are already present and stay unchanged. Existing workflow import SearchStatusMutationPermit and _status_note are reused. Add only _CleanupCloseSuperseded to handoff's existing status_writes import; its exact worker classification is owned by witness plan. Preserve lifecycle/route-removal guards. The repository plan owns transition close and mark_cleanup_complete_in_uow. Worker requires genuine producer witness before either writer.

## Task 1 — lexical writers

- [ ] Add the following mandatory method to _HandoffStatusWriter and _WorkflowStatusWriter, without changing other members:

```python
    def mark_cleanup_complete_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
    ) -> int:
        raise NotImplementedError
```

- [ ] Insert the two complete methods below beside handoff's existing status helpers. Factory failure occurs before binding; same unbound attempt remains. Partial entry is recovered with actual aclose. A bound original is acknowledged once after lexical exit/recovery. Unknown or incomplete original stays pending. No test-side aclose can supply missing production recovery.

```python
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
                or cleanup.acknowledged_cause_generation
                != slot.acknowledged_cause_generation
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
                        or (
                            slot.acknowledged is ownership
                            and slot.acknowledgment == "rolled_back"
                        )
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

    async def _complete_receipt(
        self, record: _Record, permit: SearchStatusMutationPermit
    ) -> None:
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
```

The close selection captures its own attempt before await. Only exact authentic revoked/unclaimed prebind or bound worker supersession can become a new selection after affirmative native rollback/full exit. Other errors propagate, even with a concurrent cause. Postclaim generation changes commit the claimed generation then obtain a different permit from the advanced cursor. No retry/re-mint of an obsolete permit.

Completion consumes exactly the synchronous finish return; on committed/full-exit ack it retires then clears through witness plan. If delivery failed after native commit, real committed state may be acknowledged but original error is re-raised, never a returned answer. Explicit same-owner rollback recovery is status_retry(record, permit) followed by _complete_receipt(record, permit), only after actual rolled-back/full-exit acknowledgment; no production automatic loop.

## Task 2 — minimal integration into current owned cleanup

- [ ] Add this receipt-only generation routine. It emits no writes for nonreceipt cursor paths. Closed terminal receipt with missing genuine proof fails in actual writer, not optional bypass.

```python
    async def _acknowledge_receipt_causes(
        self, record: _Record, cleanup: _Cleanup
    ) -> None:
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
                    or cleanup.acknowledged_cause_generation
                    != slot.acknowledged_cause_generation
                ):
                    raise PermissionError("search_cleanup_generation")
                if slot.cause_generation == slot.acknowledged_cause_generation:
                    return
            # Only genuine new generations cause another selection. The close
            # shell returns superseded only after exact affirmative rollback.
            await self._write_receipt_close(record, cleanup)

```

- [ ] Replace _direct_owned with this complete method. Keep current close_owned_turn and route-before-citation order; always try citation release even after route or close-persistence error. Never replace owned route lifecycle with invocation-local close_turn.

```python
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

```

- [ ] Replace _clean with this complete method. Preserve its existing drain/quiescence/resume/finite scopes and one actual finish sequence. New cause checks occur after every successful relevant resource await. Already applied unchanged scopes are never re-executed. Any close-storage failure blocks successful finish and remains primary. The failure-release path remains existing behavior; unsupported nonreceipt terminal recovery is not implemented here.

```python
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

```

- [ ] Replace _capture only to keep the original error if reporting its coverage failure also raises:

```python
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

```

No change to _wait, _request, finish, route preparation, source removal, tracker or native UoW. No await between final readiness in finish and its actual one-shot lease finish. Postfinish errors never invoke failed, refinish, reopen cleanup, or retarget a successor.

## Task 3 — answer postfinish separation

- [ ] Replace only ControlledSearchWorkflow.answer with the following. Body errors use existing failed while lease remains. Actual finish/completion errors follow separate fault reporting and preserve primary after lease is gone.

```python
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
```

## Task 4 — intentional ordinary-close2 terminal assertion migration

Existing genuine ordinary-close2 RED fc14636d is preserved. Every original route/accounting/receipt assertion, source setup, actual lifecycle and try/finally stays byte-identical. Only final obsolete _cursor(f)[4] is True must migrate because successful acknowledgment intentionally clears live cursor. Replace only that line:

```python
        slot = f.record.status
        assert slot.retired and slot.finish_attempted
        assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
        assert slot.attempt is slot.body_task is slot.acknowledged is None
        assert slot.route_removal is slot.route_removal_ack is None
        assert slot.acknowledgment == "committed"

        async with database.factory() as original:
            rows = await original.run_sync(
                lambda tx: (
                    tuple(tx.exec_driver_sql(
                        "SELECT phase,revision,validation_entered,cleanup_complete,"
                        "context_session_id,receipt_id FROM search_status_current "
                        "WHERE household_id=? AND turn_id=?",
                        (route.household_id.bytes, route.turn_id.bytes),
                    ).one()),
                    tuple(tx.exec_driver_sql(
                        "SELECT phase,revision,validation_entered,receipt_id "
                        "FROM search_status_route_index WHERE household_id=? AND turn_id=?",
                        (route.household_id.bytes, route.turn_id.bytes),
                    ).one()),
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.exit_complete
        assert original.transaction_outcome.state == "rolled_back"
        expected_phase = "answered" if decision_code == "answered_with_citations" else "rejected"
        assert rows[0] == (expected_phase, 8, 1, 1, None, receipt.receipt_id.bytes)
        assert rows[1] == (expected_phase, 8, 1, receipt.receipt_id.bytes)
```

Expected uncontended revision6 receipt ->7 close ->8 completion must be confirmed against actual source and runtime, never weakened to arbitrary greater-than. Narrow inverse of precisely this final replacement must reconstruct full old test file 348d63e7. Captured direct answer3 migration is separately owned; no default-unprepared/negative branch changes.

## Required coherent qualification dependencies

Do not accept this shell component alone. ROOT native/reuse test plan must exercise:
- genuine successful normal answer3 and ordinary-close2, actual same task one finish/one writer/native original full exit before ack/return;
- both shell factory/entry/bind/run_sync/worker/CAS/commit/exit/aclose/ack faults; cancellation before claim and after commit; primary+secondary identity; no blanket test recovery;
- generation changes before bind, bound before worker claim, after claim, across actual route/citation awaits; duplicates no extra event, new cause same scope no repeat resource;
- explicit completion rollback retry same owner, wrong/dead finishing owner rejection, UNKNOWN/incomplete custody with genuine next-turn B denied before recovery;
- actual current/index CAS stale/missing/duplicate row failures and receipt tamper before close/completion/replacement;
- same graph adjacent A->B success and rollback reuse, X->Y->X/restart/historical fail closed.
Test support must use genuine producer and native original sources; deterministic fault injection only observes/perturbs real calls. Separate actual SQL durability from bridge-probe mechanics. Keep unsupported authority/native/home scope held.

## Review gate and self-review

Before implementation: root reads other component plans; independent coherent review resolves exact APIs and test coverage. Stage tests and record expected behavioral RED before relevant production edits. Main source checks retained actual owned route methods (unlike stale 2026-09-23 fragment), existing dependencies, exact original shell outcome and no arbitrary retry. Native/reuse complete test definitions are still a required dependency, not silently omitted. This component is not an implementation release or completion claim.
