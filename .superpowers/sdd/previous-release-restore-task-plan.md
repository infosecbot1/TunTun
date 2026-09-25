# Previous-release upgrade/repair rollback implementation plan

> **For agentic workers:** Use `superpowers:executing-plans` after ROOT explicitly dispatches this increment. This document grants no implementation/runtime authority. Direct restore currently owns all runtime; do not edit its paths or start another worker.

**Goal:** An updated parent must durably fence upgrade/repair rollback before restoring the previous release link or launching its storage-restore child, then acknowledge recovery only after verifying that exact previous release's packaged database head and parent-owned SQL closure.

**Architecture:** Keep the accepted installation recovery branch unchanged. Add old-mode-only prerequisite gates and separate durable child completion from fallible storage verification. Reuse the accepted permanent ownership store and the direct increment's synchronous closure wrapper; no second publication or migration occurs during verification.

**Tech stack:** Existing Python 3.12 lifecycle journal/controllers, SQLCipher, immutable ownership store, synchronous `restore_with_sql_closure`, pytest synthetic release layouts and keys.

## Constraints and dependencies

- Managed restore is ROOT-accepted (169 tests plus statics); do not replay or modify its capture, terminal, quarantine, classification, or diagnostic safeguards.
- Direct restore is in flight. Consume only its accepted final interface: `restore_with_sql_closure(*, database: Path, key: bytes, operation_id: UUID, publish: Callable[[], None]) -> None`. It owns its local engine/factory, worker publication and terminal cleanup. Dispatch this increment only after ROOT accepts that interface.
- Preserve `_attempt_install_recovery_steps`, `_INSTALL_RECOVERY_INTENTS`, ownership store, original-native machinery, migrations, CLI restore, and direct helper bodies entirely.
- No Git writes, runtime, imports, network, installed DB, Keychain/native authentication, clock/settings/device/VPN operations are authorized by this plan. Proposed tests use temporary synthetic resources and substituted command/key boundaries only. No new recovery/reset authority.

## Exact ownership and interfaces

Modify only:

1. `apps/core/src/tuntun_core/deploy/lifecycle.py`: `DeploymentOps`, `_UPGRADE_RECOVERY_INTENTS`, `UpgradeCoordinator._attempt_upgrade_recovery`, `RecoveryCoordinator.resume`, old-mode `_attempt_recovery_steps`, and `ProductionLifecycleOps.restore_encrypted_backup`; add `ProductionLifecycleOps.verify_recovery_storage` and small private old-mode gate helpers if needed.
2. `tests/integration/deploy/test_core_macos_lifecycle.py`: add `FakeOps.verify_recovery_storage()` event/failure seam and narrowly update existing upgrade/repair/recovery event assertions.
3. `tests/integration/deploy/test_installation_ownership_lifecycle.py`: add `test_previous_release_*` cases using its temporary real ownership-store fixture and synthetic key substitutions. Preserve existing install tests unchanged.

Consumed store functions are `fence_installation(database: Path, reason: str, operation_id: UUID) -> OwnershipFence` and `require_installation_fenced(database: Path) -> OwnershipFence`; each acquires/releases its own short lock. Existing `OwnershipFence.first_operation_id` is a UUID string; preserve its first operation and reason, including when an earlier valid permanent fence already exists.

Add required `DeploymentOps.verify_recovery_storage(self) -> None`. Add keyword `verify_storage: Callable[[], None] | None = None` to `_attempt_recovery_steps`. Install delegation remains the first branch and returns without consulting it. Both upgrade/repair call sites provide `self.ops.verify_recovery_storage`; absence in an old-mode call fails its storage/start/completion gates rather than emitting a success event. No optional-method fallback for this security prerequisite.

The controller, which owns `record.previous_current`, binds this no-argument verifier to the expected previous release: require a non-null validated previous path and `_current_release_path(journal.layout) == Path(record.previous_current)` before invoking it, before database restore, before service/protocol admission, and before completion. Recheck after child commands before acknowledging current validity. For the restore child specifically, persist its successful effect as `database:restore=True` immediately on successful return, before any fallible post-child link/fence/storage check; a later check may append False but must not erase that durable nonreplay evidence. Historical `link:restore=True` is never current-link evidence. On mismatch, fail closed; do not replay a completed link or DB restore to conceal drift.

## Task 1 — Meaningful existing-entrypoint RED, then controller integration

- [ ] Save exact beforeimages for the three owned files. Read the accepted direct handoff and current lifecycle diff before editing.
- [ ] Add a `test_previous_release_fence_precedes_link_and_old_child` parametrized for `upgrade` and `repair`. Use a real temporary `LifecycleJournal` record, candidate/current/previous directories and verified backup step; call existing `RecoveryCoordinator.resume`. Instrument the existing `ReleaseLayout.publish_current` seam only when `event == 'link:restore'`, and the fake restore method, to call `require_installation_fenced(layout.database)` before recording the event. Assert `reason == 'rollback'` for a fresh store and `first_operation_id == str(record.record_id)`. The observer delegates to the real link publication. On baseline the missing fence denies both observations and resume fails; this is behavioral RED through an existing public controller, not a missing import/method failure. Ensure the fake verifier method exists before this RED, so it cannot be the cause.
- [ ] Add `('ownership:close', 'storage:migrate')` first in `_UPGRADE_RECOVERY_INTENTS` and `('storage:verify', 'storage:migrate')` immediately after `database:restore`. Preserve all existing inverse entries/order. Resumed historical records without these planned entries must still perform both checks and record results.
- [ ] Implement the following old-mode algorithm in `_attempt_recovery_steps`; do not fold it into or change the accepted install branch.

```text
if mode == install: delegate unchanged and return
require mode in {upgrade, repair}
try durable fence(database, 'rollback', record_id)
record ownership:close current success/failure; remember failure for this attempt

for existing inverse in order:
    safe cleanup {service:stop, candidate:remove, staging:remove}:
        retain existing skip/attempt/error-record behavior; continue after failures
    link:restore:
        require this attempt's successful fence and current valid permanent fence
        if any historical success: additionally verify current == previous; skip effect
        else run existing link effect, verify current == previous, journal outcome
    database:restore:
        require fence and exact previous-current binding
        if any historical success: skip effect regardless of later False entries
        else run existing backup eligibility/restore callback
             immediately persist database:restore=True after successful child return
        run storage gate described below; then continue safe cleanup
    service:start or protocol:verify:
        rerun storage gate even if this inverse has historical success
        on valid prerequisites: skip historical effect or run/journal pending effect
        on invalid prerequisites: journal this inverse=False and continue cleanup

rerun storage gate before caller decides recovered/needs_owner_recovery
```

`storage gate` is concrete: reject a failed initial fence attempt; require the current permanent fence; require the exact previous link; call `verify_storage()`; then recheck link and fence. Journal `storage:verify` from this current result. Gate service/protocol additionally on a historical successful child acknowledgement when a verified backup required restoration; do not let merely matching old schema hide a failed required backup restore. This is an **any historical True** check, not a latest-status check: later prerequisite False must be recoverable by revalidation. If a historical database restore succeeded, current gate failure records `database:restore=False`, and later successful revalidation records it True without executing restore again. If no verified backup existed, preserve the existing no-op restore eligibility rule but still verify the previous release's actual storage before service/completion.

Use `_recovery_completed`'s existing **any historical True** semantics exclusively to avoid repeating effects. Use latest attempted status for current validity, as `_recovery_failed` already does. Do not replace either global helper. Record at most one unchanged gate result per status/error value in an attempt; append again when a later check changes it. Thus subsequent verification can invalidate earlier success, and later resume can clear that failure. The final gate must mark start/protocol False on invalidation even if their operations were previously completed, and restore their current-prerequisite statuses on a later good pass without reexecuting them. Preserve `record.primary_error` throughout.

Fence failure suppresses link publication, child restore, storage verifier, service start and protocol verification. It still permits the existing owner/path-validated stop and failed-candidate/staging cleanup. A storage/key/head failure cannot abort the loop before those cleanup attempts. Do not add any unguarded removal of the recorded previous release or change existing tree/path protections.

## Task 2 — Parent child boundary and post-child verifier

- [ ] Change `ProductionLifecycleOps.restore_encrypted_backup` to the following bounded sequence:

```text
fence_installation(layout.database, 'rollback', uuid4())  # short lock exits here
_run_tuntunctl('storage', 'restore', '--backup', str(backup), '--json')
return  # controller immediately journals child success, before verification
```

This method deliberately does **not** bundle verification into its return. Otherwise a successful child followed by failed verification would be recorded as a failed restore and repeated on resume. ROOT agreed this source-derived correction to the older inventory. Controller fencing occurs before link restoration; this method's redundant idempotent fence protects standalone child dispatch. Existing first fence ID remains authoritative.

- [ ] Implement the verifier with this exact order:

```text
first = require_installation_fenced(layout.database)  # lock released
_run_tuntunctl('storage', 'verify-migration-graph', '--database-state', '--json')
# Uses the verified current/previous release launcher, never candidate launcher.
current = require_installation_fenced(layout.database)
require current == first
key = MacOSKeychainSecretProvider().get('tuntun.database', 'root-v1')
require type(key) is bytes and len(key) == 32, else InstallationError
restore_with_sql_closure(database=layout.database, key=key,
    operation_id=UUID(first.first_operation_id), publish=lambda: None)
require require_installation_fenced(layout.database) == first
```

Use local imports consistent with `ProductionLifecycleOps.initialize_sqlcipher`; never expose the key in events/errors/journal. The controller's pre/post expected-link checks surround this method. Parent fencing and key/closure work occur outside the child subprocess; do not retain any `OwnershipStore.locked()` context across either child command. The old executable's existing `--database-state` check compares the database with **its own packaged head**; current-parent head or a successful generic probe is not a substitute. The no-op publication wrapper projects `closed_restore` where supported or accepts only its frozen known-legacy negative schema; it must not upgrade/stamp/create ownership tables on old schemas.

- [ ] Add `FakeOps.verify_recovery_storage`: append `storage:verify`, raise a configured synthetic exception when requested, otherwise return. Keep fake backup publication byte-oriented. Real head/SQL evidence belongs to the focused production-ops tests below. Update exact event lists for repeated verifier calls and new journal entries; do not weaken assertions to mere event presence. Record a parent fence event only with an observer delegating to the real store, not a fake replacement of fencing.

## Concrete acceptance cases

All new tests are `test_previous_release_*` in `test_installation_ownership_lifecycle.py`; use its `issued_install` temporary layout/key substitutions when real SQL is needed. Launcher stubs must never execute a child, launchctl, authority prompt or installed runtime. Inside each intercepted child call, acquiring `OwnershipStore(database).locked()` must succeed, proving the parent released its flock.

1. **Fence ordering, both modes:** durable marker before link observer and old-child observer; exact previous link at launch. Events are parent fence, stop, link restore, restore child, durable `database:restore=True`, packaged-head verification, local-key read, no-op closure, then allowed start/protocol. The verifier observer reads the persisted journal and sees restore True even when it raises.
2. **Old child does no fencing:** production restore launcher stub sees the existing parent fence and returns; separate verifier performs closure. Seed a real temporary known-old SQLCipher revision (for example `0023_search_status_lifecycle`) using the existing migration fixture setup only. In the verification launcher stub use the existing SQL migration-state verifier against that explicitly selected old packaged head, not the parent current head. Assert old `alembic_version` unchanged, no ownership table added, permanent fence unchanged. A current-schema case asserts actual `closed_restore` after the real no-op closure helper returns.
3. **Head/key/closure failure:** parameterize old packaged-head mismatch, malformed/missing namespace, unavailable/invalid key and closure error. No migration command, successful service start, protocol admission or recovered result. Closure never runs after graph/key failure. Cleanup continues and original lifecycle error remains preserved.
4. **Fence failure:** patch fence publication to raise without modifying the store. No link/child/verifier/start/protocol. Stop plus safe candidate/staging inverses still attempted; record needs_owner_recovery. Parameterize failure before any historical success and after a prior successful recovery.
5. **True→False→True resume:** recover once, save fence bytes and restore-call count; then make storage verifier fail, resume and assert needs_owner_recovery with database/start/protocol validity transitioning True→False; repair the verifier and resume, assert True again and recovered, with exactly one restore child total and unchanged fence bytes/first ID. Repeat with fence acknowledgement failure. Use journal transition values (collapse only adjacent unchanged values, not False entries) to assert `[True, False, True]` for each affected prerequisite-dependent inverse.
6. **Changed current after historical link success:** republish the candidate/current link after first recovery; resume must detect mismatch to `record.previous_current`, deny head verifier/start/completion, keep completed database restore count unchanged, and require owner recovery. Do not silently accept the candidate's valid packaged head or replay restore.
7. **Crash checkpoints:** synthesize a durable record before link, after successful link, after persisted child success but before storage verification, and after verification/start/protocol were previously recorded successful. Resume always refreshes fence/link/storage. The post-child-success checkpoint never invokes the restore child. Missing new planned entries in historical journals cannot bypass these checks.
8. **No verified backup:** retain the existing stale-backup exclusion. Do not launch restore from an unverified journal path; nevertheless verify existing previous-release storage before recovered/start. Do not convert failed required restore to successful recovery because schema/head alone happens to match.
9. **Install unchanged:** existing install fence-before-removal, fence-failure cleanup, permanent marker, and transient resume tests retain their source and pass unchanged. Add a private-dispatch assertion if needed that an install record never calls the new verifier.

## Explicit guarantee boundary

This increment guarantees no replay of **journal-acknowledged** `database:restore=True`, including the child-success/post-verification-failure window fixed above. It does not guarantee exactly-once restore across child-success/parent-journal crash. `_run_tuntunctl` currently reduces the child's result to return-or-error, and the inspected restore interface supplies no durable operation-bound child completion receipt; the specialized installed-initialization terminal observer is not a restore receipt and must not be repurposed. No existing inspected facility safely closes this gap.

A process crash **after the child changed the DB but before the parent saved success** cannot be distinguished from an incomplete child by today's journal or schema/head check. Retain current behavior for that unacknowledged window in this increment. A durable receipt protocol or a new started-but-unacknowledged refusal policy is a separate design decision, not a prerequisite for the scoped fence/head/revalidation progress here. Do not infer completed publication from current bytes/head or add either policy implicitly.

## Finite verification and handoff

After direct acceptance and explicit runtime transfer, ROOT's designated worker runs the new behavioral RED, then the same node GREEN, then:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_lifecycle.py -k 'previous_release or installer_failure_after_ready_fences_before_database_removal or installer_fence_failure_preserves_database_and_original_error or install_resume_revalidates_even_when_database_removal_already_complete or real_install_recovery_resume_preserves_fence_and_skips_removed_database or install_resume_recovers_after_transient_fence_failure_without_repeating_remove' --tb=short

env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_core_macos_lifecycle.py -k 'upgrade_drains_providers_backs_up_before_switch_and_rolls_back_on_readiness_failure or repair_same_version_failure_preserves_active_release_and_current_link or upgrade_recovery_attempts_all_inverses_when_recovery_stop_fails or repeated_recovery_resume_does_not_restore_a_verified_backup_twice or recovery_resume_ignores_stale_backup_without_verified_step or recovery_resume_continues_after_completed_recovery_phase or recovery_coordinator_resume_replays_durable_upgrade_inverses' --tb=short
```

Expected all selected pass; audit the final fixtures before dispatch rather than running whole deployment modules. Ruff check and format-check only the three owned paths; strict mypy only `apps/core/src/tuntun_core/deploy/lifecycle.py` with the established repository `MYPYPATH`, `--strict --no-incremental --cache-dir=/dev/null`. Direct helper and accepted managed suites remain compatibility inputs selected by ROOT, not edit targets. Record unaltered terminal evidence and all handle/resource cleanup; independent spec/quality review precedes ROOT acceptance. No commit or whole-release acceptance follows from this plan.

Self-review: source-derived child/journal ordering and exact previous-link binding are explicit; no flock spans subprocess; no migrated-old-schema fallback; any-success prevents replay while latest-status prevents stale success; safe cleanup survives gate failure; accepted install branch is excluded; unacknowledged child completion remains an explicit decision rather than an invented guarantee.
