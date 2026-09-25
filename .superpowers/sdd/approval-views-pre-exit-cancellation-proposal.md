# Exact proposal: pre-exit reader cancellation delegates real exit

Status: source-only exact proposal; not applied or executed. Scope is exactly `test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task`, preserving the ordered `("deadline", "contender", "cleanup_error")` matrix (three cases). Inspected views source: `d72635404d06701dafdcc5e928fc966f3f47272e2581dfdebd1da558b3468697`. Design: `approval-views-concurrency-design.md` `dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1`.

Replace only this complete decorated definition. No import, shared helper, fixture, production, timeout, lifecycle, authority, registration or cleanup-policy change is proposed.

## Exact replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("wrapper_shape", ("deadline", "contender", "cleanup_error"))
async def test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    wrapper_shape: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        gate = asyncio.Event()
        entered = asyncio.Event()
        exit_attempted = asyncio.Event()
        exit_done = asyncio.Event()
        publication = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__
        skipped_before_rescue = False
        reader_uow: AsyncUnitOfWork | None = None

        async def delegated_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            if wrapper_shape == "cleanup_error":
                raise RuntimeError("forced real-exit cleanup error")
            return result

        async def gated_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_uow, skipped_before_rescue
            if reader_uow is None:
                reader_uow = self
            if self is not reader_uow:
                return await original_exit(self, *args)
            try:
                return await _exit_after_gate(
                    delegated_exit,
                    self,
                    args,
                    gate,
                    entered=entered,
                    exit_attempted=exit_attempted,
                    exit_done=exit_done,
                    after_exit=publication if wrapper_shape == "contender" else None,
                )
            finally:
                if not exit_attempted.is_set():
                    skipped_before_rescue = True
                    exit_attempted.set()
                    primary = sys.exception()
                    try:
                        await delegated_exit(self, *args)
                    except BaseException as cleanup:
                        if primary is None:
                            raise
                        primary.add_note(f"exit cleanup raised {type(cleanup).__name__}: {cleanup}")
                    finally:
                        exit_done.set()

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(entered.wait(), 2)
            task.cancel("forced approval pre-exit cancellation")
            # Observe the named cancellation without injecting another one.
            # The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            gate.set()
            publication.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        gate,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if phase == "operation" and isinstance(error, asyncio.CancelledError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"pre_exit_reader_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(asyncio.CancelledError) as caught:
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)
        assert caught.value is operation_error
        assert caught.value.args == ("forced approval pre-exit cancellation",)
        if wrapper_shape == "cleanup_error":
            assert any(
                "exit cleanup raised RuntimeError: forced real-exit cleanup error" in note
                for note in getattr(caught.value, "__notes__", ())
            )
        assert exit_done.is_set()

        async def acquire_after_cancel() -> None:
            async with owner_original(h.factory) as probe:
                await probe.rollback()
            outcome = probe.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and probe.terminal_release_complete

        probe_task: asyncio.Task[Any] | None = None
        probe_release = asyncio.Event()
        probe_controller_error: BaseException | None = None
        probe_operation_error: BaseException | None = None
        probe_settlement_error: BaseException | None = None
        try:
            probe_task = lockout_support._tracked_worker(
                h.factory,
                acquire_after_cancel(),
            )
            await asyncio.wait_for(probe_task, 2)
        except BaseException as error:
            probe_controller_error = error
        finally:
            probe_release.set()
            if probe_task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        probe_task,
                        probe_release,
                        probe_controller_error,
                    )
                except BaseException as error:
                    probe_settlement_error = error
                if probe_task.done():
                    try:
                        probe_task.result()
                    except BaseException as error:
                        probe_operation_error = error

        probe_primary = probe_controller_error
        for phase, error in (
            ("controller", probe_controller_error),
            ("operation", probe_operation_error),
            ("settlement", probe_settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if probe_primary is None:
                probe_primary = error
            elif error is not probe_primary:
                lockout_support._cleanup_note(
                    probe_primary,
                    f"pre_exit_probe_{phase}_secondary:{type(error).__name__}",
                )
        if probe_primary is not None:
            raise probe_primary.with_traceback(probe_primary.__traceback__)

        assert probe_task is not None and probe_task.done()
        assert not skipped_before_rescue

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Preserved cancellation and exit semantics

- `_exit_after_gate`, `delegated_exit`, the fallback `finally`, all five events, `reader_uow` identity, `skipped_before_rescue`, exact cleanup error/message/note, and the conditional contender publication wait are literal originals.
- The reader is cancelled exactly once by the controller with `"forced approval pre-exit cancellation"` after the unchanged two-second entered wait. Normal flow observes completion with non-cancelling `asyncio.wait`; `_settle_worker` sees an already-done child and cannot manufacture the expected cancellation.
- Cancellation while `_exit_after_gate` awaits `gate` invokes the genuine `delegated_exit` on the reader's own task, marks `exit_attempted`/`exit_done`, retains any real-exit cleanup error as a note on the actual cancellation, and re-raises that same cancellation object. `caught.value is operation_error` makes identity explicit before checking exact args and note.
- Both gates are set before the reader's single settlement attempt on every controller path. The public reader retains production ownership of its original; no wrapper original or controller close is introduced.

## Accepted reducer and probe ownership

The reader controller uses the accepted consent reducer exactly in structure: distinct controller/operation/settlement slots; only controller error passed to settlement; done-only post-settlement result capture; all objects retained in custody diagnostics; controller first, then unexpected operation, then settlement precedence by identity; cleanup notes for later distinct errors; expected cancellation inspected only after cleanup succeeds. With an earlier controller primary, settlement's internal cleanup failure remains in custody errors and its helper note on that primary; absence of a locally re-raised settlement object is not treated as successful proof.

The acquisition probe remains after the reader's actual cancellation, exit and settlement. It is now an explicitly registered child. `asyncio.wait_for(probe_task, 2)` preserves the original two-second acquisition bound and may cancel only that registered probe on timeout. The probe allocates its own `owner_original` on its own task, performs the original rollback, exits, and proves rollback/exit/release before returning. It has one settlement and the same done-only capture/reducer without an expected-error exception. The reader-specific exit patch delegates probe exit directly to the real original because `probe is not reader_uow`.

No task is gathered or handed a UoW allocated elsewhere. `_finish_pending_tasks` is not combined with tracked settlement and remains unchanged. The outer `_canonical_await` retains the existing ten-second bound; the two original two-second waits remain exactly two seconds.

## Exact preservation and gates

- Preserve three cases/order, all wrapper branches, actual cancellation message/object, cleanup note text, `exit_done`, real acquisition after cancellation and `not skipped_before_rescue`.
- Static RED/GREEN must require exactly two tracked children (reader and probe), one settlement site for each, all-path gate release, reader normal completion observation before settlement, done-only late outcome capture, both consent-style reducers, exact two-second waits, exact ten-second outer canonical helper, and no raw task creation, gather, `_finish_pending_tasks`, direct engine/database, new timeout, shared helper/import or unrelated top-level change. Ruff check/format are separate gates.
- Before native execution, independently model the exact reader controller and probe controller for normal cancellation in all three shapes, wrong/no cancellation, controller failure before and after cancel, reader proof failure, unexpected reader error/return, probe timeout/cancellation/error, probe proof failure, and controller+operation+settlement combinations. Verify exception identity, notes, gate order, exactly-once settlement and retained registration on failed proof. Model success is not native evidence.
- Native acceptance requires all three parameter cases selected explicitly, terminal exit zero, exact source/static pins, fixture teardown and no custody failure. A timeout, wrong cancellation, absent exit proof, probe failure, settlement failure or teardown failure blocks expansion; do not retry uncertain state or alter any bound.

No runtime duration/result is predicted. This proposal used only shell/JavaScript source reads and this Markdown write; no Python/import, static, native/test, Git, network or application-source action was performed.
