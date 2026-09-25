# Real factor recorder fixture integration — source advice

2026-09-24. Source-only review. No Python edits/imports/execution, Git operations,
installed/native operations, network access or cleanup. Constructor argument spelling
below is proposed `owner_lockout_authority`; ROOT should align it with the actual
new RecoveryService constructor. The requested consume argument is
`owner_lockout_run_id`.

## Minimal composition

`Task1IdentityMutationServices` is a frozen slotted dataclass
(`services/identity/runtime.py:164`). Replace its `recovery` field with a real newly
constructed `RecoveryService`; retain every other existing service by identity.
The fixture already imports `dataclasses.replace`.

Construct one actual
`ClosedEnrollmentAuthority(issued_install.layout, factory,
execution_provenance="offline_fixture")` immediately after
`InstallationOwnershipReconciler(...).reconcile()` and the authenticated enrolled
fence assertion, currently `tests/owner_lockout_support.py:2055`.
At that point the fixture has the exact real factory, layout, clock, source installation
records, current owner, canonical enrolled passkey and complete key bundle. The
authority constructor itself only validates/stores these dependencies; scope is
actually checked by its acquired lease later inside the factor writer.

Keep this authority in a local `scope_authority` variable, pass it to the new recovery
service and reuse it in the replacement committer. Do not acquire its lease during
fixture setup, share a live lease across tasks, or derive authority from the fixture's
in-memory `scope` object alone.

The existing `services.authentication` and `services.local_presence` already refer to
the same real factory and key material. Reuse `services.recovery._audit`, preserving
the exact existing real `AsyncAuditLedger` instance used by recovery. The suite already
patches that audit dependency for post-audit time and rollback cases. This is fixture
composition, not a production private-state mutation.

```diff
--- tests/owner_lockout_support.py
+++ tests/owner_lockout_support.py
@@
 from tuntun_core.services.auth.persistence import (
@@
 )
+from tuntun_core.services.auth.recovery import RecoveryService
@@
         fence = require_installation_fenced(issued_install.layout.database)
         assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
+        scope_authority = ClosedEnrollmentAuthority(
+            issued_install.layout, factory, execution_provenance="offline_fixture"
+        )
+        services = replace(
+            services,
+            recovery=RecoveryService(
+                factory,
+                clock,
+                services.authentication,
+                services.local_presence,
+                services.recovery._audit,
+                audit_root=keys.audit_payload.root_key,
+                audit_key_id=keys.audit_payload.key_id,
+                owner_lockout_authority=scope_authority,
+            ),
+        )
         bootstrap = LocalCredentialBootstrapService(services.authentication)
```

Using `AsyncAuditLedger(audit_chain)` is also authentic, with identical configured
chain and payload keys, but preserving the old recovery audit object is smaller and
retains the existing audit injection seam. Do not replace the audit with a recorder
test double.

## Replace manual factor staging with actual consumption and readback

Keep the seed up through `candidate_verified` unchanged for this bounded integration.
This fixture still does not prove reservation or real attestation production.
Keep real PIN challenge/verification and real signed local-presence production.
The new composition must be in place before the `factor_inputs` early yield, so both
early and normal branches expose the same service instance.

Replace the entire block from current `recovery = await services.recovery.consume`
through the later manual factor UoW's `await original.commit()` with:

```python
        recovery = await _canonical_await(
            factory,
            services.recovery.consume(
                pin_grant.grant_id,
                RECOVERY_CODE,
                presence,
                binding,
                owner_lockout_run_id=run_id,
            ),
        )

        async def read_recorded_factors():
            async with owner_original(factory) as original:
                recorded = await original.owner_lockout.load_in_uow(run_id)
                assert recorded.state == "factors_consumed" and recorded.revision == 3
                assert recorded.reservation == run.reservation
                assert recorded.candidate == run.candidate
                assert recorded.binding == binding
                assert recorded.replacement is None
                assert recorded.factors is not None
                assert recorded.factors.pin_grant_id == str(pin_grant.grant_id)
                assert recorded.factors.pin_credential_id == str(pin_id)
                assert recorded.factors.presence_receipt_id == str(presence.receipt_id)
                assert recorded.factors.recovery_code_credential_id == str(code_id)
                assert recorded.factors.recovery_grant_id == str(recovery.grant_id)
                assert recorded.factors.consumed_at == utc_storage(recovery.issued_at)
                assert recorded.factors.recovery_grant_expires_at == utc_storage(
                    recovery.expires_at
                )
                # This existing reader authenticates the actual factor rows,
                # canonical challenge and both real recovery audit receipts.
                await original.owner_lockout.require_factors_and_challenge_in_uow(
                    recorded, now=clock.now()
                )
                await original.rollback()
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and original.terminal_release_complete
            return recorded

        run = await _canonical_await(factory, read_recorded_factors())
```

This readback is not a second factor writer: it authenticates what the real factor
transaction committed and deliberately rolls back its own read-only transaction.
The callback closes over the revision-2 `run`; assignment to the revision-3 `run`
occurs only after the awaited callback returns.

Reuse the already-composed authority in the existing committer constructor:

```diff
@@
         committer = OwnerLockoutReplacementCommitter(
             factory,
             clock,
-            ClosedEnrollmentAuthority(
-                issued_install.layout, factory, execution_provenance="offline_fixture"
-            ),
+            scope_authority,
             services.authentication,
```

Delete the now-unreferenced `_fixture_factor_update` and `_factor_projection` helpers,
currently lines 293–337, and the fixture-only `OwnerLockoutFactorEvidenceV1` import.
Keep `_sealed_run` and `_fixture_insert`: they still seed the bounded revision-2
candidate/run snapshot. Do not remove unrelated helpers or fabricate production
registration evidence as part of this factor integration.

## Update the early-input caller only

`tests/integration/storage/test_recovery_factor_writer_time.py::_consume` is the
shared dedicated caller for the moving-clock positive and three post-audit negatives.
Pass the actual run UUID there:

```diff
@@
         case.services.recovery.consume(
-            case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
+            case.pin_grant.grant_id,
+            RECOVERY_CODE,
+            case.presence,
+            case.run.binding,
+            owner_lockout_run_id=case.run.run_id,
         ),
```

The `access.change` ordinary-control call near line 170 intentionally omits the new
argument. Passing the lockout run UUID there would make its binding mismatch correct
and would destroy its purpose as an ordinary public-delegate compatibility control.
The direct public presence not-yet-valid test does not call recovery and needs no
change.

An optional extension to `factor_inputs` is yielding `scope_authority`, solely if new
tests need to inspect real acquisition/release or factory mismatch. It is unnecessary
for consumption because the service already owns the composed authority. Never pass
the yielded expected `scope` as a replacement for actual lease validation.

## Custody details

- `new_owner_custody` installs `AsyncUnitOfWorkFactory.__call__` observation before
  first creation. Therefore internal originals allocated by RecoveryService are
  retained in fixture custody even when not explicitly opened with `owner_original`.
- `_canonical_await` runs the whole service call in one tracked task. The service's
  lease acquisition, original allocation, entry, commit/readback and close must stay
  on that task. Do not wrap the call in `owner_original`; that would create a nested
  writer around a service that owns its own transaction.
- `_settle_worker` checks every original allocated by the worker and requires actual
  terminal release, including cancelled/failing calls. Use it for normal consumption
  and readback as in the sketch; `factor_inputs` tests already use it.
- Keep the outer fixture's existing `try/except BaseException/finally _close_fixture`.
  The early-yield `return` still executes that same final cleanup. No new raw task,
  independent factory or manual native connection is needed.
- ClosedEnrollmentAuthority acquires its own filesystem lease per call. Release it
  only after its exact original UoW has reached terminal release, per the production
  implementation; fixture `scope_authority` reuse does not mean lease reuse.

## Finite affected inherited controls

1. `test_recovery_factor_writer_time.py` has six cases after the latest addition:
   moving-clock positive; presence expiry (+61), PIN expiry (+121), clock regression
   (−1) after real audits; ordinary post-presence +9-second issuance; direct public
   presence before-issuance denial. All are `factor_inputs`. Dedicated calls need the
   run UUID; ordinary/public-presence calls do not. Once the recorder runs, the ±clock
   tests may encounter a truthful candidate/run-deadline denial before the former
   final temporal denial. ROOT should preserve their stated temporal target (for
   example by testing the final fence before recorder validation) or revise only the
   expected truthful denial when the test explicitly targets the combined flow;
   never bypass the recorder to retain a historical error string.
2. `tests/security/test_recovery.py::test_recovery_issuance_time_is_sampled_after_presence_consumption`
   at 494 patches the **public** presence consumer. It uses ordinary `_binding()` and
   must continue through the ordinary branch. No run ID/authority is needed there.
3. That file's `test_presence_expiry_race_after_precheck_rolls_back_final_uow` at 731
   patches `presence.verify` to advance 61 seconds. Ordinary recovery must still
   perform verification outside the final writer and then reject in the consumer.
4. `test_owner_lockout_transaction.py:263,283` patches public local-auth consumption
   only during **finish**, after fixture setup. Those hooks still observe the actual
   recovery grant consumption in the committer. Do not switch finish to the private
   shared-time factor helper.
5. `test_owner_lockout_record_boundaries.py:300` modes `overflow_canonical` and
   `overflow_session` stage valid factors and then require final replacement to deny
   before consuming its recovery grant. The recorder should not add finish-only
   credential/session-version increment checks; if it deliberately adds them later,
   these tests need explicit fixture redesign, not silent bypass.
6. Mode `snapshot_probe` returns before candidate/PIN/presence/recovery staging. Its
   new service composition is inert; its capacity/cross-scope tests stay unchanged.
7. Existing complete factor fixtures use `pending_action`, `completed_action`,
   `prepared_open`, `prepared_pending`, `prepared_completed`, `canonical_consumers`,
   `child_memory_consumer`, and `preservation`. Preserve their earlier setup and the
   clock advance before reservation. The recorder receives the exact later run-owned
   PIN challenge/grant and presence receipt; it cannot treat these permitted artifacts
   as unrelated additions to the frozen retirement snapshot.
8. The fixture installs `count_pending` and `count_insert` monkeypatches only **after**
   factor production/readback. Keep that ordering so their existing counters continue
   measuring the committer under test rather than fixture recorder activity.

Once connected, positive replacement tests prove real factors plus the same-writer
recorder. They still do not prove a real reservation/attestation producer or ordinary
replacement-login qualification; those retain their separate task boundaries.
