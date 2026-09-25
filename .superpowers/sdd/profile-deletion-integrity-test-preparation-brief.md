# Profile deletion integrity boundary — parallel test preparation

2026-09-23. Prepare the service-boundary tests for the accepted profile-search
cleanup plan while the accounting author owns the only Python/SQL runtime lane.
This is source-only test preparation, not production implementation or a passing
test claim.

## Ownership and constraints

Create only `tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py`
and `.superpowers/sdd/profile-deletion-integrity-test-preparation-report.md`.
Verify the new test path is absent before editing; stop on an existing owner.
Use apply_patch for every file edit. Preserve all other dirty files. No Git
writes, worktree creation, installs, Python/imports/pytest/static tools, SQL,
Node, network, devices, providers, real credentials, installed state, or other
agent dispatch. No production file changes in this preparation.

## Accepted boundary

Read `search-settled-cleanup-production-blueprint.md`, Task 2's required
`ProfileDeletionSourceIntegrityPort`, service wiring, and pending-job ordering
requirements, plus the explicit interface gap. Read the actual
`apps/core/src/tuntun_core/services/data_lifecycle/deletion.py` and relevant
existing deletion-service test helpers. This bounded task covers only the
service's required dependency and its ordering, not SQL graph validation,
provider accounting, destruction, or archive contents.

The accepted implementation will require keyword
`source_integrity: ProfileDeletionSourceIntegrityPort` on
`ProfileDeletionService`. The port exposes exactly
`async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None`.
Construction must reject a dependency without that callable. There is no default
allow-all/no-op production fallback.

The first operation of `_finish_pending_backup_reconciliation` must await that
port with the exact job profile ID, before session replay, action-result
cleanup, managed backup deletion, WAL checkpoint, creation/adoption of the
post-delete archive, or job completion. Source-integrity failure propagates its
exact `ManagedBackupReconciliationPending` reason and leaves the job pending.
Startup `reconcile_pending` and authenticated `delete_or_resume` must both cross
this boundary. A fresh open job still performs its existing authorized destroy
before it becomes pending; it must then cross this same guard before backup
effects. Do not move the guard before authorized source destruction or fabricate
authority for open-job startup recovery.

## Tests to prepare

Use small explicit deterministic fake ports and a shared ordered event list.
Exercise public service APIs, with genuine exact contract objects and existing
binding verifier patterns for authenticated calls. Do not bypass authorization
with monkeypatches or call the private method as the only evidence.

1. Required dependency: missing keyword and noncallable/missing method rejected;
   a correctly shaped asynchronous fake accepted.
2. Existing pending job via startup: each accepted pending reason is propagated
   unchanged; no sessions, action results, backups, checkpoint, archive, destroy,
   or complete side effects occur after the failed guard. Assert exact target ID
   and job state, not just an exception. Reasons are
   `profile_search_evidence_retained`,
   `profile_search_receipt_orphan_unassignable`,
   `profile_search_receipt_integrity`, and
   `profile_search_consumption_orphan_unassignable`.
3. Existing pending job via authenticated replay: same first-boundary failure
   and no re-destruction. Exact fake job lookup/auth checks may occur beforehand;
   distinguish these reads from forbidden downstream effects.
4. Positive pending startup control: guard first, then the actual service's
   session/action-result/backup/WAL/archive/completion sequence with exact IDs.
5. Fresh authorized deletion: session clearing and destruction occur, job turns
   pending, then guard runs before backup effects. A guard failure leaves pending
   and causes no second destruction on authenticated retry; the successful retry
   rechecks integrity before completing.
6. An async guard suspended on an explicit event must keep all downstream
   effects absent until the event releases it. No arbitrary sleeps.

The integrity fake represents only the port outcome. It must not be described as
proof of real SQL ownership or orphan detection. Existing `complete` replay
semantics are unchanged by this task. Keep tests proportional and avoid a large
new framework or importing prepared modules with absent future dependencies.

## Report and handoff

Report exact source hash, test inventory, source-only status, and any unresolved
interface question. No behavioral RED/GREEN claim is possible without runtime.
The later runtime owner must first distinguish missing constructor support from
the intended ordering assertion failures, then perform TDD and full affected
verification. Freeze the test source after handoff. Do not change the accepted
plan or other ledgers.
