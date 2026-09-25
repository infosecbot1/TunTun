# Owner recovery runtime composition review

Date: 2026-09-20  
Scope: task-only packet at unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`

## Verdicts

- **Spec Compliance: Issues Found**
- **Task Quality: Needs Fixes**

The production composition itself is correct and the supplied test evidence is
substantial. The verdicts are held by two Minor findings: one explicit test-shape
requirement was not followed, and the container suppresses the audit dependency's
type contract with `Any`. There are no Critical or Important findings.

## Strengths

- `apps/core/src/tuntun_core/bootstrap/local_presence.py:16` implements the required
  pure builder with the prescribed concrete factory, clock, key bundle, and
  `AsyncAuditLedger`; its receipt and audit material comes from the correct bundle
  slots.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py:330` preserves the existing
  wrapper signature and delegates only service construction. The supplied hunk
  leaves the backup observation closure and its `console.observe()` timing intact.
- `apps/core/src/tuntun_core/bootstrap/container.py:3658` and `:3664` construct
  presence and recovery immediately from the already-composed runtime dependencies.
  No duplicate authentication, clock, UoW factory, or audit ledger is introduced.
- `apps/core/src/tuntun_core/services/identity/runtime.py:179-180` exposes both new
  services as required concrete, non-optional dataclass fields.
- `tests/integration/storage/test_owner_recovery_runtime.py:218-229` asserts exact
  dependency identity and exact audit/receipt key material, while `:200-213` guards
  construction against the three named native/secret-provider side effects.
- The behavioral tests use the head-migrated `MigratedDatabase` fixture
  (`tests/integration/storage/test_owner_recovery_runtime.py:186`), provision real
  factors through the composed authentication service, exercise the real recovery
  path, and assert persisted single-use, binding, audit, and passkey-separation
  outcomes. In particular, the post-replay pair count and absent admin session are
  asserted at `:320-321`.
- The task-only diff is confined to the five authorized production/test files.
  It adds no route, DTO, OpenAPI path, browser method, CLI ceremony, secret slot,
  configuration switch, or owner-app dependency, and it does not edit the accepted
  recovery algorithm or authentication implementation.

## Critical findings

None.

## Important findings

None.

## Minor findings

### 1. The atomic/replay persisted-state assertions are split across two database connections

**Location:** `tests/integration/storage/test_owner_recovery_runtime.py:275` and
`:308` (the helper opens its own connection at `:164`).

**Impact:** The task explicitly requires the PIN consumption, presence consumption,
recovery credential, recovery challenge/grant pair, and audit bodies to be read in
one connection. The test reads recovery/audit/admin rows in the connection opened at
`:275`, closes it, then calls `factor_state` at `:308`, which opens a second
connection for the PIN, presence, and active recovery count. The assertions are
behaviorally meaningful and the isolated test makes a false result unlikely, but
the test does not provide the single coherent database observation the specification
mandates.

**Remedy:** Read the PIN and presence `consumed_at` values (and, if retained there,
the active recovery count) through the existing connection at `:275`, then assert
all persisted effects from that one captured snapshot. Keep `factor_state` for the
binding test, where the requirement separately asks for the adapted helper.

### 2. `cast(Any, audit_ledger)` erases the recovery audit boundary's type contract

**Location:** `apps/core/src/tuntun_core/bootstrap/container.py:3669`.

**Impact:** Runtime identity and behavior are covered, so this is not a demonstrated
runtime defect. However, casting the concrete `AsyncAuditLedger` to `Any` disables
strict checking for the entire constructor argument and can hide future interface
drift at a security-sensitive audit boundary. The implementer report confirms this
was added only to silence the existing protocol's broader `object` parameter.

**Remedy:** Use a narrowly typed compatibility cast (for example to the recovery
audit protocol) rather than `Any`, or align the existing recovery audit protocol's
UoW parameter with the concrete async UoW protocol in a separately authorized
change. Preserve the same `AsyncAuditLedger` object; do not introduce an adapter or
second ledger merely to satisfy typing.

## Focused unchanged-source checks

- **Named risk: audit protocol compatibility.** Inspected only
  `tuntun_core.services.auth.recovery.RecoveryService`'s constructor/append use and
  `AsyncAuditLedger.append`. The concrete ledger accepts the async UoW used by the
  recovery path, but the existing `AuditPort.append(uow: object, ...)` annotation is
  broader and causes the static incompatibility that the `Any` cast suppresses.
- **Named risk: canonical test seed/helper drift.** Inspected only
  `tests/security/test_recovery.py::_seed_owner` and
  `_unconsumed_factor_state`. The new seed preserves the same three-row schema and
  timestamp handling, and its helper uses the same three queries adapted to one
  recovery code.

## Cannot verify

- Per the review contract, I did not rerun the reported pytest, Ruff, formatting,
  mypy, or diff-check commands. Their stated results (`208 passed`, one existing
  LangChain warning, clean static checks) are implementer claims rather than
  independently reproduced evidence.
- The exact unchanged 62-route inventory and broader owner-app/OpenAPI behavior were
  not independently enumerated. The supplied diff contains no route-facing edits,
  and the implementer reports the prescribed contract suites passed.
- No external/native/real-secret system was exercised, so absence of those effects
  is assessed from the construction test guards and task-only diff rather than live
  platform execution.

## Gate conclusion

The runtime composition and recovery behavior appear fit for the bounded task, but
the task should address the two Minor findings before this gate is marked fully
compliant and approved.
