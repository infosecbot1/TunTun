# Action-stage evidence singleton: exact source-only candidate

Status: ready for independent source review, not applied or executed. ROOT explicitly approved the minor test-only composition choice in `overview-next-action-evidence-singleton-design.md`: use the existing accepted `action_evidence` phase, including its production key-bundle provenance/encryption/real audit, and retain the original five-minute draft lifetime relative to its existing clock. This is not byte-identical legacy setup. No additional adaptation, fixture phase, helper change, production change, registry mutation, factory, owner or clock is proposed.

## Frozen inputs and scope

- Target: `tests/integration/storage/test_owner_approval_evidence_producers.py`, SHA-256 `ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6`.
- Original gesture construction: `tests/integration/actions/test_external_execution.py`, SHA-256 `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Accepted phase: `tests/owner_lockout_support.py`, SHA-256 `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- Real evidence composition: `apps/core/src/tuntun_core/bootstrap/action_memory.py`, SHA-256 `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`.
- Actual public staging service: `apps/core/src/tuntun_core/services/actions/proposals.py`, SHA-256 `6c8ac85ae4cc7dcd2ee5f1e37fa15048ccd3d78c482752387ca45019ed0023d9`.

Change only the three import entries and the one decorated original singleton below. All other bytes, including the adjacent memory singleton, mixed `production` fixture, existing accepted helpers and legacy external helpers, remain unchanged. The support plugin and every other required import already exist.

## Complete patch

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_approval_evidence_producers.py
@@
 from tuntun_contracts.actions import (
     ChildMemoryDecisionEvidence,
+    DiagnosticActionDraft,
     IdentityActionDraft,
@@
 from tests.integration.actions.test_external_execution import (
     _NOW,
-    _build_environment,
     _commitment,
     _seed_owner_authority,
-    _stage_reachy_gesture_test,
 )
@@
 @pytest.mark.asyncio
-async def test_actual_action_stage_persists_request_evidence(head_sqlcipher_engine):
-    engine = head_sqlcipher_engine
-    household, subject, session = _seed_owner_authority(engine)
-    environment = _build_environment(engine)
-    try:
-        staged = await _stage_reachy_gesture_test(
-            environment, household_id=household, subject_id=subject, session_id=session
+@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
+async def test_actual_action_stage_persists_request_evidence(lockout_case):
+    case = lockout_case
+
+    async def exercise():
+        harness = await _accepted_action_production(case)
+        resource_id = uuid4()
+        idempotency_key = uuid4()
+        turn_id = uuid4()
+        context = ProposalContext(
+            household_id=harness.household,
+            subject_id=harness.actor,
+            actor_subject_id=harness.actor,
+            session_id=harness.session,
+            turn_id=turn_id,
         )
-        async with environment.factory() as uow:
+        draft = DiagnosticActionDraft(
+            proposal_id=uuid4(),
+            schema_version="1.0",
+            action_name="reachy.gesture_test",
+            resource_type="reachy",
+            resource_id=resource_id,
+            parameters_commitment=_commitment(),
+            uncertainty_micros=0,
+            expires_at=harness.clock.now() + timedelta(minutes=5),
+            idempotency_key=idempotency_key,
+            registered_asset_id="fixture-wave-v1",
+        )
+        await _accepted_action_attach(harness, draft, context)
+        staged = await harness.runtime.action_proposals.stage(draft, context)
+        async with owner_original(harness.factory) as uow:
             result = await uow.run_sync(
                 lambda tx: tuple(
                     tx.exec_driver_sql(
                         "SELECT approval_evidence_format FROM action_proposals WHERE id=?",
                         (str(staged.proposal_id),),
                     ).one()
                 )
             )
             assert result == (1,)
             count = await uow.run_sync(
                 lambda tx: tx.exec_driver_sql(
                     "SELECT COUNT(*) FROM action_approval_request_evidence WHERE request_id=?",
                     (str(staged.proposal_id),),
                 ).scalar_one()
             )
             assert count == 1
             await uow.rollback()
-    finally:
-        await environment.factory.aclose()
+
+    await lockout_support._canonical_await(case.factory, exercise())
*** End Patch
```

## Preservation and explicit differences

The existing `_accepted_action_production` operates on the exact accepted factory/clock/key bundle, asserts authentication identity, updates and reads back generation 7 for the existing owner and current-owner pointer, and commits the original-shaped device/active-session setup. It creates no second owner or household. This test reuses that setup without copying its SQL.

Within the gesture construction the original relative UUID order is unchanged: resource, idempotency key, turn, proposal. The context maps original household/owner/session roles to the accepted helper's household/owner/new session; subject and actor remain equal. All original `DiagnosticActionDraft` values are unchanged except the explicitly approved absolute-time translation. `_commitment()` is the original synthetic parameter input, not a claim of genuine user approval or family qualification.

The existing `_accepted_action_attach` still issues the actual audit-backed keyed local source on an owned original and commits it, verifies committed terminal release, then attaches real provenance to this exact draft/context/source. Source audit-chain/payload keys and approval-request signing keys come from the same deterministic task-key bundle used in the original environment. Provenance/encryption keys and stage audit implementation switch to the already-accepted production evidence composition, exactly as approved; no claim of byte-identical ciphertext/audit output is made.

The transaction sequence remains:

1. Commit owner/device/session setup through the existing accepted helper.
2. Issue and commit the real local source through the existing accepted helper.
3. Invoke **public** `ActionProposalService.stage(draft, context)`. Its own original performs actual source/current-authority/generation validation, encrypted proposal insertion, signed request insertion and audit append, then commits. No external wrapper substitutes `stage_in_uow` or moves this commit.
4. Open one separate owned read original. The original two `run_sync` expressions, SQL strings, parameters using `staged.proposal_id`, both assertions and explicit rollback are retained verbatim. Tuple conversion occurs inside the first callback; the second returns a scalar. No Row/connection/UOW crosses the worker-result boundary.

One outer canonical worker covers all of this. Existing setup helpers do not nest `_canonical_await`; the service-owned originals remain observed by the same factory custody. There is no direct engine route, local `aclose`, manual cleanup, late facade registration or extra native owner. The existing fixture remains responsible for finalization after the canonical worker settles.

Read-only JavaScript text comparison of the proposed diff's retained readback window against the frozen target returned exact equality: 692 characters from `result = await uow.run_sync` through `await uow.rollback()`, including both callbacks, SQL arguments and assertions. This is source preservation evidence only, not a Python parse or runtime check.

## ROOT verification boundary

This is one existing singleton, not a new case matrix. Independent review must precede ROOT application. Then ROOT may apply the coherent import+definition patch and execute only the exact accepted selector:

`tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_stage_persists_request_evidence`

Do not run the legacy singleton first for an intentional failure or select the whole mixed module. Preserve all unrelated top-level definitions/helpers/imports; compare the original two read callbacks/assertions/rollback and gesture fields/order directly, accounting only for the approved identity/time/composition mapping. Statics and any scoped regression selection are ROOT-only. The prior external-four/final-140 results concern an independently completed slice, not this unexecuted singleton. No passing, collection or runtime result is claimed here.
