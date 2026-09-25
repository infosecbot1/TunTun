# Spec compliance: Issues found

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
