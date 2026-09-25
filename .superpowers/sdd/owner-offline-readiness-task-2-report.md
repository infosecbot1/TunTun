# Owner offline readiness Task 2 report

Date: 2026-09-21. Status: DONE v2; source and tests are frozen for independent
re-review. No commits.

## Scope and implementation

Changed only:

- `apps/core/src/tuntun_core/offline/readiness.py` (new);
- `tests/unit/offline/test_readiness.py` (prepared RED contract plus the
  stop-under-invalid-clock regression required at production GO); and
- this report.

No container/source-bundle files or accepted Task 1 files were changed. No Git
commands, installs, dependency changes, network, listeners, browser, database,
Keychain, provider, robot, VPN, audio, installed model or native Vosk execution
occurred.

`OfflineAsrStatusLifecycle` owns one coordinator task and at most one retained
default-executor future. `bind()` rotates binding/observation authority and only
signals the existing coordinator. Only the exact `LocalAsrRecognizer` is
inspected; unsupported objects are never called. The coordinator publishes
checking before each real probe, awaits the cleanup-complete boolean result,
suppresses results from replaced generations, and waits the fixed 240-second
refresh interval after success, failure, false result or unsupported binding.

Snapshots are frozen, slotted and identity-based. Their repr/public fields expose
only state and the source observation time; exact source, generation and
observation provenance remain private. Revalidation requires the exact current
object plus all stored provenance and public values. Ready, unavailable and
unverified observations become stale at 300 monotonic seconds, retaining the
original `asr_observed_at`; the resulting current stale token is revalidatable.

Start binds mutation to the exact loop/thread. Stop rotates immediately to a
stopped observation without sampling the clock, signals the coordinator and
drains the retained worker despite repeated caller cancellation before propagating
that cancellation. This also prevents an invalid clock during stop from skipping
the owned native future. Snapshot and revalidation never schedule work.

## RED evidence

Before production creation, and again after adding the stop/invalid-clock test:

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py -q --tb=short
```

Both runs stopped at the expected collection RED because
`tuntun_core.offline.readiness` did not exist: one import error, one inherited
`LangChainPendingDeprecationWarning`, exit 2. No test body or worker ran.

## GREEN and final verification

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short
36 passed, 1 warning in 0.64s

.venv/bin/ruff check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/offline/readiness.py
Success: no issues found in 1 source file
```

All commands exited 0. Pytest's only warning is the inherited LangChain pending
deprecation from `langgraph/checkpoint/base/__init__.py:17`. Mypy also emitted the
existing unused-configuration note for `LocalAuthentication`, `Quartz` and
`Security`.

## Ownership and transition coverage

The 15 lifecycle test functions use real executor threads coordinated with bounded
asyncio/threading events, never sleeps for worker completion. They cover:

- initial/current negative tokens, unsupported objects and exact-recognizer false;
- install-before-start, synchronous late bind and duplicate/terminal lifecycle;
- checking to ready/unavailable, fixed success/failure refresh, and no concurrent
  probes;
- rebind during a blocked probe, old-result suppression and sequential new work;
- 300-second expiry, stale timestamp preservation and exact token rejection for
  foreign, copied, tampered, replaced and expired observations;
- immediate stopped publication, stopped negative revalidation, repeated
  cancellation drain, and invalid-clock stop drain;
- owner loop/thread rejection; and
- malformed, naive, nonfinite, negative and backwards clock failures.

Every worker wait has a one-second bound and releases its thread event in
`finally`. Tests assert inspection runs without a running asyncio loop, on a
non-event-loop thread, and with maximum active probes equal to one.

## Frozen SHA-256

```text
a4161561329711d9a83e5e2c1d9751750b0343b414c40b25388470ddb6b21e76  apps/core/src/tuntun_core/offline/readiness.py
1c58e09e0f8df2ee0dec6885c704ee8533babe25622a82d831d59d1d0c390536  tests/unit/offline/test_readiness.py
```

Accepted Task 1 hashes remain unchanged:

```text
ed30c2e36b05e8fa94b99f8dc77859cefe1c0d8126570b1b52fe340d8fd8e4b4  apps/core/src/tuntun_core/offline/local_asr.py
fd1d2b33f14918bc1782c418f5b36c0b44507cbe67c79a121d8a4b68aa372875  tests/unit/offline/test_local_asr_defensive.py
4a5e7a43da6d2d88edfb967b35ee9c7df95fc55304629c9aac945ad0b2daea1d  tests/unit/offline/test_local_asr_readiness.py
```

Limits: no hard native timeout is promised, the lifecycle does not terminate
external/native references, and no installed runtime/device behavior was tested.
Task 2 does not compose the lifecycle into the container or expose a public GET
contract.

## Independent-review v2 closure

The first independent review found one Important completion-boundary race in
`_drain_owned_task`: when caller cancellation and owned-task completion became
visible together, the `task.done()` branch discarded the caught cancellation.
The new deterministic regression registers caller cancellation as an owned-task
completion callback, so the owned task is already done when the drain receives
`CancelledError`.

RED, before the production correction:

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py::test_drain_propagates_caller_cancellation_at_owned_completion_boundary -q --tb=short
1 failed, 1 warning in 0.35s
Failed: DID NOT RAISE <class 'asyncio.exceptions.CancelledError'>
```

The minimal correction records the caught caller cancellation before inspecting
owned completion, then retrieves the owned result and propagates the retained
cancellation after drainage. Focused GREEN:

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py::test_drain_propagates_caller_cancellation_at_owned_completion_boundary -q --tb=short
1 passed, 1 warning in 0.19s
```

Final v2 verification:

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short
37 passed, 1 warning in 0.43s

.venv/bin/ruff check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/offline/readiness.py
Success: no issues found in 1 source file
```

All commands exited 0. Pytest retained only the inherited LangChain pending
deprecation warning. Mypy retained only the existing unused-configuration note.

The v2 reviewer approved the source with no Critical or Important findings and
requested one Minor test-bounds correction. The completion-boundary regression
now awaits the drain through `asyncio.wait_for(..., timeout=WAIT_SECONDS)`; the
accepted lifecycle source hash is unchanged. Follow-up evidence:

```text
.venv/bin/pytest tests/unit/offline/test_readiness.py::test_drain_propagates_caller_cancellation_at_owned_completion_boundary -q --tb=short
1 passed, 1 warning in 0.41s

.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short
37 passed, 1 warning in 0.76s

.venv/bin/ruff check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/offline/readiness.py tests/unit/offline/test_readiness.py
2 files already formatted
```
