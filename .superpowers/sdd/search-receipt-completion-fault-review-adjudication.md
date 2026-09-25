# Receipt completion fault-plan review adjudication

2026-09-23. Source-only corrections to the HELD proposal; not implemented,
collected, executed or accepted. Original fragment bytes remain immutable.
Durable receipt authentication and legacy policy still await user approval.

Reviewed fragment: `search-receipt-completion-fault-plan-fragment.md`, SHA-256
`5585b1af3af5486bf49c82fdc3896e525e7da7d2f0fdc739b06c9fdb01e33133`.
Independent reviewer: `/root/completion_fault_plan_review`.

## Accepted P1: test must observe the writer's recovery, not provide it

The independent-failure scenario at fragment lines 927–933 calls `aclose` on
every original after the operation under test fails. That can hide a missing
lexical recovery in the writer. The entry injector forwards actual native entry
before raising, so its original really needs recovery. The rollback injector
forwards rollback then loses delivery; rollback alone is not complete exit.

Root checked the actual native `__aenter__`, `rollback`, `aclose` and `__aexit__`
in `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:318,421,426,449`
and the proposed close writer's `finally` in the handoff fragment. The writer
must close the entered original before returning, even when delivery of entry
or rollback failed. Retain the primary exception and the source snapshot checks.

In the future assembled test, replace only the scenario tail starting at
`with pytest.raises(PermissionError) as caught:` with this complete block. The
first assertions remain INSIDE `monkeypatch.context`, before patch restoration.
No test-side `aclose` is permitted in this case.

```python
                    with pytest.raises(PermissionError) as caught:
                        await call()
                    assert caught.value is primary
                    assert len(f.mutation_originals) == int(fault != "factory")
                    for original in f.mutation_originals:
                        assert original._sync is None
                        outcome = original.transaction_outcome
                        assert outcome is not None
                        assert outcome.state == "rolled_back"
                        assert outcome.exit_complete
                    if fault == "ack":
                        attempt = f.record.status.attempt
                        assert attempt is not None
                        assert attempt.original is f.mutation_originals[0]
                        assert not f.record.status.retired
                # Only the explicitly injected acknowledgment failure may be
                # settled here, after observing the writer's complete native
                # recovery above. This is still the original cleanup owner.
                if fault == "ack":
                    attempt = f.record.status.attempt
                    assert attempt is not None and attempt.original is not None
                    assert f.handoff.status_acknowledge(
                        f.record, attempt.permit
                    ) == "rolled_back"
                assert await _snapshot(database) == before
                raise primary
```

This does not change the separately named incomplete-native-recovery matrix:
that matrix must first assert the intended incomplete outcome and prove B is
denied, then recover only that exact original in its existing owner. No blanket
drain may precede those observations.

## P2 exception-class finding: not adopted; owner path contradicts it

The reviewer proposed replacing `PermissionError` with `_SearchOperationClosed`
for cleanup retry. Root source tracing found an earlier ownership guard:

1. Fault `_drive` calls `_quiesce`, which invokes bridge `_suspend` before
   entering the actual cleanup task (fault fragment lines 173–182, 281–294).
2. `_suspend` clears `slot.body_task` (`status_writes.py:994–1000`).
3. `status_retry` validates cleanup ownership and then calls `check`
   (`operation_handoff.py:354–359`).
4. `check` calls `status._body` BEFORE testing `record.closing`
   (`operation_handoff.py:410–416`). `_body` rejects a null/different body task
   with `PermissionError` (`status_writes.py:479–487`).
5. The proposed `_clean` resumes the tracker lease, not the bridge's body task
   (handoff fragment lines 581–740). Bridge `_resume` also forbids closing slots.

Thus the actual proposed cleanup test path reaches `PermissionError` before
`_SearchOperationClosed`. Keep the existing expected class; do not change
production exception taxonomy to accommodate the review suggestion. This is
source adjudication, not runtime verification of the HELD test. Recheck during
actual RED/GREEN once the full behavior is authorized. Completion retry remains
subject to its separate finish-owner path.

The independent reviewer rechecked the exact owner chain and withdrew P2 in
full. It also source-reviewed the P1 replacement above and confirmed that the
native terminal assertions precede restoration and only explicit failed-ack
settlement remains. No runtime acceptance follows from this correction.

## Accepted admission coverage requirement

The matrix's unknown/rollback-unknown, incomplete-exit/secondary-recovery and
failed-ack cases must try a genuine different-turn B on the same graph and
household BEFORE their explicit recovery/acknowledgment. Calling `_pending`
only retries A and is insufficient. A B attempt after `_drive` can miss the
unrecovered interval. The source-only next-admission supplement owns this
additional coverage; it must update both real admission resolvers and avoid a
SQL snapshot while A's original holds the factory lock.

## Collection and authenticity dependencies remain open

Missing `_CleanupCloseSuperseded` at import time is a collection failure, not
behavioral RED. Stage the private diagnostic before collecting the new test
module; obtain RED from the missing/wrong actual behavior. This does not license
implementing the held behavior now.

The altered source/result-HMAC cases still require the unanswered durable
authentication design. Neither the proposed assertions nor a structural receipt
check proves that dependency. Public read-only observer fault coverage also
remains required. No completion, test-suite or Phase 1 acceptance is claimed.
