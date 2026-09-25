# Global Privacy Task 5 — Production Composition Report

Date: 2026-09-21

Status: `DONE_WITH_CONCERNS`

## Scope and constraints

Modified only the four authorized implementation/test paths plus this report. No
Git writes, commits, staging, installs, dependency changes, network access,
listeners, browsers, SSH/VPN, Reachy hardware, provider calls, recording,
installed databases, Keychain access, credentials, commissioning, process
discovery, or external probe execution occurred. Every edit used `apply_patch`.

The pre-existing copies under `.superpowers/sdd/global-privacy-before/` were read
only and preserved.

## Implementation

- Removed the obsolete `privacy_transport_reconciler` and
  `privacy_budget_reconciler` inputs from `ProductionContainer.build`, the
  production privacy helper, and all three named fixture/probe callers.
- Moved production privacy runtime construction below the exact
  `TurnCoordinator` and `SessionManager` construction.
- The disabled helper still returns `None` before boundary construction.
- Native-enabled composition now creates exactly one
  `PrivacyReconciliationBoundary` from the retained `CoreContainer`,
  `SessionManager`, `TurnCoordinator`, and existing `ExpiredBudgetReconciler`.
- The worker receives a concrete `PrivacyTransportReconciliationAdapter`, a
  concrete `PrivacyBudgetReconciliationAdapter`, and that same required boundary.
  No new Guard, tracker, UoW factory, authority, or expiry reconciler is created.
- Components and audit remain explicit injected boundaries; missing production
  fields are now exactly `privacy_component_ports,privacy_audit_appender`.
- Decoupled the identity audit fixture from obsolete scoped reconciliation
  methods and corrected the global audit receipt to retain the real recovery
  receipt ID.
- Removed variadic transport/budget branches from the provider fixture and probe;
  both now exercise the real scoped production adapters.
- Added production evidence for the exact identity graph, disabled proof denial,
  foreign reconciler rejection, and a real worker global zero-row call that
  observes both reservation snapshot and final-absence SQL statements.

## TDD evidence

### RED

Command:

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k privacy
```

Result: exit 1; `6 failed, 3 passed, 34 deselected, 1 warning in 3.79s`.
The new graph test and five existing native-enabled tests failed at
`ProductionContainer._build_privacy_post_response_runtime` because the old
composition did not pass the worker's required `reconciliation_boundary`. This
was the intended missing production composition failure, not live setup.

### First GREEN for the new concrete graph

Command:

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py::test_production_container_builds_one_native_privacy_reconciliation_graph
```

Result: exit 0; `1 passed, 1 warning in 0.75s`.

### Honest first-green retained-policy tests

The disabled-policy and exact missing-field/signature assertions were added after
the concrete composition. Their first focused run passed immediately because the
already accepted authority/boundary implementations enforce disabled native
denial and the Task 5 source migration already removed the old inputs.

Command:

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k 'privacy_enabled_fails_closed_without_required_adapters or native_privacy_disabled_cannot_issue_proof'
```

Result: exit 0; `2 passed, 42 deselected, 1 warning in 0.94s`.

### Required focused GREEN

Command:

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k privacy
```

Result: exit 0; `10 passed, 34 deselected, 1 warning in 3.71s`.

## Final verification

Command:

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/faults/test_scenario_gate.py
```

Result: exit 0; `116 passed, 2 warnings in 87.85s (0:01:27)`.
The exact tool session handle was `70365`; it completed with exit 0 and is no
longer live.

Command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py packages/testing/src/tuntun_testing/privacy_supervisor_probe.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py
```

Result: exit 0; `All checks passed!`.

Command:

```text
.venv/bin/mypy apps/core/src/tuntun_core/bootstrap/container.py packages/testing/src/tuntun_testing/privacy_supervisor_probe.py
```

Result: exit 0; `Success: no issues found in 2 source files`.
Mypy also emitted the informational note that the `LocalAuthentication` module
configuration section is unused.

Command:

```text
git diff --check -- apps/core/src/tuntun_core/bootstrap/container.py packages/testing/src/tuntun_testing/privacy_supervisor_probe.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py
```

Result: exit 0 with no output.

Source migration search:

```text
rg -n 'privacy_transport_reconciler|privacy_budget_reconciler' apps tests packages scripts
```

There are no live callers or definitions. The only two matches are negative
signature assertions in the identity integration test at its then-current lines
640–641.

## Warnings

- Pytest runs emitted a LangGraph pending-deprecation warning for the future
  `allowed_objects` default; its baseline provenance was not independently
  verified in this task.
- The complete covering run additionally emitted a pytest assertion rewrite
  warning because `tests.fixtures.provider_routes` was already imported; its
  baseline provenance was not independently verified in this task.
- No task-created runtime/resource warning or stray output was observed.

## File hashes

Frozen Task 5 versions (SHA-256):

```text
978eeb348d8dbbadd97e8d23a5810483cc2be3bdcb5e0df083bb41aac378a5c5  apps/core/src/tuntun_core/bootstrap/container.py
d6314aab3ab124f3404761a751dee788749cacd4cdde0c6c04dc2988fae82cbd  packages/testing/src/tuntun_testing/privacy_supervisor_probe.py
4ca98e1dde80514d10f044cd731f0b5de71e57890b10e0036d4b19251d5a74da  tests/integration/identity/test_production_container_wiring.py
70e73d83242ec19c33474140d64bc1c093a63aab2eee643a4bdbd1556634b71d  tests/integration/providers/test_gateway_runtime_wiring.py
```

Preserved pre-task copies (SHA-256):

```text
a41f66841aeeaf7797e0b4f1d7df3ccd0f797a2cb6b12eda6c4d013239ff253c  .superpowers/sdd/global-privacy-before/apps/core/src/tuntun_core/bootstrap/container.py
9b6020cee26533af58b1e4f09aea8d95466b0071843edc4f74eb1c890c12e147  .superpowers/sdd/global-privacy-before/packages/testing/src/tuntun_testing/privacy_supervisor_probe.py
9ff5b2a22c4173a71e64d2e911c486ea769b401e7ac4e05795ccb38cf1381dde  .superpowers/sdd/global-privacy-before/tests/integration/identity/test_production_container_wiring.py
f273bafdfeca7f71688507dec30d7728b126ab7866afe3aec81e44c2168f978a  .superpowers/sdd/global-privacy-before/tests/integration/providers/test_gateway_runtime_wiring.py
```

## Self-review

- Re-read the Task 5 brief and preflight against the final diff.
- Confirmed the disabled early return precedes boundary construction.
- Confirmed one retained expiry reconciler is passed into the boundary and budget
  adapter and that the worker receives the same boundary.
- Confirmed the concrete zero-row test reaches real SQL through the shared factory
  and validates both required reservation SELECT phases.
- Confirmed the audit fixture uses the registered global receipt identity.
- Confirmed no obsolete fixture transport/budget branches or production override
  callers/definitions remain.
- Confirmed no unrelated edits were intentionally introduced; the owned files
  contain substantial pre-existing/root-coordinated work that was preserved.

## Concerns and acceptance boundary

- Task 3 and Task 4 interfaces are present and this implementation passes against
  them. Their initial reviews completed with bounded, API-compatible fixes still
  running in the owning tasks; Task 5 must not be accepted until the resulting
  re-reviews pass.
- The separately tracked historical search cancellation timing risk remains open.
- This report does not claim full Phase 1, home, historical-search, or connected
  global privacy acceptance; those remain root-owned qualification decisions.

## Terminal/live handle status

No command or test session remains live. The only yielded handle, `70365`, was
polled directly to completion. No external system, probe program, listener, or
hardware handle was opened.

## Format-only correction evidence

Root's fresh format gate identified one multiline comprehension in the added
zero-row SQL assertion. It was changed only to Ruff's single-line comprehension
format; no source, behavior, or API changed.

Commands and results after that correction:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py packages/testing/src/tuntun_testing/privacy_supervisor_probe.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py
```

Exit 0: `All checks passed!`.

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/container.py packages/testing/src/tuntun_testing/privacy_supervisor_probe.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py
```

Exit 0: `4 files already formatted`.

```text
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k privacy
```

Exit 0: `10 passed, 34 deselected, 1 warning in 3.54s`. The warning was the
LangGraph pending-deprecation warning described above; its baseline provenance
remains unverified.

Refrozen owned implementation/test hashes after the correction:

```text
978eeb348d8dbbadd97e8d23a5810483cc2be3bdcb5e0df083bb41aac378a5c5  apps/core/src/tuntun_core/bootstrap/container.py
d6314aab3ab124f3404761a751dee788749cacd4cdde0c6c04dc2988fae82cbd  packages/testing/src/tuntun_testing/privacy_supervisor_probe.py
4ca98e1dde80514d10f044cd731f0b5de71e57890b10e0036d4b19251d5a74da  tests/integration/identity/test_production_container_wiring.py
70e73d83242ec19c33474140d64bc1c093a63aab2eee643a4bdbd1556634b71d  tests/integration/providers/test_gateway_runtime_wiring.py
```

No tool session was yielded by these correction checks; no live handle remains.
