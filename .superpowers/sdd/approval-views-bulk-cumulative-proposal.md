# Exact proposal: phased cumulative approval-view support overflow

Status: source-only exact proposal; not applied or executed. Current source pin: `tests/integration/storage/test_owner_approval_views.py` `b5503d7257c3fdddeb1f3ce85e18983d74b5ef48a5eed07925a276b1f5337972`. The target original and every referenced helper were re-read unchanged after the nonoverlapping advance from the design-time `2ac4ec17…` pin. Design input: `approval-views-bulk-design.md` `0ba1b57ce4be0b6c2b38c30f9e26129b7e699190a5099c5294907675c2c01ad2`.

Replace only the complete singleton definition `test_cumulative_support_overflow_at_4097_uses_actual_signed_producers` with the block below. No import, shared helper, fixture, production, timeout, lifecycle, authority, registration or cleanup change is proposed. Preserve any concurrently accepted nonoverlapping source changes.

## Exact replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_cumulative_support_overflow_at_4097_uses_actual_signed_producers(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def compose() -> tuple[Any, Any]:
        h = await _accepted_owner_memory_harness(case)
        await _decide_child(h)
        producer = _accepted_producer(h)
        surface = SimpleNamespace(
            factory=h.factory,
            context=h.context,
            clock=h.clock,
            keys=h.keys,
            owner=SimpleNamespace(
                auth=SimpleNamespace(sessions=h.owner.auth.sessions),
            ),
            identity=SimpleNamespace(
                identity_services=SimpleNamespace(
                    consents=h.identity.identity_services.consents,
                ),
            ),
        )
        return surface, producer

    surface, producer = await lockout_support._canonical_await(case.factory, compose())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    def counts(tx: Any) -> tuple[int, int, int]:
        candidates = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM action_proposals)+"
            "(SELECT COUNT(*) FROM memory_proposals)"
        ).scalar_one()
        evidence_rows = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM action_approval_request_evidence)+"
            "(SELECT COUNT(*) FROM action_approval_event_evidence)+"
            "(SELECT COUNT(*) FROM memory_approval_request_evidence)+"
            "(SELECT COUNT(*) FROM memory_approval_event_evidence)"
        ).scalar_one()
        selected_support = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM prepared_mutations)+"
            "(SELECT COUNT(*) FROM authentication_grants)"
        ).scalar_one()
        return int(candidates), int(evidence_rows), int(selected_support)

    candidates, evidence_rows, selected_support = await lockout_support._canonical_await(
        case.factory,
        lockout_support._canonical_sql(case.factory, counts),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
    assert candidates <= evidence_rows < 4096
    assert selected_support >= 1

    # Every filler is staged through the real local-source and proposal
    # producers, which create its authenticated request envelope. No copied or
    # forged success evidence is used to reach the stage-1 support ceiling.
    remaining = 4096 - evidence_rows
    batch_index = 0
    while remaining:
        batch = min(remaining, 128)
        batch_index += 1

        async def stage_batch(batch_size: int) -> None:
            async with owner_original(case.factory) as uow:
                try:
                    for _ in range(batch_size):
                        await _stage_action_in_uow(
                            surface,
                            uow,
                            "budget",
                            producer=producer,
                        )
                    await uow.commit()
                except BaseException:
                    await uow.rollback()
                    raise
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert outcome.exit_complete and uow.terminal_release_complete

        try:
            await lockout_support._canonical_await(case.factory, stage_batch(batch))
        except BaseException as error:
            error.add_note(
                "owner_approval_cumulative_batch_failed:"
                f"index={batch_index}:size={batch}:remaining_before={remaining}"
            )
            raise
        require_owner_observation(case.custody)
        assert case.factory._active_owner is None
        remaining -= batch

    candidates, evidence_rows, selected_support = await lockout_support._canonical_await(
        case.factory,
        lockout_support._canonical_sql(case.factory, counts),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
    assert candidates <= 4096
    assert evidence_rows == 4096
    assert selected_support >= 1

    async def direct_support_overflow() -> None:
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        async with owner_original(case.factory) as uow:
            try:

                def load(tx: Any) -> None:
                    stage_one = views.load_approval_evidence_data(
                        tx,
                        surface.context.principal.household_id,
                        surface.clock.now(),
                    )
                    selection = views.approval_history_support_selection(
                        views.approval_history_snapshot_from_data(stage_one),
                        keys=_history_keys(surface),
                    )
                    assert selection[2] == 4096
                    assert any(selection[3:])
                    with pytest.raises(
                        ValueError,
                        match="owner_approval_snapshot_support_overflow",
                    ):
                        views.load_approval_support_data(tx, selection)

                await uow.run_sync(load)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, direct_support_overflow())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    async def full_reader_overflow() -> None:
        with pytest.raises(
            ValueError,
            match="owner_approval_snapshot_support_overflow",
        ):
            await _reader(surface).approvals(surface.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, full_reader_overflow())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
```

## Exact preservation

ROOT lint amendment: Ruff B023 rejected the loop closure over `batch` despite sequential immediate await. Pass the exact current batch as an explicit `batch_size` argument instead. This binds the same integer at call time; counts, transaction bodies and scheduling are unchanged. The original exact review requires a bounded applied amendment review before native execution.

- The original real `_decide_child` completes public preparation, signed WebAuthn verification, owner mutation and authenticated decision evidence before fillers. `_accepted_producer` creates the same real device/session once through the accepted owned sync path and exposes no engine.
- The three original count SQL expressions and integer conversion are literal. The seven original assertions remain in original order relative to setup, batching and reads: two initial, three final, then two selection assertions.
- `remaining = 4096 - evidence_rows`, `batch = min(remaining, 128)`, the same producer, one transaction per batch, real `_stage_action_in_uow`, commit-on-success and rollback-on-error are preserved. Each existing batch transaction is merely placed in its own settled canonical task. It is neither split nor merged; `remaining` changes only after commit, exit and release proof.
- The direct probe retains one connection/original for actual stage-one load, snapshot conversion, authenticated support selection and exact support-loader `ValueError`. The full reader retains its separate exact error and `ApprovalFilter(limit=1)`. Added outcome checks observe actual rollback/exit/release; they do not supply success.
- `batch_index` and its exception note are diagnostic only. It records the failing existing batch size and pre-commit remaining count; it does not add timing, retry, fallback or transaction mutation. A failed/uncertain batch is never retried.

## Narrow cross-phase surface and ownership proof

The only value returned from `compose` is `(surface, producer)`:

- `surface`: the existing factory, immutable request context, clock and exact key bundle, plus shape-only namespaces retaining only the existing owner-auth session service and consent service required by `_reader`.
- `producer`: the already accepted reference-only namespace with factory, identity, frozen `ActionMemoryRuntime`, clock, household UUID, actor UUID and session UUID.

It deliberately omits the legacy harness's `database`, engine, path and custody fields, its owner mutation runtime, the rest of the identity container, and proposal/private-key data not needed after composition. It contains no UoW, native connection, SQLAlchemy connection, Row/RowMapping, cursor, coroutine, task, event or cleanup callback.

Current helper field use is sufficient and no hidden engine-bearing harness is required:

- `_stage_action_in_uow(surface, ..., "budget", producer=producer)` calls `_action_draft`; the non-memory `budget` branch builds the draft solely from `producer`. Receipt issue, provenance attachment and proposal stage use `producer.runtime`. The `surface` is not dereferenced on this branch.
- `_history_keys(surface)` reads only `surface.keys.action_parameters`.
- `_reader(surface)` reads only `surface.context`, `factory`, `clock`, the exact full key bundle required by the production reader's type check, `owner.auth.sessions` and `identity.identity_services.consents`. The two shape-only namespaces expose no other owner/identity capability.
- Count/probe callbacks receive their transaction as a local argument and return only exact builtin integers or `None`.

The retained service objects are inactive composition references, not task-owned scopes. `ActionMemoryRuntime` is a frozen slots dataclass of services. `AsyncUnitOfWorkFactory` binds to the event loop, not permanently to a task; each original claims `_active_owner` on entry and clears it on release. Every original here is constructed, entered, committed/rolled back and closed by the same phase task. `_canonical_await` then settles that task and proves its recorded originals released. `require_owner_observation` plus `_active_owner is None` executes between phases. No UoW or original crosses a task boundary.

## Required review and gates

1. **Model review before source application.** Independently verify the complete original body, exact singleton matrix, all three SQL expressions, seven assertions, two exact error scopes, real decision/producer paths and 128-item transaction boundaries. Confirm that the narrow surface has exactly the six top-level fields shown, its owner/identity shapes expose only sessions/consents, and the producer remains engine-free at the source pin being applied.
2. **Static RED/GREEN.** RED must reject the legacy database fixture/body. GREEN must compare the complete original normalized for only the declared fixture, accepted composition/producer, ownership and phase substitutions; require one definition/one case, exact SQL/assert/error matrices, one commit per batch loop, no imports/helpers/direct engine/database/path, no new timeout, and exact equality of all other top-level nodes. Run Ruff check and format separately.
3. **Native prerequisites.** Source and static pins must be frozen. No other native process may be live. The runner retains the existing outer process timeout and scratch guard; each `_canonical_await` retains ten seconds. Run this singleton alone before any regression set.
4. **Native acceptance.** A pass must reach exactly 4096 evidence rows, settle every batch phase, observe direct support overflow and full-reader overflow, and complete fixture teardown. Record selected ID/count, source hash, terminal chunk/session/exit and warnings. A timeout, cancellation, batch-note failure, cleanup note, retained owner or teardown failure blocks acceptance.
5. **Failure handling.** Report the named phase; for a batch report its diagnostic index/size/remaining value and whether actual outcome/exit/release was established. Do not add timing instrumentation to accepted source, retry, subdivide a 128-item transaction, increase a cap, lower 4096, or continue to a regression run after uncertain state.

No runtime duration is predicted. Current fast-path timestamp formatting and prior snapshot timing are contextual only, not evidence that any phase passes. This proposal used only shell/JavaScript source reads and this Markdown write; no Python/import, static, native/test, Git, network or application-source action was performed.
