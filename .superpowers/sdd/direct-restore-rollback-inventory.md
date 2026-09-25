# Direct restore and previous-release rollback source inventory

Source-only inventory, 2026-09-24. This report is not implementation or acceptance.
The managed restore slice is still in flight and unaccepted; its production/test
paths remain exclusively owned by that implementer. No runtime, imports, tests,
linters, formatters, Git operations, installed/native operations, credentials,
clock/settings, device, VPN or network activity was used here.

## Recommendation and dependency boundary

After the managed restore slice is handed back and ROOT accepts its exact source,
the smallest dependency-closed **connected old-release rollback** increment is:

1. finish the synchronous direct-storage boundary on top of the accepted managed
   ownership helper (`restore_ownership.py`, `probe.py`, `storage_probe.py`); then
2. connect that boundary to the existing upgrade/repair recovery controllers
   (`deploy/lifecycle.py`) with parent-side pre-link fencing, old-child packaged-head
   verification, post-child closure projection and resume revalidation.

The direct-storage part can be implemented/reviewed as a smaller first checkpoint,
but it cannot claim previous-release rollback continuity. Conversely, lifecycle
gating without the direct probe/publication lifetime is not dependency-closed: the
old child still reaches the current synchronous restore implementation, whose probe
close failure can currently enter destructive file cleanup.

No new authority or policy decision is required. The only new integration choice is
the small private cleanup hook described below, needed because the new managed helper
does not expose the historical `finish_scope` interface. Existing major policy
questions and all installed/owner/Phase-1 holds remain unchanged.

## Two distinct CLI paths

These paths must not be conflated:

- `tuntunctl storage restore` is the lifecycle/direct path. Typer
  `cli/commands/storage_probe.py:224-236` calls
  `_restore_verified_sqlcipher_backup`; the body at `:249-333` performs direct
  descriptor-backed source verification, staging verification, rename/fsync,
  rollback-copy handling and exception cleanup. `ProductionLifecycleOps` invokes
  this command at `deploy/lifecycle.py:1293-1294` after the controller has restored
  the previous-release symlink.
- `tuntunctl backup restore` is the managed BackupService path.
  `cli/commands/backup.py:93-105` dispatches through the backup runtime; its concrete
  service is composed with `SqlBackupRestoreSwitcher` at `:209-220`. That switcher,
  BackupService reconciliation and production composition are already in the
  unaccepted managed slice. They are prerequisites/gates, not work to duplicate in
  the direct increment.

## Direct storage: exact current call graph and smallest changes

### Current source

- `_verify_sqlcipher_file` delegates to `probe_storage` at
  `cli/commands/storage_probe.py:65-68`.
- The restore body verifies the opened source at `:263-266`, copies/fsyncs staging at
  `:267-273`, and verifies staging at `:274-276`. Both probes therefore occur before
  the target publication at `:286`.
- Its exception branch at `:298-330` can unlink staging, replace the published target
  with the rollback copy, unlink the published target, remove a rollback copy and
  fsync the directory.
- `adapters/sqlcipher/probe.py:34-53` opens a qualified native directly and closes it
  in `finally`. It has no `NativeTerminal`/publisher scope, so a failed exact-native
  close propagates after the function has lost ownership evidence.
- The accepted negative-only store entry points already exist at
  `deploy/ownership_store.py:286-293`. Do not replay Task 4 step 1.

### Minimum production integration after managed acceptance

1. **Extend, do not replace, the accepted managed helper.** Add the synchronous
   `restore_with_sql_closure` boundary to
   `adapters/sqlcipher/restore_ownership.py`. It creates a local engine/factory,
   rejects execution inside an already-running event loop, and calls the accepted
   `run_fenced_restore` rather than duplicating fencing, historical-negative-schema
   handling, projection, quarantine or classification.
2. Its publication callback must use the new two-argument interface
   `(PublicationCompletion, PublisherLease)` and call the file publisher through
   `factory.run_exclusive_sync(..., _publisher_lease=publisher_lease)`. Mark
   publication complete only after the direct file body returns. This is the
   corrected worker-owned shape in
   `.superpowers/sdd/publisher-native-lifetime-plan.md:587-603`; do not copy the older
   direct-caller callback from the main-plan Appendix C.
3. In `adapters/sqlcipher/probe.py`, replace only the raw open/`finally` close with
   `owned_connection(path=path, key=key)`, preserving the probe body/result. When
   called by direct restore it then belongs to the exact publisher invocation; when
   used standalone it still gets the process-private unscoped retention path.
4. Rename the current complete file-mechanics body to
   `_restore_verified_sqlcipher_backup_locked` and keep its fd identities, rename,
   rollback and descriptor-finally behavior unchanged. The public function supplies
   a fresh operation UUID and invokes `restore_with_sql_closure`.
5. Import `publisher_cleanup_pending` and make it the first statement of the locked
   body's `except BaseException` branch. If pending, immediately re-raise before any
   staging/target/rollback unlink or replacement. The existing `finally` may still
   close ordinary file descriptors. Both source and staging probes must remain in
   the one admitted publisher worker.

This preserves the already-accepted producer/native/prebind semantics: no alternate
native close, no inferred terminal from wrapper/file state, no reset/unquarantine,
and no positive return after a retained publisher original.

### Conflict with the in-flight managed helper

The historical main-plan wrapper at
`docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md:2066-2093`
passes `finish_scope` and a one-argument publisher. The selected managed helper in
`.superpowers/sdd/managed-restore-continuity-task-brief.md:573-673` instead has a
two-argument publisher and **no `finish_scope` parameter**. Its long-lived managed
factory is deliberately not closed after each restore, but the direct wrapper owns a
new local engine/factory and must close both while the installation lease and failure
classification boundary still exist.

The smallest source reconciliation is one private optional cleanup callback on the
accepted `run_fenced_restore` interface (the historical name `finish_scope` is fine):

- default `None`, so the managed switcher call remains unchanged;
- run only when no publisher/projection original is retained or quarantined;
- run after projection terminal/commit acknowledgement and before ownership-context
  exit, holder/state retirement and successful return;
- preserve its failure as the primary/additional restore failure through the same
  negative classification path; and
- direct composition uses it to call `factory.aclose()` then `engine.dispose()`,
  preserving the first failure.

Closing the local factory in an outer `finally` after `run_fenced_restore` returns is
not equivalent: the ownership lease and helper classification may already have been
retired. Copying a second direct version of the managed helper would duplicate the
quarantine and historical-schema rules and is not the smallest change. This helper
delta must wait for managed handback/acceptance; this report does not edit that file.

## Previous-release upgrade/repair rollback: exact current call graph

- Upgrade and repair share `UpgradeCoordinator._apply`
  (`deploy/lifecycle.py:843-923`). Failure enters `_attempt_upgrade_recovery` at
  `:989-1015`; its present order is service stop, previous link publication, database
  restore, safe tree cleanup, service start and protocol verification.
- Resumed upgrade/repair uses `RecoveryCoordinator.resume` at `:1046-1061` and
  `_upgrade_recovery_steps` at `:1063-1081`, with the same link-before-database order.
- Both paths call `_attempt_recovery_steps` at `:1867-1883`. For non-install records
  it currently skips journalled successes without revalidating any fence/storage
  prerequisite, catches every step error, and can later report `recovered`.
- `_UPGRADE_RECOVERY_INTENTS` at `:197-205` has no `ownership:close` inverse. The
  install intent already does at `:206-220`.
- `ProductionLifecycleOps.restore_encrypted_backup` at `:1293-1294` only launches
  the current `storage restore` child. It neither fences before launch nor performs a
  packaged-head/fence/closure check after the child.
- The accepted install failure path is separate:
  `_attempt_install_recovery_steps` at `:1809-1865` performs the durable
  `failed_install` fence, broader destructive gating and resume revalidation.
  `_attempt_recovery_steps` delegates install records to it at `:1872-1874`.

### Minimum lifecycle integration; preserve accepted install fencing

1. Prepend `("ownership:close", "storage:migrate")` to
   `_UPGRADE_RECOVERY_INTENTS`. Do not change the accepted install intent or fold
   `_attempt_install_recovery_steps` back into the older all-mode draft.
2. Extend the non-install part of `_attempt_recovery_steps` with optional
   `verify_storage`. For upgrade/repair, attempt the durable `rollback` fence before
   any step, record `ownership:close`, and gate `link:restore`, `database:restore`,
   `service:start` and `protocol:verify` on the current permanent fence. Gate the two
   start/verify steps additionally on `verify_storage`. Revalidate fence plus storage
   even when relevant steps were already journalled successful and once more before
   allowing recovery completion. Continue safe `service:stop`, candidate removal and
   staging removal after fence failure. Never re-run a completed database restore.
3. Add `verify_recovery_storage` to the lifecycle operations interface/fakes.
   `UpgradeCoordinator._attempt_upgrade_recovery` supplies it, and
   `RecoveryCoordinator.resume` supplies it only for upgrade/repair. The install
   delegation remains exactly as accepted.
4. `ProductionLifecycleOps.restore_encrypted_backup` first calls
   `fence_installation(database, "rollback", uuid4())`, releases that lock, then
   launches the old `storage restore` child. On successful child exit it calls
   `verify_recovery_storage`; it does not hold the same flock across subprocess
   invocation.
5. `verify_recovery_storage` requires the fence, launches the **current symlink's
   old-release** `storage verify-migration-graph --database-state --json`, reads the
   database key, and invokes `restore_with_sql_closure(..., publish=lambda: None)`
   with the existing fence operation ID. This is parent-side no-op publication after
   the child is known complete, not a second restore. It must not migrate the old
   schema; the accepted historical negative helper determines whether SQL closure is
   projectable, while the external fence remains authoritative.

The same controller code covers `mode="repair"`. Already-distributed old **parent**
executables cannot be retrofitted; the protection applies when this updated parent
controller launches an old storage child.

## Exact current test fixtures and gaps

### Direct CLI/probe

- `tests/integration/cli/test_installed_storage_cli.py:73-82` provides
  `_storage_layout`; `:118-130` provides `_patch_storage_restore_key_and_verifier`.
  The eleven `test_storage_restore_*` nodes at `:133-512` already cover predictable
  symlinks, source hardlinks/path swap, unsafe targets, fsync order, replace failure,
  publish-fsync rollback and staging-verification cleanup. They are the compatibility
  base for factoring the locked body.
- Those tests monkeypatch `_verify_sqlcipher_file`, so they do **not** exercise the
  actual `probe_storage`, publisher invocation, permanent fence, SQL closure or
  failed exact-native close. Add bounded direct cases using a real temporary
  SQLCipher source/target for: successful fenced closure; source-probe close failure;
  staging-probe close failure; no receipt/projection and no staging/target/rollback
  destructive cleanup while pending; and closure/projection failure retaining the
  fence and withholding success. Physical test cleanup must finish the exact native
  on its creator worker without clearing quarantine.
- `tests/security/test_sqlcipher.py:1016-1038` is the existing real probe success and
  sanitized-output fixture. Keep it as a compatibility gate; it has no failed-close
  assertion.
- `tests/integration/storage/test_native_terminal_lifetime.py:15-52` and
  `:189-241`, plus `test_prebind_native_terminal.py:20-57`, contain the accepted
  exact-native/rejected/prebind fault and finite physical-cleanup patterns. They are
  dependencies/gates, not an invitation to add an alternate cleanup algorithm or
  to import their test classes into production.

### Upgrade/repair rollback and resume

- `tests/integration/deploy/test_core_macos_lifecycle.py:57-143` has the existing
  `FakeOps` event recorder. Add only the fake `verify_recovery_storage` event and
  update the rollback order assertions.
- Existing focused nodes are
  `test_upgrade_drains_providers_backs_up_before_switch_and_rolls_back_on_readiness_failure`
  (`:1444`), `test_repair_same_version_failure_preserves_active_release_and_current_link`
  (`:1488`), `test_upgrade_recovery_attempts_all_inverses_when_recovery_stop_fails`
  (`:1508`), `test_repeated_recovery_resume_does_not_restore_a_verified_backup_twice`
  (`:1553`), `test_recovery_resume_ignores_stale_backup_without_verified_step`
  (`:1585`), `test_recovery_resume_continues_after_completed_recovery_phase`
  (`:1619`) and
  `test_recovery_coordinator_resume_replays_durable_upgrade_inverses` (`:1704`).
  They currently assert no ownership/head-verification events.
- `tests/integration/deploy/test_installation_ownership_lifecycle.py:58-119` supplies
  `issued_install` with temporary real ownership storage, synthetic installed signer,
  key and CLI layout; `_prepare` at `:122-139` supplies a durable record/intent. It is
  the right existing fixture for parent-old-child fence observation, fence-publication
  failure, skipped-step revalidation and permanent marker assertions. Its current
  recovery tests around `:453-561` and `:903-950` are install-failure regressions;
  preserve them unchanged as the accepted producer/failure-install fence.

Required new lifecycle assertions are narrowly source-integrating: marker exists
before link publication and before the old child; event order is fence, link restore,
backup restore, packaged-head verify, service start; fence failure suppresses link,
database and start while safe cleanup continues; completed restore/start records are
revalidated without a second child restore; missing/unsafe marker or head mismatch
cannot yield `recovered`; and crash/resume on either side of link publication retains
denial.

## Files in the next connected increment

Production, after managed acceptance:

- `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py` — minimal
  optional private cleanup interface plus synchronous wrapper; this currently
  conflicts with in-flight ownership and must not be edited early.
- `apps/core/src/tuntun_core/adapters/sqlcipher/probe.py` — owned short native scope.
- `apps/core/src/tuntun_core/cli/commands/storage_probe.py` — locked-body factoring,
  synchronous wrapper and first-statement pending guard.
- `apps/core/src/tuntun_core/deploy/lifecycle.py` — old-mode-only fence/verify/resume
  integration; preserve `_attempt_install_recovery_steps`.

Targeted test edits/additions:

- `tests/integration/cli/test_installed_storage_cli.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/integration/deploy/test_installation_ownership_lifecycle.py`

Compatibility/gate inputs, not necessarily edit targets:

- `tests/security/test_sqlcipher.py`
- `tests/integration/storage/test_native_terminal_lifetime.py`
- `tests/integration/storage/test_prebind_native_terminal.py`
- `tests/integration/storage/test_installation_ownership.py`
- the accepted managed restore connected suite and its exact helper/API tests.

No change to `deploy/ownership_store.py` is needed. No backup CLI, managed switcher,
fresh-Mac/StagedRestore, startup reconciler, migration, credential, installed
producer or accepted install-failure code belongs in this increment.
