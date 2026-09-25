# Spec Compliance

- ✅ Spec compliant for this frozen increment. `apps/core/src/tuntun_core/deploy/lifecycle.py:1906` keeps install delegation first and adds old-mode fencing, exact previous-current binding, required storage verification, continued cleanup, and current-status revalidation without changing the global historical-success/latest-status helpers at lines 2008 and 2017. Both public old-mode callers defer required verifier lookup into the gated operation (lines 1018 and 1061), so missing verification fails recovery without preventing cleanup.
- ✅ `apps/core/src/tuntun_core/deploy/lifecycle.py:1981` journals successful restore return before post-child verification; later failures retain historical success and cannot cause acknowledged child replay. The final gate at line 2002 invalidates dependent statuses and permits later revalidation. The explicitly documented child-success/pre-journal-crash window remains outside the guarantee; no receipt, retry, or authority policy was added.
- ✅ `apps/core/src/tuntun_core/deploy/lifecycle.py:1308` fences before standalone restore dispatch; the separate verifier at line 1312 checks the previous release's packaged database head, fence continuity, exact key shape, and parent no-op SQL closure using the original fence operation ID. No lock context spans either child boundary in this delta.
- ⚠️ Cannot verify installed readiness or whole-release/Phase 1 acceptance from this source-only review. Production launcher tests intentionally intercept execution (`tests/integration/deploy/test_installation_ownership_lifecycle.py:393`), and the accepted store/native/direct helper internals are compatibility inputs, not re-reviewed implementation. ROOT owns runtime and its independent final rerun. The task's raw recorded evidence supports 35 ownership selections plus seven core lifecycle selections, Ruff checks/format, and strict lifecycle mypy; I did not execute them.

# Strengths

- `apps/core/src/tuntun_core/deploy/lifecycle.py:1939` binds verification to the recorded previous release rather than relying on a historical link success. The storage gate at line 1947 repeats fence/link checks around verification and refuses to substitute matching storage for an unacknowledged required backup restore.
- `apps/core/src/tuntun_core/deploy/lifecycle.py:1919` suppresses unchanged status/error repetitions within an attempt while allowing meaningful True→False→True transitions. Safe inverse execution remains in the same loop, preserving cleanup after prerequisite failures.
- `tests/integration/deploy/test_installation_ownership_lifecycle.py:80` observes real fence/link/journal boundaries; line 151 covers recovery after transient gate failure without repeating acknowledged child/start/protocol effects; lines 225, 245, and 309 cover stale links, historical crash checkpoints, and post-effect drift. Line 358 exercises the missing-verifier regression through both public entrypoints.
- `tests/integration/deploy/test_installation_ownership_lifecycle.py:460` uses real temporary SQLCipher state and the accepted closure helper for historical/current schemas, checks preserved fence identity, unchanged old revision, absent old-schema ownership table, current-schema closure, and released publisher leases. Line 529 checks head/namespace/key/closure failures, cleanup, original error preservation, and no child replay.

# Issues

## Critical (Must Fix)

- None identified in the scoped delta.

## Important (Should Fix)

- None identified in the scoped delta.

## Minor (Nice to Have)

- `.superpowers/sdd/previous-release-restore-task-terminal.json:266` and line 157: successful pytest output still contains `LangChainPendingDeprecationWarning` about the future `allowed_objects` default. Line 217 records an unused `LocalAuthentication` mypy configuration note. These are acknowledged environment/configuration noise, not failures caused by this delta; track separately so future verification output is clean rather than silently filtering them here.

# Focused Source Checks

- Launcher-selection risk: followed unchanged `_run_tuntunctl` at `apps/core/src/tuntun_core/deploy/lifecycle.py:1426` to `_run_task1_trusted_installed_command` at line 3069. It selects `_current_release_path(layout)` for the trusted registry; the new verifier does not use the candidate launcher.
- Path/cleanup risk: the supplied hunk cuts `_upgrade_recovery_steps` mid-function, so I read its remainder at `apps/core/src/tuntun_core/deploy/lifecycle.py:1078`, existing recovery cleanup callbacks at line 1121, record path validation at line 3211, `_validate_record_path` at line 3274, and `_current_release_path` at line 2807. The new gates use existing owner/path validation, and the delta adds no removal primitive or alteration to recorded candidate/staging cleanup.
- Review used the task beforeimage diff, brief, implementer report, and raw terminal record. No test, interpreter, linter, import, network/native operation, source/test edit, or Git write was performed. Only this report was created.

# Assessment

**Task quality: Approved.** The implementation matches the narrow fence/head/closure/revalidation contract and preserves the documented acknowledged-success replay boundary. No blocking spec or quality defect was found; recorded warning/configuration noise and installed-runtime verification remain explicitly outside this approval.
