# Ordinary settled cleanup — bounded implementation review

2026-09-23. Prepared review brief; start only on root's explicit dispatch after
the implementer's owned paths are frozen. Existing worktree and dirty baseline
are authoritative; HEAD is unchanged f779ee813929fdcf142d4adc681d2704c83f3a09.
There is no committed base/head range for this increment. Use the preserved
before copies and exact supplied diff, never the whole dirty branch diff.

Read the complete `search-settled-cleanup-ordinary-implementation-brief.md`,
`search-settled-cleanup-ordinary-report.md`, and
`search-settled-cleanup-ordinary-review.diff`. Assess spec compliance and code
quality of that exact ordinary-close/consent/privacy slice, including the
root-requested post-proof mutation rowcount rollback correction. Inspect the
frozen answered/rejected receipt-close regression for its real source-chain
assertions. Full profile-dependent destruction/backup handling and the separately
confirmed provider-revocation ledger defect remain pending required work; this
review is not full cleanup/Phase 1 acceptance.

Global constraints copied from the controlling production plan:

- This implements the already-approved dependent-record deletion policy; it
  does not add a retention duration, tombstone type, or deletion authority.
- Preserve `audit_receipts`/audit segments and remove only the existing profile
  pseudonym mapping. Preserve provider calls, budget reservations, and the cost
  ledger under their existing retention.
- No migration is required. SearchReceipt, routes, and consume markers already
  live in `runtime_settings`/`idempotency_receipts`.
- Search Status index hooks are deferred to Task 3 because no index exists yet.
  Do not add a dummy table, callback, no-op adapter, or future-facing test here.
- A receipt/route ownership mismatch is an integrity failure. Never compensate
  with a broad `search.receipt.%` or idempotency-prefix deletion.
- `expires_at` on an idempotency receipt is not proof of physical deletion. No
  production lifecycle writer currently deletes expired `search.route.consume`
  rows, so an expired orphan remains an integrity problem until an authorized
  repair exists.

Review the exact settled-preservation boundary; actual proof of unconsumed,
claimed-unsent and already-released states; canonical route/marker/call binding;
scope/attempt mismatch handling; post-proof CAS and deletion failure atomicity;
replay denial after exact marker+route removal; preservation of unrelated state;
and whether real SQLCipher tests establish these facts rather than just matching
a fake's SQL strings. Existing fixture updates must maintain actual semantics,
not erase failing cases. The author report carries runtime evidence; do not run
duplicate tests. Root will independently verify the frozen gate.

Use the requesting-code-review/task-review template, but do not modify source,
tests, index, HEAD or branch. No Python/import/SQL/pytest/Ruff/Node, external
operations, new worktree or child agents. Write only
`.superpowers/sdd/search-settled-cleanup-ordinary-review.md` via apply_patch.
Return both Spec Compliance and Code Quality verdicts, C/I/M findings with exact
source/test line citations and smallest bounded correction; distinguish findings
about this slice from separately required integration obligations. Source-only
review cannot claim runtime or production readiness.
