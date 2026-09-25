# Global Privacy Task 1 Implementation Report

Status: **DONE_WITH_CONCERNS**

Date: 2026-09-21

## Scope and ownership

Implemented only the authorized Task 1 files:

- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py`
- `tests/unit/privacy/test_reconciliation_boundary.py`
- `tests/integration/privacy/global_reconciliation_support.py`
- this report

No existing source or test file was edited. There were no Git writes, commits,
staging, installs, network calls, live-system calls, lifecycle/listener starts,
process leases, or factory disposal by `NativeCase`. The frozen
`operation_lifetime.py` and its prerequisite tests were read and executed only.

## Result

The new composition-owned boundary:

- constructs only through `from_production_core(...)` with exact concrete type
  checks and the selected Core/manager/coordinator/reconciler identity graph;
- retains the original tracker, authority, Guard, and UoW factory and detects
  graph drift after construction;
- issues immutable, slotted, self-sealed `PrivacyEffectScope` objects on the
  tracker's loop without consulting tracker health;
- permits `None` only for an unusable job scope and permits well-shaped OPEN job
  observations at issuance, while consumption requires the exact current CLOSED
  native observation;
- validates exact observation field types and decoded native word shape;
- rejects bool/non-finite/already-expired deadlines and rechecks a scope that
  expires after issuance before an empty-registry drain can return;
- delegates caller self-join denial to the original tracker;
- performs the specified drain sequence and wraps the resulting exact operation
  proof in an opaque, self-sealed `ClosedGlobalQuiescenceProof`;
- revalidates scope, operation proof, original Guard/UoW/reconciler provenance,
  and graph identity on-loop;
- exposes `require_native_current()` as the SQL-thread-safe native-only check;
  it performs no tracker, loop, Guard, UoW, or reconciler access.

The new `NativeCase` constructs the exact specified native Core graph with the
existing `PrerequisitesFake` and caller-provided validated provider defaults. It
does not start lifecycle/listener work or acquire a process lease. `aclose()`
cancels and joins the exact manager/coordinator-owned tasks it can create; the
caller remains responsible for factory disposal.

## RED and GREEN chronology

### Frozen prerequisite baseline

Command:

```text
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py
```

Result before implementation: `93 passed, 1 warning in 0.62s`.

The warning was the inherited
`LangChainPendingDeprecationWarning` from
`.venv/.../langgraph/checkpoint/base/__init__.py:17`.

### Initial production-absence observation (not a behavioral RED)

After adding the test/support files first, command:

```text
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py
```

Result: collection stopped with one error:

```text
ModuleNotFoundError: No module named
'tuntun_core.services.privacy.reconciliation_boundary'
```

This was the authentic first production-module absence, but it was a collection
error. It is recorded separately and is **not** represented as a collected
behavioral RED. Test/support imports were subsequently made lazy so the test
module collects independently of the new production module.

### Provisional first GREEN

After the first minimal production implementation, the focused command returned:

```text
7 passed, 2 warnings in 2.36s
```

One warning was the inherited LangGraph/LangChain warning. The second was a newly
introduced `PytestAssertRewriteWarning` because the support module imported
`tests.fixtures.provider_routes` before pytest plugin registration. Moving the
mandated `PrerequisitesFake` import inside `make_native_case()` removed that
warning. The corrected focused run returned `7 passed, 1 warning in 1.92s`, with
only the inherited warning.

This provisional GREEN followed the collection-time absence above, not a
behavioral failing assertion, so it is not overstated as a full behavioral
RED/GREEN cycle.

### Genuine collected behavioral RED

Root identified a downstream Task 5 interface dependency: the boundary must
retain exact `_guard` and `_uow_factory` identities, validate graph drift against
them, and validate `core.operations is` the original tracker. A regression was
added before production was changed.

Command:

```text
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py::test_boundary_retains_exact_accounting_owners_and_rejects_graph_drift
```

RED result: `1 failed, 1 warning in 4.69s`, at the intended assertion:

```text
AttributeError: 'PrivacyReconciliationBoundary' object has no attribute '_guard'
```

The test collected normally and failed on the missing retained production owner.

Production was then changed to retain the original Guard/UoW identities, validate
all later graph checks against them, validate `core.operations is _tracker`, and
construct budget proofs from those retained owners.

Correction GREEN command:

```text
.venv/bin/pytest -q \
  tests/unit/privacy/test_reconciliation_boundary.py::test_boundary_retains_exact_accounting_owners_and_rejects_graph_drift \
  tests/unit/privacy/test_reconciliation_boundary.py::test_budget_proof_waits_for_suspended_body_and_retained_child
```

Result: `2 passed, 1 warning in 1.05s`.

### Substantive first-green controls

- None and valid OPEN job scopes are both issued while the tracker is deliberately
  unhealthy; consumption of both fails.
- The retained-owner test waits for the first real tracker waiter, finishes the
  suspended body, then waits for a distinct replacement tracker waiter before
  asserting the budget proof is still pending. This proves the production waiter
  actually rechecked and re-entered its wait because of the retained child.
- The proof returns only after that retained child terminates.
- Exact foreign Core, manager, coordinator, reconciler, Guard, UoW, authority,
  unbound tracker, foreign boundary, copied scope, foreign reconciler proof use,
  and copied proof are denied.
- Post-issuance tracker/Guard/UoW graph drift is denied.
- Exact target types, malformed decoded observations, bool generation/raw shape,
  bool/non-finite deadlines, already-expired issuance, and expiry after issuance
  against an empty registry are denied.
- Reopen/reclose makes the old scope and proof stale even though native state is
  closed again.
- On-loop proof use rejects a wrong thread and an explicit wrong loop. The same
  proof's native-only check succeeds from a SQL-style worker thread, proving the
  intended thread/loop separation.

## Static-analysis correction

An intermediate Ruff run reported lint clean but format check would reformat all
three owned files. Formatting was corrected through `apply_patch`.

An intermediate strict-mypy run then reported one error:

```text
Argument "tracker" to "PrivacyReconciliationBoundary" has incompatible type
"PrivacyOperationTracker | None"; expected "PrivacyOperationTracker"
```

The factory now rejects a non-exact tracker before reading its authority, giving
mypy the required narrowing. The next strict run succeeded.

## Final fresh verification

The frozen three code/test files were verified with:

```text
set -e
set -o pipefail
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py
.venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/global_reconciliation_support.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/global_reconciliation_support.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
shasum -a 256 -c .superpowers/sdd/global-privacy-baseline.sha256 | awk '{ checked += 1; if ($NF != "OK") print } END { print checked " baseline hashes OK" }'
shasum -a 256 apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/global_reconciliation_support.py
```

Results:

```text
8 passed, 1 warning in 1.66s
93 passed, 1 warning in 0.48s
All checks passed!
3 files already formatted
Success: no issues found in 1 source file
432 baseline hashes OK
```

Mypy also emitted the informational existing configuration note:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
```

Both pytest commands emitted only the inherited LangGraph/LangChain pending
deprecation warning described above. No pytest assertion-rewrite, fixture,
unclosed-task, or resource warning remained.

## Final hashes

```text
b218af529a56a1f0efc52a7fa48d5fadc505b0c5c259e40b6cf865d4ae3c8b98  apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
4c7a1c011a486f631040cd5a3ae1f30b7b78cd483c290fe457346c4730ffcfb9  tests/unit/privacy/test_reconciliation_boundary.py
e4bd1193c63017d93d95b869f226c60856c8e979538e6396c823243f7c7becb4  tests/integration/privacy/global_reconciliation_support.py
```

All 432 entries in `.superpowers/sdd/global-privacy-baseline.sha256` matched.

## Self-review and concerns

- The initial absent-module result was collection-time, not behavioral. The later
  retained-owner/graph-drift regression is the genuine collected behavioral RED.
- This boundary proves only the exact composed producer graph in the selected
  design. It does not claim arbitrary standalone producer, process, SQL-writer,
  commissioning-traffic, or independently authenticated household provenance.
- `NativeCase` intentionally does not dispose the caller-owned factory.
- The existing LangGraph/LangChain warning and mypy configuration note are not
  introduced by these files.
- The older unexplained natural search cancellation timing failure remains open
  under root ownership. This task did not edit its files, rerun it, solve it, or
  claim overall connected/Phase 1 acceptance.
- Downstream transport/accounting/worker/composition/connected tasks remain
  separate ownership and are not implemented or accepted here.

## Handle and process disposition

Every pytest, Ruff, mypy, hash, and inspection command handle started by this task
reached terminal status. Every test-created waiter/future is completed or cancelled
and gathered in `finally`; every secondary `NativeCase` calls `aclose()`; each
temporary foreign event loop is closed; pytest fixtures dispose their caller-owned
UoW factories after `NativeCase` has joined its owned work.

An explicit OS process-list check was attempted, but this sandbox returned
`sysmon request failed with error: sysmond service not found` and
`pgrep: Cannot get process list`. Therefore no unidentified live handle is hidden
as a successful process-list claim: all handles available to the task tooling are
terminal, and OS-wide process enumeration was unavailable.
