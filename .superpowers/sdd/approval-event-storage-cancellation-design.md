# Event-storage cancellation migration design, revision 2

Source-only proposal for the original two `kind=(decision,closure)` cases. Both findings in `approval-event-storage-cancellation-review.md` are valid: gather can suspend even for done inputs, and settlement can surface a release error while discarding the operation exception it inspected. This revision supersedes the previous exact controller. ROOT alone implements and executes.

## Preservation contract

Preserve the exact exception object selected by this precedence: controller failure before settlement; otherwise a completed operation's non-cancellation exception; otherwise settlement failure; otherwise expected-cancellation assertion failure; otherwise gather interruption. Every locally observed error object is rooted in existing custody diagnostics, including the selected primary; later errors annotate the primary. Existing settlement cleanup errors also remain in custody errors. An outer canonical timeout therefore cannot erase the inner operation error by observing/discarding its controller's result.

“Operation exception” means the exception exposed by the completed operation task. The original operation's explicit rollback in `finally` is preserved; this proposal does not reinterpret an exception that original rollback already replaced inside that operation. Expected operation cancellation is an oracle, not a primary failure. An unresolved child remains registered; guaranteed reclamation under arbitrary repeated cancellation is not claimed.

## Exact full replacement

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_actual_async_cancellation_drains_worker_and_rolls_back(
    lockout_case, monkeypatch, kind
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        other, other_sealed = await _accepted_event_stage(production)
        await _accepted_event_put(production, _closure(other, other_sealed), kind="closure")
        unrelated = await _accepted_event_stored(production, other.key)
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        method = f"put_{kind}_in_tx"
        original = getattr(ApprovalEvidenceRepository, method)

        def pause(self, tx, candidate):
            original(self, tx, candidate)
            loop.call_soon_threadsafe(entered.set)
            if not release.wait(10):
                raise TimeoutError("event worker release missing")

        monkeypatch.setattr(ApprovalEvidenceRepository, method, pause)

        async def operation():
            async with owner_original(production.factory) as uow:
                try:
                    await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
                finally:
                    await uow.rollback()

        task = None
        primary = None

        def retain(error, phase):
            nonlocal primary
            case.custody["diagnostics"].append(error)
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"event_cancellation_{phase}_secondary:{type(error).__name__}",
                )

        try:
            task = lockout_support._tracked_worker(production.factory, operation())
            await asyncio.wait_for(entered.wait(), 10)
            task.cancel()
            release.set()
        except BaseException as error:
            retain(error, "controller")
        finally:
            release.set()
            if task is not None:
                settlement_error = None
                try:
                    await lockout_support._settle_worker(
                        production.factory, task, release, primary
                    )
                except BaseException as error:
                    settlement_error = error

                # Completed operation failure precedes simultaneous settlement
                # failure when no earlier controller failure exists.
                if task.done() and not task.cancelled():
                    operation_error = task.exception()
                    if operation_error is not None:
                        retain(operation_error, "operation")
                if settlement_error is not None:
                    retain(settlement_error, "settlement")

                if primary is None:
                    try:
                        assert task.done()
                        with pytest.raises(asyncio.CancelledError):
                            await task
                    except BaseException as error:
                        retain(error, "assertion")

                if task.done():
                    try:
                        await asyncio.gather(task, return_exceptions=True)
                    except BaseException as error:
                        retain(error, "gather")

        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        assert await _accepted_event_stored(production, request.key) == ()
        assert await _accepted_event_stored(production, other.key) == unrelated

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

`retain` is a synchronous local exception reducer using existing custody diagnostics and note capability. It creates no worker, owner, authority, native resource, timeout or cleanup policy. `_cleanup_note` delegates to existing exception-safe `owner_cleanup_note`. There is exactly one settlement attempt and at most one gather. No shared support edits or imports are proposed.

## Ownership, exception and bounded-join proof

The sole accepted factory owns staging/read originals on the canonical controller. The separately tracked operation creates, enters, exits and closes its own actual original. `_settle_worker` unregisters that operation only after completion and release proof; its error path retains registration and cleanup error.

The real class-method patch inserts before thread-safe notification. Actual `task.cancel()` precedes release. Settlement repeats cancellation before its first await if needed; production `_terminal_call` already shields and drains its native-call task before propagating cancellation. Explicit rollback and actual exit/close occur on the operation task. Settlement precedes expected-cancellation observation, original gather, then unchanged target/unrelated byte oracles. Both original 10-second waits and existing canonical/settlement budgets remain unchanged.

There is no unfinished-task join before settlement. `.exception()` is nonblocking and done/non-cancelled guarded. Expected-cancellation `await task` follows `assert task.done()`. Gather receives the existing completed Task and creates no operation child. It may suspend for its callback; cancellation there is caught and retained, never retried or allowed to replace a selected primary. A first gather interruption becomes primary and prevents byte oracles.

A controller error is stored before settlement, which receives that exact primary and uses its existing cleanup retention. Without a controller error, a raised settlement error is held until completed-operation inspection selects any existing non-cancellation operation primary. The release failure remains in custody errors and is then retained/annotated as secondary. Normal task return after successful settlement fails the original expected-cancellation assertion. All selected errors are raised by identity after the final cleanup await.

If outer canonical cancellation interrupts settlement, native release already happened. Existing settlement retains cleanup failure and registration. A done child is inspected/gathered; an unresolved child is never joined or unregistered. Retained custody prevents false success. Outer canonical timeout can remain externally primary according to its unchanged contract; local error objects remain rooted in diagnostics. Eventual reclamation under arbitrary repeated cancellation would require separate lifecycle design and is not claimed.

## ROOT verification recommendation

Use the approved source/static route first. If ROOT is authorized for model execution, a deterministic controller-only model should drive this actual proposed orchestration with Task-shaped completions and controlled settlement/gather checkpoints. It must not replace the real-native test or be counted as native cancellation evidence. Explicitly release model checkpoints rather than waiting 10 seconds or changing budgets. Assert exception identity (`is`), diagnostic/error retention, worker registration, release-before-settle, exactly one settle and at most one gather:

| Case | Required outcome |
| --- | --- |
| Completed cancellation; successful release | No primary; cancellation oracle; gather; both byte oracles |
| Entered timeout/cancellation; child eventually cancelled | Same controller primary; release/settlement/gather; no byte oracles |
| Controller primary plus operation and/or settlement error | Controller identity wins; operation diagnostic; cleanup retained |
| Completed non-cancel operation error alone | Same operation exception surfaced/rooted; done-only gather |
| Operation error plus release-proof failure | Operation identity wins; release failure retained/noted; registration retained |
| Completed cancellation plus release-proof failure | Release error wins; gather; registration retained |
| Settlement timeout with unresolved child | Settlement error; no await-task/gather; registration retained |
| Settlement interrupted with unresolved child | Cancellation error retained; no join or retry; registration retained |
| Completed normal return; successful release | Expected-cancellation assertion fails; gather still attempted |
| Gather interruption with controller/operation/settlement/assertion primary | Existing primary identity preserved; gather error retained/noted; no retry |
| Gather interruption with no earlier primary | Gather error is exact primary; no byte oracles |
| Outer canonical timeout after local selection | Outer contract unchanged; every observed local error object remains rooted |

Then run the two exact real-native `kind` cases in ROOT's authorized stable SQL lane, preserving actual insert/notification/cancel/drain/rollback and both byte oracles. Model success does not establish real drain or rollback.

## Alternatives and scope

Reject raw task await/gather before settlement (unbounded), unconditional unresolved-child gather (bypasses gate), extra wrapper/cleanup Task (new child ownership), new timed wait or settlement retry (unneeded policy). No source file was edited and no Python/import/static/runtime/native/Git execution was performed for this revision. Sources reviewed: exact original and adjacent accepted tests, independent review, worker/canonical helpers, custody original registration/release/close, and production terminal-call/rollback/exit implementation.
