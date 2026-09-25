### Spec Compliance

- ❌ Issues found. The drafts cover the main consent/profile/legacy matrices, but the two cancellation cases do not meet the brief's explicit early-completion and finally-owned task/waiter requirement; the profile setup can leak its factory on setup failure; the accepted-action fixture records a claim identifier that has no corresponding execution claim; and the profile rollback snapshot omits a seeded inventory relation that the real callback deletes.
- ⚠️ Cannot verify from this draft-only diff: behavioral RED/GREEN, SQL execution, mandatory future `closures=` fixture migration, production selector/order correctness, and atomic runtime behavior remain intentionally unexecuted. Subject-memory closure coverage is outside these three drafts and must be verified in the later full twelve-path packet.

### Strengths

- The consent draft uses real staged format-1 requests for both the no-action and action-backed paths, opens the signed events, compares distinct request commitments, and checks the exact guardian actor/time mapping (`test_child_memory_consent_revocation.py:849`, `test_child_memory_consent_revocation.py:889`).
- First-slot and terminal-source coverage is concrete: the draft preserves existing closure bytes, exercises an earlier replay rejection, and verifies approved/rejected memory decisions remain unchanged (`test_child_memory_consent_revocation.py:934`, `test_child_memory_consent_revocation.py:981`).
- Both malformed-selected cases use legal delete/reinsert corruption and observe the real source transition before asserting full rollback (`test_child_memory_consent_revocation.py:1096`, `test_export_delete.py:5871`).
- The profile positive covers before/equal/after deadline boundaries, retained decision bytes, deletion-proposal exclusion, replay stability, signed actor/cause/time, and canonical legacy no-backfill (`test_export_delete.py:5687`). The overview increment separately retains the externally claimed format-0 action while asserting no fabricated event (`test_owner_overview_snapshots.py:815-826`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- `test_child_memory_consent_revocation.py:1195-1205` and `test_export_delete.py:6012-6029` — Both plan-mandated cancellation proofs create the owner task before the `try` and wait only on `asyncio.wait_for(callback_returned.wait())`. If the owner task returns or fails before setting the event, the test waits for a timeout instead of immediately surfacing the real outcome; neither test owns a separate waiter and joins it in `finally`. Initialize `task`/`waiter`, create both inside the protected block, use `asyncio.wait(..., FIRST_COMPLETED)` with an early-task-completion failure path, then release/cancel/join both in `finally`.
- `test_export_delete.py:2205-2254` — `_profile_closure_scenario` creates an `AsyncUnitOfWorkFactory` and then awaits container construction, three staging operations, and job creation without local failure cleanup. Any setup exception before the tuple is returned leaks the factory, violating the brief's failure-safe cleanup requirement and making a future constructor/setup RED noisy. Wrap post-creation setup in `try/except BaseException`, close the factory on failure, and re-raise.
- `test_export_delete.py:2127-2147` — `_record_accepted_profile_action` invents a `claim_id` and seals it into accepted-action evidence without persisting an `action_execution_claims` row. The focused unchanged-source check found that `AcceptedActionApprovalHistory` validates only the workflow identifier shape/exclusivity and the evidence repository authenticates the envelope/request; neither establishes that this claim exists. The fixture is callable, but it creates an orphaned, semantically untruthful workflow fact for a test described as retaining a real accepted-action decision. Create the claim through the real claim repository/coordinator and pass its ID, or use an actually persisted receipt-backed accepted action.
- `test_export_delete.py:2151-2176` — `_profile_closure_snapshot` omits `current_owner_authority`, although this scenario seeds that row and the unchanged `_close_profile_deletion_inventories` callback deletes it. Consequently the malformed-request and cancellation tests can claim “every inventory effect” rolled back without checking a real mutated relation. Add `current_owner_authority` to the snapshot (and retain the existing exact before/after comparison).

#### Minor (Nice to Have)

- None.

### Focused unchanged-dependency checks

- `AcceptedActionApprovalHistory.record_accepted_action_in_uow` and `ApprovalEvidenceRepository.put_decision_in_tx`: confirmed the fabricated non-null claim passes shape/workflow and signed-event checks without a claim-row existence check; no runtime execution was performed.
- `_close_profile_deletion_inventories`: confirmed it deletes `current_owner_authority` for the selected owner while the draft snapshot does not include that table; no SQL execution was performed.
- Current callback names remain `expire_captured_work` and `destroy_in_tx`, so the monkeypatch targets are callable against the current interface, subject to the cancellation-control defects above.

### Assessment

**Spec verdict:** Needs fixes.

**Quality verdict:** Needs fixes.

**Reasoning:** The drafts have strong real-request and rollback-oriented coverage, but four Important findings prevent trusting the future RED/atomicity packet yet. This was a read-only review of diff SHA-256 `285a35e23c76cd3b7b36b968801a5b1711c31fe23bde98c0d6b6572acf7f122e`; no import, collection, pytest, SQL, Git, or network action was run.

## Corrected-draft rereview (v2)

### Spec Compliance

- ✅ The corrected packet resolves all four previously reported Important findings. The cancellation drafts now detect owner-task completion before the callback gate, release/cancel/join both owned tasks in `finally`, and surface a non-cancelled task result (`test_child_memory_consent_revocation.py:1151-1227`, `test_export_delete.py:5973-6067`).
- ✅ `_profile_closure_scenario` now owns cleanup for every post-factory setup failure, preserves the primary exception, and records a secondary close failure as a note (`test_export_delete.py:2199-2271`).
- ✅ `_record_accepted_profile_action` now creates a real execution claim through the UoW repository and passes the returned claim identity into accepted history (`test_export_delete.py:2117-2154`).
- ✅ The exact profile rollback snapshot now includes `current_owner_authority`, the seeded relation deleted by the real closure callback (`test_export_delete.py:2157-2196`).
- ⚠️ Behavioral callability, RED/GREEN behavior, SQL rollback, and production integration remain unverified by design. This rereview accepts only the corrected draft's static construction; the reported static evidence handle `847683` was not rerun here.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- None.

### Assessment

**Spec verdict:** Approved for the draft-only authoring stage.

**Quality verdict:** Approved for the draft-only authoring stage.

**Reasoning:** The bounded old-packet-to-new-packet delta introduces no new review finding. The cancellation controls now handle timeout, early normal return, early exception, cancellation, and waiter/task cleanup without leaving an owned async task behind; setup cleanup preserves its original error; accepted history uses a persisted claim identity; and rollback observation covers the omitted authority table. This was a read-only rereview of correction delta SHA-256 `2bbb154ffdfa49e84b111a438abd137680dbc354ff9043c9f8eb3d9b5ad8ec41`; no import, collection, pytest, SQL, source edit, Git, or network action was run.
