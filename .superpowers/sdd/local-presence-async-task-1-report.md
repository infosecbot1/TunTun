# Local presence async task 1 report

Runtime ownership was held exclusively for this task and is now handed back to ROOT. No process, terminal, worker, native handle, browser, listener, database, Keychain, credential, clock, device, VPN, Git write, install, or network operation remains held by this worker.

## TDD and test results

- RED: `.venv/bin/python -m pytest -q tests/unit/auth/test_local_presence_async.py --tb=short` — exit 1; 16 failures and 1 compatibility test passed. The expected first failure was missing `AsyncMacOSLocalConsoleInspector`.
- GREEN focused: same command — exit 0; 17 passed, 1 inherited LangChain pending-deprecation warning.
- Prior acceptance: `.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py tests/security/test_local_presence.py -k 'local_console_post_auth or macos_local' --tb=short` — exit 0; 87 passed, 11 deselected, 1 inherited warning.

## Static checks

- Ruff check on all four scoped source/test paths — exit 0.
- Ruff format check on all four scoped paths — exit 0.
- Strict mypy command from brief — exit 0; no issues in 2 source files.
- `git diff --check` on all four scoped paths — exit 0.

## Implementation and review

Added the per-observation cancellation token, event-loop-confined async adapter, shielded worker lifecycle, busy-slot retention until actual worker terminal acknowledgement, native invalidation, timeout handling, and late-reply suppression. Backup receipt delivery remains on the event loop and ordinary unconfirmed observations still reach the existing denial/audit guard. Caller cancellation uses `cancel()`; timeout and invalidation failures use `deny()`. Capability/start failures close the state in cleanup and the inspector returns an unconfirmed observation. None of those ordinary failures is marked caller cancellation, so the existing denial audit remains intact. Two-argument evaluator injection remains compatible.

Native behavior is established only against the supplied fake LocalAuthentication boundary. A blocked native call remains busy until it exits. First-owner and PIN/code/Mac-auth owner-recovery policies remain separate required work.

## Final SHA256

```
7d86adc1d54967c06bf32fbffd405c0d63bbff59c587dee02dd690929de6d1c6  apps/core/src/tuntun_core/services/auth/local_presence.py
0f9540ce5415ec7f9723b7a3568768832d65e545fcc20c7374e8c5e20c20aa1b  apps/core/src/tuntun_core/bootstrap/action_memory.py
315b50d038bf555b67651df1973c57f2ff398c20150571d4f7d945a05baf8a72  tests/security/test_local_presence.py
e1809fdd1cda921245be5fa10d590b22170ae88edb5c3eb57d21ee03d2e9c59b  tests/unit/auth/test_local_presence_async.py
```

## Self-review

Only the requested four implementation/test paths were touched for this task, plus this report. No exports were added. No authority is issued from a native callback; cancellation produces zero attempted receipt calls in the focused tests. The fake native boundary now records invalidate calls. Existing dirty worktree changes outside this task were preserved.
