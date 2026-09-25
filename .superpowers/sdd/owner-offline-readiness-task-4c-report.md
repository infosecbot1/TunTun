# Owner offline readiness Task 4C HTTP tests

Status: DONE; test-only file frozen for review. No production edits or commits.

## Scope

Read the Task 4 brief first and reused the existing `test_owner_reachy_access_http.py` authentication composition: migrated private synthetic SQLCipher database, synthetic P256 passkey, production owner authentication service, production read-port builder, and httpx ASGI transport. No socket/listener or real account is used. Native privacy words are private synthetic process-local fixtures. The exact `LocalAsrRecognizer` inspection method is stubbed only while the actual lifecycle establishes a pre-request ready observation; no Vosk/model/audio runs.

Changed only:

- `tests/integration/test_owner_offline_http.py` (new)
- this report

Tasks 1/2/3/5 stayed frozen; Task 4A/4B production and storage tests belong to other owners and were not edited.

## Coverage and sequencing

Eleven cases cover:

- Valid real passkey login and nonce-chained, signed DPoP GETs for known-open, known-closed, and unknown privacy; exact response field set, initialization/state/availability relationship, canonical nine-entry prompt registry, stable ASR observation time, advancing response observation time, and unchanged probe count.
- Anonymous GET rejection before reader capture; persistent owner-generation revocation rejects later authenticated GET without another reader capture.
- Source rebind, monotonic expiry, and stop during the final awaited owner check reject the captured response with exactly the existing sanitized 503 envelope.
- Native privacy close-and-reopen changes the raw word while restoring the same open bit; a separate process-epoch change preserves the word. Both invalidate publication at the same terminal boundary.
- Owner generation revoked before the real terminal SQL authorization rejects with 401 and never calls the finalizer.
- Cancelling an HTTP task held inside terminal owner authorization propagates `CancelledError`, rather than emitting an unavailable/partial response; finalizer remains uncalled. Event waiting and request drainage are bounded and cleanup releases the held event.
- GET tripwires reject model activation, exact inspection/recognition, decoder initialization/decode, loader/extractor calls, both importlib and builtin Vosk imports, lifecycle start/coordinator creation, fixed prompt playback, urllib download, socket connect/connect_ex/bind/listen. The authenticated GET still succeeds with zero effect calls, the same source token/coordinator task, no probe future, and one total pre-request inspection.

The production reader itself is never substituted. Its exact returned envelope is wrapped only to count capture/finalizer calls. The production session-authority method is wrapped, not replaced by an allow-all implementation: it still executes its real SQL check. Hooks activate only after the real reader returns its captured envelope. Source/privacy changes occur after that final real check's await but before it returns to the route, proving the route's synchronous finalizer closes that gap. The revocation case changes the synthetic authority row before this real check so denial is independently exercised.

Reader rollback-only/no-DML and exhaustive projection rows remain the separate storage suite's responsibility. HTTP authentication legitimately persists proof/session bookkeeping, so this HTTP suite does not incorrectly assert that the entire authenticated request performs no DML.

## Initial failures and test corrections

Dependencies landed while this test-only file was being prepared. First run:

```text
.venv/bin/pytest tests/integration/test_owner_offline_http.py -q --tb=short
6 failed, 5 passed, 1 warning in 15.61s
```

These were **test setup/expectation failures, not production behavior RED**. The native privacy fixture begins closed; the intended known-open case needed explicit synthetic owner reopening. The terminal-denial tests already returned 503, but initially expected a generic `{status: unavailable}` body rather than the existing `{detail: {code: owner_read_unavailable}}` envelope. Corrected only the owned fixture/assertions. No production TDD claim is made for this run; Task 4A/4B have their own production RED evidence.

The next run passed all 11 cases. Self-review then added builtin-import/connect_ex tripwires and bounded final cancellation drainage. Final verification below covers that frozen version.

## Final verification

Worktree-root commands:

```text
.venv/bin/pytest tests/integration/test_owner_offline_http.py -q --tb=short
11 passed, 1 warning in 6.40s

.venv/bin/ruff check tests/integration/test_owner_offline_http.py
All checks passed!

.venv/bin/ruff format --check tests/integration/test_owner_offline_http.py
1 file already formatted
```

All exited 0. The sole warning is inherited `LangChainPendingDeprecationWarning` at `langgraph/checkpoint/base/__init__.py:17` regarding the future `allowed_objects` default. No new warning. No other suite was rerun by this HTTP subtask.

No Git, installs/dependency changes, network/listeners/browser, real secrets/Keychain/database/models, recording, commissioning, provider/robot/VPN actions occurred. All database/key operations were the existing private test fixtures. No live/home/full-Phase-1 qualification is implied.

## Frozen SHA-256

```text
7a06a8631b3c48a1fb6fc41abafd9116fc5498df5d10c5e09fea1e63d1778daf  tests/integration/test_owner_offline_http.py
```

No known remaining HTTP-test correctness concern; independent review and combined verification remain root responsibilities.
