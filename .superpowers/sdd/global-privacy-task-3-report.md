# Global Privacy Task 3 Implementation Report

Status: **DONE_WITH_CONCERNS**

Date: 2026-09-21

## Scope and result

Implemented only the five Task 3 code/test paths plus this report. The existing
source-before snapshots under `.superpowers/sdd/global-privacy-before/` were not
changed. No Git/index/HEAD writes, installs, dependencies, network, listeners,
browser, process discovery, live systems, hardware, credentials, or installed
database access occurred.

The implementation adds:

- immutable `BudgetAllOpenCompletion` and proof-bound
  `ExpiredBudgetReconciler.reconcile_all_open(...)`;
- one shared `_reconcile_rows_locked(...)` accounting dispatch for expiry,
  restart, and global all-open reconciliation;
- checked snapshot, bounded UUID-keyset pages, and unfiltered final-absence SQL
  transactions through the existing BEGIN IMMEDIATE UoW and Guard;
- exact canonical selected identities and bounded canonical
  `BudgetTurnBindingV1` validation before any page mutation;
- clarification-compliant handling: canonical selected reservation/attempt keys
  drive rollback-then-existing-freeze for mapping/request corruption, while an
  unrepresentable selected id/attempt is rejected without a normalized surrogate;
- deadline, batch bound, proof identity, native-in-transaction, progress, page,
  selected-count, post-commit, and whole-database completion checks;
- the optional exact concrete boundary/reconciler pair on the legacy adapter,
  while retaining the positional constructor and turn-only claim helper;
- scoped job/global entrypoints using the same all-open method, exact pre-drain
  target/key/generation validation, proof/completion identity checks, and stable
  `uuid5(target_id, idempotency_key)` downstream identity.

The adapter stores the exact boundary only as `_reconciliation_boundary`, matching
the downstream production-composition identity contract.

## RED/GREEN chronology

### Collected SQL/API RED

Command:

```text
.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py
```

Initial result: `1 failed, 2 warnings in 0.51s`. The test collected and reached a
real migrated SQLCipher/Guard/native proof case, then failed at the intended
missing production API:

```text
AttributeError: 'ExpiredBudgetReconciler' object has no attribute 'reconcile_all_open'
```

The warnings were the inherited LangGraph/LangChain pending deprecation warning
and a pytest plugin-order assert-rewrite warning. Explicit plugin ordering removed
the latter. After the first minimal implementation the same command returned
`1 passed, 2 warnings in 1.24s`; this was the first narrow GREEN.

### Collected adapter RED

Command:

```text
.venv/bin/pytest -q tests/unit/budget/test_privacy_reconciliation.py::test_scoped_entrypoint_requires_concrete_global_configuration
```

Result: `1 failed, 1 warning in 0.38s`, at the intended missing method:

```text
AttributeError: 'PrivacyBudgetReconciliationAdapter' object has no attribute 'reconcile_open_once'
```

After the scoped adapter implementation, the unit file first returned
`4 passed, 1 warning in 0.25s`; the final file has five passing tests.

### Expanded behavioral GREEN

The first full expanded all-open file run exposed four test-fixture/assertion
mistakes (GatewayResult projection, exact error text, JSON-valid oversized test
data, and a deferred CursorResult). Those tests were corrected without weakening
production. The expanded file then passed 14 cases; native-in-transaction and
concurrent-expiry cases brought the final focused result to:

```text
17 passed, 1 warning in 13.19s
```

Coverage includes three `batch_size=1` pages, multiple turns, null-turn/old-job
receipt identity, both unsent shapes, both conservative sent shapes across tests,
authenticated exact usage and estimate overrun, unknown-overage quarantine,
repeat and zero-row scans, mapping preservation, missing/non-text/malformed/
oversized/noncanonical/mismatched mappings, malformed selected request identity,
unrepresentable selected attempt identity, final unexpected open row, wrong
proof/composition/Guard, deadline/batch rejection, native reopen before SELECT and
after mutations, concurrent expiry, one ledger per settled reservation, and no
ledger for releases.

## Final fresh verification

Covering tests:

```text
.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
```

Result: `57 passed, 1 warning in 15.86s`.

Statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py
```

Results:

```text
All checks passed!
5 files already formatted
Success: no issues found in 2 source files
```

Mypy emitted only the existing informational configuration note:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
```

All pytest runs emitted only the inherited LangGraph/LangChain pending deprecation
warning after plugin ordering was corrected. No unclosed-task, resource, fixture,
or assertion-rewrite warning remained.

## Hashes and baseline

V1 owned file hashes before the authorized I1 review correction:

```text
5b333223951d10f3159836c84b1a82b230ee86048e754436d54a664ad90c4540  apps/core/src/tuntun_core/services/budget/reconciler.py
af8750552fd27bbc6021c8cd4f22a02b48ba6fcfa1f2f4c58eaeafc1a528b7e7  apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py
87cec2145026e7842fc336b6edd04ac2d263857eb42039fad4a367ce5ad55710  tests/integration/budget/test_expiry_reconciliation.py
11b19f48da3058347d7cfda0dcc7d95e5c28abeb3458a2d10a0d4610a09ca6e2  tests/integration/budget/test_privacy_all_open_reconciliation.py
75d5fc4d37ffbc3b19d874c26a4be38d65fd9d55094b80fe8f0fefed63def642  tests/unit/budget/test_privacy_reconciliation.py
```

Source-before snapshot hashes remain:

```text
41052aab7cc3ca8e3588a1d802cf87dbe8ab48c318d1737ba4f357b1eff355d1  global-privacy-before/.../budget/reconciler.py
36c4058c575bbdd7c5def0ec2ec24f5e9d049f1fcd41a7ea3a8f1e6a9e8567ba  global-privacy-before/.../budget/privacy_reconciliation.py
363f0b6e2eaacd7d071f77fe082a1517adec9b05baca9531ca31a742346edb7c  global-privacy-before/.../budget/test_expiry_reconciliation.py
b1c8ccf61b368721dbfb5f5c512de8b60e782e96346965a9feea650b71f5f401  global-privacy-before/.../budget/test_privacy_reconciliation.py
```

The final shared baseline check reported `427 baseline hashes OK; 5 mismatches`.
All five mismatches are disjoint concurrent/root-owned paths, not Task 3 paths:

```text
apps/core/src/tuntun_core/services/sessions/manager.py
apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
tests/integration/identity/test_production_container_wiring.py
docs/superpowers/plans/2026-09-21-global-privacy-reconciliation.md
tests/integration/privacy/test_post_response_audit_replay.py
```

## Self-review and concerns

- Snapshot, page, and final queries are separate real UoWs. Each SQL callback
  checks native state before reservation SELECT and after its work; loop-affine
  proof checks occur after every explicit await, before commit, after actual
  commit, and after UoW exit.
- Page mappings are all validated before `_reconcile_rows_locked` dispatches any
  row. The all-open selector has no time, turn, household, parse, or join filter.
- Mapping quarantine escapes the selecting UoW first, so rollback/exit precedes
  the existing Guard freeze. Ordinary transport-shape errors remain ordinary
  `PermissionError` failures.
- The initial count/high-water mark bounds page work; cursor progress, page count,
  and selected total are checked; the final query has no cursor/high-water filter.
- Earlier committed pages are intentionally historical progress if a later page,
  final check, timeout, cancellation, or stale proof denies completion. Terminal
  Guard transitions and the unique ledger constraint make retries idempotent.
- Existing expiry/restart selectors and their timestamp behavior are unchanged;
  they now call the extracted identical dispatch helper. A new mixed regression
  confirms release/settlement counts and ledgers.
- The baseline mismatches above are a concurrent-work concern requiring root
  integration review. Task 3 did not edit or accept those files.
- The separately tracked historical search cancellation timing risk remains open.
  This report does not claim connected/global or Phase 1 acceptance.

## Handle status

Every command handle returned by this task reached terminal status. All test-owned
native cases closed their manager/coordinator work in `finally`; every temporary
UoW exited or rolled back/committed through its normal owner. No background
session handle remains. Per instruction, no OS process discovery/listing was used.

## Authorized review correction — v2

The complete v1 review was read before changes. Important finding I1 was verified
against the actual async UoW: `__aenter__` can suspend on the real transaction lock,
while the callback's native-only check does not substitute for the full
scope/operation-proof/composition check. The minimal production correction adds:

```text
quiescence.require_current(reconciler=self)
```

as the first statement after successful UoW entry and before `run_sync` callback
submission. No API, timeout, selector, schema, owner, or adapter change was made.

### Causal review RED

The focused regression holds the actual factory with an entered UoW, starts
`reconcile_all_open`, waits until its UoW entry is blocked on the real transaction
lock, then invalidates the reconciler/Guard composition while retaining the exact
unchanged CLOSED native observation. An engine observer records reservation SQL.

Command:

```text
.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py::test_full_proof_drift_during_actual_uow_entry_prevents_reservation_select
```

RED result on v1 source: `1 failed, 1 warning in 0.61s`. The task raised the
expected composition error, but the causal assertion failed because the snapshot
callback had already executed:

```text
Left contains one more item:
"SELECT COUNT(*),MAX(id) FROM budget_reservations WHERE state IN ('reserved','sent')"
```

This was a collected behavioral failure, not a collection/import error. The test
also checks that the native observation is byte-for-byte unchanged, quarantine
markers remain zero, and the reservation remains open.

### Focused review GREEN

After the one-line check, the same command returned:

```text
1 passed, 1 warning in 0.45s
```

The stale full proof now rejects immediately after actual UoW acquisition, before
reservation callback submission: zero reservation SELECTs, zero quarantine writes,
and the original open reservation remains.

### V2 final fresh verification

Covering command:

```text
.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
```

Result: `58 passed, 1 warning in 13.33s`.

Static commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py
```

Results:

```text
All checks passed!
5 files already formatted
Success: no issues found in 2 source files
```

The only pytest warning remains the inherited LangGraph/LangChain pending
deprecation warning documented above. Mypy emitted only the existing informational
unused `LocalAuthentication` configuration-section note.

V2 final owned file hashes:

```text
9997900feedf77c41898295897b5eb5fda169b3423ff29bd1b1cb3e822924f2d  apps/core/src/tuntun_core/services/budget/reconciler.py
af8750552fd27bbc6021c8cd4f22a02b48ba6fcfa1f2f4c58eaeafc1a528b7e7  apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py
87cec2145026e7842fc336b6edd04ac2d263857eb42039fad4a367ce5ad55710  tests/integration/budget/test_expiry_reconciliation.py
5605b1c567716ac2573277c068d51a61987aeddd308c5c66cdc099846242ba60  tests/integration/budget/test_privacy_all_open_reconciliation.py
75d5fc4d37ffbc3b19d874c26a4be38d65fd9d55094b80fe8f0fefed63def642  tests/unit/budget/test_privacy_reconciliation.py
```

The fresh shared baseline check reported `425 baseline hashes OK; 7 mismatches`.
All are disjoint concurrent/root-owned paths, including Task 2/4/5 work:

```text
apps/core/src/tuntun_core/bootstrap/container.py
apps/core/src/tuntun_core/services/sessions/manager.py
apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
tests/integration/identity/test_production_container_wiring.py
tests/integration/providers/test_gateway_runtime_wiring.py
docs/superpowers/plans/2026-09-21-global-privacy-reconciliation.md
tests/integration/privacy/test_post_response_audit_replay.py
```

Every focused and covering pytest, Ruff, mypy, hash, and inspection handle reached
terminal status. The blocker UoW in the new causal test always exits in `finally`,
the engine observer is removed, the exact drifted Guard reference is restored, and
the reconciliation task is joined. No live task/UoW/tool session remains, and no
OS process discovery was performed.
