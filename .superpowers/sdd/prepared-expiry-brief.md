# Expired unexecuted owner preparations — execution brief

Continue the accepted C12 plan (2026-08-27 control-console execution plan,
line 6890): an expiry reconciler destroys display/draft DEKs and marks stale
open preparations expired; proposal/audit metadata follow their own retention.
This is a bounded slice, not completion of owner API/container/CLI/Phase 1.

## Binding constraints

- Preserve the dirty worktree; no staging, commits, resets, installs, real
  databases/secrets, Keychain, network, hardware, deployment, or provider actions.
- SQLCipher tests use temporary migrated databases and synthetic keys only.
- Expiration is `expires_at <= now`, with trusted UTC time sampled after acquiring
  the transaction. Use the existing locked async UoW; no separate commit inside
  the repository. Pair both key updates and status transitions atomically.
- Only stale prepared `open` or `expired` rows qualify. All prepared grant,
  claim, provider, receipt, and execution columns must be null. The joined
  proposal must be admin-origin and exact-bound to the prepared admin session
  and idempotency key, pending/expired, with no execution receipt and no claim
  or receipt rows of any state. Inconsistent eligible candidates raise one
  content-free reconciliation error and roll back the batch, preserving evidence.
- Keep `external_pending` and `executed` preparations and their proposals wholly
  untouched. They still need encrypted draft evidence for claim reconciliation,
  replay and result authorization. This slice does not change their retention.
- Replace each eligible wrapped DEK with 48 zero bytes and mark prepared and
  proposal expired. Retain ciphertext, nonces, root IDs, commitments, timestamps,
  identifiers, issued grants, receipts and audit evidence. Existing constraints
  accept these tombstones; no schema migration. Do not claim physical purge of
  prior SQLite/WAL pages or backups.
- Fully tombstoned expired rows must not consume the batch limit forever. Select
  work in deterministic expiry/id order; bounded exact-int limit 1..1000.
- No plaintext decryption or secret access is needed for cleanup.

## Task 1 — repository and reconciler (delegated implementer)

Owned files: services/auth/persistence.py, adapters/sqlcipher/owner_auth_repositories.py,
new services/auth/prepared_expiry.py, new tests/integration/storage/test_prepared_expiry.py,
new tests/unit/auth/test_prepared_expiry_service.py. Do not edit container.py or its tests.

Add `expire_stale_in_uow(*, now: datetime, limit: int) -> int` to the prepared
repository and its protocol. Return count of paired records changed, commit owned
by caller. Validate inputs and all candidate evidence before any destruction;
conditional writes must confirm ownership or fail, never silently skip conflicts.

Add `ExpiredPreparedMutationReconciler(uow_factory, clock, *, batch_size=100,
interval_seconds=1.0)` with structural service-layer protocols (no adapter imports).
Methods `reconcile_batch() -> int`, `drain_before_ready() -> None`, and
`run_periodically(stop: asyncio.Event) -> None`. Validate batch bounds and finite
interval in 0.001..60 seconds; cancellation propagates; stop interrupts the wait.
The service samples time inside the acquired UoW, invokes the repository and
commits. No swallowed failures, logging content, or close of caller-owned factory.

TDD requirements: real migrated SQLCipher covers exact-boundary expiry, both
tombstones and statuses, parsers still load/decryptors reject, idempotent rerun,
deterministic batches, untouched nonexpired/executed/external_pending/other origins,
issued grants retained, invariant conflict fails closed, and injected mid-pair
failure rolls both writes back. Unit tests cover drain, periodic stop/cancellation,
invalid bounds, and trusted time sampled only after UoW acquisition.

Report RED/GREEN commands/results, changed files, self-review and limits in
`.superpowers/sdd/prepared-expiry-report.md`. Return short status; no commits.

## Task 2 — production lifecycle integration (root)

Construct this reconciler from ProductionContainer.build's authoritative existing
SQLCipher UoW factory and clock; require it in Task1IdentityRuntimeSupervisor.
Drain before owner/identity readiness, run the periodic worker under the same
owned task registry, withdraw readiness on unexpected failure/exit, and stop/await
it before closing shared storage. Preserve cancellation and close coroutines on
task-creation failure. Add focused lifecycle tests before production edits.

## Task 3 — review and verification (root + independent reviewer)

Review scoped diff and evidence independently. Run combined cleanup/lifecycle,
owner mutation/result and adjacent identity/repository regressions, lint/format,
strict typing and dependency checks. Document safe retention boundaries and
remaining service transport/browser/CLI design gaps. Update checkpoint/ledger.
