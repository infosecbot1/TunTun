# Global Privacy Task 2 Report

Status: DONE

## Scope delivered

- Added `PrivacyTransportReconciliationAdapter` with required scoped job/global methods,
  validation before side effects, one absolute deadline, actual session cancellation,
  independent operation drain, retained-owner quiescence, and UUID5 effect receipts.
- Added synchronous closed-cleanup seams to `SessionManager` and `TurnCoordinator`.
  They bracket owner inspection with exact native-observation checks and use the base
  `asyncio.Future.done` descriptor for every retained task container.
- Added focused real-owner integration coverage for lexical operations, controlled search,
  PTT, old cancellation-resistant Reachy attempts, manager finalization/context leases,
  SAFETY_BLOCKED, reconciliation owners, misleading Task subclasses, scope/target/key/
  generation validation, terminal retained entries, and cancelled adapter waiters.
- Coordinator join and budget reconciliation defaults remain unchanged at 1 second and
  2 seconds respectively.

## TDD evidence

Initial invocation RED:

```text
.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py::test_job_receipt_uses_exact_scope_target_and_uuid5
1 failed, 1 warning in 0.74s
Failed: PrivacyTransportReconciliationAdapter is not implemented
```

Full pre-implementation RED (collection succeeded):

```text
.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py
15 failed, 1 warning in 3.97s
```

Failures were missing concrete adapter and owner seam invocation. The full RED also exposed
a lying-Task cleanup harness issue; the harness was corrected before production work by
waiting and reading through base `asyncio.Future` descriptors.

First focused GREEN:

```text
.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py
15 passed, 1 warning in 4.10s
```

Self-review behavior RED:

```text
.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py::test_malformed_job_generation_precedes_cancellation
1 failed, 1 warning in 0.65s
```

The expected exception occurred only after `cancel_started` became set. Exact job generation
and closed-state validation were moved before transport work. Selector GREEN:

```text
1 passed, 1 warning in 0.33s
```

Final focused GREEN:

```text
.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py
16 passed, 1 warning in 2.81s
```

Required covering regressions, rerun after all fixes:

```text
.venv/bin/pytest -q tests/integration/test_turn_cancellation.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py
100 passed, 1 warning in 0.42s
```

The pytest warning in each run is the existing LangGraph `allowed_objects` pending
deprecation warning from the installed environment; there were no task-owned warnings.

## Static verification

```text
.venv/bin/ruff check <four owned source/test files>
All checks passed!

.venv/bin/ruff format --check <four owned source/test files>
4 files already formatted

.venv/bin/mypy <three owned production files>
Success: no issues found in 3 source files
```

An exploratory mypy invocation including the integration test followed imported existing
search test modules and reported 62 errors. Two errors in the new test file were corrected;
the remaining reported locations were pre-existing imported search-test files. Task 2 only
requires Ruff on owned tests, and production mypy is clean.

## Frozen owned files

```text
3a0703f586e8486de7d0305f3cbb94a20e4252e9db372041e51a99e8a38adc1f  apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py
948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d  apps/core/src/tuntun_core/services/sessions/manager.py
977cae8403194e49e468a768d26f6350679a02a206b483216e89318be18bd04f  apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
ba45b4ff6d88faa0ed067fb71b6e16b7353515b9fab861c7f75bdc9606d9ae36  tests/integration/privacy/test_transport_reconciliation.py
```

## Self-review

- Exact target identity and derived keys are checked before reading active session state.
- Global target receipt UUID, canonical base key, generation, closed flag, and observation
  generation are checked before effects. Old durable job generation is intentionally not
  compared numerically with the current observation; only its exact positive shape is
  validated, preserving the design's old-job rule.
- No receipt is created until cancellation, operation drain, owner scan, and final scope
  validation all succeed. No success cache, owner discovery/cancellation, recovery path,
  native reopen behavior, public budget API, or schema change was added.
- Manager shielding is unchanged. A cancelled adapter waiter leaves its exact manager
  operation live, and focused coverage proves fresh reconciliation succeeds only after the
  underlying owner terminates.
- Manager/coordinator scans ignore terminal retained tasks and zero lease entries while
  denying every specified live container, active/non-IDLE state, and restart-required state.
- Every created test task is released and joined in `finally`; final focused and regression
  runs returned normally with no retained application handles reported.

## Unresolved concerns and handles

- The separately tracked historical unchanged search-cancellation timing risk remains open;
  this task makes no overall connected/Phase 1 acceptance claim.
- No OS process discovery was performed. No tool-provided terminal/process/session handle is
  live. No network, listener, browser, hardware, credential, installed database, Git/index,
  dependency, or live-system action was used.
