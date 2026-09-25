# Queued contender: exact singleton proposal

Status: source-only proposal for review/model verification; not applied. Scope: `test_queued_contender_waits_for_real_exit_but_can_run_before_public_return`, one definition / one case, plus two existing custody-function imports. No shared helper, factory, authority, lifetime, guard or timeout change.

Pins read: views `28a5309cec3ad56b6e14884edcc19a3e6758fa6d042b2cca6c511ca4b7e2e785`; accepted concurrency design `dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1`; custody `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`; worker support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.

## Feasibility and deliberate ordering clarification

The accepted harness provides the genuine complete owner graph and its sole bound factory before either child starts. Its final global observation is repeated before instrumentation. The contender cannot use `owner_original`: that wrapper's entry-time global observation would reject the still-active reader. Instead its existing local `contend` function calls the exact observed factory on its own tracked task. The installed custody observer records that exact original and allocating task synchronously before asynchronous entry/native acquisition. The proposed explicit assertion checks that record before entry; it neither registers nor transfers ownership.

Only this contender locally composes existing original enter/rollback/exit with `close_owner_original` and worker-specific release proof. This is the narrow existing-primitives route in the accepted design, not a new permissive context manager. The explicit enter/exit sequence is needed to retain a body/entry exception when exit also fails. Failed entry still receives same-task close/proof. The reader retains its real production allocation/rollback/exit; the controller never closes either original.

All six original events, four original `wait_for(..., 2)` calls, `sleep(0)`, real-exit wrapper/selector, and `assert result.items` remain. The original test only explicitly observed **acquisition**, not contender completion, before opening publication. Per this task's requested ordering, the proposal additionally observes the contender task's completion while publication remains shut, then preserves the assertion that the reader has not returned. This is an explicit strengthening of the ordering oracle, not a claim of literal original scheduling identity. Normal completion observations use non-cancelling `asyncio.wait`; no added deadline or clock sample. The canonical ten-second limit and existing settlement bounds remain unchanged.

Rejected alternatives: using `owner_original` while the reader is outstanding fails the existing guard; postponing contender allocation until release would stop testing genuine queueing; allocating on the controller would break same-task custody. No shared change is needed.

## Exact import addition

Replace only the existing custody import block with:

```python
from tests.fixtures.owner_lockout_custody import (
    close_owner_original,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
    require_owner_originals_released,
)
```

## Exact complete replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_queued_contender_waits_for_real_exit_but_can_run_before_public_return(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        require_owner_observation(case.custody)
        exit_entered = asyncio.Event()
        allow_exit = asyncio.Event()
        actual_exit_done = asyncio.Event()
        allow_publication = asyncio.Event()
        contender_started = asyncio.Event()
        contender_acquired = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__
        reader_uow: AsyncUnitOfWork | None = None

        async def gated_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_uow
            if reader_uow is None:
                reader_uow = self
            if self is not reader_uow:
                return await original_exit(self, *args)
            return await _exit_after_gate(
                original_exit,
                self,
                args,
                allow_exit,
                entered=exit_entered,
                exit_done=actual_exit_done,
                after_exit=allow_publication,
            )

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        reader_task: asyncio.Task[Any] | None = None
        contender_task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_errors: list[tuple[str, BaseException]] = []
        settlement_errors: list[tuple[str, BaseException]] = []
        result: Any = None

        async def contend() -> None:
            contender_started.set()
            original = h.factory()
            entered = False
            operation_error: BaseException | None = None
            exit_error: BaseException | None = None
            close_error: BaseException | None = None
            release_error: BaseException | None = None
            try:
                owners = [
                    owner for value, owner in case.custody["originals"] if value is original
                ]
                assert len(owners) == 1 and owners[0] is asyncio.current_task()
                await original.__aenter__()
                entered = True
                contender_acquired.set()
                await original.rollback()
            except BaseException as error:
                operation_error = error
            finally:
                if entered:
                    try:
                        await original.__aexit__(
                            type(operation_error) if operation_error is not None else None,
                            operation_error,
                            operation_error.__traceback__ if operation_error is not None else None,
                        )
                    except BaseException as error:
                        exit_error = error
                close_primary = operation_error if operation_error is not None else exit_error
                try:
                    await close_owner_original(h.factory, original, close_primary)
                except BaseException as error:
                    close_error = error
                try:
                    require_owner_originals_released(
                        case.custody,
                        worker=asyncio.current_task(),
                    )
                except BaseException as error:
                    release_error = error
                    case.custody["errors"].append(error)

            primary = None
            for phase, error in (
                ("operation", operation_error),
                ("exit", exit_error),
                ("close", close_error),
                ("release", release_error),
            ):
                if error is None:
                    continue
                case.custody["diagnostics"].append(error)
                if primary is None:
                    primary = error
                elif error is not primary:
                    lockout_support._cleanup_note(
                        primary,
                        f"queued_contender_{phase}_secondary:{type(error).__name__}",
                    )
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)

            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and original.terminal_release_complete

        try:
            reader_task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(exit_entered.wait(), 2)
            contender_task = lockout_support._tracked_worker(h.factory, contend())
            await asyncio.wait_for(contender_started.wait(), 2)
            await asyncio.sleep(0)
            assert not contender_acquired.is_set()
            allow_exit.set()
            await asyncio.wait_for(actual_exit_done.wait(), 2)
            await asyncio.wait_for(contender_acquired.wait(), 2)
            # Complete the actual contender rollback/exit while publication is gated.
            await asyncio.wait((contender_task,))
            assert contender_task.done()
            assert reader_task is not None and not reader_task.done()
            allow_publication.set()
            # Observe completion without propagating controller cancellation.
            await asyncio.wait((reader_task,))
        except BaseException as error:
            controller_error = error
        finally:
            allow_exit.set()
            allow_publication.set()
            for phase, task in (("reader", reader_task), ("contender", contender_task)):
                if task is None:
                    continue
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        allow_exit,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_errors.append((f"{phase}_settlement", error))
            # The first child may finish while the second settlement is awaited.
            for phase, task in (("reader", reader_task), ("contender", contender_task)):
                if task is not None and task.done():
                    try:
                        value = task.result()
                        if phase == "reader":
                            result = value
                    except BaseException as error:
                        operation_errors.append((f"{phase}_operation", error))

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            *operation_errors,
            *settlement_errors,
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"queued_contender_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert reader_task is not None and reader_task.done()
        assert contender_task is not None and contender_task.done()
        assert result.items

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Error/ownership obligations

The contender retains entry/body failure over exit, close and release-proof failures, preserving the exact exception objects and existing close-helper notes. It calls genuine exit only after successful entry, and existing same-task close once regardless of entry/exit success. No original is handed to another worker or returned as data. The normal transaction remains rollback-only; the postconditions are actual production outcome/release fields, not a test-owned release flag.

The outer controller releases **both** gates before its per-worker settlement loop. It attempts exactly one settlement for each allocated tracked child even if the other's settlement throws or is interrupted. Normal completion occurs before settlement, so normal paths inject no child cancellation. On failures the unchanged settlement helper may cancel an unfinished worker. A separate done-only `task.result()` pass follows both settlement attempts, retaining child failures that emerge during cancellation, including the first child finishing while the second settlement is awaited. Still-pending workers remain rooted under the unchanged helper policy; no later completion/recovery is claimed. There is no pending gather or second settlement/retry.

Exception precedence is controller, then reader operation, then contender operation, then reader settlement, then contender settlement. Every locally caught object is retained in diagnostics; distinct secondary objects receive notes on the unchanged primary. Internal settlement failures suppressed onto a controller primary remain in the helper's existing `errors` and notes. Locally thrown lookup failures before helper retention remain captured by the controller. Neither reader nor contender has an expected exceptional outcome, so no exception class is ignored. Existing `_exit_after_gate` cancellation-cleanup note behavior remains unchanged. The old `_finish_pending_tasks` is not additionally called; its general cleanup-note strings are not asserted by this singleton.

Only after both worker outcomes and settlements are reduced is the original nonempty-result oracle evaluated. Successful contender completion before opening publication means its own real rollback/exit and worker-specific release proof have finished; a failing contender never yields success even if the reader later returns data. Global observation happens after the canonical exercise, when both children have been settled; it is never invoked to admit the contender while the reader is outstanding.

## Required source-extracted model checks before native

Extract the exact proposal's controller and local `contend`/`gated_exit`, together with actual `_tracked_worker`, `_settle_worker`, `_exit_after_gate`, `close_owner_original` and worker-release proof. A fake lock/original may model ownership and failure points, but must not claim SQLCipher, full factory/authority, canonical outer timeout or repeated-real-cancellation coverage. Exercise the actual contender body rather than substituting an already-completed worker.

- Normal ordering: reader owns the lock and reaches its pre-exit gate; contender starts, is recorded on its own task before entry, and remains blocked through the original scheduling yield. Real reader exit releases the lock; contender rollback/exit/close-proof completes while reader is still unpublished; only then publication opens and nonempty result returns. Both settlement calls see done workers; no normal cancellation; exact worker registrations removed.
- Same-task proof: record/allocation, entry, rollback, delegated exit and actual fallback `aclose` all use the exact contender task/original. Include failure before successful entry and while waiting for acquisition; close still executes on that task. Wrong/missing custody record must fail, never silently acquire accepted authority.
- Local reducer: inject entry/body error, exit error, close error and release-proof error separately and paired with body/exit failures. Assert exact primary identity, each distinct retained object/note, genuine original arguments to exit, one same-task close attempt, and retained errors on unproved release. Include close-helper custody lookup failure before its internal retention.
- Controller failures at each event wait (including pre-contender creation), blocked-acquisition assertion, contender-completion observation and reader-completion observation: both gates released, every created child settled once, untouched primary identity. Verify second-worker settlement still occurs after first-worker settlement failure/interruption.
- Reader and contender operation faults independently and together, including operation error produced only in response to settlement cancellation. Inject each worker's release-proof/lookup failure, with and without controller/operation error. Verify deterministic precedence and exact diagnostics/notes; an unfinished/unproved worker stays registered under the actual helper policy, with no test-local deletion or fake success.
- Wrong successful reader outcome (empty items), premature reader return and failed contender transaction postconditions still fail; failure cannot be converted into a successful publication assertion. Track all gates, registration counts, normal completion-before-settlement and done-only result inspection.

ROOT alone may run structural verification and bounded native selection after exact review/model acceptance. Preserve unrelated definitions/imports/helpers except the explicit two import additions, original reader filter and gated-exit body, event/wait matrix, rollback, and result oracle. No time estimates, increased limits or runtime success claims are made here.

Only shell/source reads and this Markdown proposal were performed. The brainstorming skill informed the explicit alternatives, ordering disclosure and review-before-implementation boundary; the accepted design/task constraints supply the already-selected direction. No source/Python/import/static/model/native/test/Git/network execution occurred.
