# Receipt completion: handoff, bridge and workflow implementation fragment

2026-09-23. Source-only proposal for the root writing-plans document. This file
does not release source edits, execution, tests, SQL, or static checks. The
adopted design and root adjudication control; the repository implementation and
test plan are separate root-owned sections.

## Read source and insertion anchors

All paths below are relative to the existing
`Project_TunTun/.worktrees/live-cloud-production-composition` worktree. Line
anchors refer to the unchanged source, before these proposed insertions.

- `docs/superpowers/specs/2026-09-23-search-receipt-completion-design.md`, all
  sections, SHA-256 `ecda7a5f0ca5590f30472cdfa78610451d41334919d072d983c5bfe1ae68f0e9`;
  `.superpowers/sdd/search-receipt-completion-root-adjudication.md` and
  `.superpowers/sdd/search-receipt-completion-planning-inputs.md`, both complete.
- `apps/core/src/tuntun_core/services/search/operation_handoff.py`: imports
  8–34, required constructor 119–134, cleanup issuance/ownership 260–285,
  binding/ack/retry 299–326, pending-original drain 328–340, actual finish
  410–437, request/capture/wait 488–578, current cleanup body 580–635.
  SHA-256 `15f096c1f185c8f5c3ae3548953f48860ce90f4eb0f424ddda8fe3967f9e35b0`.
- `apps/core/src/tuntun_core/services/search/status_writes.py`: private error
  placement beside `_reject` at 112; cleanup event 217, cursor/attempt 163–183,
  cleanup issue 742–761, bind 794–811, worker 813–859, acknowledgement 861–938,
  retry 940–961, generation invalidation 963–982, finish 1015–1081.
  SHA-256 `505ab5927f98bbbf184b48389b53fae08673e9ef3e9ea68baac872b773777682`.
- `apps/core/src/tuntun_core/services/search/workflow.py`: original/factory and
  repository protocols 75–128, exact dependency wiring 896–901, existing phase
  lexical shell 998–1064, answer finish boundary 1292–1314.
  SHA-256 `4a098186161e55d29aaf5ed759908d7c987b134f368f3521bee90f00529f2dcc`.
- Native original behavior: `adapters/sqlcipher/async_unit_of_work.py`
  124–128, 155–200, 266–359, 406–461, SHA-256
  `8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700`;
  `adapters/sqlcipher/unit_of_work.py` 154–220;
  `services/transactions/protocols.py` 1–79. `OperationLease` resume/finish
  requirements were read at `services/privacy/operation_lifetime.py` 55–108.

## 1. Required local protocols and dependency identity

In `operation_handoff.py`, extend the existing imports with `TracebackType`,
`Self`, `SearchOperationPhase`, `_CleanupCloseSuperseded`, and
`UnitOfWorkProtocol`. Preserve its other imports. Insert these complete local
structural protocol definitions next to `_Lifecycle`. Protocol method bodies
are declarations with a defensive `NotImplementedError`; implementations remain
the already composed native original and real repository.

```python
class _HandoffStatusOriginalUoW(_AsyncOutcomeUoW, Protocol):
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

Replace the handoff constructor with the following complete method. Neither
dependency is optional; construction does not call either dependency or clock.

```python
    def __init__(
        self,
        operations: PrivacyOperationTracker,
        resolve_admission: Callable[[UUID], SessionAdmission],
        routes: _Lifecycle,
        citations: _Lifecycle,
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
```

Add this method declaration to the existing `_WorkflowStatusWriter`; its
existing broader transition event annotation and other methods stay intact.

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

Replace only the existing `_OperationHandoff(...)` constructor expression in
`ControlledSearchWorkflow.__init__` with this expression. The existing workflow
attributes retain these same constructor locals.

```python
        self._handoff = _OperationHandoff(
            operations,
            resolve_admission,
            route_lifecycle,
            citation_registries,
            status=status,
            uow_factory=uow_factory,
            status_repository=status_repository,
        )
```

The eleven mandatory constructor/configuration migrations and genuine versus
probe-only fixture rules are enumerated completely in planning-inputs. Include
those tasks in the main plan; no default dependency is introduced here.

## 2. Narrow worker-side supersession diagnostic

Insert the private exception beside `_reject` in `status_writes.py`:

```python
class _CleanupCloseSuperseded(PermissionError):
    """An authentic unclaimed close selection lost to a newer actual cause."""
```

Replace the existing `_SearchStatusBridge._worker` with this complete method.
The original native binding and its transaction ID are established before
looking at revocation. The worker outcome accessor remains outside the lock.
`require_claim` and candidate recording cannot emit the new subtype; neither can
a previously claimed attempt. Other invalid tokens continue through `_reject`.

```python
    def _worker(
        self,
        permit: _Permit,
        transaction: UnitOfWorkProtocol,
        *,
        claiming: bool,
        candidate: _Candidate | None = None,
    ) -> None:
        # No worker handle is retained. Accessors stay outside the slot lock.
        if candidate is not None:
            _candidate_values(candidate)
        outcome = _outcome(transaction)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            slot = self._slot
            if slot is None or slot.retired:
                _reject()
            assert slot is not None
            attempt = slot.attempt
            if (
                attempt is None
                or attempt.permit is not permit
                or attempt.original is None
                or attempt.transaction_id != outcome.transaction_id
            ):
                _reject()
            assert attempt is not None
            if attempt.revoked:
                cursor = slot.cursor
                if (
                    claiming
                    and candidate is None
                    and not attempt.claimed
                    and attempt.candidate is None
                    and type(permit) is SearchStatusMutationPermit
                    and permit._owner_kind == "cleanup"
                    and permit._event == "close_requested"
                    and type(permit._cause_generation) is int
                    and permit._causes is not None
                    and slot.closing
                    and not slot.finish_attempted
                    and slot.cause_generation > permit._cause_generation
                    and permit._causes <= slot.causes
                    and cursor is not None
                    and cursor.key == permit._key
                    and cursor.revision == permit._expected_revision
                    and cursor.sources == permit._sources
                    and not cursor.cleanup_complete
                ):
                    raise _CleanupCloseSuperseded("search_cleanup_close_superseded")
                _reject()
            if claiming:
                if attempt.claimed:
                    _reject()
                if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "cleanup":
                    if (
                        permit._cause_generation != slot.cause_generation
                        or permit._causes != slot.causes
                    ):
                        _reject()
                    _cleanup_event(slot, permit._event, permit._sources)
                attempt.claimed = True
            elif not attempt.claimed:
                _reject()
            if candidate is not None:
                if attempt.candidate is not None:
                    _reject()
                _candidate(slot, permit, candidate)
                attempt.candidate = candidate
```

No changes are made to `_retry`: cleanup retry stays forbidden. Its existing
finish exception remains the sole explicit rearming mechanism after affirmative
completion rollback, full exit and acknowledgement.

## 3. Lexical receipt-preserving close writer

Insert this complete method on `_OperationHandoff` beside its existing private
status methods. It captures the real selected attempt as well as the immutable
committed cursor before its first await. That retained attempt proves the
pre-bind case is its own revoked selection, rather than merely a coincidental
generation change. Factory failures propagate before any bind or SQL.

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
```

The exact supersession signal is control classification, not a swallowed
storage error. Explicit rollback errors become the primary failure; later exit,
recovery or ack failures receive `_combine`'s content-free type notes. The
pre-bind case cannot return superseded after any entry/rollback/exit/recovery
error. Bound cancellation delivered instead of the worker signal remains a
`CancelledError`; a concurrent generation does not convert it to success.

After claim, `_close` leaves the admitted transaction intact. Its successful
ack advances only the claimed generation. The producer loop below observes the
remaining generation gap and selects a new event from the new committed cursor.
It never retries the obsolete cleanup permit.

## 4. Lexical receipt completion writer

Insert the following complete method on `_OperationHandoff`. Its initial owner
check is the finish-owner branch of `_status_owner`, so it still works after
actual finish clears the record's cleanup and lease. An acknowledged rollback
does not implicitly obtain another attempt; `_retry` must already have rearmed
this exact permit in this exact finishing task.

```python
    async def _write_receipt_completion(
        self, record: _Record, *, ownership: SearchStatusMutationPermit
    ) -> None:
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

There is exactly one acknowledgement call per bound writer invocation. If
commit succeeds natively and delivery then raises, the same task still exits,
recovers if needed and acknowledges the real committed outcome. The error is
then re-raised. Completion acknowledgement retires and clears the slot; no
subsequent error path re-acknowledges, retries the CAS, invokes finish again or
retargets the successor.

The explicit rollback test/recovery boundary, after separately verifying this
actual attempt's rolled-back/full-exit/ack state, uses this exact sequence in
the existing finishing task. It is not an automatic retry loop or public API.

```python
        handoff.status_retry(record, ownership)
        await handoff._write_receipt_completion(record, ownership=ownership)
```

If the factory or entry fails before binding, the identical unbound attempt
remains available to its same owner. `status_retry` is not applicable to that
unbound attempt. Unknown outcome, incomplete exit and failed acknowledgement
retain the fence. An abandoned finishing task transfers no ownership.

## 5. Actual cleanup producer integration

Replace `_clean` with this complete method. Its local `acknowledge_causes`
function is only this cleanup body's sequencing routine: it creates no task,
owner, public writer or generic SQL callback. Every resource await is followed
by the generation check before another resource action or successful finish.
The early route close still releases producer transport before joining producer
quiescence. Scope application uses the same route-then-citation order as
`_direct`, preserving its behavior of attempting citation release after a route
failure. The successful scope is recorded only after both resource calls.

```python
    async def _clean(self, record: _Record, cleanup: _Cleanup) -> None:
        self._cleanup_owner(record, cleanup)
        signal = record.producer_quiescent
        assert signal is not None
        primary: BaseException | None = cleanup.setup_error
        drained = False
        resumed = False
        receipt_backed = False
        finish_started = False
        completion: SearchStatusMutationPermit | None = None

        async def acknowledge_causes() -> None:
            nonlocal primary
            while primary is None and receipt_backed:
                try:
                    self._cleanup_owner(record, cleanup)
                    slot = record.status
                    assert slot is not None
                    with self.status._lock:
                        self.status._current(slot)
                        if (
                            cleanup.cause_generation != slot.cause_generation
                            or cleanup.acknowledged_cause_generation
                            != slot.acknowledged_cause_generation
                        ):
                            raise PermissionError("search_cleanup_generation")
                        if slot.cause_generation == slot.acknowledged_cause_generation:
                            return
                    await self._write_receipt_close(record, cleanup)
                except BaseException as error:
                    primary = _combine(primary, error)
                    return

        try:
            await self._status_wait_attempt(record)
            drained = True
            slot = record.status
            assert slot is not None
            with self.status._lock:
                self.status._current(slot)
                cursor = slot.cursor
                receipt_backed = (
                    cursor is not None
                    and cursor.phase in {"answered", "rejected"}
                    and cursor.validation_entered
                    and not cursor.cleanup_complete
                    and cursor.terminal_source_kind == "receipt"
                    and cursor.sources.receipt_id is not None
                    and cursor.terminal_source_id == cursor.sources.receipt_id
                )
        except BaseException as error:
            primary = _combine(primary, error)
        await acknowledge_causes()

        if drained and not signal.done():
            try:
                await self.routes.close_turn(
                    turn_id=record.admission.turn_id,
                    reason=next(iter(cleanup.scopes.values())),
                )
            except BaseException as error:
                primary = _combine(primary, error)
            await acknowledge_causes()

        try:
            cancellation = await _join_terminal(signal)
            if cancellation is not None:
                primary = _combine(primary, cancellation)
        except BaseException as error:
            primary = _combine(primary, error)
        await acknowledge_causes()

        if signal.done():
            try:
                self._cleanup_owner(record, cleanup)
                if record.lease is None:
                    raise PermissionError("search_cleanup_lease")
                record.lease.resume_body()
                resumed = True
                record.phase = "CLEANING"
            except BaseException as error:
                primary = _combine(primary, error)

        resource_failed = False
        while drained and resumed and not resource_failed:
            scopes = [
                (wide, reason)
                for wide, reason in cleanup.scopes.items()
                if wide not in cleanup.applied_scopes
            ]
            if not scopes:
                break
            wide, reason = scopes[0]
            scope_failed = False
            for resource in (self.routes, self.citations):
                try:
                    await resource.close_turn(turn_id=record.admission.turn_id, reason=reason)
                except BaseException as error:
                    primary = _combine(primary, error)
                    scope_failed = True
                await acknowledge_causes()
            if scope_failed:
                resource_failed = True
            else:
                cleanup.applied_scopes.add(wide)

        try:
            if primary is None:
                self._cleanup_owner(record, cleanup)
                slot = record.status
                assert slot is not None
                with self.status._lock:
                    self.status._current(slot)
                    cursor = slot.cursor
                    ready = (
                        drained
                        and resumed
                        and receipt_backed
                        and cleanup.setup_error is None
                        and set(cleanup.scopes) <= cleanup.applied_scopes
                        and slot.attempt is None
                        and not slot.finish_attempted
                        and cursor is not None
                        and cursor.phase in {"answered", "rejected"}
                        and cursor.validation_entered
                        and not cursor.cleanup_complete
                        and cursor.terminal_source_kind == "receipt"
                        and cursor.sources.receipt_id is not None
                        and cursor.terminal_source_id == cursor.sources.receipt_id
                        and cleanup.cause_generation == slot.cause_generation
                        and cleanup.acknowledged_cause_generation
                        == slot.acknowledged_cause_generation
                        and slot.cause_generation == slot.acknowledged_cause_generation
                    )
                if not ready:
                    raise PermissionError("search_status_pending_recovery")
                # No await separates readiness, real finish and completion sealing.
                finish_started = True
                completion = self.finish(record, "CLOSED")
                if type(completion) is not SearchStatusMutationPermit:
                    raise PermissionError("search_receipt_completion_missing")
        except BaseException as error:
            primary = _combine(primary, error)

        if primary is not None:
            if resumed and not finish_started:
                # Failure release cannot mint a successful finish permit.
                finish_started = True
                try:
                    self.finish(record, "CLEANUP_FAILED")
                except BaseException as error:
                    primary = _combine(primary, error)
            try:
                self._fault()
            except BaseException as error:
                primary = _combine(primary, error)
            raise primary

        assert completion is not None
        try:
            await self._write_receipt_completion(record, ownership=completion)
        except BaseException as error:
            try:
                self._fault()
            except BaseException as fault_error:
                _note(error, fault_error)
            raise
```

Important edge consequences:

- A setup error is retained as the primary error from the start. Resource
  release proceeds when its existing ownership preconditions are established;
  neither close persistence nor completion success is produced after that
  setup failure. An unresolved prior original prevents resource-scope work as
  it does in the current producer.
- A newer generation arriving during either native writer await, early route
  close, quiescence join, route scope or citation scope is checked again. Each
  real generation has a preservation event; duplicate requests introduce no
  revision. A newly added cause in an already successful scope still has its
  event but does not repeat that resource scope.
- A resource error or cancellation blocks success. Both resource members of
  that selected scope are attempted as `_direct` does today; no subsequent
  scope is marked applied when the selected resource scope failed. A storage
  error stops further status issuance but does not discard resource-release
  responsibilities for scopes whose resources remain operable.
- A missing receipt source receives resource release followed by a visibly
  pending/fault result. No completion permit is fabricated, and audit-backed
  or unsent-source obligations are not filled in by this receipt package.
- `finish_started` is set before actual `finish`. A raising finish cannot be
  invoked again, even if `record.lease` remains non-null. Failure of a release
  finish adds a note to the original storage/resource/cancellation error.
- Completion is awaited in this same cleanup task after finish cleared the
  record cleanup/lease. A later close follows existing invocation-local
  `_direct` behavior and cannot retarget or reopen this finish owner.

To preserve a cleanup error even if coverage fault reporting itself raises,
replace `_capture` with this complete small adjustment. Its existing task and
settlement ownership remain unchanged.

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

## 6. Normal answer: separate body and finish boundaries

Replace `ControlledSearchWorkflow.answer` with this complete method. Existing
post-await body fences remain inside the body failure handling block. Actual
finish and completion are outside it; neither exception can reach `failed`.
This does not change the no-web `decide` branch or waive its Gate B work.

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
            await self._handoff._write_receipt_completion(record, ownership=completion)
        except BaseException as error:
            try:
                self._handoff._fault()
            except BaseException:
                _status_note(error, "search finish coverage reporting also failed")
            raise
        return answer
```

## Review caveats and required proof

These complete proposed bodies have been source-read, not executed, imported,
type-checked or tested. Root must incorporate and independently review them
with the repository code and all nine test families. Private slot reads in
these methods use the existing bridge lock; no native property or await is
executed while holding that lock. Only trusted immutable cursor/token fields
and internal scalar state are inspected there.

The new worker signal is tied to the existing native original binding and its
captured transaction ID. It does not strengthen the entire bridge into a new
concrete-adapter type system or change existing worker access contracts.

`_combine` uses the existing content-free exception-type note. The native
outcome property is the real non-throwing primitive already relied upon by the
phase writers; no proxy outcome source is introduced. Outcome observation is
not a grant to retry, and no callback return is treated as commit evidence.

No design impossibility was found in the read source. The most sensitive review
points are (1) pre-bind versus bound supersession, (2) acknowledgement after
known-commit lost delivery, (3) resource release preserving its primary error,
(4) the no-await finish readiness boundary and (5) keeping non-receipt failures
visible. Full type/test qualification remains root-owned and unreleased.
