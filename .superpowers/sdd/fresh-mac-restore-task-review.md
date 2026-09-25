### Spec Compliance

- ❌ Issues found: the final-cleanup guarantee is incomplete in `StagedRestore.abort`: inventory deletion can prevent the distinct recovery lease from being released (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1546`). This is an Important gap against the binding requirement to always attempt both cleanup operations; it does not require changing installation ownership or retry policy.
- ✅ The required neutral port and mandatory injection are present (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:248`, `:970`). Both actual compositions supply the concrete boundary (`apps/core/src/tuntun_core/cli/commands/recovery.py:153`; `apps/core/src/tuntun_core/bootstrap/container.py:2848`). No optional unfenced fallback or service-to-adapter import is introduced.
- ✅ The adapter validates arguments, prepares the configured parent, owns its local engine/factory, marks publication completion after the service callback returns, and delegates closure/retirement to the accepted helper (`apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py:35`, `:51`, `:59`, `:76`). Public replay fences journal pathname presence before authenticated rollback under the same lock (`:84`); internal publication rollback avoids recursively entering that public boundary (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1106`).
- ✅ Activation preserves classified/completed imports and exact primary exceptions, independently attempts its inventory/recovery cleanup, and refuses to return a success receipt after cleanup failure (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1464`, `:1489`, `:1504`, `:1525`). The supplied eight-path delta does not modify the forbidden accepted components or add startup readiness/signing authority.
- ⚠️ Cannot verify from this source review: historical RED-before-production-edit ordering, claimed runtime results, statics, beforeimage/hash provenance, or terminal runtime custody (`.superpowers/sdd/fresh-mac-restore-task-report.md:30`, `:38`, `:52`, `:56`). ROOT owns the raw-evidence verification and finite acceptance runs; I ran no tests, linters, Python, or native/runtime operations.
- ⚠️ Cannot verify from the diff alone: internals of unchanged fixture helpers and the complete accepted quarantine/classification implementation. This review verifies the new integration and test assertions, not those earlier tasks. The focused accepted-helper contract check below establishes the relevant cleanup ordering without reopening their implementation scope (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:160`).

### Strengths

- The production adapter is small and stateless, passes the service's target path on each call, and exposes no signer/shared-factory parameter (`apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py:24`). Factory-constructor failure disposes the created engine; scope cleanup tries both close and dispose and guards secondary diagnostic failures (`:43`, `:59`).
- Real success coverage exercises both unavailable and eligible source ownership, actual migrated SQL/archive/recovery/factor paths, proof/key preservation, permanent denial, and scope cleanup before holder retirement (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:79`, `:121`, `:225`). These assertions would detect the missing fence and missing SQL closure, rather than merely accepting a fake receipt.
- Error tests distinguish projection failure, actual caller cancellation, valid-receipt state failure, constructor/scope errors, and final caller cleanup errors; malformed exception notes cannot replace the primary (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:264`, `:325`, `:376`, `:404`, `:636`).
- The quarantine test observes the exact original/native/creator thread, checks fail-fast admission and unchanged files, and only performs physical fixture cleanup using the saved original/executor/context (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:465`). It does not erase accepted quarantine records or turn retained installation admission into ordinary cleanup.
- Replay failure and foreign-state tests preserve authenticated ownership as the deletion authority, while the crash cases verify permanent marker retention across replay (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:568`, `:595`; `tests/integration/data_lifecycle/test_fresh_mac_restore.py:1795`). Composition tests forbid restore-engine creation during construction and verify the startup adapter does not capture/close the shared factory (`tests/unit/test_cli.py:922`; `tests/integration/identity/test_production_container_wiring.py:1528`).

### Issues

#### Critical (Must Fix)

- None found in the reviewed task delta.

#### Important (Should Fix)

- **I1 — Abort can retain the recovery lock after inventory cleanup fails.** `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1546`: `abort()` runs `_delete_staging_inventory_for_temp()` and only then `_release_recovery_lock()` in the same `finally`. The deletion helper propagates unlink errors other than `FileNotFoundError`, and also calls parent fsync (`:2528`). Consequently a permission/I/O failure skips release and leaves `_closed` false and the lease held while the staged object remains referenced; a later restore can fail as already running. The destructor is not a deterministic final-release guarantee. This is pre-existing code left behind by the cleanup changes, but the task explicitly binds both final cleanup attempts and permits a narrow shared helper for abort. Make abort attempt both operations independently, preserve the applicable first error, and retain its existing single-release semantics. Add a focused abort regression with an inventory error raised **before** successful deletion, asserting the same error escapes, release was attempted, and the temporary recovery lock can be reacquired. Keep retained installation admission/factory state untouched.

#### Minor (Nice to Have)

- **M1 — Reported test output is not pristine.** `.superpowers/sdd/fresh-mac-restore-task-report.md:50` reports `LangChainPendingDeprecationWarning` in every pytest selection. This is inherited warning noise, not evidence of a restore regression. ROOT should retain its provenance and track/remediate it in the owning dependency/test configuration without broadening this task or concealing unexpected warnings.

### Focused Source Checks

- Read the entire supplied exact beforeimage review diff once, in contiguous chunks (`.superpowers/sdd/fresh-mac-restore-task-review.diff:1`). No Git commands were run.
- **Cut-off hunk:** the recovery diff ends `abort()` at `finally`, so I inspected `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1536` through `:1559` to judge final cleanup and single-release semantics. The concrete risk was skipped release after inventory failure; the focused deletion-helper check at `:2528` through `:2537` confirms that real filesystem errors can propagate.
- **Changed constructor contract risk:** searched `KeychainRestoreSwitcher(` call sites in `apps` and `tests`; every located construction is accounted for by the supplied delta, including the two production roots (`apps/core/src/tuntun_core/cli/commands/recovery.py:153`; `apps/core/src/tuntun_core/bootstrap/container.py:2848`).
- **SQL-before-fence risk:** inspected the unchanged engine creator (`apps/core/src/tuntun_core/adapters/sqlcipher/engine.py:14`); it supplies a lazy SQLCipher connection creator with `NullPool`, so the new pre-fence engine construction itself does not open SQL.
- **Local-resource retirement/quarantine contract risk:** inspected the unchanged `run_fenced_restore` body (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:129`). Its protected block encompasses installation-lock acquisition; its finalization calls `finish_scope` only outside terminal quarantine and before releasing installation ownership (`:215`, `:229`, `:234`). The new adapter's use is consistent with that contract.

### Assessment

**Task quality:** Needs fixes.

**Reasoning:** The boundary, real producer coverage, and activation error precedence are strong and closely follow the pinned design. I1 leaves an explicitly required final-release guarantee incomplete; address it with a narrow abort cleanup change and focused regression before acceptance. No other Critical or Important issue was found in this frozen source delta.
