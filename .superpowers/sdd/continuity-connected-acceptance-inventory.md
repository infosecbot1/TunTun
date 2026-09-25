# Installation continuity connected-acceptance inventory

Source-only inventory, 2026-09-24. No implementation, Python/import, test,
formatter, type checker, compiler, package/install target, Git operation, external
service, installed data, native authentication, Keychain, clock/settings, browser,
listener, Reachy or VPN action was performed for this inventory.

## Boundary and prerequisites

- Governing sources are the main continuity plan's Global Constraints and Task 6,
  Appendix B's genuine producer fixture, and the adopted design's Acceptance
  section. Task 6 remains installation-continuity acceptance only; it cannot claim
  first-owner admission, first-pair/commissioning, lockout qualification, an
  installed release, or Phase 1 completion.
- Do not replay the accepted foundation456, installer277, managed/search169,
  direct29, previous-release42 or fresh-Mac53 matrices. The separately accepted
  canonical credential slice (142 cases) is also evidence to consume, not a reason
  to rerun its module.
- The current restore-target-binding I1 work remains ROOT-owned and is not accepted
  by this inventory. Startup remains undispatched. Task 6 cannot close until the
  target-binding prerequisite and the seven-path startup slice have their own ROOT
  acceptance. In particular, Task 6 must consume, not reimplement, the future
  `InstallationOwnershipReconciler`, production callback wiring and genuine
  positive-preservation test described in
  `.superpowers/sdd/startup-ownership-continuity-task-plan.md`.
- Do not edit either active target-binding path or any future startup-owned path for
  this acceptance slice. Prefer a new acceptance test file; any small assertion
  additions to existing tests happen only after upstream custody returns.

## Source-grounded evidence already present

| Contract | Current source/test evidence | Task 6 treatment |
| --- | --- | --- |
| Genuine producer -> registered CLI -> one eligible SQL row and ready receipt | `tests/integration/deploy/test_installation_ownership_lifecycle.py::test_consumed_producer_actual_dispatch_exact_scope_and_ready` uses `issued_install`, `_prepare`, `_dispatch`, real temporary SQLCipher and synthetic P-256 authority. `test_installer_calls_real_preparation_before_actual_dispatch` drives `Installer.install_verified`. | Consume installer277 evidence; do not duplicate the producer matrix. |
| Canonical owner-admin insertion closes in the caller transaction | `tests/integration/storage/test_production_owner_passkeys.py::test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity`; production write is `_insert_webauthn_credential` in `owner_auth_repositories.py`, which calls `close_ownership_in_tx` in the same UoW. | Consume canonical acceptance. Do not pretend its owner/household seed is a verified fresh-install producer or a complete first-owner ceremony. |
| Managed restore publication and owned closure | `tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_success_returns_only_after_sql_closure` through `SqlBackupRestoreSwitcher.atomic_restore`. | Consume managed169 behavior; add only producer-to-managed composition below. |
| Direct CLI restore publication and owned closure | `tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_cli_fences_projects_and_finishes_local_scope`. | Consume direct29 behavior; add only producer-to-direct composition below. |
| Previous-release rollback | The prior-release cases in `test_installation_ownership_lifecycle.py`, especially `test_previous_release_old_child_parent_closure_uses_exact_packaged_head`. | Consume previous-release42; no new old-child runtime selection. |
| Fresh-Mac deny-only publication without installed signing | `tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_restore_fences_before_publish_and_returns_after_closure`; its autouse sentinel forbids installed ownership/signing. | Consume fresh53 behavior; add only producer-snapshot-to-fresh-Mac composition below. |
| Restart/startup preservation | Not in current source. The future startup plan names `test_startup_preserves_exact_positive_after_terminal_classification`, the negative decision matrix, lifetime cases, and production construction-only wiring. | Blocking upstream evidence; do not add a parallel Task 6 startup adapter/test. |

The existing producer test proves exact production of positive state, while the
accepted restore success tests start from independently migrated or fixture-seeded
databases. That is the precise remaining cross-slice gap: no current test takes an
eligible database produced by `prepare_installation_ownership` plus registered
`storage sqlcipher-init` and submits its snapshot to all three publication classes.

## Remaining connected acceptance tests

Use one new file:

`tests/integration/deploy/test_installation_ownership_connected_acceptance.py`

It may explicitly import the already source-audited `issued_install`, `_prepare`,
`_dispatch` and `KEY` fixture helpers from
`test_installation_ownership_lifecycle.py`. This cross-test fixture reuse is already
the upstream startup plan's chosen interface. Every case gets a fresh temporary
issued installation; restoration is terminal for that installation, so the three
restore consumers must not run serially against one already-fenced target.

### 1. `test_connected_eligible_snapshot_direct_restore_denies_ready`

- Call `_prepare` and `_dispatch`; require the public
  `require_installed_ownership_ready(layout, KEY)` to return the exact intent.
- Snapshot `intent.json` and `ready.json` bytes and create an encrypted snapshot
  from the produced eligible database with `encrypted_backup`.
- Invoke the registered Typer `storage restore` command, not its handler or a fake
  publisher.
- Require the real permanent marker (`reason == "restore"`), SQL
  `closed_restore` with the same marker operation ID, byte-identical positive
  records, and denial from that same public readiness reader. The backup itself
  remains eligible and unmodified.

### 2. `test_connected_eligible_snapshot_managed_restore_denies_ready`

- Produce eligibility through the same issued fixture and public readiness check.
- Build a finite `VerifiedBackup` from an `encrypted_backup` copy using the existing
  source-audited `_verified_sqlcipher_backup` helper in
  `test_backup_restore.py`; do not fabricate a successful SQL result.
- Construct the actual engine/factory for the issued database and call
  `SqlBackupRestoreSwitcher(factory, database_path=layout.database).atomic_restore`.
- Require `closed_restore`, exact fence/closure identity, unchanged intent/ready
  bytes, denial from the public readiness reader, no retained publisher lease, and
  owner-side factory/engine cleanup in `finally`. This is the one new managed
  compatibility case; do not rerun the accepted managed module.

### 3. `test_connected_eligible_snapshot_fresh_mac_restore_denies_ready`

- Begin with the same genuine producer-created eligible database. Add only the
  bounded synthetic recovery-factor/record-root fixture rows needed by the existing
  `RecoveryBootstrap` ceremony; these rows are not genesis authority and are added
  after public readiness has already proved the producer.
- Create the portable archive with the real `BackupWriter`, binding a fixed
  in-memory X25519 recipient and a recovery bundle whose SQLCipher key is the
  producer fixture's `KEY`. Restore into a distinct empty
  `ReleaseLayout.for_home(...)` target through actual `RecoveryBootstrap`,
  `KeychainRestoreSwitcher` and `SqlCipherFreshMacRestoreBoundary`.
- Keep the accepted no-installed-signer sentinels: no sign operation, installed
  approval, real Keychain or native call is permitted. To exercise the *same public
  readiness reader* after recovery, replace only context construction with a fixed
  inert synthetic `InstalledOwnershipContext`; the valid `closed.json` must deny at
  `store.require_open` before any intent/ready read or signature operation. This is
  a test seam, not positive authority for the fresh target.
- Require target `closed_restore` with the marker's ID, no positive files minted in
  the fresh target store, public readiness denial, and the original source database
  and its positive witness bytes unchanged.

These three cases are the minimum genuine producer-to-consumer matrix. Do not add a
producer-to-seeded-owner test: the adopted specification explicitly leaves the
first-owner ceremony outside this subproject, and the accepted canonical test is
the separate existing-owner same-UoW closure regression required by Task 6.

## Small preservation assertions still absent

Task 5 also says uninstall and owner/credential/device deletion leave witness bytes
unchanged. Current source only checks `intent.json` across
`test_installer_calls_real_preparation_before_actual_dispatch`; it does not snapshot
the ready receipt. No installation-ownership assertion appears in the profile-delete
or passkey-revoke suites.

After upstream custody returns, the finite additions are:

- In the new connected acceptance file, add
  `test_connected_positive_witnesses_survive_runtime_uninstall`: run the genuine
  install once, snapshot both signed files, invoke
  `Installer.uninstall_preserving_state`, and require both files plus public
  readiness to remain unchanged. This avoids modifying the startup-owned lifecycle
  test file.
- Add byte-preservation assertions around the already-real successful deletion
  nodes only:
  `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_completed_profile_delete_unlinks_every_managed_backup_archive`
  and
  `tests/integration/storage/test_production_owner_passkeys.py::test_passkey_revoke_consumes_action_bound_step_up_grant_once`.
  Establish a valid external deny marker for each fixture database before the
  operation, snapshot it, and require byte identity afterward. The marker is
  negative policy state only; it must not alter either deletion's authorization or
  SQL assertions. One passkey revoke covers the present credential/device removal
  representation; do not invent a new device API.

If ROOT decides those two accepted large test files must remain byte-frozen, the
equivalent assertions may be placed in the new acceptance file by reusing their
source-audited service fixtures. That is a test-organization choice, not a product
or authority decision.

## Packaging and head inventory

No packaging edit is presently missing:

- `apps/core/pyproject.toml` force-includes
  `migrations/versions/0024_installation_ownership.py` at the packaged migration
  asset path.
- `Makefile`'s offline wheel-smoke command asserts the 0024 asset exists and the
  migrated wheel database reports `0024_installation_ownership`.
- `tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head`
  checks both literals while retaining 0023.
- `tests/integration/storage/test_migrations.py` defines 65 head tables, includes
  the ownership table and all three immutable-transition triggers, requires the
  single 0024 head and its 0023 parent, and contains
  `test_installation_ownership_current_head_cannot_be_downgraded`.
- The current-head assertions in
  `tests/integration/timers/test_timer_migration.py`,
  `tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head`,
  and `tests/integration/search/test_search_status_schema.py` name 0024.

The current SHA-256 values for `apps/core/pyproject.toml`, `Makefile`, migration
0024, `test_package_smoke.py`, `test_migrations.py` and `test_timer_migration.py`
match `.superpowers/sdd/installation-ownership-task-1-final.sha256`. The current
`test_core_macos_lifecycle.py` hash matches the later accepted
`.superpowers/sdd/previous-release-final.sha256`; its 0024 assertion remains in
source. `test_search_status_schema.py` has later unrelated edits but still defines
`_CURRENT_HEAD = "0024_installation_ownership"`.

Therefore Task 6 should source-check these literals/hashes and consume foundation
acceptance. Do not rerun foundation456 or execute a wheel/package/install target.
Only if a later scoped fix changes one of these files should ROOT run the exact
affected packaging/head node, not the old broad Task 6 command.

## Finite future selection

After target-binding and startup are independently accepted and all runtime custody
has returned, the new runtime selection is only:

1. the four named tests in
   `test_installation_ownership_connected_acceptance.py` (three restore consumers
   plus uninstall preservation);
2. the exact profile-delete and passkey-revoke node only if their source was changed;
3. Ruff check/format-check on changed test paths only.

Run each process with the project's accepted bounded wrapper, `TMPDIR=/private/tmp`,
`-p no:cacheprovider`, a 180-second outer process-group limit, and at-most-10-second
bounded in-test waits. This inventory supplies no execution permission and makes no
pass/readiness prediction.

Final source review should consume the accepted slice reports plus the future
target-binding/startup reports, then trace: producer authority and target binding;
intent/ready immutability; public eligibility denial after each publication path;
marker-before-publication ordering; exact target binding; terminal original/native
cleanup and sticky quarantine; old-child acknowledged sequencing; resume
idempotence; same-UoW canonical closure; and package/head literals. Review only new
Task 6 deltas plus any observed scoped repair, not the entire dirty worktree.

## Major-decision gate

No major user decision is required for the finite synthetic acceptance above. The
existing specification already chooses synthetic in-memory authority, deny-only
fresh-Mac fencing, separate existing-owner credential closure, and no package or
installed execution.

Stop for a separate decision if acceptance is broadened to any actual installed
authority/Keychain/native prompt, an actual wheel install, a full first-owner or
device ceremony, a remote/hardware monotonic witness, whole-Mac replay detection,
or a policy that lets restored/authority-unavailable state regain eligibility.
Those are not compatibility-test details and must not be inferred here.
