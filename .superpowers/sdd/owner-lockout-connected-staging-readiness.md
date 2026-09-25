# Owner-lockout Tasks 1–3: finite connected staging readiness

2026-09-24. Source-only inventory against adoption review `3a1a0914dfc3b7ec43a3294ab48eeb8723b6ce5e59baff67be40552b53398633` and frozen main plan `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. No Python, imports, tests, native operations, Git or network were run. Only this report is authored.

## Decision

The adoption review's missing consumer and preservation bodies are now supplied by bounded appendices. Do not repeat those gaps or require Task 4 to stage independently reviewed 0026 work. Three already-named finite acceptance areas still lack complete executable negative bodies: original-terminal/readback custody, commit-before-effect rollback, and the new closed-enrollment scope composition. These are remaining test-design work, not findings against production that has not been applied. They need finite closure for joint Tasks 1–3 acceptance; they do not require another design or an expanded matrix.

Coherent ROOT-controlled staging may proceed in the order below while these bounded bodies are completed. This is not connected GREEN, exposure approval, or product completion.

## Original adoption gaps now have bodies

| Original requirement | Current bounded source recipe / disposition |
| --- | --- |
| Actual 0025 predecessor, 0026 schema and exact head inventories | Migration appendix `23ffb875` and head appendix `51ef1d9f`; migration test module and head test changes are staged. Production 0026 is still a separate unapplied change. Migration test custody review accepts actual module `e476889a`. Preserve historical 0023/0024 cases. |
| Genuine fixture originals/native cleanup | Shared appendix `4854c23d`, source acceptance `0cc934e`; corrected actual helper `tests/fixtures/owner_lockout_custody.py` is `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8`, accepted by the successor section of the staging review. This is fixture custody, not proof that production terminal-failure branches have been tested. |
| Referenced expired challenge retention with ordinary pruning | Retention appendix `46b0d638`, accepted with shared successor; complete seven-case recipe and narrow existing helper replacement. |
| Subject-null login, pending registration, independent canonical grant consumers | Canonical appendix `74133a85`; four cases. Its historical fixture-custody finding is addressed by the accepted shared successor, which must be composed during staging. |
| Genuine unused next-nonce loopback proof and direct lower child-memory proof | Remaining-consumer appendix `19dd9ea5`; two cases. Independent review `447fd7fd` found no new P1/P2 in consumer bodies. |
| Unrelated adult/child relational preservation, real owner non-admin preservation, all eleven retirement families and receipt-insert rollback | Preservation appendix `1e4b293f`; thirteen cases, covered by review `447fd7fd`. Preserve its honest relational-versus-producer classifications. Reconcile old custody dependency pins to accepted `4854c23d`; do not rewrite the bodies merely to update pins. |
| Strict row/MAC/linkage, scope-member/count, SQL capacity and overflow | Record appendix `149507aa`; successor section of record review `a849f775` closes its P2. The two pure test files are now present. Eleven SQL cases and the specified pre-effect version-overflow check remain to be staged, not designed anew. |
| Unused/consumed/expired/self-delete local grant denial | Local appendix `66d33349`; review `82d547ca` now accepts the five-case private partial-schema fixture and bodies. Four compatibility selectors remain unchanged and retain their explicitly separate inherited custody boundary. |

The acceptance statuses above come from current source review text, not merely the earlier dispatch's “review underway” labels. They make no runtime claim. Canonical/remaining/preservation support changes all target the same future `tests/owner_lockout_support.py`; stage them as one composed fixture, not competing replacements.

## Only remaining executable-body gaps

### 1. Original terminal custody and entered readback failure

Original requirement: main lines 810 and 741–777. Production targets are the planned `services/auth/owner_lockout.py` methods `finish` and `_readback` (main 4076–4181), and `deploy/owner_lockout_scope.py::_ClosedEnrollmentLease.close_original` / original binding (2848–2901). Integration target is `tests/integration/storage/test_owner_lockout_transaction.py`, consuming the common support fixture.

Existing complete selectors are:

- `test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry` (main 2212): genuine commit then response failure, with ordinary terminal completion and successful exact readback.
- `test_readback_setup_failure_preserves_original_commit_error[factory]` and `[bind]` (main 4194): allocation/bind failure before entering the second original. Apply the shared appendix's same-owning-task close of the allocated never-entered bind original; do not weaken its release gate.

Neither covers a genuine original whose terminal release is withheld, proving no second original/readback before actual release and retained original/lease custody. Neither enters a readback original and demonstrates unavailable or conflicting readback preserving the original primary and remaining unresolved. Supply those already-named bodies with actual originals/outcomes and real cleanup; fixture inventory alone does not cover the production branches. Do not fabricate terminal flags or return a tentative committed view as evidence.

### 2. Commit-before-effect rollback

Original requirement: main line 809. Existing `test_internal_finish_failure_rolls_back_every_replacement_effect` (parameter declaration immediately before line 5270) covers retirement, credential insert, epoch CAS and audit append; preservation adds all eleven family boundaries and receipt insertion. No supplied body injects the separately named commit-before-effect failure.

Target the same integration module, genuine commit boundary and existing whole-database before/after snapshot plus same-run retry contract. Preserve genuine rolled-back/full-exit/released original observations and original-primary identity. This is one remaining boundary, not another family matrix. Successful commit-then-raise tests do not substitute for it.

### 3. Closed-enrollment scope composition negatives

Original requirement: main line 805 and reconciliation's scope-tampering remainder. Main `read_closed_enrollment_records_locked` (559), `_ClosedEnrollmentLease.require_scope_in_uow` (2857), `ClosedEnrollmentAuthority.require_uow_factory` (2915), and repository `closed_owner_projection_in_tx` have complete proposed production bodies but no complete negative consumer-test bodies in the inspected appendices or current tests.

Retain exactly the existing named scope failures: wrong factory/actual database target, missing ready/malformed signed records, home/target/closure/current-owner mismatch, and restore/rollback/inconsistent fence. Place their bounded composition checks in the common transaction integration/support targets; do not add policy variants. Existing `tests/unit/deploy/test_ownership_store.py` and `tests/integration/data_lifecycle/test_restore_target_binding.py` already test the reused signature/store/target primitives. Reuse those controls rather than reproducing them, but do not claim they invoke the new enrolled-fence/exact-original/current-owner composition. Record-link scope mutation and the SQL cross-household credential test cover different boundaries.

## Prerequisite staging order, not additional acceptance gates

1. Use accepted current shared helper `32856b6a`; reconcile appendix dependency pins to `4854c23d` and its acceptance. Compose the main fixture's registration, worker settlement, guarded raw SQL and allocated-before-entry bind-failure cleanup exactly once. The staged helper by itself does not integrate those consumers.
2. Stage/apply the independently bounded migration/head unit against actual 0025, together with the necessary challenge-retention helper and its seven finite cases when exercising normal current-head options. Keep the private local-grant fixture partial: only its specified additive helper, not full 0026. None of these units waits on unavailable Task 4 producers.
3. Stage the main strict records and remaining transaction support/tests, then canonical, remaining-consumer and preservation additions in their documented composition order; stage the record SQL module and local-grant/retention cases. Preserve accepted proof code and its separate existing tests. Missing record/repository modules are prerequisite/import failures, not meaningful behavioral consumer RED.
4. Apply the reviewed Tasks 1–3 production composition: schema/row fields and strict readers; Task 2 live-reader/lower-mutation guards; Task 3 records, repository, closed-enrollment scope lease and internal final committer, including the record appendix's explicit pre-effect version-overflow check. No public route/container registration or Task 4 producer is implied. The above three missing test groups must receive complete bounded bodies before claiming this joint acceptance.
5. ROOT runs the already enumerated finite selectors and affected retained regressions, followed by independent actual-source review. Record source-plan acceptance, staging match and behavioral results separately. No new test count, universal matrix, or product-completion prerequisite is introduced here.

Current actual owner-lockout source inventory contains the separate proof implementation, shared custody helper, migration test module and two pure record-test modules. The planned record/scope/repository/committer production modules and connected support/integration modules are not yet present at this inventory checkpoint. Their absence is **unapplied implementation**, not missing production design. This report identifies only the three residual test-body groups above; it does not reopen already supplied consumer, preservation, capacity or local-grant work.
