# Post-producer next-increment source audit

Source-only audit for ROOT, 2026-09-24. The connected verified Installer producer
is **not accepted by this report**; ROOT is repairing its prebind readback case.
No application imports, tests, Python/Node, linters, installed operations, network,
Git writes, or implementation/test edits were performed. Only this report was
written. Paths below are worktree-relative; line numbers describe inspected source.

## Recommendation

After producer acceptance, execute **one managed-restore continuity increment**:
actual BackupService -> SqlBackupRestoreSwitcher -> admitted publisher -> retained
installation lease -> owned SQL closure projection. Include native-pending cleanup
suppression and the service reconciliation gate in that same increment. Do not
dispatch the historical publisher Tasks 2 and 3 independently, and do not paste
the projection appendix verbatim.

This is the smallest next *publicly connected restore* slice. A factory-only
quarantine patch could be smaller, but would neither protect the publisher's
destructive handler nor connect a public restore result to SQL closure. No new
owner policy or recovery authority is required. The accepted foundation,
canonical enrollment closure, original terminal behavior, and migration repair
must not be reimplemented.

There is one additional narrow prerequisite absent from the earlier reconciliation:
uncaptured prebind/rejected-resource denial must cover both the publisher short
scope **and the projection's real UnitOfWork**. ROOT's producer-local prebind fix
does not automatically protect either path. This needs complete bounded code and
RED evidence in the execution brief before runtime dispatch.

## Exact production scope

1. `adapters/sqlcipher/native_terminal.py`: add deferred `PublisherInvocation`,
   `owned_connection`, and worker-local pending observation. Preserve accepted
   wrapper-first close, exact-worker checks, rejected-original retention, native
   guard-stage evidence, and first-primary/cause behavior. Add only the narrowly
   needed uncaptured-initialization deny retention shared with the next item; do
   not replay historical Task 1.
2. `adapters/sqlcipher/unit_of_work.py`: narrowly wire an actual
   `SQLCipherCleanupError` carrying an uncaptured connection/separate guard into
   original terminal denial before `_terminate` can acknowledge `closed`.
   Retain exact resources without promoting them to captured native/worker state
   or retrying native close on an unproven worker. This is a prerequisite extension,
   not a rewrite of accepted native/transaction behavior.
3. `adapters/sqlcipher/async_unit_of_work.py`: appendix original-UoW failed-terminal
   evidence and sticky fail-fast quarantine; publisher invocation issuance and
   separate publisher quarantine; preserve current cancellation drain, result
   boundaries, task ownership, and nonpublisher `run_exclusive_sync` behavior.
4. New `adapters/sqlcipher/restore_ownership.py`: permanent fence, pre-registered
   lifetime holder(s), admitted publication, separately owned closure projection,
   bounded original close, private reconciliation classification, qualified legacy
   negative-schema helper. All incorporated publish callbacks take both completion
   and publisher lease. No synchronous CLI wrapper is needed in this first slice.
5. `adapters/sqlcipher/data_lifecycle.py`: mandatory configured target path,
   connected managed wrapper, owned checkpoint scope, narrow pending-native guard
   before destructive exception/finally actions. Preserve every existing identity,
   digest, staging, rollback, and ordinary checkpoint-busy check. Remove only the
   switcher's discovery helper, not `SqlDatabaseMaintenance._database_path_sync`.
6. `services/data_lifecycle/backup.py`: the private reconciliation check at the
   actual `restore` exception handler **before** `catalog.mark_failed`.
7. `bootstrap/action_memory.py`: add/pass explicit database path only when building
   the real default switcher; injected backup/switcher fixtures retain their existing
   behavior. This is the concrete builder at lines 377-409, not a generic container
   change alone.
8. `bootstrap/container.py`: pass `configured_state_root / _PRODUCTION_DATABASE_NAME`
   at the actual `build_backup_external_action_provider` call around line 2959.

If ROOT lands the narrowly specified shared prebind prerequisite separately, item 2
becomes an accepted dependency rather than an owned path. Otherwise this is eight
production paths, not the earlier seven-path estimate. `cli/commands/backup.py:220`
already supplies its exact path and needs no source change. All ten existing real
switcher constructions found in `test_backup_restore.py` already supply their paths.

## Corrections required before dispatch

### 1. Rejected originals conflict with historical publisher validation

Current `NativeTerminal.retain_rejected` is at lines 67-69; pending rejected-native
state can exist with `original.native is None`. The previous reconciliation correctly
requires calling it before rejecting returned-native mismatch. However publisher
plan lines 236-248 and 507-522 still require `original.native is not None`; the first
validator runs **before** assigning `invocation.pending`. Merely adding the returned
identity check therefore leaves the rejected original pending without publication
denial. The worker can reach the old destructive cleanup and the factory can release
admission.

Retain the exact issued original and rejected/prebind resources and install sticky
deny state **before any fallible validator, allocation, observer, or callback**.
Validation may reject invalid evidence, but its failure must never erase a live
resource, release admission, enable projection, or authorize file mutation. Preserve
public rejection of cross-task/factory, fabricated, active, unfailed, and completed
originals; a negative internal retention slot is not positive terminal authority.

### 2. Prebind is not equivalent to no resource being acquired

`connection.py:482-563` can raise `SQLCipherCleanupError` after connect but before
capture; the error owns the exact native plus still-local guard. Current
`NativeTerminal.complete` treats no captured/rejected handle as complete. Current
`UnitOfWork.__enter__:83-111` calls `_terminate` without recording this exception's
resources; `_terminate:178-203` can set `_closed=True`. Async ownership release at
`async_unit_of_work.py:271-295` then clears `_sync` and releases admission.

The historical `owned_connection` body has the same no-capture assumption. Neither
publisher `pending` nor projection's failed-original quarantine can safely be based
solely on that false terminal result. Include captured initialization, returned
rejection, and uncaptured prebind as distinct cases. For the last case, preserve
exception/native/separate guard with conservative denial, **no outer native retry,
no captured promotion**. Accepted migration logic at `migrations.py:603-625` is the
existing policy example; do not modify/replay that implementation for this slice.

### 3. Projection retention is still allocated too late in the appendix

Appendix lines 292-306 construct `_QuarantinedProjection`, append it to the process
list, and only then set `quarantined=True`, after original close has persistently
failed. Allocation/append failure can escape before the exact lease has permanent
retention. The publisher holder addition alone does not cure this: its historical
`retained` predicate observes only publisher pending/original fields.

Register the projection-capable holder before opening projection SQL; assign exact
original/factory/task/lease references and sticky denial before materializing a
snapshot or invoking quarantine registration. An injected allocation/registration
failure must retain the original lease and leave all subsequent admissions denied.
Do not add reset/unquarantine or a caller-supplied terminal Boolean.

### 4. Keep the prior reconciliation's integration corrections

- Actual `restore_ownership.py`, `PublisherInvocation`, `owned_connection`, and both
  factory terminal quarantines are absent from current source. Compose their
  dependencies together; do not import a placeholder helper.
- `data_lifecycle.py:4124` exception cleanup and `4159` destructive finally must see
  worker-installed pending denial before any unlink/rollback. This is the sole
  narrow exception to the appendix's old "unchanged publication body" sentence.
- Preserve pending checkpoint error identity; translate ordinary SQLAlchemy
  operational errors only when no publisher original is pending.
- Keep the existing `run_exclusive_sync` cancellation drain at lines 638-660.
  Worker return or cancellation receipt alone cannot release an original native.
- The service's current `backup.py:878-887` unconditional catalog write can deadlock
  behind quarantine. The negative reconciliation gate is not optional.
- Use `test_restore_ownership_projection.py`, not the publisher draft's inconsistent
  `test_installation_restore_ownership.py`. Use
  `projection.restore_requires_reconciliation`, explicit publisher imports, and the
  prior reconciliation's finite connected-test finally block.

## Finite test scope and evidence

Own new `tests/integration/data_lifecycle/test_restore_ownership_projection.py` for
the real managed archive/service/switcher/factory path and selected legacy cases.
Own narrowly targeted additions to existing
`tests/integration/storage/test_native_terminal_lifetime.py` and
`tests/integration/storage/test_transaction_outcomes.py` for shared prebind and
publisher/factory admission regressions. Modify existing
`tests/integration/data_lifecycle/test_backup_restore.py` only where old file-only
fixtures need an explicit projection stub or a real migrated schema; preserve all
file-identity/rollback assertions. Add an exact configured-path assertion to the
existing backup-provider composition test in
`tests/integration/identity/test_production_container_wiring.py:1647` (its real
BackupService assertions already occur around 1693-1696).

Required bounded cases before calling this increment accepted:

- Genuine successful managed restore returns only after `closed_restore` commits
  and original terminal acknowledgement; permanent external fence remains.
- Post-publication exact-native close failure, with and without retention observer
  failure: preserve target/rollback/sidecars, exact primary, lease, blocked factory,
  and no catalog write/receipt. Recover exact physical resources in finite test
  cleanup on their actual worker, without clearing production quarantine.
- Returned uncaptured qualified native and uncaptured prebind cleanup failure in
  both short publisher scope and actual projection UoW: no inferred completion,
  no unknown-worker close, no dropped separate guard. Include denial-registration
  failure while these resources remain pending.
- Projection error, repeated cancellation during real work, transient and persistent
  original close, terminal-but-noncommitted outcome, and failure while materializing
  the quarantine record. Exact original/cancellation identity remains primary.
- Publisher-specific wrong-task/factory, fabricated/active/unfailed/completed
  rejection and cancellation while its actual worker is live. Appendix UoW
  quarantine tests are not substitutes for this distinct validation.
- Known packaged historical heads 0001-0023 stay old and externally fenced;
  malformed/missing/unknown version or search namespace is denied. Do not weaken
  the accepted shared SQL adapter's strict missing-table behavior.
- Existing transaction/outcome and managed backup restore compatibility, plus
  the targeted real composition test. ROOT must audit the chosen synthetic fixtures
  and explicitly transfer runtime before running any gate.

## Deliberate exclusions / sequence after this slice

Keep synchronous `storage restore`/probe, fresh-Mac switcher and StagedRestore,
old-release upgrade/repair rollback gates, startup reconciliation, and migration
negative-fence projection for subsequent connected increments. CLI must land its
owned worker wrapper and probe cleanup guard together. Fresh-Mac must land its
public fence/projection wrapper and StagedRestore reconciliation handler together.
Startup callbacks must later accept the new two-argument publisher interface.

No installed execution, home-playtest ETA, owner/Edge policy acceptance, or whole
Phase-1 completion follows from this audit or the proposed managed slice.
