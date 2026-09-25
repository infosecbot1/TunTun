# Remaining approval-views bulk cases: bounded migration design

Source pin: `tests/integration/storage/test_owner_approval_views.py` `2ac4ec1704c2318c8b16d25d514493a497d0b20b7d179a3cee3eef4960b4747e`.

This is a source-only design for exactly two existing singleton definitions:

1. `test_candidate_overflow_at_4097_fails_before_support_loading`
2. `test_cumulative_support_overflow_at_4097_uses_actual_signed_producers`

No count, batch size, commit boundary, loader, oracle or ten-second canonical limit may change. No new timeout, lifecycle, factory, authority, registration, cleanup primitive, fake producer/loader, copied signed-success evidence or production change is needed.

## Decision

**Candidate overflow fits one canonical exercise structurally.** Its genuine initial stage, one indivisible bulk transaction and one reader transaction are bounded source operations. The reader must fail while the actual stage-one loader is active, before selection or support loading. A runtime gate still decides ten-second feasibility; source inspection supplies no duration promise.

**Cumulative signed support requires an explicitly reviewed finite-phase schedule before its first run.** It performs genuine signing/staging until exactly 4096 evidence rows, in up to 32 already-distinct transactions of at most 128 items, and then performs both a direct authenticated support-overflow read and the full reader negative. Collapsing those operations under one canonical ten-second worker is not justified by source. The accepted snapshot bulk evidence is only a warning, not a timing surrogate: a different signed bulk setup completed before its later read exceeded the cap. The views workload must be measured on its own.

Current `utc_storage` uses the `datetime.isoformat` path for the 2026 timestamps used here rather than the year-under-1000 `strftime` compatibility path. That removes a known formatting cost but does not establish whole-case completion time.

## Exact safe replacement: candidate overflow

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_candidate_overflow_at_4097_fails_before_support_loading(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_stage_one = views.load_approval_evidence_data
        original_support = views.load_approval_support_data
        original_selection = views.approval_history_support_selection
        stage_one_started = False
        stage_one_completed = False
        selection_called = False
        support_called = False

        def observed_stage_one(*args: Any, **kwargs: Any) -> Any:
            nonlocal stage_one_started, stage_one_completed
            stage_one_started = True
            result = original_stage_one(*args, **kwargs)
            stage_one_completed = True
            return result

        def observed_selection(*args: Any, **kwargs: Any) -> Any:
            nonlocal selection_called
            selection_called = True
            return original_selection(*args, **kwargs)

        def observed_support(*args: Any, **kwargs: Any) -> Any:
            nonlocal support_called
            support_called = True
            return original_support(*args, **kwargs)

        monkeypatch.setattr(views, "load_approval_evidence_data", observed_stage_one)
        monkeypatch.setattr(views, "approval_history_support_selection", observed_selection)
        monkeypatch.setattr(views, "load_approval_support_data", observed_support)
        draft = await _accepted_stage_action(h, "budget")

        def seed_overflow(tx: Any) -> None:
            baseline_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert 1 <= baseline_candidates < 4097
            persisted_columns = tuple(
                str(row[1])
                for row in tx.exec_driver_sql("PRAGMA table_xinfo(action_proposals)").all()
                if row[1] != "id" and row[6] == 0
            )
            source = dict(
                tx.exec_driver_sql(
                    f"SELECT {','.join(persisted_columns)} FROM action_proposals WHERE id=?",
                    (str(draft.proposal_id),),
                )
                .mappings()
                .one()
            )
            # Bounded-source negative: these copies deliberately have no success evidence.
            columns = ("id", *persisted_columns)
            for _ in range(4097 - baseline_candidates):
                values = tuple(
                    str(uuid4()) if name == "idempotency_key" else source[name]
                    for name in persisted_columns
                )
                tx.exec_driver_sql(
                    f"INSERT INTO action_proposals ({','.join(columns)}) VALUES "
                    f"({','.join('?' for _ in columns)})",
                    (str(uuid4()), *values),
                )
            exact_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert exact_candidates == 4097

        await lockout_support._canonical_sql(case.factory, seed_overflow, commit=True)
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))
        assert stage_one_started is True
        assert stage_one_completed is False
        assert selection_called is False
        assert support_called is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The callback preserves the original single committed bulk transaction and every SQL expression, argument, UUID rule and count assertion. Mapping/Row data remains in the native callback and it returns `None`. The accepted genuine stage replaces only the legacy stage. The reader and four instrumentation oracles are literal originals.

If this case reaches the canonical cap, stop after settlement/release proof. Do not split the bulk transaction, lower 4097, use `executemany`, raise the cap or interpret an eventual post-timeout completion as a pass. A later phase design may separate the already-distinct stage, bulk commit and reader transactions, but only after actual phase evidence; it must never subdivide the bulk commit.

## Required finite phases: cumulative signed support

Do not apply a one-wrapper mechanical replacement. Preserve the original operation order with these sequential phases, each invoked through unchanged `lockout_support._canonical_await(case.factory, phase())` and completely settled before the next:

1. **Composition/decision/producer phase.** Build `_accepted_owner_memory_harness(case)`, complete the unchanged real `_decide_child`, and call `_accepted_producer`. Retain only an explicitly narrow test-local surface containing the existing factory, context, clock, keys, owner and identity services plus the accepted producer. Do not retain/expose `h.database`, an engine, path, connection, UoW, Row or cursor across phases. The accepted producer already contains no engine.
2. **Initial count phase.** Use `lockout_support._canonical_sql(factory, count_callback)` to return only the exact three integer counts. Preserve `candidates <= evidence_rows < 4096` and `selected_support >= 1`.
3. **One phase per existing batch transaction.** Compute the unchanged `remaining = 4096 - evidence_rows`. For each `batch = min(remaining, 128)`, enter exactly one `owner_original(factory)`, call unchanged `_stage_action_in_uow` exactly `batch` times with kind `"budget"` and the same accepted producer, then commit. Preserve the original rollback-on-error path. After exit, assert committed outcome, completed exit and terminal release before decrementing `remaining`. Do not merge batches, split a 128-item transaction, retry an uncertain commit or substitute `_accepted_stage_action`, whose one-item commit would change the original boundary.
4. **Final count phase.** Repeat the same detached integer callback and preserve `candidates <= 4096`, `evidence_rows == 4096`, and `selected_support >= 1`.
5. **Direct support-overflow phase.** On one `owner_original`, run the actual stage-one loader, snapshot conversion and authenticated support selection. Preserve `selection[2] == 4096`, `any(selection[3:])`, and exact `ValueError("owner_approval_snapshot_support_overflow")` from the real support loader. Roll back unconditionally; assert actual rollback, exit and release after the expected loader failure. Nothing from the native callback may escape except detached scalar counts if needed for assertions.
6. **Full-reader phase.** In a final canonical worker, call the unchanged real reader with `ApprovalFilter(limit=1)` inside the exact support-overflow `ValueError` match. Finish with `require_owner_observation(case.custody)` only after this worker settles.

This schedule changes no database transaction boundary: composition helpers retain theirs; every original 128-item batch remains one commit; counts remain rollback-only reads; direct support probing and the production reader retain separate originals. The only new boundaries are worker settlement points between already-completed transactions. Sequential worker ownership is compatible with custody because each original is allocated and closed by its current phase task; no original is handed between tasks.

The narrow cross-phase surface needs exact independent review before application. It must be a reference-only view of already accepted services and identifiers, not a reconstructed graph or new capability. If the existing helpers require an engine-bearing harness in a later phase, stop: do not pass the full harness or add an engine field merely to make the split convenient. Instead transcribe the budget draft inputs into the narrow surface or keep the dependent operation in the composition phase.

## Runtime gates and uncertainty

- Run the candidate-overflow singleton alone first. Record whether the bulk commit completed, whether stage one started without completing, and whether selection/support remained uncalled. A timeout is a failure even if SQL later returns.
- For cumulative support, initially run only the composition, one representative 128-item batch, and terminal custody proof if ROOT needs feasibility evidence. Do not infer all 32 batches from that timing. Then run the exact full phased case.
- Each phase retains the existing ten-second cap. Failure evidence must identify the current phase/batch index and whether its transaction committed or rolled back, without adding timing probes or source instrumentation to the accepted implementation.
- The snapshot bulk timing evidence demonstrates that setup and authenticated reads can consume separate substantial intervals; it does not predict these views durations. `utc_storage`'s fast path likewise is not a performance guarantee.
- Any single 128-item batch, indivisible 4097 seed transaction, support probe or full reader that reaches the cap blocks acceptance. No extra phases can split those atomic operations without a new reviewed design.

## Preservation checklist

- Candidate test: exact 4097 count; one real budget stage; exact persisted-column discovery; one bulk commit; actual loader failure; started true/completed false/selection false/support false.
- Cumulative test: real child decision; exact 4096 signed evidence rows; same producer; batch `min(remaining, 128)` and original commit/rollback per batch; all seven count/selection assertions; direct support-loader error and full-reader error with exact message.
- Both: accepted singleton fixture, same factory, final custody observation, no direct engine connection, no clock substitution, no count reduction, no new timeout/cleanup/lifecycle/authority, and no unrelated source change.

This design used only shell/JavaScript source and artifact reads plus this Markdown write. No Python/import, static, native/test, Git, network or application-source action was performed.
