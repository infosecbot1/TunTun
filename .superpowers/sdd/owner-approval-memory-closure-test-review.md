# Memory closure integration test packet review

Date: 2026-09-22

Reviewed packet: `.superpowers/sdd/owner-approval-memory-closure-test-review.diff`

Observed SHA-256:
`e98b1020811830a11d7b57f75173cb39e4644fe57f5106fa5bf6fb24c9eac200`

Scope: source review of the four integration-test modules in the immutable
before-copy-relative packet. The already reviewed production five were not
re-reviewed. No import, collection, pytest, SQL execution, Git operation, or
network operation was performed.

## Verdicts

- **Spec compliance: Needs changes.** One required profile helper route lacks
  behavioral coverage.
- **Test-source quality: Approved.** The authored tests otherwise use real
  producers, signer-backed evidence, actual UoWs, legal corruption, precise
  in-transaction witnesses, broad exact snapshots, and disciplined async
  cleanup.
- **Execution/acceptance: Unverified.** The author runtime/final report is still
  pending, and this review was intentionally read-only.

## Findings

### Critical

None.

### Important

1. **The cascade-enabled tombstone/retry profile route is not exercised.**
   `tests/integration/data_lifecycle/test_export_delete.py:6321` names a replay
   scenario, but its second phase calls
   `action_mutations.complete_post_commit(...)` at line 6510; it does not call
   `SqlProfileDataDestroyer.destroy_profile_data(...)` again and therefore does
   not enter the already-revoked/version+1 branch of the cascade-enabled
   destroyer. The only direct destroyer retry at lines 7242-7263 constructs the
   destroyer without `subject_revocations`, so it covers the noncascade retry
   branch only. The deadline case at lines 5817-5834 likewise covers normal and
   retry behavior only for the noncascade destroyer. Consequently the packet
   proves three of the four required helper-call routes, but not the
   cascade/tombstone retry call that must also pass the mandatory closure writer.
   Add a real-format-1 action/memory case that constructs the destroyer with the
   real subject cascade, presents the canonical already-revoked version+1 state,
   invokes `destroy_profile_data`, and authenticates the resulting first-slot
   evidence and replay-stable bytes.

### Minor

None.

## Confirmed strengths

- The subject owner uses a real staged format-1 request, opens the signed closure,
  proves implicit rollback and committed repeat, legally corrupts the selected
  request for exact rollback, and gates cancellation after the actual callback
  (`tests/integration/memory/test_sql_memory.py:2360`, `:2462`, `:2568`).
- Consent coverage distinguishes the independent memory selector from its guarded
  supporting-action selector, includes no-action and real action-backed requests,
  claim/receipt and terminal exclusions, preserved decisions and first closure,
  malformed-selected rollback, audit rollback, and actual callback cancellation
  (`tests/integration/memory/test_child_memory_consent_revocation.py:548`, `:680`,
  `:858`, `:898`, `:943`, `:990`, `:1105`, `:1160`, `:1263`).
- The profile deadline matrix uses real staged action and memory requests at
  before/equal/after deadline, persists a real execution claim before recording
  accepted-action history, retains the decision, excludes the deletion proposal,
  proves legacy no-backfill, and preserves event bytes on the noncascade retry
  (`tests/integration/data_lifecycle/test_export_delete.py:5719`).
- Profile corruption is a legal delete/reinsert with a bad MAC; the test witnesses
  source updates before rejection and compares a broad snapshot that includes
  owner authority, routes, search budget, job state, inventory, and both evidence
  namespaces (`tests/integration/data_lifecycle/test_export_delete.py:5912`).
- All three cancellation tests own task and waiter handles, detect timeout and
  early completion, release/cancel/join in `finally`, preserve primary failures by
  attaching cleanup notes, and assert exact post-cancellation rollback. The
  profile scenario helper also closes its factory on setup failure
  (`tests/integration/data_lifecycle/test_export_delete.py:2140`, `:6006`).
- The full self-delete case proves the real cascade wins the first slot with
  `subject_revoked`, including the actual deletion proposal, while the later
  profile selector excludes that proposal (`tests/integration/data_lifecycle/test_export_delete.py:6137`).
- The overview test retains the legacy external-pending projection and explicitly
  proves that canonical format-0 inventory is expired without fabricated evidence
  (`tests/integration/storage/test_owner_overview_snapshots.py:759`).

## Unverified acceptance items

- Callable execution, SQL trigger behavior, runtime pass counts, warnings, and
  cleanup behavior under the actual runner remain unverified until the pending
  focused/full gates complete.
- Final four-file hashes and the author report's terminal handle ledger were not
  yet available in the report reviewed here.
- The packet contains no new trigger/FK bypass, and its malformed-row changes use
  legal delete/reinsert operations; this is a source observation, not runtime
  proof.
- Unchanged production behavior and unchanged legacy fixtures are outside this
  packet review except where the added assertions directly exercise them.
