# Prepared expiry lifecycle — Task 2 report

Root added `tests/integration/storage/test_prepared_expiry_runtime.py` after the fixes:
the real production container starts over a temporary fully migrated SQLCipher database,
drains actual encrypted expired preparation/proposal keys before readiness, retains a
nonexpired pair unchanged, and holds its process lease. The focused run passed1 test
(0.85s, existing LangGraph warning); synthetic production adapters only.

Implemented in bootstrap/container.py and tests/unit/auth/test_prepared_expiry_lifecycle.py,
with one production failure regression in integration/identity/test_production_container_wiring.py.

- ProductionContainer.build constructs ExpiredPreparedMutationReconciler using the
  already installed authoritative SQLCipher factory and clock. Structural port cast
  reflects the registered prepared repository facade, not alternative authority.
- Identity supervisor requires the reconciler, drains before identity readiness,
  registers its periodic task under existing owned-worker readiness observation,
  checks immediate worker exit and closes unscheduled coroutines on creation failure.
- Stop cancels and awaits any in-flight startup before workers/storage. Startup
  cannot replace the task registry during an existing start or cleanup. Cleanup is
  separately owned and shielded against repeated caller cancellation. Ordinary
  cancellation/control-flow exceptions remain observable after cleanup completes.
- Production releases its process lease after identity startup cleanup fails, before
  any foundation/runtime has started or accepted traffic.

TDD evidence:

1. Six new lifecycle tests failed with unexpected `prepared_mutations` constructor
   argument before implementation, then passed (6 passed).
2. Three new tests demonstrated registry replacement during blocked start (timeout),
   stop returning with start still pending, and repeated cancellation leaving storage
   unclosed. Added owned-start tracking and shielded cleanup; all9 passed.
3. Production failure test initially failed because lease still held after expiry
   drain failure. Narrow failed-start release repair; final focused selection10 passed,
   27 deselected (0.36s).

Commands: `.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_lifecycle.py -q --tb=short`
and `.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_lifecycle.py tests/integration/identity/test_production_container_wiring.py -k 'expiry or task_creation_failure or second_start' -q --tb=short`.

All these runs have the existing upstream LangGraph pending-deprecation warning.
The broader production wiring run during concurrent Task1 implementation had24 passes
and3 failures because the repository method did not yet exist; it must be rerun after
Task1 completes. No claim of broad-suite success yet. Ruff found one import-spacing
issue, repaired without behavior change; formatting applied. Final checks pending.

No commits/staging, real services/databases/secrets, hardware, providers, Keychain,
network installs, or deployment. This is production container lifecycle composition,
not exposure through the still-incomplete installed service HTTP transport.

## Independent-review fixes — 2026-09-20

Resolved all three findings in the fix brief. Root approved a narrow additional
edit to `bootstrap/lifecycle.py` to cover foundation's internally owned failed-start
lease release as well as normal shutdown.

- `ProductionContainer.start` claims its single process-lifetime startup before
  its first await. Duplicate/concurrent calls fail outside owned cleanup, preserving
  the first invocation's lease, workers, and readiness. A failed/stopped container
  cannot be restarted using its already released lease/closed storage.
- Identity cleanup retains the initial or subsequently observed caller cancellation
  until its shielded owned cleanup finishes, including repeated cancellation and
  storage-close failure. Cancellation remains primary; the sole added failure note
  is `identity_cleanup_failed`, with no exception message or other private content.
- Identity keeps the expiry task handle and exposes the real staged
  `stop_prepared_mutations` operation. Production build supplies that bound method
  as `BudgetReconciliationSupervisor(before_lease_release=...)`. Both budget
  failed-start cleanup and normal shutdown await the gate before releasing the
  lease. A gate failure retains the lease. The default optional hook preserves
  standalone budget-supervisor behavior. Foundation safety work retains shared
  storage and identity revocation workers; existing reverse shutdown remains intact,
  with final identity stop closing the factory afterward.

Changed production/test files: `apps/core/src/tuntun_core/bootstrap/container.py`,
`apps/core/src/tuntun_core/bootstrap/lifecycle.py`,
`tests/unit/auth/test_prepared_expiry_lifecycle.py`, and
`tests/integration/identity/test_production_container_wiring.py`. Ruff normalized
five preexisting formatting sites in lifecycle.py without changing their behavior.

Fixture correction: the inherited `migrated_sqlcipher_engine` fixture was ordinary
SQLite with a partial identity migration set and disabled foreign-key enforcement.
It lacked `prepared_mutations`; running migration 0008 after its existing 0015 also
renamed FK targets incorrectly. The owned wiring file now uses its own temporary,
head-migrated real SQLCipher fixture with `bytes(range(32))` as a synthetic key.
One existing timer proposal test needed its synthetic exact reservation/provider
call evidence seeded before inserting its response receipt under enforced FKs.
No shared fixture or production schema was changed.

RED evidence (before production repairs):

1. `.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_lifecycle.py
   tests/integration/identity/test_production_container_wiring.py -k
   'cancellation_remains_primary or staged_expiry_stop or rejected_production_start
   or worker_stops_before_foundation' -q --tb=short`: four supervisor failures
   reproduced lost cancellation (three paths) and the missing staged stop. The
   initial integration attempt exposed the incomplete fixture described above.
2. After correcting the missing test schema, `.venv/bin/python -m pytest
   tests/integration/identity/test_production_container_wiring.py -k
   'rejected_production_start or worker_stops_before_foundation' -q --tb=short`:
   4 failed, 28 deselected. Both duplicate/concurrent starts lost the lease; both
   normal shutdown and failed foundation startup released it with expiry active.

GREEN / final verification:

- `.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_lifecycle.py
  tests/integration/identity/test_production_container_wiring.py
  tests/integration/budget/test_expiry_reconciliation.py -k
  'not cleanup_uses_task_fallback' -q --tb=short`:
  **77 passed, 4 deselected**, 19.49s. This includes all 13 supervisor tests
  (the original nine plus four new cases), all 34 production wiring tests
  (including failure, duplicate/concurrent ownership, actual expiry-before-release,
  and failed-gate lease-retention cases), and 30 adjacent budget tests.
- `.venv/bin/ruff check` and `.venv/bin/ruff format --check` with the four changed
  production/test paths above: passed; all four files formatted.
- `.venv/bin/mypy --strict --follow-imports=silent
  apps/core/src/tuntun_core/bootstrap/container.py
  apps/core/src/tuntun_core/bootstrap/lifecycle.py`: success, no issues in two files.
  Existing unused mypy override note for `LocalAuthentication` remains.
- `git diff --check`: passed.

Adjacent baseline failures, deliberately not repaired:

The unfiltered three-file run had 74 passed / 5 failed before the final synthetic
timer setup repair. Four failures are unchanged rejecting-task-factory budget tests:

- `test_failed_start_cleanup_uses_task_fallback_and_releases_process_lease`
- `test_cancelled_start_cleanup_uses_task_fallback_and_observes_startup_work`
- `test_stop_cleanup_uses_task_fallback_to_join_live_start_before_lease_release`
- `test_stop_cleanup_uses_task_fallback_to_join_live_worker_before_lease_release`

All four fail before the new lease gate, in existing startup restart recovery.
Verified against the untouched HEAD lifecycle source in an isolated subprocess,
without rewriting shared files:

```sh
git show HEAD:apps/core/src/tuntun_core/bootstrap/lifecycle.py | .venv/bin/python -c 'import importlib, sys, pytest; module = importlib.import_module("tuntun_core.bootstrap.lifecycle"); exec(compile(sys.stdin.read(), "<HEAD lifecycle baseline>", "exec"), module.__dict__); raise SystemExit(pytest.main(["tests/integration/budget/test_expiry_reconciliation.py", "-k", "cleanup_uses_task_fallback", "-q", "--tb=short"]))'
```

Result: the same four failures, 30 deselected, 10.53s. The failed-start case reports
`startup_turn_recovery_unhealthy` instead of the expected budget error; the two
blocked-start cases time out waiting for work that never starts; the live-worker
case reports startup recovery failure. These are documented baseline failures,
not a claim that the entire budget suite is green. Final combined run has the
existing LangGraph pending-deprecation warning and a pytest assertion-rewrite
warning for the already imported `tests.fixtures.provider_routes` module.

Self-review: no new storage authority or factory, no early shared-storage close,
no conditional missing-capability escape hatch, and no changes to retention or
owner transport scope. Only temporary SQLCipher and synthetic adapters/keys were
used; no commits/staging, hardware, network, providers, real databases/secrets,
Keychain, or dependency installation.

## V2 re-review — concurrent stop during startup expiry drain

The reviewer identified one remaining lease-ownership gap: the gate only joined
the periodic expiry task, which does not yet exist during the initial drain.
Concurrent production stop could therefore release the lease before the still
running drain was cancelled by final identity shutdown.

Added `test_production_stop_joins_inflight_expiry_drain_before_lease_release` using
the fully built production container, real budget supervisor, temporary SQLCipher
factory, and a synthetic expiry drain that holds an acquired UoW while blocked.
Its cancellation cleanup is separately blocked to prove the lease remains held
and storage stays open until reconciliation cleanup completes. At the first and
only release, it verifies `(startup.done(), drain.finished, storage.closed)` is
`(True, True, False)`; after production stop storage is closed and startup raises
`CancelledError`.

RED: `.venv/bin/python -m pytest
tests/integration/identity/test_production_container_wiring.py -k
'joins_inflight_expiry_drain' -q --tb=short` failed with
`core_process_lease_not_held` while drain cancellation cleanup was still blocked
(1 failed, 34 deselected, 0.75s).

Repair, confined to container.py and that test file:

- The expiry gate cancels and joins the identity supervisor's active startup owner
  before joining any periodic expiry task. This owner is cleared when identity
  start returns, before foundation startup; foundation failed-start cleanup
  therefore cannot wait on its own enclosing production start through the gate.
  Direct calls from identity's own startup task are rejected before spawning
  cleanup, consistent with the existing full-stop self-join guard.
- When the gate takes over an in-flight startup, failed-start cleanup leaves
  factory closure to final identity shutdown, preserving storage for foundation
  safety work.
- Production stop records ownership before its first await. Cancelled identity
  startup then leaves lease release to the foundation gate rather than releasing
  it independently; starts after a requested stop are also rejected.

GREEN: the same focused command passed (1 passed, 34 deselected, 0.53s).
Final covering command from the previous section, with only the same four proven
baseline task-factory cases excluded: **78 passed, 4 deselected**, 16.99s, with
the same two documented warnings. This includes all 13 supervisor tests, all
35 production wiring tests, and 30 budget tests. Ruff lint/format checks on the
four scoped files passed; strict mypy on container.py and lifecycle.py passed
(two source files, only the existing unused override note). No additional scope,
shared-fixture changes, commits, or staging.

## Adjacent Reachy retry expectation

Root approved a test-only expansion to
`tests/integration/reachy/test_production_composition.py` after its adjacent
selection found one expected-error mismatch. The container's intentional
process-lifetime guard now rejects a second start with
`production_container_already_started` before reaching the transport lifecycle.
Updated the container retry assertion accordingly and retained the original
`reachy_production_lifecycle_cleanup_pending` assertion by invoking the existing
non-null `production.reachy_transport_lifecycle.start()` directly. Existing checks
for both original failure causes, held lease/listener, one serve call, and final
successful cleanup remain. No production behavior changed. Ruff also normalized
two preexisting multiline `-> None` annotations in this test file.

Reproduced the mismatch with `.venv/bin/python -m pytest
tests/integration/reachy/test_production_composition.py -k
'failed_start_unproven_close_surfaces_both_causes' -q --tb=short`:
1 failed, 25 deselected (0.68s).

After the test correction, `.venv/bin/python -m pytest
tests/integration/reachy/test_production_composition.py
tests/integration/test_operational_runtime_composition.py -q --tb=short`:
**33 passed**, 5.18s, with the same two documented warnings. Ruff lint and format
checks on the changed Reachy test file, plus `git diff --check`, passed. No commits
or staging.
