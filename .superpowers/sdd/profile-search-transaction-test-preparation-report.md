# Profile-search transaction test preparation report

Status: **SOURCE-PREPARED ONLY**. No Python process, import, test runner, static checker,
SQL execution, Node process, Git command, network access, installed application, or device
was used for this preparation. This report is not a RED/PASS claim and is not acceptance
of the accounting work or the future profile-search cleanup implementation.

## Ownership and provenance

This preparation created only the two transferred paths:

1. `tests/integration/data_lifecycle/test_profile_search_transaction.py`
2. `.superpowers/sdd/profile-search-transaction-test-preparation-report.md`

The test path did not exist at the original handoff, so its original initial state is
`ABSENT`. Root reopened this same-author source after reviewing the first prepared SHA-256,
`cf3fdeaaf238f341ff65d71f11dfda79e45db19da6963625f8bca09005db64ad`.
Its corrected frozen SHA-256 is
`dcc3c93a6a01d8c6e5b47ff40437c9549cfab8fa4bcc50cc05aa49a57cab3d9a`
(551 lines). The report path also did not exist at the original handoff; its correction
baseline SHA-256 was
`15f9054faa122d7218eae368329a6280158f33881bb0df7f62a3be358aad907e`.
Its corrected final hash is supplied in the handoff message rather than embedded in the
file, because embedding a file's own hash would invalidate it.

The source preparation was based on the complete approved Task 2, Task 3, and interface-gap
sections of:

- `search-settled-cleanup-production-blueprint.md`, SHA-256
  `45b0257ba2b04dcb5759fc4cddfaa19b23dbbec025dd5d4cba9b674616f90c78`;
- `profile-search-cleanup-implementation-brief.md`, SHA-256
  `fc101ca5686f5a83dfa9a4ab265cb625aeb0c82bd08a20cb42b868890dc76007`.

Existing real-chain shapes were taken from the profile deletion, search receipt, search
revocation accounting, Task 1 identity, and full-head SQLCipher fixture sources. No shared
helper or production source was changed.

## Six-case inventory

1. Authentically reserve, consume, start, attest exact provider usage, finish, settle, and
   record an `answered_with_citations` search receipt for the deletion target. Direct
   authenticated profile destruction must remove that exact route, receipt, and consume
   marker in its transaction while retaining the exact full provider call, reservation,
   and sole ledger row. An unrelated subject's full chain is byte-for-byte unchanged. The
   same authenticated destruction replay returns the same tombstone and changes no captured
   database row.
2. The same proof for an authentic `no_accepted_public_sources` rejected receipt, including
   the empty-excerpt/empty-citation receipt shape and authenticated replay.
3. An authentic target stopped at `marked_sent` is destroyed. Destruction must first finish
   its call as ambiguous and its reservation as settled, create exactly one conservative
   full-reservation ledger row, and only then remove its exact route and consume marker.
   The real subject-revocation worker subsequently drains the real outbox once and then
   reports empty without failing because the route metadata has already been removed.
4. The same proof for a target stopped at `network_invocation_starting`.
5. A scoped SQLite trigger ignores the target's cost-ledger insert. The expected
   `budget_ledger_insert_failed` failure must roll back the complete source, accounting,
   profile, owner/session, deletion-job, and revocation state. The trigger is removed in a
   `finally` block, and every `run_sync` callback returns detached primitives.
6. An otherwise authentic succeeded/exact-usage target has its terminal ledger usage proof
   changed to a coherent-but-contradictory value through the established test-only SQL
   corruption approach. `budget_terminal_settlement_unproven` must leave the complete
   corrupted baseline unchanged, including the still-active profile and open deletion job.

The first and second parameterized rows plus the third and fourth parameterized rows count
as four independently collected cases; the two rollback tests bring the inventory to six.

## Authenticity and transaction boundaries

- The module imports the existing full-head `migrated_database` fixture explicitly.
- It uses `build_test_task1_accounting_factory` to obtain one authentic factory/guard pair,
  then passes that exact guard to the Task 1 identity container and the future required
  `SqlProfileDataDestroyer(..., budget_guard=guard)` constructor.
- It constructs the provider/receipt `BudgetEvidenceService` locally from the same
  `keys.receipt.root_key`, `keys.receipt.key_id`, and exact local clock used by the authentic
  factory guard. That one matching service is shared by every provider call, usage
  attestation, and controlled receipt operation in both the target and unrelated chains.
  The incompatible generic pytest `budget_evidence`/`route_clock` fixture and its plugin
  dependency are not used.
- Search evidence is created through `BudgetGuard.reserve`, real route persistence and
  consumption, `BudgetGuard.mark_sent`, real provider-call state transitions, genuine
  signed provider usage attestation, `BudgetGuard.settle`, and the controlled receipt store.
- Profile destruction uses the real `SqlProfileDataDestroyer`, real subject-authority
  cascade, real deletion job, and a command/authentication binding created by the existing
  profile action helper. There is no fake guard and no prewritten settled happy-path SQL.
- Success assertions retain complete row values for the call, reservation, and unique
  ledger, not merely counts. Unrelated route, receipt, marker, call, reservation, and ledger
  rows are also captured in full.
- Failure assertions compare complete captured rows from households, sessions, subjects,
  current owner authority, runtime settings, idempotency receipts, provider calls, budget
  reservations, cost ledger, revocation outbox, and revocation effects.
- If `_profile_case` setup raises before returning ownership to a test, it awaits the
  factory's `aclose()` shutdown boundary so the created executor is drained and closed.

## Deliberate fidelity boundary for in-flight receipts

An authentic `marked_sent` or `network_invocation_starting` call cannot have a controlled
search receipt: that store requires a succeeded provider call and proven settled ledger.
The approved blueprint likewise states that terminal cancelled/in-flight work may
legitimately have no `SearchReceipt`. Cases 3 and 4 therefore prove that no receipt existed,
that no receipt is fabricated, and that the exact route and consume marker are removed only
after conservative accounting finalization. They do not falsely claim deletion of an
impossible pre-settlement receipt.

## Required future integration assumptions

1. Production must add the already-resolved, required, no-default `budget_guard` keyword to
   `SqlProfileDataDestroyer`; the current constructor does not yet accept it. The test module
   intentionally names that future public contract and must not be executed before the
   accounting owner releases the implementation lane.
2. The destroyer must invoke the shared synchronous search-graph coordinator inside its
   active profile-deletion UoW, before subject-revocation cascade handlers can remove source
   metadata. It must not open a nested async UoW.
3. The coordinator must prove existing terminal accounting without rewriting it, finalize
   in-flight network-started work conservatively through the exact guard, delete the exact
   target route/receipt-if-present/consume marker, and preserve all call/reservation/ledger
   evidence.
4. The post-commit provider-route revocation handler must treat a terminal call whose search
   route was already removed by the owning deletion transaction as completed work, not as
   missing evidence.
5. The full-head SQLCipher fixture must continue to contain the Task 1 accounting, subject
   revocation, action-authority, and profile-deletion schemas used by the real containers.
6. The genuine provider attestation API and web-search price policy must retain their
   current exact-usage and `conservative_full_reservation` semantics.

## Explicitly unclaimed coverage

These are bounded direct-destroyer transaction tests. A successful direct destruction ends
at `backup_reconciliation_pending`; it does not exercise `ProfileDeletionService` completion,
managed backup reconciliation, post-deletion archive creation, archive exclusion, or final
`complete` publication. Those remain required service/archive proofs in their owning suites.
This module also does not replace the separate SQL graph-integrity validator regressions or
the accounting acceptance gates. Runtime/TDD execution, formatter/linter/type-checker work,
and any necessary source corrections belong to the sole runtime/implementation owner after
the accounting gate is accepted.

## Freeze

Both paths are frozen at source handoff. Any change requires an explicit reopen from the
root owner; otherwise the runtime owner should consume the exact hashes reported here and in
the handoff message.
