# Approval revocation-history migration design

Source-only design and inventory for the remaining legacy-production consumers in `tests/integration/storage/test_action_approval_revocation_history.py`. This is not implementation or execution authorization. ROOT alone may edit Python/imports or run static/native verification.

## Pins

- Current module SHA256: `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3`.
- Accepted production/helper provider `tests/integration/storage/test_owner_approval_evidence_producers.py`: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Ownership source `tests/fixtures/owner_lockout_custody.py`: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Canonical source `tests/owner_lockout_support.py`: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Consumed foreign-authority seed source `tests/integration/actions/test_external_execution.py`: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Consumed transaction-level subject seed source `tests/integration/data_lifecycle/test_export_delete.py`: `85aaafe34c17b651bda9cf60b801fbb741646fe4e84b0dfc46e4c40ddc2404b3`.

## Verified inventory

The module has seven test definitions. `test_invalid_selector_inputs_are_rejected_before_sql` is already production-independent: its eight `(overrides, error)` cases use `_NoSqlTx` and remain unchanged. The remaining six definitions are the previously reported 11 legacy-production cases:

| Definition | Exact matrix in source order | Cases | Route |
| --- | --- | ---: | --- |
| `test_exact_scope_generation_and_status_selection_without_backfill` | none | 1 | Separate foreign-authority seed review |
| `test_production_identity_builder_injects_matching_action_closure_keys` | none | 1 | Separate builder/credential seed review |
| `test_threshold_above_sqlite_integer_max_preserves_positive_integer_domain` | threshold(`2**63`, `2**80`) | 2 | Next owned batch |
| `test_selected_format_one_integrity_failure_rolls_back_all_closures` | damage(`missing`, `bad_mac`, `crosslink`, `source_drift`, `generation_drift`) | 5 | Next owned batch |
| `test_elapsed_but_still_pending_request_is_not_silently_excluded` | none | 1 | Next owned batch |
| `test_existing_first_decision_and_first_closure_are_byte_preserved` | none | 1 | Next owned batch |
| **Legacy total** | | **11** | |

The added indirect `lockout_case` value would not multiply case counts. Preserve both existing parameter value sequences exactly.

## Consumed graph and capability decision

The legacy `production` fixture builds the same identity/action-memory composition family but owns a separate engine/factory lifecycle. Its local consumers are:

- `_stage`: optional generation update and commit through a direct legacy original; pure `support._context_for` and `support._action`; legacy `support._attach`; the real public `action_proposals.stage`; legacy `support._sealed`; pure authenticated `support._open`; then the exact staged/request generation assertions.
- `_stored`: direct `h.engine.connect()` followed by `_snapshot`. `_snapshot` already fully materializes a detached three-tuple of row tuples.
- `_close`: one `uow.run_sync` call invoking the real `SqlActionApprovalClosureWriter.close_pending_actor_requests_in_tx`; it is already caller-UoW-shaped and remains unchanged.
- `_opened_events`, `_writer`, and `_snapshot`: synchronous data/authentication helpers with no lifecycle ownership; retain them unchanged.
- The first complex definition additionally consumes transaction-level `_insert_lifecycle_subject`, engine-owning `_seed_owner_authority`, direct engine begin/connect, and `SimpleNamespace` views.
- The builder definition additionally consumes `production.identity.transactional_subject_revocation_handlers["action_authorities"]`, direct credential seeding, and direct credential readback.

Existing accepted capability is sufficient for all 11 cases. Use one `guest_identity_services_only_inputs` case, one genuine `support._accepted_action_memory_production(case)` inside one `lockout_support._canonical_await(case.factory, exercise())`, `owner_original(production.factory)` for every direct original, and `require_owner_observation(case.custody)` after the canonical exercise. That accepted production already constructs `build_task1_identity_container(..., action_authorities_installed=True)`, exposes it as `production.identity`, shares the exact factory with the action-memory runtime, and installs the real action-authority revocation handler. No new authority, factory, repository facade, lifecycle primitive, engine proxy, retry, timeout, or cleanup policy is required.

Implementation will need the existing lockout-support and custody imports, but must retain all current legacy helpers/import exports until the two deferred definitions are migrated. Do not rewrite `_close`, `_snapshot`, `_opened_events`, or `_writer`.

## Exact local accepted counterparts for the next batch

Add counterparts beside the legacy helpers; do not change the legacy versions yet.

```python
async def _accepted_stage(h, *, generation=None, actorless=False):
    if generation is not None:
        async with owner_original(h.factory) as uow:
            changed = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=? WHERE id=?",
                        (generation, str(h.actor)),
                    ).rowcount
                )
            )
            assert changed == 1
            await uow.commit()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
    context = support._context_for(h, actorless=actorless)
    draft = support._action(h, "sensitive_change" if actorless else "budget")
    await support._accepted_action_attach(h, draft, context)
    staged = await h.runtime.action_proposals.stage(draft, context)
    sealed = await support._accepted_action_sealed(h, "action", draft.proposal_id)
    request = support._open(sealed)
    assert request.key.request_id == staged.proposal_id
    if generation is not None:
        assert request.actor_authority_generation == generation
    return staged, request, sealed


async def _accepted_stored(h):
    async with owner_original(h.factory) as uow:
        try:
            snapshot = await uow.run_sync(_snapshot)
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return tuple(snapshot)
```

The stage counterpart retains the original generation update, row-count assertion, real commit, public staging call, authenticated sealed read, and both result assertions in their original order. It changes only the ownership routes to the existing accepted counterparts. The stored counterpart executes the exact `_snapshot` callback, unconditionally rolls back, proves exit/release, and returns only its already detached triplet; no row, cursor, connection, UoW, or engine escapes.

## Next smallest coherent batch: four definitions / nine cases

Migrate the threshold, integrity-failure, elapsed-pending, and existing-decision definitions together. For each definition:

1. Add the single indirect `lockout_case = "guest_identity_services_only_inputs"` decorator and replace `production` with `lockout_case` in the signature while preserving its existing parameter decorator and value order.
2. Set `case = lockout_case`; place the entire original body inside `exercise`, preceded only by `production = await support._accepted_action_memory_production(case)` and `h = production`.
3. Replace each `_stage` call with `_accepted_stage`, each `_stored` call with `_accepted_stored`, and each `async with h.factory()` with `async with owner_original(h.factory)`. Leave `_close`, `_snapshot`, `_opened_events`, repository calls, SQL callbacks, exception scopes, commits, rollbacks, and every assertion byte-for-byte otherwise.
4. Await exactly one `lockout_support._canonical_await(case.factory, exercise())`, then call `require_owner_observation(case.custody)`.

Exact per-definition preservation:

- **Threshold / 2 cases:** retain generation `2**63 - 1`, the two oversized thresholds, pre-close full baseline, `after[:2] == baseline[:2]`, single opened closure, exact key/commitment/proposal assertions, unconditional rollback, and full post-rollback snapshot equality.
- **Integrity failure / 5 cases:** retain both staged requests, full baseline, the exact five corruption branches and SQL, in-transaction damaged snapshot and `damaged != baseline`, the unchanged `(TypeError, ValueError, PermissionError)` scope around `_close` only, the deliberately limited post-failure `[:2]` comparison, unconditional rollback, and full post-rollback baseline equality. Do not invent an event-row-order or partial-insert oracle.
- **Elapsed pending / 1 case:** retain `closed_at = request.expires_at + 1 second`, all source/request byte comparisons, the exact pending-status cell oracle, opened closure timestamp, rollback, and full baseline equality.
- **Existing first decision/closure / 1 case:** retain construction of the exact decision and real repository. The first direct original becomes `owner_original` but still performs the real `put_decision_in_uow` then real commit with no added rollback. The second direct original retains its `try/finally` rollback, both `_close` calls and timestamps, exact stored decision bytes, authenticated decision equality, idempotent full snapshot equality after the second close, unchanged source/request bytes, pending status, and exact sealed request read. Finish with full post-rollback baseline equality.

This batch is coherent because it needs only the two local accepted counterparts above plus the already accepted production/canonical/owner APIs. It contains no direct engine consumer, foreign authority seed, or identity credential seed.

## Deferred one-case definitions and unresolved choices

### Exact scope/generation/status selection

All selection, configuration, receipt, closure, admission-failure, and final full-byte oracles remain valid under existing capability, but every direct engine interval must first be made caller-owned:

- `_insert_lifecycle_subject` is already transaction-level and can run unchanged inside an owned `run_sync` callback followed by a real commit.
- `configure`, `_snapshot`, and all reads can use the same owned transaction patterns as the next batch.
- `_seed_owner_authority` is not transaction-level: it accepts an `Engine` and opens its own `engine.begin()`. Do not pass `case.custody["engine"]` to it and do not expose an engine on accepted production.

Before exact proposal, choose one of two source-equivalent data routes: (a) add a local transaction-level accepted counterpart preserving `_seed_owner_authority`'s exact household/device/session/subject/current-owner rows, `_NOW` timestamps, and `_OWNER_GENERATION`, then invoke it through an owned committed original; or (b) explicitly approve reuse/generalization of the existing `_accepted_snapshot_seed_other_household` pattern while proving any timestamp/generation differences cannot weaken this test. Route (a) is the safer exact-preservation choice. This is a test-data helper choice, not a new authority or lifecycle capability.

The final migration must preserve the exact excluded tuple, baseline timing, legacy evidence deletion then marker update, expired update, real receipt add/transition, `after[:2]` equality, exact closure set and fields, all negative membership checks, pending status, current-authority `PermissionError` scope, rollback, and complete post-rollback snapshot equality.

### Production identity builder / matching closure keys

The accepted production already exposes the matching real builder and handler, so no new authority is needed. The unresolved exact proposal choice is only whether the credential insert and baseline/final credential reads use a small local owned helper or inline `owner_original` callbacks. Prefer inline owned callbacks to preserve the current SQL and byte tuples without adding a public helper. The insert must really commit before the baseline; the handler call and both after-state reads must remain in one owned original followed by unconditional rollback; final evidence and credential bytes must be read through separate rolled-back owned originals.

Preserve the exact credential fields, key id, verifier bytes, request generation, baseline timing, selected `action_authorities` handler, revoke arguments/reason/time, closure key/commitment/time assertions, auth `(0, utc_storage(now))` assertion, rollback, and both complete post-rollback evidence/auth comparisons. The accepted builder includes additional owner-lockout composition, but the test must continue selecting the exact handler from `production.identity`; no substitute or fake handler is allowed.

## Limits

No source, import, Git, static-analysis, native-test, or runtime action is authorized by this document. Do not change the eight pre-SQL validation cases, legacy helper bodies, matrix order, SQL text, exception scopes, commit/rollback order, full-byte comparisons, or public staging/revocation calls.
