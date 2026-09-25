# Approval evidence cancellation: complete two-case candidate

**UNAPPLIED, source-only candidate requiring coherent base and independent review.** This replaces exactly the existing action/memory parametrized cancellation definition; it does not approve the forthcoming fixture phase or whole 29-case batch. No Python/import/runtime/static/source operation was performed. Baseline producer: `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`.

## Prerequisite contract

The provisional phase is `guest_identity_services_only_inputs`, not `guest_identity_base`. The latter already fixes the identity composition with the wrong action-handler setting for this batch and is not an accepted substitute.

Forthcoming `async _accepted_action_memory_production(case)` must be reviewed/applied coherently. Called inside the outer canonical worker, it synchronously composes the actual accounting, full identity with `action_authorities_installed=True`, and full action-memory runtime on the sole observed factory **before its first await/seed original**; only then does it perform its accepted canonical committed seed. It returns `factory`, `runtime`, `clock`, `household`, `actor`, `session` and the other reviewed batch fields. No new factory, registry reopening after entry, native owner or local closer is permitted. The candidate deliberately cannot run until that contract exists and is approved. Do not run a manufactured missing-helper RED or the legacy `production` fixture.

The existing `_accepted_action_attach` is reused unchanged for the action-only actual source receipt/commit. `_accepted_action_sealed` is not needed: adding it would change this test's reads.

## Exact import change

Retain all existing imports, including `asyncio`, `threading`, `SimpleNamespace`, `pytest`, the real repository class and module-qualified `lockout_support`. Add the read-only coroutine-state inspector and expand the custody import:

```diff
 from datetime import timedelta
+from inspect import getcoroutinestate
 from types import SimpleNamespace
-from tests.fixtures.owner_lockout_custody import owner_original
+from tests.fixtures.owner_lockout_custody import (
+    owner_cleanup_note,
+    owner_original,
+    require_owner_originals_released,
+)
```

## Complete decorated definition

Replace from the original `@pytest.mark.asyncio` immediately preceding `test_cancellation_after_actual_evidence_write_rolls_back_request` through the end of that definition. The following next decorated function is `test_async_existing_request_authenticates_after_primitive_worker_transfer`; leave it unchanged.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_cancellation_after_actual_evidence_write_rolls_back_request(lockout_case, namespace):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        original = ApprovalEvidenceRepository.put_request_in_tx
        callback_errors = []

        def pause_after_write(self, tx, value):
            try:
                original(self, tx, value)
                loop.call_soon_threadsafe(entered.set)
                if not release.wait(5):
                    raise TimeoutError("evidence cancellation gate timed out")
            except BaseException as error:
                callback_errors.append(error)
                raise

        # Independent patch: never enrolled in the shared fixture's later undo.
        patch = pytest.MonkeyPatch()
        task = None
        stage_coroutine = None
        creation_attempted = False
        primary = None
        try:
            patch.setattr(ApprovalEvidenceRepository, "put_request_in_tx", pause_after_write)
            stage_coroutine = service.stage(draft, context)
            creation_attempted = True
            task = lockout_support._tracked_worker(production.factory, stage_coroutine)
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            if callback_errors:
                raise callback_errors[0]
        except BaseException as error:
            primary = error
            raise
        finally:
            release.set()
            try:
                if creation_attempted and task is None:
                    raise RuntimeError("approval_evidence_child_creation_ownership_unresolved")
                if task is not None:
                    await lockout_support._settle_worker(
                        production.factory, task, release, primary
                    )
                    if not task.done():
                        raise RuntimeError("approval_evidence_cancellation_child_unresolved")
                    require_owner_originals_released(case.custody, worker=task)
                    if not task.cancelled():
                        child_error = task.exception()
                        if child_error is not None and child_error is not primary:
                            case.custody["diagnostics"].append(child_error)
                            if primary is not None:
                                owner_cleanup_note(
                                    primary,
                                    "approval_evidence_child_secondary:"
                                    f"{type(child_error).__name__}",
                                )
                patch.undo()
            except BaseException as cleanup:
                retained = RuntimeError("approval_evidence_cancellation_cleanup_retained")
                retained.__dict__["test_retention"] = SimpleNamespace(
                    patch=patch,
                    worker=task,
                    stage_coroutine=stage_coroutine,
                    coroutine_state=(
                        None if stage_coroutine is None else getcoroutinestate(stage_coroutine)
                    ),
                    callback_errors=callback_errors,
                    cleanup=cleanup,
                )
                case.custody["errors"].append(retained)
                if primary is None:
                    raise retained from cleanup
                owner_cleanup_note(
                    primary,
                    "approval_evidence_cancellation_cleanup_secondary:"
                    f"{type(cleanup).__name__}",
                )
            finally:
                for callback_error in callback_errors:
                    case.custody["diagnostics"].append(callback_error)
                    if primary is not None and callback_error is not primary:
                        owner_cleanup_note(
                            primary,
                            "approval_evidence_callback_secondary:"
                            f"{type(callback_error).__name__}",
                        )

        async with owner_original(production.factory) as uow:
            for table in (f"{namespace}_proposals", f"{namespace}_approval_request_evidence"):
                assert (
                    await uow.run_sync(
                        lambda tx, table=table: tx.exec_driver_sql(
                            f"SELECT COUNT(*) FROM {table}"
                        ).scalar_one()
                    )
                    == 0
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

## Retention semantics needing explicit review

The original real method is always called before notification and the original native release wait. The hook adds only actual exception retention/re-raise, not a replacement result. `callback_errors` is written by the actual synchronous callback and read after terminal settlement on the normal path. The same mutable list is retained on an unresolved path so a subsequently arising callback error remains rooted. No callback-held SQL/UOW object is returned through `run_sync`.

`pytest.MonkeyPatch()` is independent and has no automatic fixture/context-manager undo. Its actual undo runs only after the child is done and its original-release check succeeds; if creation was never attempted, no child owns a patched native operation and undo is safe. If `_tracked_worker` raises before returning, actual adoption/registration is unknown: retain the constructed real stage coroutine, its observed state, patch and failure, and do not undo or close it. Even `CORO_CREATED` does not prove that no task adopted it. There is deliberately no task-factory recovery framework, speculative close, manual tracked-list mutation or manufactured ownership proof. The same terminal rule applies after outer orchestration cancellation. No class patch is restored merely because `_settle_worker` returned with a primary.

The local `RuntimeError.test_retention` object retains only test bookkeeping references: actual patch, child, constructed coroutine/state, error list and actual cleanup exception. It is appended to the existing custody errors, not a new owner/cleanup capability, success flag or alternate close route. On failed proof the patch remains installed and error/worker retention prevents normal custody acceptance; do not continue with another native case or clear this state as cleanup. ROOT must adjudicate this intentionally fail-closed diagnostic behavior before application. On successful proof, undo precedes readback and eventual accepted owner finalizer.

Unexpected primary exceptions retain their identity via bare re-raise. Cleanup failures are rooted and added as notes rather than replacing that primary; without a primary, retained cleanup is raised with the real failure as its cause. `_settle_worker` still controls its actual tracked-record removal and ten-second bound; this candidate never removes a retained worker itself. Terminal non-cancelled child exceptions are retrieved and preserved as diagnostics when distinct from the primary. Callback failures are likewise retained; a failure otherwise hidden behind expected `CancelledError` is explicitly raised after the actual task terminates, not counted as a passing cancellation.

There is no unbounded pre-settlement gather. The exact public stage await remains the original oracle; both existing outer canonical and inner settlement limits are unchanged. `release.set()` runs before settlement on all paths. A ten-second canonical cancellation does not authorize factory/native close, patch restoration or manufactured terminal success.

## Preserved obligations / declared test-only differences

- Exactly two original cases, same `("action", "memory")` order; same context/draft branch/service branch and action-only committed keyed source.
- Same real post-write method, thread-safe notification, `release.wait(5)`, entered `wait_for(..., 5)`, gate TimeoutError text, cancellation/release order and `pytest.raises(asyncio.CancelledError)`.
- Same two SQL COUNT expressions, zero assertions and one explicit rollback in the same read original. Only its ownership wrapper changes from bare factory to the actual accepted `owner_original`.
- Real public service-owned staging/commit boundary stays unchanged; the test cancellation prevents reaching commit. Neither service is replaced with caller-owned staging, a fake repository or an injected factory.
- New test-only changes are explicit task tracking, bounded release proof, independent conditional patch restoration and retained primary/secondary diagnostics. These strengthen honest failure handling without changing product cancellation/rollback policy.
- Base composition, source seed clock/key/label choices and full-runtime registration remain separately reviewed prerequisites. This candidate alone neither enables them nor validates the whole batch.

## ROOT-only verification after coherent acceptance

Read/compare original method delegation, exact two namespace parameters, both five-second constants and original query/assert/rollback text. Confirm helper composition occurs before first original and uses actual identity `action_authorities_installed=True`. Independently review partial patch installation, pre-enter service failure, callback timeout racing cancellation, outer canonical cancellation, unresolved child and original-release failure paths; no added parameter matrix or fabricated failure result is proposed.

Then ROOT may apply the coherent fixture/helper/test slice and run exactly the existing two expanded cases under accepted custody. Preserve any genuine setup/producer/settlement/teardown failure; no missing-helper RED, legacy runtime, full mixed-module selection or cleanup-success assumption. This author ran no test and makes no native/static/collection success claim.

## R1 review correction

Initial `c71a4560` constructed the stage coroutine inline. Independent review correctly identified that a no-return `_tracked_worker` failure could drop that coroutine and restore the patch without knowing whether task creation adopted it. The successor roots the coroutine first, records whether creation was attempted, and retains unknown creation outcomes with the actual state observation. No assumption about a custom task factory or allocation failure is used to authorize cleanup; normal returned-task behavior is unchanged. This is a source correction, not an executed failure-control result.
