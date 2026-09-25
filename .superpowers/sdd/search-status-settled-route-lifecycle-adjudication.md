# Search Status — settled route lifecycle adjudication

2026-09-22. Bounded SOURCE-only follow-up. No imports, runtime, SQL execution,
tests, network, Git mutation, or production edit was performed. This document
applies already accepted controlled-web and deletion requirements; it does not
choose a new retention policy or authorize implementation.

## Adjudication

### A. Ordinary turn close or cancellation after SearchReceipt commit

The accepted terminal contract preserves the durable, content-minimized result:

- Query/result/excerpt/answer bodies clear on every terminal path, while durable
  receipts remain (`docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md:31-32`).
- Privacy/stop/cancel clears ephemeral registries and bodies, settles begun
  attempts, and says that only the content-minimized receipt remains (`:1086-1095`).
- The anchor likewise says every provider/search reservation settles, all turn
  bodies clear, and content-minimized receipts remain locally
  (`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:286-291`).
- The accepted Search Status state table requires cancellation/privacy/session
  end after receipt commit to preserve `validated` or `rejected` and the exact
  SearchReceipt, including an explicit after-receipt cancellation test
  (`.superpowers/sdd/search-status-design-draft.md:74-80,164-167`).

Within ordinary/revocation cleanup, the accepted route-deletion contract is
narrower. Consent revocation
deletes **still-unconsumed** routes; consumption-first work is already in flight
and is cancelled/settled without recall
(`2026-08-27-tuntun-phase1-controlled-web-execution.md:583-585`). The accepted
CW01 repair makes the same boundary explicit for consent revocation, privacy-turn
revocation, and profile-deletion mechanics: release a **proven-unsent** budget
before deleting its route (`docs/superpowers/plans/2026-09-06-cw01-controlled-web-repair.md:47-80`).
The anchor permits budget release only with exact proven-unsent transport;
sent/ambiguous work settles conservatively
(`2026-08-27-tuntun-phase1-anchor-design.md:286,464-469`).

Under the current persisted contract, retaining a consumed, settled route on
ordinary cleanup is therefore a repair of the existing boundary, not a new
retention-policy selection. `ControlledSearchReceiptStore.record` cannot create
the receipt without reopening the persisted route and verifying its settled
reservation/call/usage/ledger chain
(`apps/core/src/tuntun_core/services/search/receipts.py:166-199,301-434`), and
household authority is available from the route rather than the receipt alone
(`search-status-design-draft.md:28`). No approved compacted source replaces that
route after commit. The bounded repair is only: ordinary cleanup must not pass a
settled consumed route through the proven-unsent deletion path while its receipt
remains. It does **not** decide the eventual route/receipt retention duration.

There is one wording tension to retain as an explicit constraint. Controlled
web says “only the content-minimized receipt remains” after terminal cleanup
(`controlled-web-execution.md:1094`), but the implemented SearchReceipt is not a
self-verifying source: `load_for_turn` parses it without reopening lineage
(`receipts.py:157-164`), while creation/strong verification needs the route. No
accepted compaction/tombstone format reconciles literal route removal with a
verifiable retained receipt. Task 3 must not invent one.

### B. Consent revocation and privacy revocation

The governing distinction is consumption, not the later accounting state:

- Revocation-first deletes every still-unconsumed authorization in the same
  transaction as the consent receipt. Consumption-first work remains an
  in-flight attempt, is cancelled best-effort, and settles conservatively
  (`controlled-web-execution.md:585`).
- Cancellation or generation drift revokes authority and reconciles the
  reservation once (`:850`); Privacy Shield/stop/cancel closes future permits
  and ephemeral state without claiming prior egress was undone (`:31-32,1094`).
- The CW01 repair explicitly scopes consent, privacy-turn, and profile deletion's
  shared route helper to proven-unsent release-before-delete
  (`cw01-controlled-web-repair.md:60-80`). Existing revocation tests encode the
  same split: unconsumed deletion at
  `tests/integration/search/test_search_revocation.py:233-264`, consume-first
  cancellation/settlement at `:308-345,474-564`, and privacy-turn deletion only
  from a seeded unsent route at
  `tests/unit/privacy/test_route_receipts.py:351-375`.

Therefore consent or privacy revocation does not authorize deletion merely
because a consumed attempt has since reached `settled`. With a committed
answered or rejected SearchReceipt, the ordinary source pair remains verifiable;
current authority is revoked independently. This is an existing contract repair
to the helper's over-broad settled branch, not new source-retention authority.

### C. Profile deletion

Profile deletion has a distinct, stronger lifecycle contract. It records a
tombstone, revokes live access, and removes profile-owned durable, cache, index,
pseudonym, credential, **route**, timer, and wrapped-key inventory
(`docs/privacy/data-lifecycle.md:1-13`). The normative plan requires dependent
record destruction plus index/pseudonym cleanup and proves no resurrection from
managed backups (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1593-1623,1822-1839`).
Only content-minimized tombstone receipts required for audit integrity survive;
profile deletion removes identity mappings without deleting the audit chain
(`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:420-435`;
`2026-08-27-tuntun-phase1-anchor.md:476`).

Consequently the ordinary-cleanup repair cannot simply retain a settled route
through profile deletion. The route and Search Status index are explicitly
profile-owned deletion inventory. But the accepted sources do not expressly
classify `search.receipt.<turn>` as a profile-owned dependent record to destroy,
an audit-integrity tombstone to retain, or a source to transform. The receipt
itself carries no subject/household field; deleting its route removes the only
authoritative household/subject lineage used by the current verifier. The
current profile-deletion implementation deletes the route through the shared
helper and has no `search.receipt.*` deletion/tombstone writer
(`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:1978-1989`;
`services/search/receipts.py:151-199,467-514`).

Profile deletion therefore requires a distinct source-coupled policy and owner:
the accepted broad deletion obligation proves that route/index cleanup is
required, while the exact SearchReceipt disposition and verifiable minimized
post-delete evidence remain unanswered. Task 3 may require its index mutation to
share the authoritative source transaction, but it may not decide whether that
transaction deletes the SearchReceipt, replaces it with an approved tombstone,
or follows another reviewed lifecycle.

## Current contradiction and decisions still missing

1. `_release_proven_unsent_search_route_budget_in_transaction` treats an
   already-finished `settled` reservation as success, and its caller then deletes
   the route unconditionally
   (`services/search/route_authorization.py:734-776,825-864`). That contradicts
   the accepted unconsumed/proven-unsent boundary when reached from ordinary
   close, consent revocation, or privacy revocation. Profile deletion is governed
   by the distinct deletion contract above.
2. The ordinary terminal contract retains an exact SearchReceipt, but no
   approved self-verifying compact receipt/tombstone replaces the route evidence.
   The final route/receipt retention duration is not specified.
3. Profile deletion mandates route/index removal, but no accepted search-specific
   deletion classification or writer couples the SearchReceipt to that removal.
   That question belongs to the profile-deletion/source-lifecycle owner, not to
   Search Status persistence.

## Smallest production-shaped SQLCipher reproduction

The smallest bounded witness belongs in
`tests/integration/search/test_search_receipts.py`; that file already has the
real migrated SQLCipher/UoW fixture and the complete authenticated accounting
chain. `tests/fixtures/provider_routes.py:31-62` creates a migrated private
SQLCipher database and real `AsyncUnitOfWorkFactory`; the alias at
`tests/fixtures/provider_egress.py:1706-1708` supplies it as
`async_uow_factory`.

Add one parametrized test for `answered_with_citations` and
`no_accepted_public_sources`:

1. Reuse `_settled_route` (`test_search_receipts.py:85-207`). It executes real
   `BudgetGuard.reserve`, `SqlSearchRouteAuthorizations.persist_issued_in_uow`
   and consume, `BudgetGuard.mark_sent`, `ProviderCallRepository.finish` with an
   authenticated provider-usage receipt, and `BudgetGuard.settle`; it verifies a
   real cost-ledger row. No receipt, settlement, or ledger repository is mocked.
2. Build the answered draft with existing `_draft` (`:43-82`). Build the rejected
   case exactly as the existing zero-source test does: empty excerpts/citations,
   limitation answer, and `decision_code="no_accepted_public_sources"`
   (`:457-486`). Persist through real `ControlledSearchReceiptStore.record` and
   first assert the route and receipt reopen.
3. Instantiate the production `SearchRouteTurnLifecycle` with the same factory,
   `SearchRouteRevocationEffects(SearchRouteRevocationOutbox())`, the fixture
   clock, and a deterministic event ID, then call
   `close_turn(turn_id=route.turn_id, reason="cancel")`. This is the smallest
   direct ordinary-cleanup owner; its real transaction/outbox path is
   `services/search/route_authorization.py:529-584`.
4. Characterize the current defect: the budget/call/ledger remain settled, the
   receipt key still parses, but `require_issued_in_uow` reports the route
   unknown and an idempotent `record` retry cannot reverify it. The repaired
   ordinary-close assertion is that both outcome variants keep the consumed
   settled route and exact receipt verifiable; unsent deletion remains covered by
   `test_search_route_persistence.py:428-508`.

That two-case witness is sufficient to prove the shared helper defect without
mocked accounting. Consent and privacy caller regressions can reuse the same
settled-chain helper in their existing files after the ordinary invariant is
fixed. Profile deletion must remain a separate real
`tests/integration/data_lifecycle/test_export_delete.py` case using
`lifecycle_database` and `_sql_profile_deletion_service` (`:309-317,1821-1869`),
but its expected SearchReceipt assertion must wait for the distinct policy
decision above; an unsent-only profile fixture (`:1661-1693,5658-5714`) cannot
adjudicate settled source coupling.

## Bounded disposition

- **Existing contract repair:** exclude consumed/settled routes from ordinary
  close, consent-revocation, and privacy-revocation proven-unsent deletion while
  their durable receipt/source chain remains.
- **Not adjudicated by existing search cleanup policy:** the eventual retention
  duration or a compact replacement for the route/receipt source pair.
- **Separate authority required:** profile deletion's exact coupled disposition
  of SearchReceipt, route, and Search Status index. The general deletion contract
  requires route/index cleanup, but Task 3 cannot invent the missing receipt
  classification.

## Supplement — profile-deletion classification resolved

This supplement supersedes Section C's claim, current-decision item 3, the
profile-deletion qualification in the reproduction section, and the last
bounded-disposition bullet above. The bounded source check found no accepted
retention or chain-integrity authority that makes an ordinary SearchReceipt a
separate major policy choice during profile deletion.

### Existing authority already classifies the dependent search records

The normative deletion step requires destruction of dependent records plus
index and pseudonym cleanup, deletion of every managed backup containing the
profile, a verified post-deletion backup, and proof that restore cannot
resurrect the profile
(`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1593-1612`). The
retention exception is narrower: audit receipts retain their integrity chain
while profile deletion removes their identity mapping, the provider cost ledger
is retained for 13 months, and only content-minimized tombstone receipts needed
for audit integrity survive export/delete
(`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:420-435`).

SearchReceipt is not that exception. Its contract contains route, turn,
reservation and settlement IDs, commitments, decision, cost, and time, but none
of the ordinal/public-hash/HMAC chain fields of AuditReceipt
(`packages/contracts/src/tuntun_contracts/search.py:279-315`;
`packages/contracts/src/tuntun_contracts/audit.py:12-29`). It is stored as
ordinary `search.receipt.<turn>` JSON in `runtime_settings`, not in the
append-only `audit_receipts` table
(`apps/core/src/tuntun_core/services/search/receipts.py:151-199,467-514`;
`apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py:188-207`). Only
`audit_receipts` has database no-update/no-delete triggers
(`apps/core/migrations/versions/0001_foundation.py:15-23`). The bounded search
found no SearchReceipt or `search.receipt` dependency in the audit service,
data-lifecycle service, SQLCipher lifecycle adapters, or audit-segment schema.
The accepted ordinary-cancellation rule that keeps a SearchReceipt is therefore
not a contrary profile-deletion retention rule.

Accordingly, deleting each exact target-linked ordinary SearchReceipt together
with its profile-owned route implements the existing dependent-record deletion
policy; it does not choose a new retention duration or invent a tombstone. For a
multi-pass receipt, all referenced routes must be resolved before deletion: the
receipt is target-linked only when its complete route set belongs to the target
profile. A mixed or missing ownership set is an integrity failure, not grounds
for a partial or broad prefix deletion.

### Consume marker and preservation boundary

Route consumption writes a normal `idempotency_receipts` row with operation
`search.route.consume`, scope equal to the route authorization ID, key equal to
the attempt ID, state `consumed`, and expiry equal to the route expiry
(`apps/core/src/tuntun_core/services/search/route_authorization.py:1163-1177,1188-1251`).
That table is a generic expiring operation/scope/key store, separate from the
audit chain (`anchor.md:463,475-476`;
`foundation_0001.py:163-207`). SearchReceipt creation verifies the persisted
route, reservation, provider call, usage receipt and cost ledger, but does not
use the consume marker as retained audit evidence
(`services/search/receipts.py:301-434`). Once profile deletion removes the
route, the exact `search.route.consume` row identified by route ID plus attempt
ID is another target-linked dependent record. It must be removed in the same
bounded ownership cleanup; unrelated idempotency rows, including deletion-job
idempotency, are outside that authority.

This classification explicitly preserves the append-only AuditReceipt and
audit-segment chain, removing only the profile pseudonym mapping, and preserves
the cost ledger for its accepted 13-month period. It also does not authorize
Task 3 to delete provider-call, budget-reservation, or other accounting evidence
whose existing retention remains in force
(`anchor.md:475-481,1603-1605`; `anchor-design.md:430-435`). The profile-deletion
audit tombstone remains an audit record; the ordinary SearchReceipt must not be
converted into a new tombstone format without separate approval.

### Managed-backup coupling is an implementation coverage gap, not a policy gap

Before deletion, the backup catalog does the right coarse operation: it indexes
backup/profile membership, blocks on unindexed archives, and deletes every
indexed archive containing the target
(`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:586-638,3761-3850`).
But the concrete content indexer records only IDs from active, non-revoked
`subjects` (`:3975-3991`). Post-deletion backup creation and verification then
reject only when the deleted profile ID appears in that active-subject list
(`apps/core/src/tuntun_core/services/data_lifecycle/backup.py:1025-1056,1058-1120`).
An orphan `search.receipt.*`, `search.route.consume` row, or Search Status index
row therefore would not make the present post-deletion check fail after the
subject row is revoked/deleted.

Task 3's profile-deletion integration must close that source-coupled coverage
gap without changing retention policy. Before route removal, it must resolve the
target's exact route IDs, turn IDs, attempt IDs, and complete receipt ownership;
the authoritative deletion transaction must remove those routes, their exact
SearchReceipts, exact consume markers, and their Search Status index rows. The
post-deletion backup proof must inspect or index those same target-linked search
artifacts, rather than treating absence from the active-subject query as proof
of absence. Cleanup must commit before the verified post-deletion snapshot so
no orphan is archived.

The smallest extension to the separate real profile-deletion reproduction is
therefore a settled answered case and a settled rejected case, each with its
real route, SearchReceipt, consume marker, status index, provider call,
reservation, cost ledger, and audit chain. After profile deletion, assert the
exact route/receipt/consume/status records are absent; the audit chain and its
profile-unlinked tombstone remain valid; the cost ledger and established
accounting evidence remain; all pre-deletion managed backups containing the
profile are gone; and the verified post-deletion archive contains none of the
target-linked search artifacts. This supplements, rather than replaces, the
ordinary close/cancellation two-case witness above.

**Resolved disposition:** no contrary accepted authority was found. Exact
target-linked ordinary SearchReceipt and consume-marker deletion with the
profile-owned route and Search Status index is required by the existing
dependent-record deletion policy, with audit-chain and cost-ledger preservation.
