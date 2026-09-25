# Exact proposal: full projected deadline gates an empty filtered publication

Status: source-only exact proposal; not applied or executed. Scope is exactly the singleton `test_full_projected_pending_deadline_gates_empty_filtered_publication`. Current views source: `d72635404d06701dafdcc5e928fc966f3f47272e2581dfdebd1da558b3468697`; this target original and `_exit_after_gate`/`_finish_pending_tasks` were re-read unchanged through the nonoverlapping advances from the initial `b5503d72…` inspection. Worker/custody helpers remain pinned `17f33038…` / `329785fb…`. Concurrency design: `approval-views-concurrency-design.md` `dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1`.

Replace only the complete definition below. No import, helper, fixture, production, timeout, lifecycle, authority, registration or shared cleanup change is proposed. Preserve concurrent nonoverlapping accepted work.

## Exact annotated replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_full_projected_pending_deadline_gates_empty_filtered_publication(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)

        # Fetch the same setup-persisted scalar before reader launch. The later
        # reader is read-only and no writer can change this proposal deadline.
        deadline = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                (str(h.proposal_id),),
            ).scalar_one(),
        )
        boundary = parse_utc_storage(deadline)

        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            return await _exit_after_gate(
                original_exit,
                self,
                args,
                release,
                entered=entered,
            )

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(
                    h.context,
                    ApprovalFilter(state="approved", kind="provider"),
                ),
            )
            await asyncio.wait_for(entered.wait(), 2)
            # The filtered page is empty, but the excluded pending child deadline
            # belongs to the full projected publication boundary.
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            # Observe completion without cancelling the reader on controller
            # interruption. The outer canonical wait retains its ten-second bound.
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
            if phase == "operation" and isinstance(error, PermissionError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"projected_deadline_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(PermissionError):
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Preserved test event and prelaunch scalar resolution

The original SQL text, parameter and `parse_utc_storage` call are unchanged. Only their position moves: immediately after genuine accepted setup and before the reader child is launched. `_canonical_sql` allocates one owned original on the canonical controller task, runs the scalar query in the native worker, rolls back, exits and proves terminal release; only the detached exact string crosses that boundary.

This relocation does not weaken the oracle:

- `h.proposal_id` names the setup-persisted pending child proposal.
- After setup, this test launches only `SqlOwnerApprovalReader.approvals`; its path is read-only and rolls back. There is no proposal writer between prefetch and publication.
- The patched exit still pauses the real reader after its actual rollback/exit path begins. Only after the original two-second `entered` gate succeeds does the test move the clock to the prefetched exact deadline and release exit.
- The public call retains `ApprovalFilter(state="approved", kind="provider")`; the page remains empty while the excluded pending child deadline belongs to the reader's full projected publication boundary. The unchanged production reader must still deny publication with `PermissionError` after exit.

Keeping the legacy scalar read inside the pause would require a direct sync connection while the reader original is outstanding. `owner_sync_connection` correctly rejects that global-observation violation, and no accepted overlapping sync seam exists. Prefetching a stable scalar is therefore the smallest ownership-correct change; it does not infer a constant, introduce a writer, relax custody or add authority.

## Task ownership and outcome precedence

The public reader remains allocated and closed by production on its registered reader child; no test-owned wrapper original is added. Normal completion is observed with non-cancelling `asyncio.wait`, bounded by the unchanged outer canonical ten-second wait. The original two-second `wait_for(entered.wait(), 2)` is literal. No second timeout or unbounded gather is added.

All paths release the gate before the child's one and only `_settle_worker` call. Only `controller_error` is passed to settlement. After that attempt, and only when `task.done()` is true, `task.result()` captures the real child result/exception even if the controller failed earlier. This prevents settlement's `task.exception()` observation from erasing the exceptional child outcome.

The accepted consent reducer is retained exactly in structure: controller, operation and locally caught settlement objects are appended to custody diagnostics; `controller_error` starts primary; an expected operation `PermissionError` is excluded from primary selection; the first remaining actual object wins by identity and later distinct objects add cleanup notes; the winner is re-raised with its original traceback. When a controller primary exists, `_settle_worker` itself retains cleanup failure in custody errors and notes that primary rather than re-raising into `settlement_error`; absence of a local settlement object is not interpreted as successful cleanup.

Only after this cleanup/reducer path succeeds does the original `pytest.raises(PermissionError)` oracle inspect the captured child outcome. Successful publication therefore fails as did-not-raise; unexpected cancellation/error is raised as its actual object; and a matching denial cannot hide settlement failure. Settlement is never used to manufacture the expected denial because normal flow observes completion before calling it.

The old `_finish_pending_tasks` path is intentionally not combined with tracked settlement. The shared helper and its independent tests remain unchanged.

## Required review and gates

1. Independently compare the entire original: singleton matrix, exact SQL/argument/parser, exit wrapper, filter, two-second entered wait, clock mutation position, gate release and `PermissionError` oracle. Confirm the only semantic relocation is the stable scalar read before launch.
2. Static RED/GREEN must require one tracked reader and exactly one settlement site, one canonical outer exercise, the literal SQL/filter/two-second gate, non-cancelling normal completion observation, all-path release, done-only post-settlement `task.result()` capture, and the exact consent-style three-phase reducer before the expected-error oracle. Require no direct engine/database connection, direct original, new timeout, `_finish_pending_tasks`, import/helper edit or unrelated top-level change. Run Ruff check and format separately.
3. Before native execution, freeze source/static pins and ensure no other native process is live. Run this singleton alone under the existing process guard and unchanged outer ten-second cap.
4. Runtime acceptance requires the selected singleton to pass, terminal exit zero, real fixture teardown, and no custody/settlement diagnostic. Record exact selector/count, source hash, terminal chunk/session, duration and warnings. A timeout, cancellation, wrong exception, settlement failure or teardown failure blocks acceptance and must not be retried after uncertain cleanup.

No timing result is predicted or claimed. This proposal used only shell/JavaScript source reads and this Markdown write; no Python/import, static, native/test, Git, network or application-source action was performed.
