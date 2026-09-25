# Local console post-auth revalidation — Task 1 report

Status: DONE

## Scope and implementation

- Changed only `apps/core/src/tuntun_core/services/auth/local_presence.py` and
  `tests/unit/auth/test_local_console_post_auth.py`; this report is the only
  additional file written. Existing unrelated dirty work was preserved.
- Added private frozen/slotted `_LocalConsoleSnapshot` with complete identity,
  session, GUI, sharing, and SSH state. `observe()` now samples before auth,
  authenticates once only for an initially interactive/non-remote console,
  samples once after successful auth, confirms only exact snapshot equality,
  returns final flags on drift, and propagates post-auth sampling errors.
- Public observation, constructor inputs, native loaders, and exports are
  unchanged. No test-only production method, provider, storage, cache,
  credential, native dependency, or external effect was added.

## Exact verification commands and results

Working directory for every command below:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

1. `.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py --tb=short`
   - RED before production edit: `43 failed, 33 passed, 1 warning in 0.49s`,
     exit `1`. Failures were the expected missing second sample, stale
     confirmation/drift, and swallowed post-sample error regressions.
   - GREEN after production edit/formatting: `76 passed, 1 warning in 0.30s`,
     exit `0`.
2. `.venv/bin/python -m pytest -q tests/security/test_local_presence.py -k macos_local --tb=short`
   - `11 passed, 11 deselected, 1 warning in 0.30s`, exit `0`.
   - Selected cases use injected loaders and `_install_default_macos_adapter_stubs`;
     no native inspection or actual authentication was invoked.
3. `.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local_presence.py tests/unit/auth/test_local_console_post_auth.py`
   - `All checks passed!`, exit `0`.
4. `.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local_presence.py tests/unit/auth/test_local_console_post_auth.py`
   - `2 files already formatted`, exit `0`.
5. `env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/auth/local_presence.py`
   - `Success: no issues found in 1 source file`, exit `0`.
6. `git diff --check -- apps/core/src/tuntun_core/services/auth/local_presence.py tests/unit/auth/test_local_console_post_auth.py`
   - No output, exit `0`.

All pytest commands emitted the inherited third-party
`LangChainPendingDeprecationWarning` from `langgraph`; no warning was suppressed.

## Final hashes

SHA-256 after all edits:

- `apps/core/src/tuntun_core/services/auth/local_presence.py`
  `577854360cb4ff2378c078921e4cdb8ce447fd2499a4a61a480e981efb1502a1`
- `tests/unit/auth/test_local_console_post_auth.py`
  `8ce0af399e05122bea135b2f29c118b48261b8ace272d49ad0f08b338318c6e8`

## Self-review and handback

The focused tests cover stable double sampling, per-call authentication,
identity/session/flag/environment drift, initial denial, authentication
PermissionError/RuntimeError, malformed post-auth values, loader errors, and
callback ordering. Snapshot equality includes identities and all observed flags.
No public API or native adapter seam changed. No Git commands that write state,
commit, cleanup, install, download, network, listener, browser, Keychain,
credential, VPN, Reachy, or native-capture actions were performed.

All runtime-terminal ownership is explicitly handed back to ROOT for final
self-review and integration decision. No commit was created.

## Evidence addendum (captured terminals)

The completed command tool responses did not retain or emit a terminal/session
ID (`session_id` was absent because each command completed in one tool call), so
no terminal ID is claimed here.

Representative exact RED output from the captured command
`.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py --tb=short`
was:

```
FAILED tests/unit/auth/test_local_console_post_auth.py::test_stable_console_is_sampled_twice_and_authenticates_once
E   AssertionError: assert ['platform', ...', 'gui', ...] == ['platform', ...', 'gui', ...]
E     Right contains 7 more items, first extra item: 'platform'
FAILED tests/unit/auth/test_local_console_post_auth.py::test_post_auth_drift_denies_and_returns_final_observation[current-user]
E   Differing attributes: ['interactive', 'os_user_confirmed']
FAILED tests/unit/auth/test_local_console_post_auth.py::test_post_auth_loader_unavailable_propagates_without_old_success[platform]
E   Failed: DID NOT RAISE <class 'RuntimeError'>
=========================== short test summary info ============================
FAILED ... (43 failed, 33 passed, 1 warning in 0.49s)
EXIT_STATUS=1
```

Exact captured final GREEN summaries were:

```
76 passed, 1 warning in 0.30s
EXIT_STATUS=0
11 passed, 11 deselected, 1 warning in 0.30s
EXIT_STATUS=0
All checks passed!
EXIT_STATUS=0
2 files already formatted
EXIT_STATUS=0
Success: no issues found in 1 source file
EXIT_STATUS=0
```
