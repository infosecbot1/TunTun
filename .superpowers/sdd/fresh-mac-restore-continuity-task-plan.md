# Fresh-Mac Restore Producer Continuity Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` when ROOT explicitly dispatches implementation. This document grants no runtime custody, spawning, Git writes, or implementation authority. The previous-release worker currently owns all runtime. Follow the named source boundary and stop for a material scope expansion.

**Goal:** Fence the actual fresh-Mac publication and authenticated rollback, return success only after accepted SQL closure and local-scope retirement, and preserve completed imports and original failures across caller cleanup.

**Architecture:** Inject a service-neutral asynchronous restore boundary into both real `KeychainRestoreSwitcher` compositions. A small SQLCipher adapter owns a local engine/factory and delegates to accepted `run_fenced_restore`; the switcher's existing journal/file/secret mechanics remain the publication body. Public journal replay uses deny-only installation locking, while its already-locked internal caller avoids recursive acquisition.

**Tech Stack:** Existing Python 3.12, asyncio, SQLCipher/SQLAlchemy, pytest, filesystem ownership store, and existing secret-provider ports. No new dependency.

## Global constraints and ownership

- Binding requirements: main `docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md`, Task 5 step 1; accepted native/UoW quarantine, negative classifier, `finish_scope`, and exact-primary diagnostic behavior. The old appendix's direct adapter imports and one-argument publisher signature are superseded by accepted interfaces.
- Never change accepted `restore_ownership.py`, `native_terminal.py`, `async_unit_of_work.py`, the legacy-schema classifier, migrations, managed/direct restore, or installation authority/retry semantics in this task.
- No setup/installed readiness, positive-record signing, full startup decision table, listeners, old-release rollback, or broad recovery refactor. Production startup only gains a correctly fenced existing restore-journal cleanup through its switcher. No claim that the global startup hook establishes setup availability.
- Existing recovery lock is distinct from retained installation admission. Always attempt its final release and inventory cleanup; never release the accepted helper's retained installation lease or dispose its quarantined factory to make cleanup finish.
- No native Keychain/presence/signing, real credentials, installed path operations, network, hardware, process-wide settings, clock changes, or broad suite execution. Test cryptography and SQLCipher are temporary offline fixtures only after runtime custody is explicitly transferred.

Exact implementation-owned paths (eight):

| Path | Responsibility |
| --- | --- |
| `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py` | Neutral port, required injection, locked body/replay split, activation error/final cleanup |
| `apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py` (new) | Local async SQL scope and deny-only replay adapter |
| `apps/core/src/tuntun_core/cli/commands/recovery.py` | Actual CLI adapter injection |
| `apps/core/src/tuntun_core/bootstrap/container.py` | Actual startup-switcher adapter injection |
| `tests/integration/data_lifecycle/test_fresh_mac_restore.py` | Explicit constructor wiring, migrated real success fixture, real crash-fence assertions |
| `tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py` (new) | Real producer/failure/cleanup matrix |
| `tests/unit/test_cli.py` | Extend existing safe CLI composition assertion |
| `tests/integration/identity/test_production_container_wiring.py` | Add one narrow construction-only switcher-boundary test |

No overlap with the previous-release worker's `deploy/lifecycle.py` or deployment tests. Save exact beforeimages/delta and raw evidence in task-named `.superpowers/sdd/` artifacts at dispatch; do not compare this dirty worktree to HEAD as the task delta. This planning turn owns only this plan file.

## Pinned interface and sequencing

Define this protocol in `services/data_lifecycle/recovery.py` after `RestoreReceipt` is available (postponed annotations permit the same module's types). Add `Awaitable` and `UUID` imports as needed; no service import of any adapter, including local imports.

```python
class FreshMacRestoreBoundaryPort(Protocol):
    async def run(
        self, *, database: Path, key: bytes, operation_id: UUID,
        publish: Callable[[], Awaitable[RestoreReceipt]],
    ) -> RestoreReceipt: ...

    async def replay(
        self, *, database: Path, journal_exists: Callable[[], bool],
        rollback: Callable[[], Awaitable[None]],
    ) -> None: ...
```

`KeychainRestoreSwitcher.__init__` gains required keyword `restore_boundary: FreshMacRestoreBoundaryPort`, stored as `_restore_boundary`. No optional unfenced default. `SqlCipherFreshMacRestoreBoundary` in the new adapter implements both methods, is stateless between operations, and has no signer or shared factory constructor parameter. Passing the database into each invocation keeps the service's configured target authoritative rather than maintaining two independently bound paths.

Public import becomes the following control flow, not a second implementation of the body:

```python
if type(temp) is not KeychainStagedRestore:
    raise TypeError("keychain staged restore must be exact")
operation_id = UUID(temp.restore_id)
return await self._restore_boundary.run(
    database=self._database_path,
    key=temp.recovery_bundle.sqlcipher_db_key.root_key,
    operation_id=operation_id,
    publish=lambda: self._atomic_import_without_provider_or_tls_locked(temp),
)
```

Move the full existing publication body to `_atomic_import_without_provider_or_tls_locked`; retain its prohibited-credential checks, journaling, identity authentication, staged descriptor cleanup, `_InjectedRestoreCrash` behavior and receipt. Change only its ordinary error rollback call to `_rollback_incomplete_restore_locked`. Public replay delegates to:

```python
await self._restore_boundary.replay(
    database=self._database_path,
    journal_exists=lambda: os.path.lexists(self._journal_path),
    rollback=self._rollback_incomplete_restore_locked,
)
```

`lexists` observes journal pathname presence, including a symlink, without trusting its contents. Adapter `replay` acquires `OwnershipStore(database).locked()`; while held, if `journal_exists()` is true, `store.fence("restore", uuid4())`; then await the unchanged authenticated rollback callback under that same lock. Absence remains a harmless inner no-op. An invalid/forged journal can cause denial but never authorize deletion. Fence failure prevents the callback. No SQL factory/key/signing dependency is needed for replay.

Adapter `run` algorithm:

```text
validate concrete path/key/operation/callable before creating resources
ensure_private_directory(database.parent)  # existing trusted path checks, no SQL
create local engine(database, key), then exact AsyncUnitOfWorkFactory
if factory construction fails: dispose engine; preserve exact constructor primary
publish(completion, publisher_lease):
    receipt = await service_publish()
    completion.mark_completed()             # only after journal deletion
    return receipt
finish_scope():
    attempt await factory.aclose()
    attempt engine.dispose() even if close raised
    raise first error, guarding diagnostic add_note against BaseException
return await run_fenced_restore(..., publish=publish, finish_scope=finish_scope)
```

The publication currently opens **no native SQL**; it may remain on its existing async caller. The separate projection uses the helper's exact owned worker/UoW. Do not promote the earlier integrity/factor native handles into publication originals. If a new publication SQL open proves necessary, stop for review of that extension: it would require `factory.run_exclusive_sync(..., _publisher_lease=lease)` and accepted `owned_connection`, not a raw open. Do not call synchronous `restore_with_sql_closure` inside this running event loop or nest `asyncio.run`. Follow accepted constructor/scope-cleanup exception precedence without changing the accepted core.

## Task 1: Real producer RED and boundary implementation

- [ ] Add the new continuity suite's temporary real pipeline helper and the first behavioral RED before production edits. Start from the existing successful production-adapter test, not fabricated completion/factory mocks. Initially exercise its current constructor shape so RED is missing durable denial, not missing new class/import/keyword.
- [ ] Source fixture: migrate an empty absolute temporary path with `upgrade_encrypted(path, DB_KEY, backup=None)`, then call existing `_write_sqlcipher_fixture` to add proof/recovery tables and factors. Current migrations do not define that helper's `proof`, `recovery_record_root_commitments`, or `owner_recovery_factors` tables. Use actual `BackupWriter` and `BackupArchiveRecoveryReader`, deterministic synthetic X25519 material, in-memory secrets, injected Darwin/SSH-empty/console/FileVault/auth observations, and a temporary `FileRecoveryLock` plus staging inventory. Retain actual factor verification and prohibited-secret checks.
- [ ] Parameterize the real success test for source SQL `unavailable` and `eligible`. For eligible source use the pure synthetic `fixture_intent()` from `tests/integration/storage/test_installation_ownership.py` with `seed_genesis_in_tx` in a fixture-owned `UnitOfWork`, commit and close/dispose that scope before archiving. Verify the actual source state before backup. No installed signer/approval is used. Both restored variants must become `closed_restore`, preserve proof/key material, and fail positive admission under the permanent marker; do not prove only unavailable-to-closed behavior.
- [ ] First RED `test_fresh_restore_fences_before_publish_and_returns_after_closure`: wrap the real `_publish_database_noreplace` to inspect its active holder's `ownership.require_fenced()` **without reacquiring its lock**, then delegate; before injection exists, ordinary unlocked store inspection exposes the absent marker. After success, inspect restored SQL `closed_restore` and closure ID equal to the marker, proof/keys, deleted journal/inventory, no prohibited secrets, recovery-lock release, and local factory/engine cleanup before holder retirement. At least one assertion must fail for missing behavior against baseline.
- [ ] Implement the neutral port, new adapter, private body/replay split, and both real constructor injections. All existing test constructors receive an explicit boundary. Extend the real production success test to migrate first and use the real boundary.
- [ ] GREEN the first test and crash/error mechanics before adding further failure gates. Use no target signer; tests install a sentinel raising if installed ownership context/signing is called.

Existing arbitrary-schema fixtures are not known legacy and must never reach successful real projection as if they were. Source inspection found only the production-adapter success case among concrete switcher successes; migrate it. Existing crash/error cases can use the real boundary because their intentional publisher exception prevents projection. If another successful file/secret-only mechanics test is uncovered, either migrate its fixture or request an explicitly named local `file_and_secret_only_restore_boundary` fixture in that exact test, whose `run` only awaits `publish` and whose `replay` only awaits `rollback`. Never make it autouse, monkeypatch the production boundary globally, use it in continuity/crash marker acceptance, or relax the schema classifier. No fake is needed for the currently inspected selection.

## Task 2: Caller exact-primary and final cleanup

- [ ] Add REDs for post-finalization error/cancellation and for failing pending-state/inventory/recovery-lease cleanup. Patch the real projection callable only after asserting target journal is gone; preserve actual projection original/factory observation where relevant.
- [ ] In `StagedRestore.activate`, track `completed_import` only after the existing exact valid receipt checks. On switcher/state error, use service-safe `restore_requires_reconciliation(error)` or `completed_import`: record `restore_closure_pending`, do not invoke `_rollback_preserving`, preserve exact primary. Otherwise preserve existing factor/import/prohibited-receipt rollback behavior; secondary rollback/state reporting must not replace the already-caught primary.
- [ ] Defer the final return until cleanup has completed. Maintain a `primary: BaseException | None` accumulator across the existing body, error-status handling, and finally. Attempt inventory deletion and recovery-lock release separately even if the first fails. Each secondary error preserves the first via guarded diagnostic notes. If there was no primary, the first cleanup error becomes the failure, not a success receipt; if a valid import already completed, best-effort record pending status without replacing it. Reraise the exact primary with its traceback. Retain the existing `_closed`/single-release semantics; do not redesign retries or `abort` behavior beyond any shared narrow cleanup helper needed to keep its existing final-cleanup guarantee.
- [ ] Confirm cancellation remains cancellation with no wrapping, rollback is not re-entered for classified failure, and the new path does not clear retained helper state. Never acquire another ownership lock to inspect the marker while retained; use the holder or expect fail-fast `ownership_busy`.

Acceptance matrix for new suite (exact node names; parameterize rows where indicated):

| Node | Required observations / meaningful baseline failure |
| --- | --- |
| `test_fresh_restore_fences_before_publish_and_returns_after_closure` | Durable fence before publication; real committed+terminal projection; scope cleanup before retirement; correct receipt/SQL/key material. Baseline lacks fence/closure. |
| `test_fresh_completed_import_survives_projection_failure` (`cancel=False/True`) | Journal absent before injected error; exact error or cancellation; target proof/imported keys intact; no data rollback; pending state; inventory cleanup and recovery lock released; no receipt. Baseline has no projection injection and no pending branch. |
| `test_fresh_pending_cleanup_preserves_primary` (`secondary=state/inventory/recovery_release`, malformed notes on primary) | Classified primary remains identical; both final cleanup actions attempted; no rollback; recovered lock can be reacquired when release itself was not injected to fail. For release failure use delegate-release-then-raise, avoiding an intentional fixture lock leak. Baseline replaces primary or skips release. |
| `test_fresh_valid_receipt_state_failure_is_not_rollback` | Real completed import, activated-state recorder fails; same primary, pending attempt, no rollback, safe final cleanup. Baseline calls rollback. |
| `test_fresh_projection_quarantine_retains_exact_original` | Real projection original/native captured on creator; inject distinct native-close failure plus projection primary with malformed notes; exact primary, original and factory retained, admission busy, factory calls fail fast, no local scope disposal, target/sidecars unchanged since first failed native close, recovery lock released. Never wait behind retained lock. |
| `test_fresh_scope_cleanup_preserves_first_error` (`phase=factory_close/engine_dispose/constructor`) | Distinct failures; first exact error wins; engine disposal attempted where appropriate; completed publication stays pending, not rolled back; constructor error occurs before fence/publication and disposes only the created engine. |
| `test_fresh_replay_fence_failure_preserves_owned_state` | Real signed crashed journal; snapshot owned DB/secrets/journal; fence throws exact error, destructive callback never runs, snapshots unchanged. Baseline deletes. |
| `test_fresh_replay_preserves_marker_and_foreign_state` | Existing authenticated replay remains authoritative; forged/identity-mismatched state not deleted, marker retained; valid replay then second no-op replay retain marker. No secret authentication weakening. |

For the quarantine test, reuse the **pattern**, not altered accepted test source, from `test_restore_note_failure_cannot_drop_original`: capture original/terminal before failing close, assert synchronous quarantine admission before any async factory checks, restore injected methods in finally, close that exact original on its creator-owned path, dispose on executor, then release only the fixture's saved context and shut down its executor. Do not reset quarantine flags or erase accepted retained records. All worker event waits and async entered waits are at most 10 seconds with release in finally. Test cleanup is physical fixture cleanup, not production unquarantine.

## Task 3: Crash/replay and production composition gates

- [ ] Inject the real boundary into `_crash_during_restore_journal_phase` and restarted switchers in `test_fresh_mac_restore.py`; all nine phase cases fail before projection, so their existing hand-written schema does not require a fake. Assert durable marker immediately after child termination and unchanged marker bytes after public rollback/stager cleanup. Assert opening the marker for positive admission fails. Keep authenticated cleanup and secret absence assertions.
- [ ] Preserve the existing child bounds: `join(timeout=10)` then finally kill/join 5 if alive; assert nonzero/non-None exit. Do not use the unrelated indefinite stager-wait helper for this selection. Add a publisher-hook fence observation in the single-process pre-confirm-publication test. Exercise failure without deadlocking on recursive flock.
- [ ] Extend `tests/unit/test_cli.py::test_production_recovery_cli_runtime_injects_process_file_lock`: it already patches the Mac Keychain provider to `FakeSecrets`, `RecoveryBootstrap` to a capturing fake, and state root to `tmp_path`. Assert captured concrete switcher has `SqlCipherFreshMacRestoreBoundary`; construction makes no secret/presence call or SQL open.
- [ ] Add `tests/integration/identity/test_production_container_wiring.py::test_production_container_wires_fresh_restore_boundary`: reuse its migrated temporary engine and `_build_production_container` with synthetic `installed_test_production_openai_runtime_identity`, inspect only startup reconciler's concrete switcher/boundary and configured path. Do not call start/provider actions/reachy/presence. Finally release `core_process_lease` and close the test's shared factory; verify adapter construction did not close or capture it. No full action-memory runtime test is needed.
- [ ] Keep dependency-direction contract unchanged. Source-review every new fixture/call graph before runtime selection; no test count substitutes for this audit.

## Exact finite commands for the designated runtime owner

These are future commands, not executed in planning. Run from the existing worktree only after explicit runtime handoff. No new timeout plugin is assumed. Use the following shell function for each command; it creates a child process group, bounds wall time to 180 seconds, and kills that owned group on timeout/interruption. Preserve raw output/exit status and stop after a timeout; do not launch a competing gate.

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

RED before production edits, then same GREEN (first test initially uses baseline constructor as described):

```sh
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_restore_fences_before_publish_and_returns_after_closure --tb=short
```

After added failure tests have been source-audited, run the complete new file and the exact existing safe selections separately:

```sh
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py --tb=short
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_production_adapters_restore_fresh_mac_and_reopen_db_audit_records tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_keychain_restore_switcher_reopens_after_process_crash_at_journal_phase tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_restore_rollback_cleans_database_published_before_confirm_journal tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_keychain_restore_switcher_recovers_crash_after_staging_unlink_before_journal_delete --tb=short
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_restore_accepts_pin_code_and_starts_no_listener_early tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_restore_accepts_restored_passkey_branch tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_activate_rolls_back_temp_restore_on_atomic_import_failure tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_activate_prohibited_provider_tls_receipt_rolls_back_and_records_state tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_activate_rollback_failure_preserves_factor_error_and_records_incomplete tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_recovery_lock_spans_empty_check_stage_and_activation tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_staged_restore_abort_rolls_back_and_releases_recovery_lock tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_stage_reconciles_incomplete_restore_before_empty_check --tb=short
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_rollback_rejects_forged_open_journal_without_deleting_foreign_state tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_rollback_incomplete_restore_rejects_signed_journal_tampering_without_deleting tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_rollback_incomplete_restore_rejects_secret_substitution_before_db_unlink tests/integration/data_lifecycle/test_fresh_mac_restore.py::test_rollback_incomplete_restore_replay_is_noop_after_owned_cleanup --tb=short
bounded .venv/bin/python -m pytest -q tests/unit/test_cli.py::test_production_recovery_cli_runtime_injects_process_file_lock tests/integration/identity/test_production_container_wiring.py::test_production_container_wires_fresh_restore_boundary tests/contract/test_dependency_direction.py --tb=short
bounded .venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_success_returns_only_after_sql_closure tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_restore_note_failure_cannot_drop_original tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_cli_fences_projects_and_finishes_local_scope --tb=short
```

The existing nodes above were inspected as source: synthetic fixtures/injected presence, tmp directories, deterministic keys, actual bounded crash child, no external calls. The new suite/composition node must receive a final source audit after authoring. Do not widen to whole fresh-Mac/CLI/container modules, which contain unrelated native/probe/process paths.

Statics (no formatting of unrelated paths):

```sh
fresh_paths=(apps/core/src/tuntun_core/services/data_lifecycle/recovery.py apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py apps/core/src/tuntun_core/cli/commands/recovery.py apps/core/src/tuntun_core/bootstrap/container.py tests/integration/data_lifecycle/test_fresh_mac_restore.py tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py tests/unit/test_cli.py tests/integration/identity/test_production_container_wiring.py)
bounded .venv/bin/python -m ruff check --no-cache "${fresh_paths[@]}"
bounded .venv/bin/python -m ruff format --check --no-cache "${fresh_paths[@]}"
bounded env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/data_lifecycle/recovery.py apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py apps/core/src/tuntun_core/cli/commands/recovery.py apps/core/src/tuntun_core/bootstrap/container.py
```

- [ ] Hand back all-terminal custody with exact eight-path delta, recorded RED/GREEN/raw gates, hashes, unresolved findings, and independent spec/quality review request. ROOT owns final rerun/acceptance. No commit, merge, or whole-continuity completion claim.

## Scope/design check

No major new product/authority decision is required: this is negative closure using a verified recovery key, not permission to commission or mint ownership. Neutral injection and async local composition reconcile stale example code with accepted layering/runtime contracts and are minor adaptations. The substantive full startup decision table and locked positive-ready verification remain an explicit next slice. If implementing this producer appears to require modifying accepted closure/quarantine policy, unrelated native lifetime boundaries, or adding authority, stop and report evidence rather than broadening this plan.

ROOT source correction after behavioral RED: both `run` and `replay` securely prepare
the configured database parent with existing `ensure_private_directory` before
acquiring the installation lock. `OwnershipStore.locked` requires an existing trusted
database parent, whereas the old publication body creates it later. This matters
for fresh empty targets/direct concrete-switcher fixtures. Validate inputs first;
retain owner/path checks; prepare only this configured parent; no SQL may open
before the fence. This minor integration correction was approved at dispatch-time
checkpoint, not a relaxation of negative admission or native ownership.
