# Installer failure-boundary inventory

Source-only inventory of the existing installer, recovery, release-layout, and macOS lifecycle tests. No production code, tests, fixtures, or runtime state were changed.

## Sources inspected

- `apps/core/src/tuntun_core/deploy/lifecycle.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`

## Layout and parent creation facts

`ReleaseLayout.for_home` maps `home` to `~/Library/Application Support/Tuntun`, with `runtime`, `releases`, `current`, `data`, `database=data/tuntun.db`, `models`, `backups`, `bootstrap_claims`, `journal`, `launch_agent`, `logs`, and `config` at [lifecycle.py:276-299](apps/core/src/tuntun_core/deploy/lifecycle.py:276).

`ensure_owner_only_roots` creates or validates `root`, `runtime`, `releases`, `data`, `models`, `backups`, `bootstrap_claims`, `journal`, `logs`, and `config.parent`; it does not include `launch_agent.parent` ([lifecycle.py:301-314](apps/core/src/tuntun_core/deploy/lifecycle.py:301)). `release_path` returns `releases/version` after version validation ([lifecycle.py:316-318](apps/core/src/tuntun_core/deploy/lifecycle.py:316)).

`Installer.install_verified` validates the preflight and checks that `current` is absent before claiming the bootstrap and writing the local consumption claim ([lifecycle.py:596-614](apps/core/src/tuntun_core/deploy/lifecycle.py:596)). The local claim writes beneath `data/bootstrap-claims`; `_ensure_private_dir(claim_path.parent)` creates that parent before the claim file ([lifecycle.py:1641-1666](apps/core/src/tuntun_core/deploy/lifecycle.py:1641)). The journal `begin` call then saves beneath `data/lifecycle-journal`; `_write_json_atomic` ensures the journal parent ([lifecycle.py:615-624](apps/core/src/tuntun_core/deploy/lifecycle.py:615), [lifecycle.py:2937-2945](apps/core/src/tuntun_core/deploy/lifecycle.py:2937)).

The explicit `roots:init` step runs `ensure_owner_only_roots` before candidate materialization ([lifecycle.py:626-631](apps/core/src/tuntun_core/deploy/lifecycle.py:626)). Therefore `data` exists by the time the later SQLCipher initialization or database cleanup steps can be reached. `roots:rollback` is an event-only recovery operation in the lifecycle module; it does not remove any root directory ([lifecycle.py:799-812](apps/core/src/tuntun_core/deploy/lifecycle.py:799)).

## Initial verified-install call path

`Installer.install_verified` records `candidate=layout.release_path(version)`, saves the record, and plans `_INSTALL_RECOVERY_INTENTS` before entering its step `try` block ([lifecycle.py:615-625](apps/core/src/tuntun_core/deploy/lifecycle.py:615)). The planned inverse names are `service:stop`, `link:remove`, `candidate:remove`, `staging:remove`, `launch_agent:remove`, `installed_authority:remove`, `backup_recipient:remove`, `household_ca:remove`, `audit_genesis:remove`, `database:remove`, `keychain:rollback`, and `roots:rollback` ([lifecycle.py:197-210](apps/core/src/tuntun_core/deploy/lifecycle.py:197).

The forward steps and their recorded inverse labels are:

| Forward step and evidence | Existing inverse label | Path/state fact |
| --- | --- | --- |
| `roots:init`; calls `ensure_owner_only_roots` ([lifecycle.py:626-631](apps/core/src/tuntun_core/deploy/lifecycle.py:626)) | `roots:rollback` | Creates/validates `data`, `backups`, `bootstrap-claims`, `journal`, and other managed parents. |
| `bundle:verify`; calls `verify_candidate_bundle` ([lifecycle.py:632-637](apps/core/src/tuntun_core/deploy/lifecycle.py:632)) | `candidate:remove` | Candidate is `releases/version`; directory copy/extract uses a sibling `.version.<nonce>.staging` and atomically replaces the release ([lifecycle.py:2303-2316](apps/core/src/tuntun_core/deploy/lifecycle.py:2303). |
| `installed_authority:material` and optional `installed_authority:publish`/`reopen` ([lifecycle.py:639-655](apps/core/src/tuntun_core/deploy/lifecycle.py:639)) | `installed_authority:remove` | Lifecycle recovery records an event only; no filesystem removal implementation is present in these lambdas. |
| `keychain:init` ([lifecycle.py:655-660](apps/core/src/tuntun_core/deploy/lifecycle.py:655)) | `keychain:rollback` | `ProductionLifecycleOps.initialize_keychain_items` invokes candidate `tuntunctl authority keychain-init`; recovery emits only `keychain:rollback` ([lifecycle.py:1135-1136](apps/core/src/tuntun_core/deploy/lifecycle.py:1135). |
| `sqlcipher:init` ([lifecycle.py:661-666](apps/core/src/tuntun_core/deploy/lifecycle.py:661)) | `database:remove` | `initialize_sqlcipher` invokes candidate `tuntunctl storage sqlcipher-init --path <layout.database>` ([lifecycle.py:1144-1151](apps/core/src/tuntun_core/deploy/lifecycle.py:1144). |
| `database:head:verify`, `audit_genesis:init`, `household_ca:init`, `backup_recipient:init`, `recovery:ceremony` ([lifecycle.py:667-687](apps/core/src/tuntun_core/deploy/lifecycle.py:667)) | Corresponding remove labels for audit/CA/recipient; no recovery inverse for migration graph/ceremony | Production operations invoke candidate CLI commands; recovery lambdas emit events for audit/CA/recipient. |
| `launch_agent:install` ([lifecycle.py:687-692](apps/core/src/tuntun_core/deploy/lifecycle.py:687)) | `launch_agent:remove` | `install_launch_agent` writes the plist at `layout.launch_agent`; its parent is not among `ensure_owner_only_roots` ([lifecycle.py:1132-1133](apps/core/src/tuntun_core/deploy/lifecycle.py:1132). |
| `link:switch` ([lifecycle.py:693-698](apps/core/src/tuntun_core/deploy/lifecycle.py:693)) | `link:remove` | `publish_current` atomically replaces `runtime/current`; it creates/validates `runtime` and rolls back the link itself on verification failure ([lifecycle.py:320-353](apps/core/src/tuntun_core/deploy/lifecycle.py:320). |
| `service:load`, probes, `readiness:check`, `preflight:verify-installed` ([lifecycle.py:699-709](apps/core/src/tuntun_core/deploy/lifecycle.py:699)) | `service:stop` is planned for `service:load` | Service operations are delegated to `DeploymentOps`; probe/preflight failures enter clean-install recovery. |

If any step in the `try` block raises, `Installer.install_verified` calls `_attempt_clean_install_recovery(record, candidate, error)` and re-raises the original exception ([lifecycle.py:706-713](apps/core/src/tuntun_core/deploy/lifecycle.py:706)).

## Immediate clean-install recovery after failure

`Installer._attempt_clean_install_recovery` constructs this exact ordered sequence ([lifecycle.py:793-812](apps/core/src/tuntun_core/deploy/lifecycle.py:793):

1. `service:stop` — calls `ops.stop_service`.
2. `link:remove` — `_unlink_if_exists(layout.current)`.
3. `candidate:remove` — `_remove_owned_tree(candidate)`.
4. `launch_agent:remove` — `_unlink_if_exists(layout.launch_agent)`.
5. `installed_authority:remove` — appends an event only.
6. `backup_recipient:remove` — appends an event only.
7. `household_ca:remove` — appends an event only.
8. `audit_genesis:remove` — appends an event only.
9. `database:remove` — `_unlink_if_exists(layout.database)`; this unlinks `data/tuntun.db` and fsyncs `data`, but does not remove `data`.
10. `keychain:rollback` — appends an event only.
11. `roots:rollback` — appends an event only.

`_attempt_recovery_steps` iterates every tuple, skips a tuple only when a prior recovery item with the same name is successful, records failures, and continues to later tuples ([lifecycle.py:1704-1717](apps/core/src/tuntun_core/deploy/lifecycle.py:1704)). The final state is `needs_owner_recovery` if any latest recovery result is false, otherwise `recovered`; the journal is finished with the original primary error ([lifecycle.py:812-814](apps/core/src/tuntun_core/deploy/lifecycle.py:812).

`_remove_owned_tree` returns if the path is absent, otherwise captures a managed snapshot, calls `shutil.rmtree(path)`, and fsyncs `path.parent` ([lifecycle.py:2784-2789](apps/core/src/tuntun_core/deploy/lifecycle.py:2784). `_unlink_if_exists` returns if absent, otherwise unlinks the path and fsyncs its parent ([lifecycle.py:2792-2796](apps/core/src/tuntun_core/deploy/lifecycle.py:2792). Thus candidate-tree removal leaves `releases`, link removal leaves `runtime`, launch-agent removal leaves its parent, and database removal leaves `data` and its other children.

Parent-presence at each cleanup boundary is therefore:

- Immediate `link:remove`, `candidate:remove`, and `launch_agent:remove` run after any failure inside the `try` block, including a failure during `roots:init`; `_unlink_if_exists` and `_remove_owned_tree` therefore handle absent `runtime`, `releases`, candidate, or launch-agent paths. `data` already exists from the bootstrap-claim and journal writes before the `try` block.
- Immediate `database:remove` runs after the journal and bootstrap-claim writes; `data` exists even when the database file does not. When `roots:init` completed, `runtime` and `releases` are also validated; when it failed partway, only the roots created before the failure are present.
- Durable install resume has loaded a journal under `data/lifecycle-journal`; its `database:remove` therefore has an existing `data` parent, and its `staging:remove` scans an existing/validated `releases` parent from the layout.
- Upgrade/repair `database:restore` operates on the existing installed layout and delegates the restore command; the lifecycle code does not remove or recreate the `data` parent.

## Durable resume call path

`RecoveryCoordinator.resume` loads and validates the journal record, accepts states `started`, `needs_owner_recovery`, or `recovered`, selects upgrade/repair or install recovery by `record.mode`, invokes `_attempt_recovery_steps`, and finishes as `recovered` or `needs_owner_recovery` ([lifecycle.py:1020-1041](apps/core/src/tuntun_core/deploy/lifecycle.py:1020).

For an `install` record, `_install_recovery_steps` derives the candidate from `record.candidate` or `layout.release_path(record.version)`, then returns this exact ordered sequence ([lifecycle.py:1063-1084](apps/core/src/tuntun_core/deploy/lifecycle.py:1063):

1. `service:stop` — `ops.stop_service`.
2. `link:remove` — unlink `layout.current`.
3. `candidate:remove` — remove the recorded candidate tree.
4. `staging:remove` — remove every `releases/.<version>.*.staging` tree.
5. `launch_agent:remove` — unlink `layout.launch_agent`.
6. `installed_authority:remove` — event only.
7. `backup_recipient:remove` — event only.
8. `household_ca:remove` — event only.
9. `audit_genesis:remove` — event only.
10. `database:remove` — unlink `layout.database`; `data` remains.
11. `keychain:rollback` — event only.
12. `roots:rollback` — event only.

The install resume path therefore adds durable `staging:remove` between candidate and launch-agent cleanup; the immediate clean-install path does not include that step because `_copy_bundle_directory` and `_extract_tar_bundle` remove an in-progress staging directory in their own exception handlers ([lifecycle.py:2303-2316](apps/core/src/tuntun_core/deploy/lifecycle.py:2303), [lifecycle.py:2319-2332](apps/core/src/tuntun_core/deploy/lifecycle.py:2319).

For completeness, resume selects the upgrade/repair sequence for `mode in {"upgrade", "repair"}`. It is `service:stop`, `link:restore`, `database:restore`, `candidate:remove`, `staging:remove`, `service:start`, `protocol:verify` ([lifecycle.py:1043-1061](apps/core/src/tuntun_core/deploy/lifecycle.py:1043). `link:restore` publishes `record.previous_current`; `database:restore` calls `restore_encrypted_backup` only when a verified backup path exists ([lifecycle.py:1086-1097](apps/core/src/tuntun_core/deploy/lifecycle.py:1086). The non-resume upgrade failure path uses the same effective sequence ([lifecycle.py:969-995](apps/core/src/tuntun_core/deploy/lifecycle.py:969). Database restore delegates to the encrypted-backup command; it does not remove the database parent.

## Release-layout replacement/removal boundaries

`ReleaseLayout.publish_current` requires the target to be beneath `releases`, captures a target directory snapshot, ensures `runtime`, creates a temporary link, replaces `runtime/current`, verifies the target snapshot, and restores the previous link if verification raises ([lifecycle.py:320-353](apps/core/src/tuntun_core/deploy/lifecycle.py:320). `_require_child` only checks lexical ancestry ([lifecycle.py:1969-1973](apps/core/src/tuntun_core/deploy/lifecycle.py:1969); managed snapshots perform the ownership/stability checks.

`_copy_bundle_directory` and `_extract_tar_bundle` write to a sibling staging directory under `releases`, replace it into the final release path, and remove the stage on failure ([lifecycle.py:2303-2332](apps/core/src/tuntun_core/deploy/lifecycle.py:2303). `_safe_copy_tree` creates stage and child directories with `_ensure_private_dir`; archive extraction creates member parents with `mkdir(parents=True, mode=0o700, exist_ok=True)` ([lifecycle.py:2469-2495](apps/core/src/tuntun_core/deploy/lifecycle.py:2469).

## Test fixtures and native-preflight evidence

`FakeOps` records events, readiness, backup path, stop-call count, and resume IDs. Its `verify_candidate_bundle` creates the release directory and copies a directory bundle or writes a manifest; `create_encrypted_backup` creates `backups/<name>` and records it; `stop_service` can fail on the second call when `fail_recovery_stop=True`; `restore_encrypted_backup` records backup restoration ([test_core_macos_lifecycle.py:57-134](tests/integration/deploy/test_core_macos_lifecycle.py:57).

The lifecycle tests use pytest `tmp_path` for every layout. `_release` calls `layout.ensure_owner_only_roots()`, creates `layout.releases/version`, and writes a mode-0600 manifest ([test_core_macos_lifecycle.py:151-158](tests/integration/deploy/test_core_macos_lifecycle.py:151). `_candidate_bundle` creates a temporary bundle with `manifest.json`, `bin/tuntunctl`, and `bin/tuntun-core-service` ([test_core_macos_lifecycle.py:176-189](tests/integration/deploy/test_core_macos_lifecycle.py:176). Authority-aware bundle helpers additionally create a native launcher, source-policy file, signed release manifest, and two SBOMs ([test_core_macos_lifecycle.py:192-276](tests/integration/deploy/test_core_macos_lifecycle.py:192), [test_core_macos_lifecycle.py:279-385](tests/integration/deploy/test_core_macos_lifecycle.py:279).

The test preflight helper `_verified_preflight` computes `BootstrapSeal.digest_bundle`, creates synthetic `PreflightReport(ok=True)`, `BootstrapApproval`, and `BootstrapSeal`, then calls `_issue_test_verified_bootstrap_preflight` ([test_core_macos_lifecycle.py:137-148](tests/integration/deploy/test_core_macos_lifecycle.py:137). The helper constructs an object through `object.__new__`, registers it in `_ISSUED_LOCAL_BOOTSTRAP_PREFLIGHTS`, and marks `authority_kind="one_use_bootstrap"` ([lifecycle.py:163-175](apps/core/src/tuntun_core/deploy/lifecycle.py:163). Direct public construction is rejected with `TypeError("VerifiedBootstrapPreflight is native-created only")` ([lifecycle.py:145-157](apps/core/src/tuntun_core/deploy/lifecycle.py:145); tested at [test_core_macos_lifecycle.py:2057-2075](tests/integration/deploy/test_core_macos_lifecycle.py:2057).

The clean-install tests using this preflight are:

- Packaged migration graph acceptance at [test_core_macos_lifecycle.py:878-898](tests/integration/deploy/test_core_macos_lifecycle.py:878).
- Installed-authority material/publish/reopen ordering at [test_core_macos_lifecycle.py:928-977](tests/integration/deploy/test_core_macos_lifecycle.py:928).
- Candidate-runtime authority bootstrap before `current` exists at [test_core_macos_lifecycle.py:979-1009](tests/integration/deploy/test_core_macos_lifecycle.py:979).
- Installed-authority publish failure and immediate rollback before `current` exists at [test_core_macos_lifecycle.py:1011-1049](tests/integration/deploy/test_core_macos_lifecycle.py:1011).
- Bootstrap claim consumption/replay and staged-candidate commitment checks at [test_core_macos_lifecycle.py:2078-2157](tests/integration/deploy/test_core_macos_lifecycle.py:2078).

`production_clean_bootstrap_preflight` imports the native `tuntun_core.deploy.bootstrap_preflight` module, calls its production preflight, validates the returned Task-1-issued object, and maps module/validation failures to `InstallationError("native bootstrap unavailable")` ([lifecycle.py:1466-1496](apps/core/src/tuntun_core/deploy/lifecycle.py:1466). `production_clean_install` calls that preflight, verifies candidate code signature, constructs the layout/production ops, and invokes `Installer.install_verified` ([lifecycle.py:1442-1463](apps/core/src/tuntun_core/deploy/lifecycle.py:1442). The inspected integration tests use the local test-issued helper rather than invoking this native module directly; CLI tests for public clean install assert the native-bootstrap-unavailable failure without creating managed roots ([test_core_macos_lifecycle.py:2045-2054](tests/integration/deploy/test_core_macos_lifecycle.py:2045).

Recovery-specific tests cover upgrade/repair durable resume and boundaries: readiness failure with link/database restore at [test_core_macos_lifecycle.py:1413-1454](tests/integration/deploy/test_core_macos_lifecycle.py:1413), recovery-stop failure followed by resume at [test_core_macos_lifecycle.py:1477-1520](tests/integration/deploy/test_core_macos_lifecycle.py:1477), duplicate resume backup suppression at [test_core_macos_lifecycle.py:1522-1551](tests/integration/deploy/test_core_macos_lifecycle.py:1522), stale/unverified backup handling at [test_core_macos_lifecycle.py:1554-1647](tests/integration/deploy/test_core_macos_lifecycle.py:1554), and durable inverse replay at [test_core_macos_lifecycle.py:1673-1711](tests/integration/deploy/test_core_macos_lifecycle.py:1673). The inspected file contains no direct `mode="install"` journal-resume test; install failure coverage is the immediate rollback path at lines 1011-1049 and the successful/replay install paths at lines 2078-2157.

## Exact boundary summary

- The first concrete database path is `layout.database = data/tuntun.db`; `data` is created by `roots:init` before `sqlcipher:init`, and database cleanup only unlinks that file.
- Candidate release removal is `shutil.rmtree(candidate)` after a managed snapshot; staging removal is a glob over sibling `.version.*.staging` directories under `releases`.
- Current-link removal is an unlink; current-link replacement is `os.replace` with prior-link restoration on target verification failure.
- Launch-agent removal is an unlink; keychain, authority, backup-recipient, household-CA, audit-genesis, and roots rollback entries are event-only in this lifecycle module.
- Resume uses the durable journal’s mode-specific step tuple and continues after individual recovery failures; no source path inspected performs a parent-tree deletion in `roots:rollback`.
