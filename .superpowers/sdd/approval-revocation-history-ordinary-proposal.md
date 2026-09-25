# Approval revocation-history ordinary source proposal

Source-only exact proposal for the accepted first four definitions and all nine source-expanded cases. This is not implementation or execution authorization. ROOT alone may apply Python/import changes and run verification. The two direct-engine definitions remain deferred and unchanged.

## Pins and scope

- Current `tests/integration/storage/test_action_approval_revocation_history.py` SHA256: `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3`.
- Accepted design `.superpowers/sdd/approval-revocation-history-design.md` SHA256: `532d507c1b13f9caf74a34b46f48289376e114b56b3111e41500421c5d6658bf`.
- Accepted provider `tests/integration/storage/test_owner_approval_evidence_producers.py` SHA256: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Ownership source `tests/fixtures/owner_lockout_custody.py` SHA256: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Canonical source `tests/owner_lockout_support.py` SHA256: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.

This proposal changes only the threshold (2), integrity-failure (5), elapsed-pending (1), and existing-first-event (1) definitions. It does not change the eight production-independent validation cases or the two deferred definitions. Existing legacy helpers and the `head_sqlcipher_engine` / `production` fixture re-exports remain present because the deferred definitions still consume them.

## Exact additive imports and plugin registration

Add these imports without removing or renaming any current import or fixture re-export:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
```

Immediately after the existing `pytestmark = pytest.mark.asyncio`, add:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

## Exact accepted helper additions

Immediately after the unchanged legacy `_stage`, add:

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
```

Immediately after the unchanged legacy `_stored`, add:

```python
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

Do not replace or modify legacy `_stage` or `_stored`: the deferred definitions still use them. `_accepted_stored` is asynchronous, and every use below—including either side of a comparison—is explicitly awaited.

## Exact replacement: oversized positive thresholds (2 cases)

Replace the complete original definition and decorator with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("threshold", [2**63, 2**80])
async def test_threshold_above_sqlite_integer_max_preserves_positive_integer_domain(
    lockout_case, threshold
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h, generation=2**63 - 1)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:
                await _close(h, uow, threshold=threshold)
                after = await uow.run_sync(_snapshot)
                assert after[:2] == baseline[:2]
                (closure,) = _opened_events(after[2]).values()
                assert closure.key == request.key
                assert (
                    closure.request_commitment
                    == support._signer().seal_request(request).commitment
                )
                assert closure.key.request_id == staged.proposal_id
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement: selected format-1 integrity failure (5 cases)

Replace the complete original definition and decorator with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "damage", ["missing", "bad_mac", "crosslink", "source_drift", "generation_drift"]
)
async def test_selected_format_one_integrity_failure_rolls_back_all_closures(
    lockout_case, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        good = await _accepted_stage(h)
        bad = await _accepted_stage(h)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:

                def corrupt(tx):
                    if damage == "generation_drift":
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET subject_authority_generation=6 WHERE id=?",
                            (str(bad[0].proposal_id),),
                        )
                        return
                    if damage == "source_drift":
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET policy_version='different-policy' WHERE id=?",
                            (str(bad[0].proposal_id),),
                        )
                        return
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(bad[0].proposal_id),),
                    )
                    if damage == "missing":
                        return
                    payload, key_id, mac = good[2] if damage == "crosslink" else bad[2]
                    if damage == "bad_mac":
                        mac = ("A" if mac[0] != "A" else "B") + mac[1:]
                    tx.exec_driver_sql(
                        "INSERT INTO action_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                        (str(bad[0].proposal_id), payload, key_id, mac),
                    )

                await uow.run_sync(corrupt)
                damaged = await uow.run_sync(_snapshot)
                assert damaged != baseline
                with pytest.raises((TypeError, ValueError, PermissionError)):
                    await _close(h, uow)
                # No assumption about unspecified SQL row order or number of partial inserts.
                assert (await uow.run_sync(_snapshot))[:2] == damaged[:2]
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The long SQL strings above are the original strings; formatting remains source-equivalent. Do not split exception scopes or add an event-row oracle.

## Exact replacement: elapsed but pending request (1 case)

Replace the complete original definition with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_elapsed_but_still_pending_request_is_not_silently_excluded(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h)
        baseline = await _accepted_stored(h)
        closed_at = request.expires_at + timedelta(seconds=1)
        async with owner_original(h.factory) as uow:
            try:
                await _close(h, uow, at=closed_at)
                after = await uow.run_sync(_snapshot)
                assert after[:2] == baseline[:2]
                assert after[0][0][4] == "pending"
                closure = _opened_events(after[2])[(staged.proposal_id, "closure")]
                assert closure.closed_at == closed_at
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement: first decision and closure byte preservation (1 case)

Replace the complete original definition with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_existing_first_decision_and_first_closure_are_byte_preserved(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, sealed = await _accepted_stage(h)
        commitments = support._signer()
        repository = ApprovalEvidenceRepository(commitments=commitments)
        # A real stored immutable event fixture, not a real-grant/provider acceptance witness.
        decision = ApprovalDecisionEvidence(
            key=request.key,
            household_id=request.household_id,
            request_commitment=commitments.seal_request(request).commitment,
            decision="approved",
            cause="accepted_action",
            actor_subject_id=request.actor_subject_id,
            reviewed_at=request.created_at + timedelta(seconds=1),
            grant_consumed_at=request.created_at + timedelta(seconds=1),
            grant_id=uuid4(),
            decision_action_id=staged.proposal_id,
            claim_id=uuid4(),
            receipt_id=None,
            enrollment_id=None,
        )
        async with owner_original(h.factory) as uow:
            await repository.put_decision_in_uow(uow, decision)
            await uow.commit()
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:
                await _close(h, uow)
                first = await uow.run_sync(_snapshot)
                assert next(row for row in first[2] if row[2] == "decision") == baseline[2][0]
                opened = _opened_events(first[2])
                assert opened[(staged.proposal_id, "decision")] == decision
                await _close(h, uow, at=h.clock.now() + timedelta(seconds=4))
                assert await uow.run_sync(_snapshot) == first
                assert first[:2] == baseline[:2]
                assert first[0][0][4] == "pending"
                assert await repository.load_request_data_in_uow(uow, request.key) == sealed
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The committed decision original intentionally retains the original two-statement order and no invented rollback. The later mutation/read original retains its original unconditional rollback.

## Application boundary

Apply only the additive imports/plugin registration, two helper additions, and four complete definition replacements above. Keep exactly one `h = production` inside each canonical exercise. Do not alter the two deferred direct-engine tests, current legacy helpers or fixture exports, the validation definition, parameter value order, SQL operations, exception scopes, real commits/rollbacks, event authentication, or byte-comparison oracles. This document makes no source-edit, collection, static-analysis, native-test, or execution claim.
