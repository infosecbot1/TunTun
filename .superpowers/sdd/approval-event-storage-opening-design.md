# Event-storage opening migration — source design and exact proposal

**Recommendation: migrate the first3 original definitions together, preserving all13 original cases.** Existing accepted full action-memory composition, public staging, sealed reads and owned originals suffice. No new factory, owner/lifecycle capability, production authority or shared helper change is needed.

Source-only artifact: no Python/imports/statics/pytest/native/Git or source edits performed. ROOT alone may review, authorize and apply this proposal. Snapshot/performance work is untouched.

## Recount correction

Fresh bounded source recount gives **26 definitions / 149 source-expanded cases**, not146. The earlier inventory lost the two2-value decorators of `test_original_pair_read_returns_authenticated_original_without_writes` because its decorator block starts with a comment; it counted that test as1 instead of4. Current source still has the original namespace=(action,memory) × synchronous=(False,True) matrix. This is an inventory correction, not added tests.

The imported `production` fixture and its `head_sqlcipher_engine` dependency are both unparameterized; fixture multiplier1. Counts below come from original literal decorators, not pytest collection or execution. No global fixture-override/skip audit is claimed.

| Original definition | Cases |
|---|---:|
| `test_actual_staged_request_event_roundtrip_and_exact_retry` (L160) | 5 |
| `test_memory_rejection_roundtrips_without_invented_execution_support` (L178) | 2 |
| `test_closure_roundtrip_and_later_invalidation_preserves_first_bytes` (L188) | 6 |
| `test_conflicting_first_decision_cannot_rewrite_bytes` (L219) | 6 |
| `test_decision_survives_closure_but_new_decision_after_closure_is_denied` (L241) | 2 |
| `test_decision_request_time_boundaries` (L271) | 10 |
| `test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry` (L291) | 1 |
| `test_closure_creation_boundary` (L305) | 3 |
| `test_incoming_event_revalidates_exact_owner_and_frozen_fields` (L319) | 5 |
| `test_request_aware_enrollment_and_direct_target_rules` (L356) | 4 |
| `test_events_require_actual_format1_source_and_authenticated_request` (L379) | 8 |
| `test_second_real_request_envelope_cannot_be_cross_linked_under_first_source` (L439) | 4 |
| `test_corrupt_present_slot_blocks_other_slot_and_same_slot_retry` (L551) | 36 |
| `test_async_storage_uses_one_real_run_sync_and_returns_none` (L600) | 2 |
| `test_post_insert_failure_rolls_back_event_and_preserves_unrelated_request` (L624) | 4 |
| `test_actual_async_cancellation_drains_worker_and_rolls_back` (L651) | 2 |
| `test_source_request_and_event_share_exact_caller_transaction` (L701) | 4 |
| `test_schema_rejects_unsupported_outer_slots_without_disabling_constraints` (L752) | 2 |
| `test_real_event_immutability_trigger_is_preserved` (L785) | 1 |
| `test_original_pair_read_returns_authenticated_original_without_writes` (L809) | 4 |
| `test_original_pair_async_uses_one_primitive_worker_and_opens_outside_worker` (L842) | 1 |
| `test_original_pair_canonical_legacy_none_and_rollback` (L917) | 4 |
| `test_initial_request_clean_format1_requires_no_event_and_never_writes` (L956) | 2 |
| `test_initial_request_rejects_any_event_and_preserves_original_state` (L1011) | 14 |
| `test_initial_event_state_allows_executed_parent_before_first_decision` (L1075) | 1 |
| `test_original_pair_fails_closed_and_preserves_rollback_bytes` (L1113) | 16 |

Opening batch: first5 + second2 + third6 = **13 cases**. Deferred remainder:23 definitions /136 source cases.

## Why this batch fits existing capabilities

The first three definitions share one coherent purpose: genuine public request staging, genuine signed event storage/opening, exact retry/rejection/first-closure byte retention. They use no SQL observer, cancellation task, malformed primitive result, direct engine mutation, failed-write poisoning, long loop or open UoW across another task.

Use existing `support._accepted_action_memory_production` once within a tracked canonical exercise per case. Its existing empty guest-services base composes real full identity with True action authorities and full action-memory on the single factory, with the accepted generation-seven seed/clock/key mapping.

Three local accepted counterparts are sufficient:
- Stage counterpart copies the original `_stage` body, changing only attach/sealed ownership entry points to existing accepted helpers.
- Stored counterpart retains exact original `_rows` SELECT and tuple materialization, one owned reader, and unconditional finally rollback.
- Put counterpart retains exact real `ApprovalEvidenceRepository.put_*_in_uow`, original result-is-None assertion and commit/rollback branching on one owned original.

**Do not reuse snapshot external/enrollment helpers here.** Event-storage's external mode still stages its original budget action; only the signed decision contains the original synthetic claim reference. Enrollment mode stages the original model-modified pending identity.enroll action with a fresh consent UUID and reenrollment30, without inserting a consent row. Snapshot helpers instead stage reachy diagnostics or insert consent/reenrollment90 and would change this test's setup.

These remain storage-only signed events over genuine pending sources. Original `_decision` grant/claim/receipt/enrollment UUIDs and `_closure` time/actor fields are not consumed live authority. Preserve them exactly; add no backing fake grant/claim/receipt row or real execution claim.

## Exact import and plugin additions

In `tests/integration/storage/test_owner_approval_event_storage.py`, add these imports without removing or changing existing imports/fixture exports:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
```

Keep `INVALID` and every original per-test mark unchanged. Add this module declaration alongside existing module-level declarations:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

The existing `support` module import exposes the already accepted production/attach/sealed helpers; no producer export change is needed.

## Complete accepted-local helper additions

Insert after original `_put`, before `_insert_raw`. Preserve all original `_stage`, `_stored`, `_put`, `_repo`, `_rows`, event constructors and signing helpers unchanged for deferred consumers.

```python
async def _accepted_event_stage(harness, namespace="action", *, enrollment=False):
    context = support._context_for(harness)
    if namespace == "memory":
        draft = support._memory(harness, context)
        await harness.runtime.memory_proposals.stage(draft, context)
    else:
        draft = support._action(harness, "identity_enrollment" if enrollment else "budget")
        if enrollment:
            draft = IdentityActionDraft.model_validate(
                draft.model_dump(mode="python")
                | {
                    "action_name": "identity.enroll",
                    "resource_id": harness.actor,
                    "subject_id": harness.actor,
                    "enrollment_id": None,
                    "modality": "face",
                    "expected_profile_version": 1,
                    "expected_consent_receipt_id": uuid4(),
                    "reenrollment_days": 30,
                }
            )
        await support._accepted_action_attach(harness, draft, context)
        await harness.runtime.action_proposals.stage(draft, context)
    raw = await support._accepted_action_sealed(harness, namespace, draft.proposal_id)
    sealed = SealedApprovalEvidence(raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2]))
    return support._signer().open_request(sealed), sealed


async def _accepted_event_stored(harness, key):
    async with owner_original(harness.factory) as uow:
        try:
            rows = await uow.run_sync(lambda tx: _rows(tx, key))
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return rows


async def _accepted_event_put(harness, value, *, kind="decision", commit=True):
    async with owner_original(harness.factory) as uow:
        try:
            result = await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
            assert result is None
            if commit:
                await uow.commit()
        finally:
            if not commit:
                await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None
    assert outcome.state == ("committed" if commit else "rolled_back")
    assert outcome.exit_complete and uow.terminal_release_complete

```

## Complete first-three replacements

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("mode", ("local", "external", "memory", "direct", "enrollment"))
async def test_actual_staged_request_event_roundtrip_and_exact_retry(lockout_case, mode):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(
            production,
            "memory" if mode in {"memory", "direct"} else "action",
            enrollment=mode == "enrollment",
        )
        value = _decision(request, sealed, external=mode == "external", direct=mode == "direct")
        await _accepted_event_put(production, value)
        first = await _accepted_event_stored(production, request.key)
        assert len(first) == 1 and _open_row(first[0]) == value
        await _accepted_event_put(production, value)
        assert await _accepted_event_stored(production, request.key) == first
        # These are storage-only events over a genuinely staged pending source.
        # No nonexistent grant/claim/receipt is presented as production authority.

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("direct", (False, True))
async def test_memory_rejection_roundtrips_without_invented_execution_support(lockout_case, direct):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        value = replace(_decision(request, sealed, direct=direct), decision="rejected")
        await _accepted_event_put(production, value)
        assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("cause", ("subject_revoked", "consent_revoked", "profile_deleted"))
async def test_closure_roundtrip_and_later_invalidation_preserves_first_bytes(
    lockout_case, namespace, cause
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        first = _closure(request, sealed, cause=cause)
        await _accepted_event_put(production, first, kind="closure")
        rows = await _accepted_event_stored(production, request.key)
        assert _open_row(rows[0]) == first
        await _accepted_event_put(production, first, kind="closure")
        other_cause = "profile_deleted" if cause != "profile_deleted" else "consent_revoked"
        await _accepted_event_put(
            production, replace(first, cause=other_cause, actor_subject_id=uuid4()), kind="closure"
        )
        assert await _accepted_event_stored(production, request.key) == rows
        await _accepted_event_put(
            production,
            replace(
                first,
                cause="profile_deleted",
                actor_subject_id=uuid4(),
                closed_at=first.closed_at + timedelta(seconds=1),
            ),
            kind="closure",
        )
        assert await _accepted_event_stored(production, request.key) == rows

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Preservation and transaction review

- Original async marks and all original matrix values/order remain:5 modes, False/True direct, action/memory namespaces ×3 causes. Single-value accepted fixture axis does not change case count.
- All six original test assert statements are retained, including exact first signed bytes after retry/later invalidation. Put helper's original result-is-None assertion remains; additional assertions prove successful owned terminal outcomes.
- Stage retains its original context/draft UUID order. Enrollment model fields remain action_name=identity.enroll, actor resource/subject, enrollment_id=None, face modality, expected profile_version1, fresh consent UUID, reenrollment30. Memory stage remains original direct public memory request.
- Each call to accepted attach commits its genuine local source evidence exactly as its original counterpart. Public stage still owns its own original transaction. Accepted sealed read reloads the same persisted request then rolls back. No staged model/signature is hand-built as a replacement for the real repository.
- Every original put invocation remains a separate committed transaction. Roundtrip still writes same decision twice with reads between; rejection writes the original rejected model once; closure test commits first, exact retry, changed cause/actor at original time, then later changed closure, retaining original first bytes throughout.
- Original constructor `_decision` remains reviewed_at/grant_consumed_at=request.created_at+1 second, with its exact mode-dependent UUID reference fields. Original closure remains created_at+2 seconds and later invalidation+1 second. Tests use relative times; no clock rewinding/new epoch policy is introduced.
- Stored reads retain original one-UoW finally rollback and detached tuple bytes. Their successful return moves after owned exit/proof. Put helper preserves original finally behavior: explicit rollback when commit=False; on exceptional commit=True path the existing owned context handles exit rollback. This opening batch calls only commit=True, as originally.
- `ApprovalEvidenceRepository.put_decision_in_uow` and `put_closure_in_uow` remain the actual async methods that delegate one real native callback, verify actual parent/request/event slots and sign/store the authentic envelope. Neither is replaced by raw INSERT or a dummy port.
- No native Row/Result escapes: `_rows` materializes tuples, repository put returns None, accepted sealed helper returns scalar envelope data. Actual request/model values are constructed/opened on the async exercise.
- Exactly one canonical worker per case; after it settles, explicit end observation. No nested worker, synthetic timeout test, deadline increase, manual cleanup or second graph. Existing ten-second cap remains unchanged; no runtime duration promise is made.

## Deferred review boundaries

The remaining23 definitions are not migrated by this artifact. Later groups include denied/conflicting event mutations, malformed/cross-linked evidence, exact one-run_sync observation, post-insert failure, actual task cancellation, caller-transaction commit/rollback matrix, schema/immutability failures and original-pair read/observer behavior. Some can reuse these accepted counterparts, but cancellation/observer/failed-write lifetimes require exact independent source review before implementation. No broader authority or ownership approval is inferred.

## Source pins and next gate

- Event module: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`.
- Producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Support/custody: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` / `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Original engine fixture/clock: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Real event repository: `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4`.

Next gate: ROOT reviews this minor route and complete exact proposal; independent spec/quality review precedes any application. ROOT then retains exact source-preservation/static checks and genuine13-case execution. No implementation authorization or native success is claimed here.

