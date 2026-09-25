# Search Status authentic accounting verifier — implementation brief

2026-09-23. RELEASED for source/offline implementation, not full Task 3 acceptance.
This is the accounting prerequisite in the accepted Task 3 implementation plan.

## Goal and authority

Implement the two synchronous, read-only caller-UoW verifiers specified in
`search-status-task3-repository-blueprint.md` section 4, including authentic
historical success, conservative non-success, outstanding, released and denied
chains. Keep SearchReceipt proof success-only. This is real reusable production
code for the subsequent status repository, not an alternative status endpoint.

Read the accepted blueprint sections 3–4 and the whole
`search-status-accounting-current-source-map.md` first. Current source governs
over old preflight line numbers. The old ordinary settled-source deletion issue
is already repaired; do not reopen it. Root adopts the source map's narrow
denied-pricing seam and zero-call released branch as internal implementation
details under the user's delegated minor-design authority.

## Ownership and hard constraints

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Own production edits ONLY:

- `apps/core/src/tuntun_core/services/search/receipts.py`
- `apps/core/src/tuntun_core/services/budget/evidence.py`
- `apps/core/src/tuntun_core/services/budget/guard.py` ONLY a narrow read-only
  helper extraction from `require_settlement_in_transaction`, if needed to share
  proof; its existing signature/behavior and all mutating methods remain intact.

Own tests ONLY:

- New `tests/integration/search/test_search_accounting_verification.py`
- `tests/integration/search/test_search_receipts.py` only targeted regression
  additions needed for the success-only wrapper; preserve existing tests.

Own associated before-images, exact delta, hashes and final report under
`.superpowers/sdd/search-status-accounting-verifier-*`.
Capture exact dirty before-images using apply_patch before reopening existing
files. Existing unrelated work belongs to the user. No Git writes, install,
download, uv run, network, browser, listeners, SSH, VPN, robot, provider, native
capture, installed database, Keychain, credentials or commissioning. No new
worktree. No edits outside named source/test/artifact paths. No child agents.
All source/artifact writes use apply_patch; no shell/Python file-write tricks.

You are sole Python/SQL runtime owner after root dispatch. Use existing `.venv`
and private synthetic SQLCipher fixtures only. Root and other agents remain
source-only. Announce exact live handles and terminal outcomes; do not restart
on observation timeout. Run one test process at a time. Do not collect prepared
`test_search_status_persistence.py`; its repository dependency is absent.

## Frozen public interfaces

Keep these functions and frozen/slotted value types in `receipts.py`:

```python
verify_search_accounting_in_uow(
    uow, *, reservation_id: UUID, household_id: UUID, turn_id: UUID,
    route: SearchRouteAuthorization | None, budget_evidence, now: datetime,
) -> VerifiedSearchAccounting

verify_persisted_search_receipt_in_uow(
    uow, *, route: SearchRouteAuthorization, budget_evidence, now: datetime,
) -> VerifiedSearchReceipt | None
```

`VerifiedSearchAccounting` fields:
`reservation_id: UUID`, `provider_call_id: UUID | None`,
`cost_ledger_id: UUID | None`, `reservation_state` (denied/reserved/sent/settled/released),
`reservation_outcome` (existing five BudgetOutcome values), `transport_phase`
(existing closed vocabulary), `provider_call_outcome` (existing closed vocabulary
or None), `reservation_created_at: datetime`,
`provider_call_finished_at: datetime | None`, `settled_at: datetime | None`,
`reserved_micros_sgd: int`, `charged_micros_sgd: int | None`.

`VerifiedSearchReceipt` fields only:
`receipt_id`, `route_authorization_id`, `turn_id`, `reservation_id`,
`provider_call_id`, `cost_ledger_id` (all exact non-nil UUID), `outcome`
(answered_with_citations/no_accepted_public_sources), `occurred_at: datetime`.
All values are exact immutable primitives, no rows, costs in receipt value,
content, commitments or callbacks. Use Literal aliases for closed vocabularies.

Define `SearchSourceVerificationError(PermissionError)` beside these functions,
with a validated `.reason` Literal of `source_missing`, `source_corrupt`,
`source_binding`, `accounting_unavailable`, `unsupported_source_contract`.
Exception text is only that fixed reason, never raw source/error content.
The future SQL status repository will translate this explicit boundary into
its own closed SearchStatusSourceUnavailable type. Do not import the future
repository from receipts or create a generic evidence framework/cache.

## Required proof and design decisions

- Exact UUID/primitive/bounded-amount shapes, canonical UTC timestamps and
  explicit trusted-now source-time bounds. Exact canonical route and budget.turn
  records, full identity equality, web_search purpose, one-call usage ceiling.
  Reopen supplied route from the actual canonical storage key and compare full
  contract. Do not require current consent/review, route expiry or today's catalog.
- Query all implicated calls/ledgers before equality checks. Do not hide a wrong
  attempt/authorization/reservation by filtering it away. Unexpected extras,
  partial HMAC columns, corrupt bindings or unsupported multipass fail closed.
- Reuse/extract the union of `_require_terminal_settlement` success proof and
  current guard terminal read proof. No writer calls from observers; no current
  monthly/hard-limit reevaluation. Existing recorded hard-cap flag is checked as
  an exact boolean-shaped field, not recalculated from other later settlements.
- Successful settled money is valid without a SearchReceipt; it must not imply
  answered/cited. Failed/cancelled/ambiguous settled money requires authentic
  full-reservation conservative evidence, no fabricated usage receipt or zero.
- Outstanding authentic reservation stays outstanding through finished-but-
  unsettled transport. Released proof permits genuine zero-call not-claimed
  release and the genuine cancelled-call release, with no ledger/charge/sent
  contradiction. Preserve guard's call-owner released reader contract.
- Denied proof recognizes all real writer shapes. Hard-limit denial retains a
  positive authenticated quote but reserves zero. Add a narrowly named denied
  snapshot verifier in BudgetEvidenceService sharing authenticated parsing and
  binding; do not weaken normal amount equality or use a generic skip flag or
  fake modified row. Unknown-price and cloud-egress-frozen deny intentionally
  have no pricing group. Validate complete null group, exact denial and no
  call/ledger/transport/terminal accounting. Validate real quote amount bounds
  and recomputation from its signed usage ceiling for the hard-limit branch.
- Receipt reopening verifies success-only accounting and the exact deterministic
  receipt ID, single route/reservation/ledger tuple, commitment binding, provider,
  recorded review, charge, controlled pass/count/outcome/time shape. Missing
  receipt returns None only after authentic source/accounting proof. Do not
  promise to recompute unavailable content HMAC payloads or refetch citations.
- All reads use exactly the caller's UoW, with no commit/rollback/new UoW,
  persistence, audit generation, lifecycle publication or ownership permit.
  Repository inventory later owns exhaustive prefix/alias/orphan coverage;
  do not pretend an exact-key read proves the whole table is covered.

## Test-first implementation sequence

- [ ] Inspect current genuine writer fixtures in test_search_receipts.py and
  budget evidence/revocation tests; preserve exact dirty before-images.
- [ ] Add focused tests and run them BEFORE implementation. Initial absent API
  import is recorded as prerequisite failure, not a behavioral RED; stage a
  minimal callable boundary if needed, then demonstrate genuine missing proof
  or incorrect result assertions. Never manufacture a failure in old code.
- [ ] Implement exact success proof/immutable values, demonstrate GREEN on real
  reserve/route/consume/finish/settle writer chains, including missing receipt.
- [ ] Add and observe RED/GREEN for failed/cancelled/ambiguous settlement, every
  open transport state, zero/one-call released, three real denied shapes.
- [ ] Cover cross-household/turn/route/request/attempt, extra wrong-attempt call,
  extra ledger, noncanonical JSON/IDs/time, partial/tampered HMAC, wrong charge/
  policy/FX/recorded flags and future source times. Verify source snapshots stay
  unchanged on both successful and failed reads. No fake settled inserts for
  positive controls; use authentic synthetic producers then mutate for negatives.
- [ ] Cover receipt recognized outcomes/deterministic ID/tuples/counts/provider/
  review/charge/time, unsupported multipass, real missing receipt, and successful
  historical reopen after current consent/review/clock/month state has changed.
- [ ] Run focused suite throughout; final affected budget/search regression
  suite once after self-review, plus Ruff check/format and source-aware mypy
  on changed production paths. Name commands/output/exit codes exactly. If
  existing unrelated failure/dependency is encountered, report, do not suppress.
- [ ] Freeze exact scoped source delta (dirty before vs final, not HEAD), final
  hashes and report; return all runtime ownership to root. No Git commits.

Report: `.superpowers/sdd/search-status-accounting-verifier-implementation-report.md`.
Include full commands and terminal handles, genuine TDD evidence, files/hashes,
exact error/result contract, source coverage and limitations, before/delta paths,
and self-review. Return concise DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT/BLOCKED.
Root will independently review source and run its own acceptance gate. This
slice does not complete status repository/private producer ownership/Gate B or
any installed/home/full Phase 1 requirement.
