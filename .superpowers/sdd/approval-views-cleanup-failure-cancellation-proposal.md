# Exact proposal: cleanup failure or cancellation never publishes a model

Status: source-only exact proposal; not applied or executed. Scope is exactly `test_cleanup_failure_or_cancellation_never_publishes_a_model`, preserving the ordered `("rollback", "exit", "cancel")` matrix (three cases). Inspected views source: `28a5309cec3ad56b6e14884edcc19a3e6758fa6d042b2cca6c511ca4b7e2e785`. Concurrency design: `approval-views-concurrency-design.md` `dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1`.

Replace only this complete decorated definition. No import, shared helper, fixture, production, timeout, lifecycle, authority, registration or cleanup-policy change is proposed. Preserve concurrent nonoverlapping accepted work.

## Exact replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("failure", ("rollback", "exit", "cancel"))
async def test_cleanup_failure_or_cancellation_never_publishes_a_model(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        rollback = AsyncUnitOfWork.rollback
        exit_ = AsyncUnitOfWork.__aexit__
        entered = asyncio.Event()
        release = asyncio.Event()

        async def failing_rollback(self: Any) -> Any:
            if failure == "rollback":
                raise RuntimeError("rollback gate")
            return await rollback(self)

        async def failing_exit(self: Any, *args: Any) -> Any:
            try:
                entered.set()
                if failure == "cancel":
                    try:
                        await release.wait()
                    except asyncio.CancelledError as primary:
                        try:
                            await exit_(self, *args)
                        except BaseException as cleanup:
                            primary.add_note(
                                "owner approval cancellation cleanup raised "
                                f"{type(cleanup).__name__}: {cleanup}"
                            )
                        raise primary
                result = await exit_(self, *args)
                if failure == "exit":
                    raise RuntimeError("exit gate")
                return result
            finally:
                entered.set()

        monkeypatch.setattr(AsyncUnitOfWork, "rollback", failing_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", failing_exit)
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
            if failure == "cancel":
                task.cancel()
                release.set()
            # Observe the original injected outcome without asking settlement to
            # manufacture it. The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            release.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        release,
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
            expected_operation = phase == "operation" and (
                isinstance(error, asyncio.CancelledError)
                if failure == "cancel"
                else isinstance(error, RuntimeError)
                and error.args == (f"{failure} gate",)
            )
            if expected_operation:
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"cleanup_reader_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        if failure == "cancel":
            with pytest.raises(asyncio.CancelledError) as caught:
                if operation_error is not None:
                    raise operation_error.with_traceback(operation_error.__traceback__)
            assert caught.value is operation_error
        else:
            with pytest.raises(RuntimeError, match=f"{failure} gate") as caught:
                if operation_error is not None:
                    raise operation_error.with_traceback(operation_error.__traceback__)
            assert caught.value is operation_error

        if failure == "cancel":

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
                        f"cleanup_probe_{phase}_secondary:{type(error).__name__}",
                    )
            if probe_primary is not None:
                raise probe_primary.with_traceback(probe_primary.__traceback__)

            assert probe_task is not None and probe_task.done()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Preserved failure timing and publication oracle

The rollback and exit delegates, exact `"rollback gate"` / `"exit gate"` messages, both `entered.set()` sites, cancellation gate, genuine same-task `exit_` rescue, and exact `"owner approval cancellation cleanup raised ..."` secondary-note text are literal originals. The rollback case still fails at the reader's explicit rollback before real context exit; the exit case still raises only after genuine `exit_` returns; the cancel case still cancels the reader while its patched exit is awaiting `release`, then delegates genuine exit on that same reader task before re-raising the actual cancellation.

The controller sends no cancellation in the rollback or exit cases. In the cancel case it calls the original argument-free `task.cancel()` exactly once and releases the gate immediately. Normal flow then uses non-cancelling `asyncio.wait` to observe the registered child before settlement, under the unchanged outer ten-second canonical bound. Thus `_settle_worker` receives an already-done child and cannot create the expected RuntimeError or CancelledError. A controller interruption instead remains a controller failure even if settlement must cancel an unfinished child.

After release and one settlement attempt, done-only `task.result()` captures the actual completed child object. The accepted three-slot reducer retains every controller, operation and locally raised settlement object in custody diagnostics; an earlier controller object wins by identity, then any unexpected operation, then settlement, with later distinct objects attached as cleanup notes. Only a RuntimeError instance whose sole argument is the exact locally injected `f"{failure} gate"` in the rollback/exit cases, or an operation CancelledError in the cancel case, is deferred to the original oracle. Any other RuntimeError remains the operation primary ahead of a simultaneous settlement failure, preserving unexpected-operation-before-settlement identity and notes.

The installed pytest source confirms `pytest.raises(..., match=...)` applies `re.search` to the formatted exception text, including PEP 678 notes. The final original `pytest.raises(RuntimeError, match=f"{failure} gate")` oracle is intentionally unchanged. The reducer predicate is deliberately not equivalent and is narrower: it identifies the literal exception this test injects by exact sole argument, rather than broadly treating an unrelated RuntimeError whose text or notes happen to contain the substring as expected. No `re` import or duplicate broad regex classifier is needed. A successful model return leaves `operation_error` empty and fails the same final oracle. Settlement never supplies an expected outcome.

## Cancel acquisition probe

Only after the cancel reader has completed, genuinely exited, been settled and passed its original cancellation oracle does the original two-second post-cancel acquisition probe run. It is now an explicitly registered child, allocates its own `owner_original` on its own task, invokes the unchanged real rollback delegate, exits and proves rolled-back terminal release before returning. The global `failure == "cancel"` exit patch sees `release` already set, so the probe immediately delegates its own genuine exit; it does not reuse or close the reader original.

`asyncio.wait_for(probe_task, 2)` preserves the exact acquisition bound and may cancel only that registered probe on timeout. Its all-path release, one settlement, done-only result capture and reducer admit no expected error. Therefore probe timeout, cancellation, operation failure, exit/release failure or settlement failure cannot be converted into success. The reader and probe each retain task-local allocation and cleanup; no UoW crosses tasks and the controller closes neither.

## Exact preservation and gates

- Preserve the three cases and order, accepted full owner composition, public reader/filter, injected method locations, exact messages/note, actual argument-free cancellation, the entered and release ordering, post-cancel real acquisition, original two-second waits and ten-second canonical bound.
- Static RED/GREEN must compare the complete normalized three-case definition and require one tracked reader in every case, a second tracked probe only in `cancel`, exactly one settlement site per allocated child, all-path gate release before settlement, reader normal completion observation, done-only post-settlement result capture, both accepted-style reducers, the exact outcome assertions, and no raw task creation, gather, `_finish_pending_tasks`, direct engine/database, new timeout, import/helper edit or unrelated top-level change. Ruff check and format are separate gates.
- Before native execution, independently model rollback failure before real exit, failure after real exit, the original argument-free cancellation during the release wait, same-task rescue exit success/failure, unexpected reader return/error, controller failure before and after the explicit cancel, reader settlement/proof failure, probe timeout/cancellation/error/proof failure, and controller+operation+settlement combinations. Include (a) wrong args/message with a note containing the otherwise matching gate text, which must remain unexpected, and (b) a wrong-message RuntimeError operation `O` simultaneous with proof/settlement failure `S`, which must keep `O` primary by identity with `S` retained as the later diagnostic/note. Check gate order, exactly-once settlement and retained registration on failed proof. Model success is not runtime evidence.
- Native acceptance requires the three parameter cases selected explicitly plus already accepted bounded controls, terminal exit zero, exact source/static pins, fixture teardown and no custody failure. A timeout, wrong exception/message, missing same-task real exit, accidental publication, probe failure, unresolved registration, settlement failure or teardown failure blocks expansion; do not retry uncertain state or alter any bound.

No runtime duration/result is predicted. This proposal used only shell/JavaScript source reads and this Markdown write; no Python/import, static, model, native/test, Git, network or application-source action was performed.
