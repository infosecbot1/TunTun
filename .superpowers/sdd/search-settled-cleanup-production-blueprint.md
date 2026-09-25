# Search settled-cleanup production implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:test-driven-development`, then
> `superpowers:verification-before-completion`. The ordinary-close regression in
> `tests/integration/search/test_search_receipts.py` has a separate owner; do not
> edit or replace that test.

**Goal:** Preserve settled SearchReceipt source evidence during ordinary turn
close, consent revocation, and privacy-turn revocation, while profile deletion
atomically destroys the exact target-owned SearchReceipt, route, and consume
marker and cannot complete or archive an orphan.

**Architecture:** Tighten the existing proven-unsent helper so `settled` is not
a deletable ordinary-cleanup state and so deletion of a consumed-proven-unsent
route also deletes its exact consume marker in the same transaction. Profile deletion uses a separate,
fail-closed transaction path: first terminalize any started provider call while
its route still supplies subject ownership **through the real BudgetGuard
evidence/ledger transaction seam**, then delete the exact receipt,
consume marker, and route in the same transaction that revokes the profile and
marks its deletion job `backup_reconciliation_pending`. The existing verified
post-deletion backup pipeline can remain unchanged; production atomicity plus an
archive-content regression using the fixture's known IDs supplies the missing
no-resurrection proof without retained search-deletion metadata.

**Tech stack:** Python 3, async service/UoW boundaries, SQLAlchemy driver SQL,
SQLCipher, Pydantic canonical contracts, pytest.

## Global constraints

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

---

## Existing state machine and the required safety boundary

| Boundary | Current source behavior | Required result |
|---|---|---|
| Ordinary close | `SearchRouteTurnLifecycle.close_turn` invokes the shared helper (`services/search/route_authorization.py:553-584`). | Release/delete only genuinely unsent or already-released routes; retain settled route + SearchReceipt. |
| Consent revoke | `SearchRouteConsentRevocationHandler.apply_in_uow` invokes the same helper through `invalidate_subject_purpose_in_uow`, then enqueues after-commit cancellation/reconciliation (`route_authorization.py:1317-1339,1399-1432`). | Same ordinary rule; settled evidence stays, while the outbox may still cancel local work. |
| Privacy-turn revoke | `PrivacyRouteReceiptRepository.revoke_turn` deletes active privacy bindings and invokes the same helper in one transaction (`services/privacy/route_receipts.py:420-463`). | Privacy authority is revoked, but a settled SearchReceipt and its verifiable route remain. |
| Profile delete, before destroy commit | `ProfileDeletionService` creates/resumes an `open` job and separately clears the speaker session (`services/data_lifecycle/deletion.py:215-237`; `adapters/sqlcipher/data_lifecycle.py:2763-2781`). | Session clearing alone is not deletion completion. Any destroy failure leaves the job non-complete. |
| Profile destroy commit | `SqlProfileDataDestroyer` marks the job pending, revokes subject authority, closes inventories, and commits them together (`data_lifecycle.py:2821-2917`; fallback `:2946-3021`). | Provider calls must already be durable-terminal before their ownership routes are removed; exact search dependent records must be gone before this commit succeeds. |
| Pending reconciliation | Startup scans only `backup_reconciliation_pending`, then re-revokes sessions, deletes managed backups, checkpoints WAL, creates/verifies the post-delete archive, and marks complete (`deletion.py:248-299`; `data_lifecycle.py:3201-3228`; `services/data_lifecycle/recovery.py:374-390`). | Safe because pending must mean source destruction already committed. It must never be used to defer unresolved search cleanup. |

The crucial in-flight constraint comes from
`_close_revoked_subject_provider_calls`: it joins each `outcome='started'`
provider call to `search.route.authorization.<authorization_id>` to recover the
subject and fails if both route joins are absent
(`adapters/sqlcipher/identity_repositories.py:2316-2389`). Therefore profile
deletion cannot simply delete an in-flight route and rely on the existing
after-commit subject-revocation worker. The call must be reconciled while the
route is still present, inside the destroy transaction; only then may the route
be deleted. The later worker becomes an idempotent cancellation/no-started-call
drain.

## Task 1: Correct ordinary proven-unsent deletion

**Files:**

- Modify: `apps/core/src/tuntun_core/services/search/route_authorization.py:734-864`
- Test, without editing the separately owned close test:
  `tests/integration/search/test_search_revocation.py`
- Test: `tests/integration/search/test_search_route_persistence.py`
- Test: `tests/unit/privacy/test_route_receipts.py`

**Interface:** Keep
`release_and_delete_proven_unsent_search_routes_in_transaction(...) -> tuple[UUID, ...]`
unchanged. Its private budget-release helper may return a private
`unconsumed`/`consumed` classification so the caller can enforce marker
coupling; do not expose a new public retention interface.

- [x] In `_release_proven_unsent_search_route_budget_in_transaction`, retain the
  idempotent `released` + `finished` + `reconciled_at` branch, but remove
  `settled` + charged + `settled_at` from its success branch. A settled
  reservation must raise `search_route_budget_not_proven_unsent`; the outer
  iterator already catches that exact error and leaves the route intact
  (`route_authorization.py:763-864`).
- [x] Preserve the existing `not_claimed`/empty-call and
  `claim_begun`/empty-usage proof, release, row-count fencing, and deletion
  behavior. Do not reinterpret `marked_sent`, `network_invocation_starting`, or
  any unknown phase as unsent.
- [x] Couple consume-marker cleanup to the same ordinary removal transaction.
  The `not_claimed`/no-call branch must prove the exact
  `search.route.consume` marker is absent. The `claim_begun`/one-call branch must
  prove exactly one marker exists at
  `(operation='search.route.consume', scope=<route id>, idempotency_key=<attempt id>)`;
  after the call is cancelled and the reservation released, delete that exact
  marker and then the exact route, fencing both row counts. The idempotent
  already-`released` branch must derive the same classification from its
  retained provider-call shape: no call/no marker is unconsumed; one matching
  `cancelled` + `finished` + no-usage call requires and removes the marker. Any
  call/marker disagreement raises and rolls the whole transaction back.
- [x] Do not retain the marker merely because it has `expires_at=route.expires_at`
  (`route_authorization.py:1234-1248`). The dispatch path reads it but never
  deletes it (`services/search/provider_execution.py:173-198`), and the bounded
  production-source scan found no expiry purge or other deletion writer. The
  route-removal transaction is the last authoritative point that still has
  subject, turn, route, attempt, and marker identity together.
- [x] Add the consumed-proven-unsent counterexamples to the existing
  route-lifecycle/revocation coverage: after commit, the route and its exact
  marker are both absent, the call is terminal-cancelled, and the reservation
  is released; an unrelated marker remains. An old `SanitizedSearchRequest`
  cannot replay because the route and claim are absent, and re-persisting the
  same authorization fails because `persist_issued_in_uow` requires the bound
  reservation still be `reserved` (`route_authorization.py:1102-1145`). Inject
  failure between marker and route deletion and assert rollback restores the
  marker, route, call, and reservation together. Also prove that a missing
  marker for a consumed claim or a stray marker for an unconsumed route fails
  closed instead of being normalized away.
- [x] Add a consent-revocation regression beside the real SQLCipher cases in
  `test_search_revocation.py:348-471`: a settled/finished target reservation and
  persisted target route survive handler commit unchanged, the other subject's
  route remains untouched, and the revocation outbox/signal is still emitted.
  Keep the existing unconsumed test as the deletion/release counterexample.
- [x] Add a privacy-turn regression beside
  `test_route_receipts.py:317-375`: revoking the privacy receipt removes the
  active privacy binding but leaves a matching settled search route and its
  budget values byte-for-byte unchanged. Keep the existing unsent route test as
  the deletion/release counterexample.
- [x] Run the separately owned answered/rejected ordinary-close RED in
  `test_search_receipts.py` after its owner lands it; do not modify that file.
  Its pass criterion is that the exact SearchReceipt remains loadable and its
  consumed settled route remains available for source verification.

## Task 2: Add exact profile-owned search evidence destruction

**Files:**

- Modify: `apps/core/src/tuntun_core/services/search/receipts.py:151-164,491-514`
- Modify: `apps/core/src/tuntun_core/services/search/route_authorization.py:643-864`
- Modify: `apps/core/src/tuntun_core/services/budget/guard.py:438-657`
- Modify: `apps/core/src/tuntun_core/services/budget/reconciler.py:63-145`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2143-2168,2194-2230,2271-2389`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:65-75,1895-2061,2784-3021`
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/deletion.py:79-133,178-206,266-299`
- Modify: `apps/core/src/tuntun_core/bootstrap/action_memory.py:452-564`
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py:1193-1284,2300-2498,3910-4022`
- Test: `tests/integration/data_lifecycle/test_export_delete.py`
- Frozen regression, do not duplicate:
  `tests/integration/search/test_search_revocation_accounting.py`
- Existing identity regression updates:
  `tests/integration/identity/test_subject_revocation_handlers.py:1640-1806`
- Constructor-contract tests: `tests/e2e/test_privacy_interrupt.py` and
  `tests/security/test_deletion_completeness.py`

**Interfaces:**

- In `receipts.py`, expose the existing canonical operations without changing
  their validation:
  `search_receipt_key_for_turn(turn_id: UUID) -> str` and
  `parse_persisted_search_receipt(raw: object) -> SearchReceipt`.
  `ControlledSearchReceiptStore.key_for_turn` and `load_for_turn` delegate to
  them, so profile cleanup cannot drift from the live key/parser contract.
- In `guard.py`, expose the existing authenticated body as a no-commit
  transaction seam, for example
  `settle_in_transaction(tx: UnitOfWorkProtocol, request: BudgetSettlementRequest, now: datetime) -> BudgetSettlement`.
  It delegates to the one existing settlement body; `BudgetGuard.settle` and
  `ExpiredBudgetReconciler` also use this seam. It must verify the pricing
  snapshot/evidence, close a started network call, compute monthly commitments,
  update the reservation, insert the unique exact `cost_ledger` row, and record
  any freeze facts exactly as the current BudgetGuard implementation does. It
  does not commit, open a nested UoW, or provide a weaker SQL-only alternative.
  Evidence-quarantine errors follow the reconciler's existing pattern: roll
  back the enclosing destruction/revocation transaction, record the freeze via
  BudgetGuard, and leave deletion non-pending/non-complete.
- In `identity_repositories.py`, replace the misleading existing helper with
  `finalize_revoked_subject_provider_calls_in_transaction(tx: UnitOfWorkProtocol, subject_id: UUID, now: datetime, settlement: BudgetSettlementInTransactionPort) -> tuple[UUID, ...]`.
  Both SQL revocation adapters and profile deletion call this one body. The
  helper may retain the existing exact proven-unsent release branch, but a
  `marked_sent`/`network_invocation_starting` call must remain `started` until
  the injected BudgetGuard seam closes it and writes the reservation and ledger
  in the same UoW. Do not first run `_settle_budget_reservation` or otherwise
  make the reservation terminal: BudgetGuard intentionally accepts only
  `reserved`/`sent` and a premature `settled` row is no longer repairable by
  that path.
- In `route_authorization.py`, add
  `destroy_profile_search_evidence_in_transaction(db: UnitOfWorkProtocol, *, subject_id: UUID, now: datetime) -> tuple[UUID, ...]`.
  This is profile-deletion-only; ordinary callers continue using the existing
  proven-unsent function.
- In `deletion.py`, add the required port
  `ProfileDeletionSourceIntegrityPort` with
  `async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None`.
  Make `source_integrity: ProfileDeletionSourceIntegrityPort` a required
  keyword of `ProfileDeletionService`; reject a dependency without that exact
  callable at construction. This port is read-only and may only return success
  or raise `ManagedBackupReconciliationPending`.
- In `data_lifecycle.py`, add
  `SqlProfileDeletionSourceIntegrity(uow_factory)` implementing that port with a
  read-only UoW/rollback around a shared
  `require_profile_search_cleanup_complete_in_transaction(tx, *, profile_id)`
  graph validator. The validator must be the same one used at the end of the
  active profile-search destroy transaction, so current and upgrade-pending
  paths cannot drift.

- [ ] Add one local transaction coordinator in `data_lifecycle.py`,
  `_destroy_profile_search_dependencies(tx, *, profile_id, now, now_text) -> tuple[UUID, ...]`.
  It first invokes
  `finalize_revoked_subject_provider_calls_in_transaction` with the injected
  authentic BudgetGuard transaction seam, then invokes
  `destroy_profile_search_evidence_in_transaction`, using the same transaction,
  target profile, and deletion time. The first step may release a proven-unsent
  claimed call or conservatively settle a sent/ambiguous call while the route
  still supplies subject ownership. Conservative settlement is not proved by
  `state='settled'`: it is proved only by the exact terminal call/reservation
  plus their unique BudgetGuard `cost_ledger` row. Any corrupt binding, missing
  or duplicate ledger, evidence failure, or unknown transport phase raises and
  rolls back profile revocation, the job-state transition, and every inventory
  mutation.
- [ ] Delete `_settle_budget_reservation` and the terminal shortcut in
  `_require_conservative_reservation_settlement` as writers/proofs for this
  path. They currently update only reservation state, phase, charge, and
  `settled_at` (`identity_repositories.py:2258-2313`); they neither verify the
  committed pricing snapshot nor insert `cost_ledger`. Do not retain them behind
  `reservations_settled_atomically=True`. The production
  `ProviderRouteRevocationHandler` suppresses its fallback whenever that flag is
  true (`subject_revocation_handlers.py:352-367`), and both the periodic and
  all-open reconcilers select only `reserved`/`sent` rows
  (`budget/reconciler.py:123-138,240-279`). `BudgetGuard.reconcile_turn` also
  skips `settled`/`released`/`denied` (`guard.py:803-825`). There is therefore no
  later real owner that can add the omitted ledger.
- [ ] Preserve the actual BudgetGuard ordering. For a network-started row,
  validate target ownership from the still-present route, then call
  `settle_in_transaction` while the provider call is still `started` and the
  reservation is still `sent`. BudgetGuard itself atomically changes the call
  to `ambiguous/finished` (`guard.py:486-510`), validates committed pricing and
  totals (`:458-560`), changes the reservation to `settled/finished` with
  `reconciled_at` (`:571-585`), and inserts the unique ledger row (`:586-625`).
  Only after that exact row is present may profile cleanup delete its route and
  consume marker. A replay may accept an already-terminal row only after
  verifying its one exact ledger row agrees with reservation identity, amounts,
  price/FX versions and hashes, settlement time, and conservative-evidence
  shape; terminal columns alone are never success. A legacy settled row without
  that proof fails closed and is not silently backfilled or deleted by this
  repair.
- [ ] Make the authentic transaction seam the single production writer for
  subject/search revocation too, not only profile deletion. Inject the same
  exact BudgetGuard instance into `SqlProviderCallsRevocationPort`, the bound
  UoW repository facade, and `SqlProfileDataDestroyer`; remove the production
  `SqlBudgetReservationsRevocationPort` weak fallback. Because the current
  identity container is built before `CoreContainer` creates BudgetGuard
  (`bootstrap/container.py:2350-2450`), production composition must construct
  BudgetGuard once before the identity revocation workers, pass it into
  `build_task1_identity_container`, and pass that same instance into
  `CoreContainer` and
  `build_sqlcipher_lifecycle_external_action_provider`. Add identity assertions
  that these three consumers share the exact factory-bound object. Do not create
  a second guard or a settlement callback carrying only reservation IDs.
- [ ] Invoke that coordinator before
  `subject_revocations.apply_in_uow` in the active cascade path
  (`data_lifecycle.py:2880-2905`), and before
  `_close_profile_deletion_inventories` in the already-revoked cascade replay and
  both non-cascade branches (`:2846-2877,2946-3021`). Ordering is mandatory:
  `ProviderRouteSubjectAuthorityRevocationHandler` itself calls the ordinary
  search invalidator (`services/identity/subject_revocation.py:348-386`), which
  can delete a consumed-but-proven-unsent `claim_begun` route. If the new
  coordinator ran afterward, the provider finalizer would lose the route it
  needs for subject ownership and the consume marker could no longer be mapped
  safely. Repeated coordinator calls are unnecessary; each branch calls it
  exactly once.
- [ ] Remove the profile path's call to
  `release_and_delete_proven_unsent_search_routes_in_transaction`
  (`data_lifecycle.py:1985-1989`) with
  no replacement inside `_close_profile_deletion_inventories`; the new
  coordinator has already handled search evidence before any cascade or generic
  provider-route deletion. Do not reuse the ordinary helper here after its
  settled-state correction: doing so would either lose a consumed unsent route
  too early or leave a settled profile route while allowing the deletion job to
  proceed to backup and `complete`.
- [ ] The destroy helper scans canonical search route rows, selects exact
  `route.subject_id == subject_id` matches, and requires every target route's
  provider call/reservation to be terminal after the preceding reconciliation.
  Unconsumed routes may be released using the existing exact proven-unsent
  proof. A consumed route requires its unique
  `operation='search.route.consume'`, `scope=<route id>`,
  `idempotency_key=<attempt id>` marker and a matching terminal provider call.
  Accept only `released` or `settled` reservations with `transport_phase='finished'`
  and their existing required reconciliation/settlement fields. A remaining
  `started` call, nonterminal reservation, missing/duplicate consumed marker, or
  route/call ID mismatch aborts the transaction.
- [ ] At the end of the active destroy coordinator, invoke the shared read-only
  graph validator before allowing its transaction to commit. It enumerates all
  current canonical search routes and scans every `search.route.consume` row.
  If a marker's scope and idempotency key do not resolve to a current route's
  exact route/attempt pair, raise
  `ManagedBackupReconciliationPending("profile_search_consumption_orphan_unassignable")`
  and keep the deletion job non-complete.
  Do not delete it by age or associate it through a provider call: provider
  calls retain authorization/attempt IDs but no subject, and the search
  revocation outbox is not authoritative retained ownership. Its event carries
  subject + revoked route IDs only while pending, then completion deletes the
  event and retains only an event-ID processed receipt
  (`route_authorization.py:146-152,270-294`). Privacy-turn removal creates no
  such search outbox record (`services/privacy/route_receipts.py:420-463`).
- [ ] Make the read-only graph validator receipt-aware independently of marker
  presence. Parse every `search.route.authorization.%` row and every
  `search.receipt.%` row canonically. A malformed route or receipt is globally
  unassignable and blocks completion. For each valid receipt, require its key to
  match its turn, require every referenced route to exist, require every route
  to have that turn, and require the full route set to have one subject and one
  household. If any referenced route belongs to the deletion target, raise
  `ManagedBackupReconciliationPending("profile_search_evidence_retained")`.
  Missing routes—including an upgrade-era orphan SearchReceipt with no marker—
  raise
  `ManagedBackupReconciliationPending("profile_search_receipt_orphan_unassignable")`;
  mixed ownership or malformed/key/turn shape raises
  `ManagedBackupReconciliationPending("profile_search_receipt_integrity")`.
- [ ] Validate markers as the other half of the graph, not as the receipt
  discovery mechanism. Every `search.route.consume` row must have canonical
  route/attempt UUIDs, `state='consumed'`, expiry equal to the resolved route,
  exactly one resolved current route with that attempt, and its exact bound
  provider call. A receipt-referenced route must have that exact marker/call;
  otherwise raise
  `ManagedBackupReconciliationPending("profile_search_receipt_integrity")`.
  A marker without a resolvable route remains
  `profile_search_consumption_orphan_unassignable`. A route belonging to the
  target blocks completion even if it has neither receipt nor marker, because
  it is itself retained target-owned authority/evidence. Fully well-formed
  unrelated route/receipt/marker graphs remain untouched and do not block.
- [ ] Invoke `self._source_integrity.require_profile_search_cleanup_complete(job.profile_id)`
  as the first operation in
  `ProfileDeletionService._finish_pending_backup_reconciliation`, before session
  replay, action-result cleanup, deletion of old backups, WAL checkpoint, archive
  creation/adoption, or `complete_once` (`deletion.py:266-299`). This second
  read-only proof is mandatory even after a fresh destroy: it also covers
  upgrade-era jobs that entered `backup_reconciliation_pending` under the old
  settled-route deletion behavior and therefore skip `destroy_profile_data`.
- [ ] Wire `SqlProfileDeletionSourceIntegrity(async_uow_factory)` in
  `build_sqlcipher_lifecycle_external_action_provider` next to
  `SqlProfileDataDestroyer` (`bootstrap/action_memory.py:545-564`). The builder's
  callers need no new argument. Update all four direct test constructors across
  `test_export_delete.py`, `test_privacy_interrupt.py`, and
  `test_deletion_completeness.py` with explicit deterministic integrity fakes;
  never default the production service to an allow-all/no-op guard.
- [ ] Scan canonical `search.receipt.%` rows before deleting any route. For each
  receipt whose `route_authorization_ids` intersects the target route set,
  require the complete receipt route set to belong to the target, require every
  referenced route to exist and share the receipt's turn, and require the
  persisted key to equal `search_receipt_key_for_turn(receipt.turn_id)`. A
  mixed-target, missing-route, wrong-turn, duplicate-turn, noncanonical, or
  malformed receipt aborts; never partially delete it.
- [ ] Within the same transaction, delete each validated target receipt by its
  exact key, each exact consume marker by the operation/scope/key triple, and
  each route by its exact key. Fence every record expected to exist with an
  exact row count. Unconsumed routes legitimately have no consume marker and
  terminal cancelled/in-flight work may legitimately have no SearchReceipt.
  Return the sorted deleted route IDs for deterministic tests. The destroy
  helper itself must not delete or rewrite already-terminal provider calls,
  budget reservations, cost-ledger rows, audit receipts, audit segments, or the
  profile-deletion job receipt. The preceding real provider finalizer is the
  sole permitted writer here: it legitimately terminalizes `started` work
  before route removal, after which those terminal accounting facts are
  preserved unchanged.
- [ ] Preserve replay semantics. The already-revoked replay branches in
  `SqlProfileDataDestroyer` must invoke the new coordinator before their
  existing `_close_profile_deletion_inventories` replay
  (`data_lifecycle.py:2846-2877,2971-2988`); with no target routes remaining,
  reconciliation and exact destruction are no-ops and the destroyer returns the
  same tombstone. A crash after the destroy commit is safe because
  `_mark_deletion_job_tombstone_pending`, subject revocation, and search cleanup
  committed together. Startup then performs backup reconciliation only.
- [ ] In `test_export_delete.py`, replace the unsent-only search fixture for the
  new cases with production-shaped SQLCipher chains. Add a parameterized
  answered/rejected settled case using real route consumption, provider call,
  terminal reservation, cost ledger, and SearchReceipt. Assert profile deletion
  removes only the exact route, receipt, and consume marker; preserves the
  provider call, reservation, cost ledger, audit chain, and unrelated subject's
  search evidence; reaches `complete`; and produces identical state on
  authenticated replay.
- [ ] Add one in-flight deletion case in the same file with a consumed
  `marked_sent` (or `network_invocation_starting`) provider call. Assert the
  destroy transaction terminalizes the call/reservation and inserts exactly one
  conservative BudgetGuard ledger row before removing the route/marker, a
  subsequent subject-revocation worker drain does not fail for missing route
  metadata, and the job cannot reach `complete` if settlement, ledger insert,
  or ledger verification is injected to fail. Assert rollback restores the
  started call, sent reservation, route, and marker and leaves no ledger. This
  is the regression preventing a shared-helper fix from making profile deletion
  falsely complete.
- [ ] Keep and pass the frozen real-chain regression
  `test_search_revocation_accounting.py` for both `marked_sent` and
  `network_invocation_starting`. The runtime owner recorded genuine RED with
  `.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py -q -m "not live_cloud and not reachy_hardware"`
  (chunk `9ba3ba`, exit 1, two failures): the current port produced
  `ambiguous/finished` + `settled/finished` but zero ledger rows. Its green
  criterion is the actual BudgetGuard evidence path and one exact conservative
  ledger row, not a mocked callback. Update the older identity revocation tests
  to use production-shaped committed pricing evidence and assert the same
  ledger invariant; their current row-only assertions at
  `test_subject_revocation_handlers.py:1713-1729,1802-1806` are insufficient.
- [ ] Add one preexisting-orphan case: a durable (including expired)
  `search.route.consume` row whose route is absent causes profile deletion to
  remain non-complete and is not broadly deleted. This is an honest authority
  failure, not a cleanup success; no current retained source can assign that
  marker to the target profile.
- [ ] Add upgrade-pending compatibility cases by seeding the deletion job
  directly as `backup_reconciliation_pending`, so `destroy_profile_data` is not
  called: (a) target-owned route + receipt + marker retained; (b) orphan valid
  SearchReceipt with no route and no marker; (c) malformed receipt; (d) receipt
  with missing or mixed target/unrelated routes; and (e) marker with missing
  route. Each must raise its exact pending code before any backup deletion,
  checkpoint, post-delete archive, or job completion. Add the positive control:
  a complete, canonical unrelated route/receipt/marker/call graph does not block
  completion for the target and remains byte-for-byte unchanged.

## Task 3: Prove the post-deletion archive contains no orphan search evidence

**Files:**

- Modify test only: `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`
- Reuse fixture support from:
  `tests/integration/data_lifecycle/test_export_delete.py`
- No production backup/index change.

The production sequence is sufficient once Task 2 is atomic: source destruction
commits before `ProfileDeletionService._finish_pending_backup_reconciliation`;
that method deletes old archives, checkpoints/truncates WAL, creates the
post-delete archive, and marks the job complete only afterward
(`services/data_lifecycle/deletion.py:266-299`). The archive creator takes a
checkpointed SQLCipher file snapshot, writes it, reopens/verifies the archive,
and checks the manifest hash (`services/data_lifecycle/backup.py:1014-1120`;
`adapters/sqlcipher/data_lifecycle.py:3929-3962`). Crash recovery only adopts the
deterministic post-delete archive while the job is already pending
(`data_lifecycle.py:3320-3363,3857-3916`). Thus an archive can contain only the
committed post-cleanup database or verification fails. The active-profile index
remains useful for catalog membership, but it is not the search-artifact proof.

- [ ] Extend the existing crash-boundary scenario
  `test_startup_reconciliation_finishes_delete_after_process_kill_boundaries`
  (`test_delete_backup_no_resurrection.py:593-678`) to seed one settled target
  route, exact SearchReceipt, consume marker, provider call, reservation, and
  cost ledger. Retain their exact IDs in the test process/fixture; do not persist
  a new deletion manifest.
- [ ] Extend `_assert_archives_cannot_resurrect_profile` to open the verified
  archive snapshot already returned by `BackupReader.verify` and query by those
  exact known keys/IDs. Assert zero target route, SearchReceipt, and consume
  marker rows, while the preserved provider call, reservation, and cost-ledger
  rows remain. Continue asserting every pre-delete archive is physically gone.
- [ ] Apply the same exact-content assertion to
  `test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash`
  (`:681-745`). This proves both fresh creation and crash adoption; it does not
  rely solely on `SqlCipherBackupContentIndexer.active_profile_ids`, whose query
  only inspects active subjects (`data_lifecycle.py:3975-3991`).

## Explicit interface gap and release boundary

There is no authoritative retained ownership source for consume markers already
orphaned by the old ordinary-removal behavior. A provider call preserves route
and attempt IDs but not subject ownership; pending search-revocation events are
deleted on completion; privacy-turn cleanup creates no such event; and marker
expiry has no production deletion writer. Therefore this repair can prevent new
orphans and fail closed when an old one is present, but it cannot safely assign
or delete preexisting orphan markers. Releasing a historical data-repair or
global expiry purge requires separate authority and is outside this plan. Do
not let a profile deletion reach `complete` while such an unassignable marker is
silently assumed unrelated.

The indispensable upgrade compatibility interface is the required
`ProfileDeletionSourceIntegrityPort` specified above. A job already in
`backup_reconciliation_pending` skips `destroy_profile_data` and enters
`_finish_pending_backup_reconciliation` directly (`deletion.py:238-299`), so a
destroyer-only check cannot protect installed state. The port proves only that
the target has no retained, attributable search evidence and that no malformed
or orphan receipt/marker graph makes ownership unknowable. It does not invent
lineage and does not mutate. Historical receipt/marker repair remains separately
authorized work; until then, the exact pending error is the truthful outcome.

An `open` profile-deletion job is not startup-resumable. Session revocation is a
separate commit before destruction (`deletion.py:225-233`), while
`pending_backup_reconciliation_jobs` deliberately selects only
`state='backup_reconciliation_pending'` (`data_lifecycle.py:3201-3220`). The
persisted job does not retain the authorized command, `expected_version`, or
auth binding needed to re-enter `destroy_profile_data`. Therefore a process
death after `begin_or_resume`/session clearing but before the destroy commit
requires an authenticated command replay; startup cannot safely manufacture
that authority without new retained metadata. This bounded repair must not
broaden the job schema or pretend otherwise.

This gap does not permit false completion: only the atomic destroy transaction
moves the job to pending, and only pending proceeds to archive/complete. Release
this repair only if tests prove that every pending/complete job has already
removed exact target search evidence, and that any injected in-flight
terminalization or ownership failure leaves the job non-complete.

## Verification commands for the implementation owner

Run only after the separately owned RED has landed and file ownership has been
released:

```bash
uv run pytest tests/integration/search/test_search_receipts.py \
  tests/integration/search/test_search_revocation.py \
  tests/integration/search/test_search_revocation_accounting.py \
  tests/unit/privacy/test_route_receipts.py -q
```

Expected: answered/rejected ordinary close, consent revocation, and privacy-turn
revocation retain settled route/receipt evidence; existing unsent cleanup tests
remain green; both network-started phases settle through BudgetGuard and retain
one exact conservative ledger row.

```bash
uv run pytest tests/integration/data_lifecycle/test_export_delete.py \
  tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py -q
```

Expected: exact profile-owned search evidence is removed atomically, accounting
and audit evidence remain, failure cannot reach `complete`, retry is idempotent,
and fresh/adopted post-delete archives contain no target search artifacts.

```bash
uv run pytest tests/integration/search tests/unit/privacy \
  tests/integration/data_lifecycle -q
```

Expected: all selected tests pass. No migration or Search Status index test is
part of this repair.
