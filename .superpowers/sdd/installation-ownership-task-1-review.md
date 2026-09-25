# V2 spec compliance: Compliant with the adopted Task 1 correction

**Task quality: Approved.** All three actionable v1 findings are resolved by the finite three-file delta. This verdict covers the foundation and the explicit durability correction only; connected continuity and Phase 1 remain outside it.

## V2 strengths and finding resolution

- **Containing-directory durability resolved.** `apps/core/src/tuntun_core/deploy/ownership_store.py:205` opens the already-existing database parent before creating the witness child; `:236` fsyncs that held containing-directory descriptor before yielding the locked store. Positive path/descriptor revalidation occurs before and after creation and after the barrier (`:206`, `:208`, `:238`). Each acquisition repeats the barrier, so a failed initial attempt cannot bypass it on retry. New regressions verify missing-parent refusal without creation (`tests/unit/deploy/test_ownership_store.py:35`), the actual containing-directory device/inode in successful fsync calls (`:47`), and exact exception preservation with no admission or marker publication when its fsync fails, followed by successful retry (`:68`).
- **Same-context durability acknowledgement resolved.** Matching existing `publish` now syncs the witness directory before returning (`apps/core/src/tuntun_core/deploy/ownership_store.py:112`), and canonical fence validation is followed by the same barrier before acknowledgement (`:180`). The post-link fence regression (`tests/unit/deploy/test_ownership_store.py:233`) leaves a valid single-link marker, makes both repeated `fence` and `require_fenced` raise the injected error in the same lease, then proves the original operation and bytes survive recovery. The positive-record counterpart (`:273`) verifies repeated matching publication also fails until the barrier succeeds and preserves the original inode and bytes. These tests reach the actual post-link condition by starting fault injection after lock acquisition and allowing real file fsync.
- **Historical migration assertion restored.** `tests/integration/storage/test_migrations.py:309` again asserts `0023_search_status_lifecycle -> 0022_owner_approval_evidence` alongside the new 0024 edge and the existing older edges.

## V2 issues

- **Critical:** None found.
- **Important:** None remaining from v1; none introduced by this delta found.
- **Minor:** The inherited LangGraph `LangChainPendingDeprecationWarning` remains, as recorded in `.superpowers/sdd/installation-ownership-task-1-report.md:8` and its appended fix evidence. It does not block this bounded foundation correction; no unrelated warning cleanup is requested here.

## V2 evidence and limits

Read the fix brief, appended implementation evidence, and the exact three-file v1-to-v2 diff once. The other twelve foundation paths are unchanged per ROOT's custody report and retain the v1 source assessment. No additional outside-source check was needed, and no changed file needed rereading to complete a truncated function. This reviewer ran no tests, linters, application imports, Git commands, or native code and edited only this report.

Implementer evidence records five focused RED failures followed by five GREEN passes, then a final covering gate of 133 passes with one inherited warning (8a4cc6), Ruff check/format success for the three changed paths (efb03c/994592), and strict mypy success for the store (eaf071). ROOT subsequently supplied the fresh corrected finite gate: 456 passed with one inherited warning in 26.66s (8e66a4, exit 0), Ruff check and format passed for all 13 Python paths (7a43c8/68ae2b), and strict mypy passed for all three production modules (21dca6; existing unused macOS module note). ROOT reports all sessions terminal, final 15-path hashes and raw v2 terminal evidence saved, and no further source changes. These are implementer/ROOT-provided runtime results, not this reviewer's own reruns.

**Cannot verify from this delta:** genuine verified/consumed installer provenance and installed-path binding (Task 2); process-lock-before-SQL ordering at all CLI/async consumers; signer/native/network exclusion inside their writer scopes; terminal-release and exact-request reconciliation after unknown commit; Task 3's separate qualified legacy wrapper and ordinary authenticated passkey additions; actual wheel execution and power-loss behavior. Carry the exact cross-task follow-ups below forward. Passing this source gate does not establish those connected behaviors.

---

# Historical v1 review — superseded by the V2 verdict above

The following preserves original findings and cross-task follow-ups. Its former Needs fixes verdict is historical; the two durability findings and migration-edge finding are resolved as documented above.

## V1 spec compliance: Issues found

The foundation implements the requested contracts, store, SQL projection, migration, packaging, and bounded historical-fixture corrections. Two plan-mandated durability defects violate the binding durable-fence acknowledgement contract, and one older migration-edge assertion was removed despite Appendix E requiring its preservation. This is only a Task 1 gate.

## Strengths

- Strict immutable contracts and canonical serialization are present (`apps/core/src/tuntun_core/services/identity/installation_ownership.py:17`); signatures bind the domain and actual public key (`apps/core/src/tuntun_core/deploy/ownership_store.py:246`, `:256`; real synthetic-key tests at `tests/unit/deploy/test_ownership_store.py:52`).
- Generic migration creates only unavailable provenance and rejects downgrade (`apps/core/migrations/versions/0024_installation_ownership.py:76`, `:86`). Same-transaction helpers retain strict missing-schema refusal, including closure (`apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py:33`, `:149`). Real SQL tests cover rollback, first closure preservation, and forbidden terminal reset (`tests/integration/storage/test_installation_ownership.py:45`, `:65`, `:97`).
- Unsafe named closure records deny eligibility without yielding a valid receipt (`tests/unit/deploy/test_ownership_store.py:112`). The historical owner-action database is disposed even when assertions fail (`tests/integration/storage/test_owner_action_sessions.py:278`).

## Critical

None found in this finite source review.

## Important

1. **Plan-mandated: the witness directory's own creation is not durably published.** `apps/core/src/tuntun_core/deploy/ownership_store.py:203` creates `ownership-continuity`, but `:229` and `:230` sync only the lock file and that new directory. The containing database directory is never synced. Named-risk source check: `apps/core/src/tuntun_core/config/secure_paths.py:472` creates a missing path component, `:492` closes its parent, and `:527` returns after revalidation without a durability barrier. Syncing entries inside the new directory does not establish durability of its entry in its parent. A first `fence()` may therefore return success before the directory containing the permanent denial is durable. Establish and revalidate the containing-directory durability barrier before admitting operations; if multiple ancestors can be created, account for those entries too. Required focused regression: start with no witness directory, record descriptor identities at fsync, and assert the containing directory is successfully synced before a fence receipt; inject failure at that barrier and assert no successful acknowledgement. This is a defect in the prescribed body, not an unauthorized implementer deviation.

2. **Plan-mandated: a same-context retry acknowledges a publication whose directory sync failed.** `apps/core/src/tuntun_core/deploy/ownership_store.py:158` can fail after the file has been synced, linked as `closed.json`, and the temporary link removed. The first `fence()` correctly raises, but the valid single-link marker remains. While retaining that same `locked()` context, catch the exception and call either `require_fenced()` (`:172`) or `fence()` (`:183`): both return the marker without another sync, even if every directory fsync would still fail. The sync on a later lock acquisition (`:230`) does not cover this sequence. A readback proves current visibility, not successful durable publication. Require a validated durability barrier before acknowledging an existing fence, or poison the context after uncertain publication and refuse acknowledgements until reacquisition establishes durability. Preserve the first marker and permanent denial. Required focused regression: allow the record-file fsync, fail only the post-link directory fsync, assert the first call raises and the marker remains, then assert both same-context acknowledgement APIs cannot succeed while the barrier remains failed; after recovery they must preserve the original operation ID. `tests/unit/deploy/test_ownership_store.py:144` fails the earlier file fsync and therefore does not exercise this case.

## Minor

1. `tests/integration/storage/test_migrations.py:306` replaces the existing `0023_search_status_lifecycle -> 0022_owner_approval_evidence` assertion with `0024 -> 0023`. Appendix E explicitly requires retaining every older-edge assertion. Restore the former assertion alongside the new one; the present successful graph check no longer checks that particular edge explicitly.
2. `.superpowers/sdd/installation-ownership-task-1-report.md:8` reports one inherited LangChain warning, so test output is not pristine. This is acknowledged inherited noise, not evidence of a new foundation failure; track its source separately without broadening this task's production changes.

## Cannot verify from this foundation diff

- Verified and consumed fresh-install provenance, installed-path binding, and genuine producer-to-genesis composition: follow up in Task 2 with the actual producer/consumer chain and its negative tests. `seed_genesis_in_tx` is a primitive receiving an intent, not proof of upstream authorization.
- Consistent process-lock-before-SQL ordering across CLI and async consumers, no signer/native/network work inside a writer, and terminal-release reconciliation after unknown commit: check those callers and exact-request reconciliation in their integration tasks. The foundation separates store/signature/SQL functions but does not demonstrate those connected execution paths.
- Restore-only qualified legacy handling and authenticated passkey additions: verify Task 3 preserves this adapter's strict missing-table contract while supplying the separate qualified wrapper.
- Actual wheel build/install behavior and power-loss survival are not established by source assertions or this review. Follow up with the authorized packaging and durability verification gates when those are in scope.

## Assessment: Needs fixes

Source compliance is otherwise close to the frozen foundation, but a durable denial store cannot be accepted while either acknowledgement path can precede required persistence. Batch the two durability repairs and restored edge assertion, then run only their focused regressions plus the authorized finite gate.

## Review evidence and limits

Read the supplied 15-path beforeimage-relative package once, including the explicitly reconstructed search beforeimage; no HEAD/Git diff was substituted. No changed source needed a separate read to complete a truncated function. The sole outside-source check was the named newly-created-directory durability risk in `secure_paths.py`. No tests, linters, imports, native execution, Git commands, or production/test edits were performed by this reviewer.

ROOT supplied fresh corrected-code evidence: 451 tests passed with one inherited warning (48cc5b), Ruff check/format passed for 13 Python paths (68640b/ea7eff), and strict mypy passed for three modules (1c8e33). These are ROOT's reported runtime results, not independently re-executed results, and do not cover the two missing failure sequences above or establish connected continuity/Phase 1 readiness.
