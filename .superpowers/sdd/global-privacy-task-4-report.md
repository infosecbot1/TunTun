# Global Privacy Task 4 Implementation Report

Status: **DONE_WITH_CONCERNS**

Date: 2026-09-21

## Scope and ownership

Implemented only the five authorized Task 4 paths plus this report:

- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`
- `tests/unit/privacy/test_post_response_worker_supervisor.py`
- `tests/e2e/test_privacy_interrupt.py`
- `tests/integration/privacy/test_post_response_audit_replay.py`
- `tests/integration/faults/state_boundary_support.py`
- `.superpowers/sdd/global-privacy-task-4-report.md`

There were no Git/index/HEAD writes, commits, staging, installs, dependency changes,
network calls, listeners, browsers, SSH/VPN, hardware/provider calls, recordings,
installed-database access, credentials, or OS-process discovery/list/kill calls.

## Result

The worker now:

- requires `reconciliation_boundary=` and validates identity with `authority`;
- runs original-caller producer preflight before the completed-claim cache and at
  global entry before any effect work;
- captures one exact job observation after `pending_components`, converts ordinary
  observation acquisition/shape failure to `None`, and does not catch
  `BaseException` at that capture seam;
- issues one immutable job scope with the actual event-loop deadline and passes the
  same required `scope=` to transport and budget while leaving components/audit
  scope-free;
- starts factories independently and collects them against one absolute deadline;
- requires the same scope immediately before each transport/budget marker while
  allowing component/audit markers to progress independently;
- retains existing cancellation, `_owned_tasks`, Reachy adoption, heartbeat,
  lease/fence, retry, and completion ownership;
- stores `_GlobalPrivacyAttempt(receipt, observation)` under
  `(source, epoch, generation, raw_word)`, prunes changed observations through
  orphan adoption, and issues a fresh scope for each retry without caching
  transport/budget success;
- validates exact global observation shape, CLOSED state, authority identity,
  registered attempt/receipt identity, exact scope target/observation, and current
  scope before synchronously consuming/counting the attempt;
- has no await between the final current-scope check, attempt pop, count, and return,
  so concurrent duplicate invocations credit only one result.

All four owned worker fixture builders now supply an explicit worker-only boundary.
Transport/budget doubles require `scope` with no permissive default. Audit helpers
remain scope-free. These doubles validate their selected scope and explicitly make
no production database-coverage claim.

## Required genuine behavioral RED

Added tests first:

- `test_worker_global_stale_native_reopen_reclose_denies_final_credit`
- `test_worker_global_concurrent_duplicate_invocations_credit_only_once`

Command:

```text
.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py -k 'global and (stale or concurrent)'
```

Collected RED result before worker source edits:

```text
2 failed, 57 deselected, 1 warning in 0.36s
```

The stale-native test failed because the worker returned normally instead of
raising `privacy_global_sweep_partial:scope`. The concurrent test failed because
both invocations returned receipts (`2 == 1`) and both were credited. These were
behavioral assertion failures, not signature/import/collection failures.

## GREEN chronology and first-green caveat

The first focused run after source and fixture plumbing produced:

```text
1 passed, 1 failed, 57 deselected, 1 warning in 0.39s
```

Both intended new behavioral assertions had passed, but an existing trailing
cache assertion and mismatch subcase had accidentally been placed inside the new
concurrent test when the tests were inserted. The failure was
`assert len(worker._global_attempts) == 1` after the one valid concurrent attempt
had correctly consumed the cache. The test layout was repaired without weakening
the new behavior.

The next exact focused run was the first fully green selector:

```text
2 passed, 57 deselected, 1 warning in 0.52s
```

Intermediate full-unit runs exposed fixture migration expectations and progressed
from 19 failures, to 3, to 1, then green. The final remaining old assertion expected
transport/budget markers after the shared deadline had expired; it was corrected
to the selected behavior: scoped markers remain pending while the independent
audit marker persists.

## Added coverage

The unit suite additionally covers:

- original producing caller while OPEN, including completed-cache shortcut and
  global wrapper entry;
- snapshot exception without recapture, OPEN observation, and unhealthy tracker,
  with every factory started and audit/component markers independent;
- current observation with an old durable job generation and original job/effect
  identity;
- malformed raw observation and foreign authority rejection before attempt work;
- `ManualClock.monotonic() == 100` versus the actual event-loop deadline;
- a timed-out retained child keeping its old scope while a retry gets a fresh scope
  and the same effect idempotency key;
- exact cached observation identity and four-part cache key;
- final stale-native denial, concurrent single credit, fresh retry scopes, and no
  transport/budget success cache;
- the documented historical marker limitation: a committed transport marker stays
  committed when native state transitions during the awaited marker transaction,
  while the next scoped marker is denied.

## Final fresh verification

Combined command:

```text
.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py
.venv/bin/pytest -q tests/integration/faults/test_state_boundary_failures.py -k privacy_ack
.venv/bin/ruff check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/faults/state_boundary_support.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/faults/state_boundary_support.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
```

Results:

```text
86 passed, 1 warning in 10.08s
2 passed, 42 deselected, 1 warning in 4.72s
All checks passed!
5 files already formatted
Success: no issues found in 1 source file
```

Both pytest commands emitted only the inherited LangGraph/LangChain pending
deprecation warning from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`.
Mypy emitted the existing informational note about unused `LocalAuthentication`,
`Quartz`, and `Security` configuration sections.

## Baseline and hashes

The expanded 432-entry baseline check reported exactly four mismatches:

```text
apps/core/src/tuntun_core/services/sessions/manager.py
apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
docs/superpowers/plans/2026-09-21-global-privacy-reconciliation.md
tests/integration/privacy/test_post_response_audit_replay.py
```

The audit replay test is an owned Task 4 change. The other three are concurrent,
authorized work outside Task 4 ownership and were not edited here. The other four
owned paths are not entries in this baseline manifest; their supplied before-state
snapshots were used for ownership comparison.

Final owned-file hashes:

```text
399f2b636382add9b1115a81d547f91ba928846d01b80d749573414a1725ced7  apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
8feb771cbd33c50725def1de5af1a2fa8084cb3409119ab9e6e983c9bef0dd32  tests/unit/privacy/test_post_response_worker_supervisor.py
52d5b1dfc5fdf4c28316bab2bac5903a795b34691d5841117107a569756311a4  tests/e2e/test_privacy_interrupt.py
26eb7249825fe84794fcc4754cad99efe1b0aeccf9166e1d842f652292da69d6  tests/integration/privacy/test_post_response_audit_replay.py
723802f885b72ca5d0b7cfdd314e10cc5ad10dab10c591eebc3141c1c7a5a7ba  tests/integration/faults/state_boundary_support.py
```

## Self-review and unresolved concerns

- Static source review confirmed exactly four scoped worker calls: job/global
  transport and job/global budget. Audit/component calls remain scope-free.
- Production `container.py` is intentionally not migrated here; it is the sole
  remaining constructor caller and belongs to Task 5. Production-backed fault and
  connected scenarios therefore remain Task 5/Task 6 acceptance work.
- Task 4 used only explicit worker doubles for Task 2/3 contracts and did not edit
  transport/accounting files or the frozen Task 1 boundary.
- The full production fault gate was not claimed; only the specified worker-only
  `privacy_ack` scenarios were run.
- The historical unexplained search cancellation timing risk remains open under
  root ownership. This report makes no full-global or Phase 1 acceptance claim.
- Final combined verification session handle `58391` completed successfully.
  There are no live terminal/session handles or retained test tasks.

## Review-v1 fixes

Status: **DONE_WITH_CONCERNS**

The authorized review correction addressed both Important findings without a
production-worker behavior or API change:

- the stale-global, concurrent-global, and retained-child tests now release their
  gates/events and join their exact reconciliation/owned handles in `finally`;
- the three matching e2e/audit-replay/state-boundary scope doubles now use one
  strict `tests/fixtures/privacy_worker_boundary.py` implementation;
- the specialized unit double retains its producer, health, and issued-scope
  controls;
- the old-job witness now derives the original durable job and activation receipt
  identities from an explicit old process epoch, uses a distinct current process
  epoch, and asserts that the issued scope observes the new epoch while the
  original durable/effect identities remain unchanged.

### Causal failure-path cleanup RED and GREEN

The bounded probe
`.superpowers/sdd/global_privacy_worker_cleanup_probe.py` invokes the actual
stale-native test, injects `InjectedFailure` after its global start gate is reached,
captures exact tasks through `asyncio.create_task`, and always releases/joins every
captured handle in the probe's own `finally`.

The first probe invocation failed at import time with `ModuleNotFoundError: tests`.
That was corrected and is not counted as behavioral RED.

Pre-fix command:

```text
.venv/bin/python .superpowers/sdd/global_privacy_worker_cleanup_probe.py
```

Genuine behavioral RED:

```text
AssertionError: test_returned_with_live_tasks:['Task-2',
'privacy-effect:audit', 'privacy-effect:budget',
'privacy-effect:component:admin_cache', 'privacy-effect:component:ephemeral',
'privacy-effect:component:graph', 'privacy-effect:component:identity_buffers',
'privacy-effect:component:llm', 'privacy-effect:component:outputs',
'privacy-effect:component:reachy', 'privacy-effect:component:stt',
'privacy-effect:component:tts', 'privacy-effect:transport']
```

The probe itself then released the gate and joined all captured tasks despite the
assertion. After adding test-owned `finally` cleanup, the unchanged command exited
0 with no output. The same probe also exited 0 in final combined verification.

### Focused and refactor evidence

Focused cleanup/global/old-job selector:

```text
.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py -k 'global_stale or global_concurrent or timed_out_child or loop_deadline'
```

The first focused run after the epoch-witness edit was `3 passed, 1 failed` because
the strengthened assertion referenced an unimported test helper. This was a test
`NameError`, not a behavioral failure. After importing the existing helper, the
focused result was:

```text
4 passed, 66 deselected, 1 warning in 0.32s
```

The behavior-preserving shared-boundary refactor's first run was:

```text
16 passed, 1 warning in 5.00s
2 passed, 42 deselected, 1 warning in 4.07s
```

The first full combined run had all tests and Ruff checks green but stopped at
`ruff format --check` for one single-line assertion formatting difference. After
that mechanical correction, the final unchanged verification command was:

```text
.venv/bin/python .superpowers/sdd/global_privacy_worker_cleanup_probe.py
.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py
.venv/bin/pytest -q tests/integration/faults/test_state_boundary_failures.py -k privacy_ack
.venv/bin/ruff check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/faults/state_boundary_support.py tests/fixtures/privacy_worker_boundary.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/faults/state_boundary_support.py tests/fixtures/privacy_worker_boundary.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
```

Final results:

```text
cleanup probe: exit 0, no output
86 passed, 1 warning in 8.87s
2 passed, 42 deselected, 1 warning in 3.50s
All checks passed!
6 files already formatted
Success: no issues found in 1 source file
```

The pytest warning remains the inherited LangGraph/LangChain pending-deprecation
warning. Mypy emitted only the existing unused `LocalAuthentication`, `Quartz`, and
`Security` configuration-section note.

### Review-fix hashes and baseline

Final six owned Python file hashes:

```text
399f2b636382add9b1115a81d547f91ba928846d01b80d749573414a1725ced7  apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
316f2988f8c730e15d93cdc794086b69b192b469cd74e6f98dccedb4d089b75e  tests/unit/privacy/test_post_response_worker_supervisor.py
1aae2c6c63f1b707744e8d974599a164cba45fb552d3b7f191a1606e2f694e94  tests/e2e/test_privacy_interrupt.py
18b297e2c8705728aef1969e087609374a45a128a95f1561098429cb494837c2  tests/integration/privacy/test_post_response_audit_replay.py
abcbba826aa227a90518c00feaab16450987fad9b8b10e6b346b4ba817b5cd40  tests/integration/faults/state_boundary_support.py
3e9fb9268502a690c29ec1cce976b04c618c4984e549b2d549fff40e8b743a10  tests/fixtures/privacy_worker_boundary.py
```

The optional cleanup probe hash is:

```text
357cc6e0f85892ad473f82bcd947910a0c9f3665996f6f81b1c618ac6b4dcc45  .superpowers/sdd/global_privacy_worker_cleanup_probe.py
```

The fresh 432-entry baseline check reported seven mismatches: the owned audit
replay test; concurrent authorized Task 5 changes in `bootstrap/container.py`,
the two production wiring tests, and the plan; and the previously reported
session manager/coordinator changes. No file outside the review-fix authorization
was edited here.

### Review-fix self-review and handle status

- Both global gate tests enter `try/finally` before task creation can escape;
  cleanup unconditionally releases the gate and joins explicit owner handles plus
  the worker's exact owned-task registry.
- The retained-child test initializes its saved handle before the protected block,
  releases the child in `finally`, and explicitly gathers it and any exact
  remaining worker-owned handles. It no longer treats `sleep(0)` as a join.
- The shared fixture requires its exact scope type/owner, an unexpired loop deadline,
  exact CLOSED observation, current process epoch, and complete current observation.
  Its module documentation denies production/database-coverage claims.
- Transport/budget scope keywords remain required and audit remains scope-free.
- Production worker hash is unchanged from the accepted Task 4 implementation.
- All command invocations completed. No terminal/session handles, reconciliation
  tasks, worker-owned descendants, or gate owners remain live.
- Task 5/6 production and connected acceptance plus the historical search timing
  hold remain outside this fix; no full-global or Phase 1 acceptance is claimed.

Root review-v2 documentation correction: the shared worker-only fixture checks
expiry, not finite-number shape. Its tests receive finite worker deadlines; exact
non-finite rejection belongs to the production boundary tests. No Python changed.
