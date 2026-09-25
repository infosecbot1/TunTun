# Dependency direction repair — bounded implementation

SOURCE AUTHORIZED after root read the full preflight and actual three source
sites. Task2C eleven paths are frozen; all its process handles are terminal.
This is a small ownership correction, not new policy or a relaxed authority model.

Read approval-dependency-direction-preflight.md in full. Its concrete invariant
is adopted with the test clarification below. Use systematic debugging and TDD.
Root reproduced unchanged dependency detector: 95076/b874cf, one failed/one
passed, exactly two preexisting import sites/four AST entries. Do not change or
allowlist the detector, hide imports, add injected successful checkers, or move
the adapter into services.

## Exact ownership

Modify only these five files plus your report:
- apps/core/src/tuntun_core/services/auth/owner_passkeys.py
- apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
- apps/core/src/tuntun_core/bootstrap/container.py
- tests/unit/privacy/test_reconciliation_boundary.py
- tests/integration/storage/test_production_owner_passkeys.py

Exact current beforecopies are preserved and root byte-verified under
.superpowers/sdd/approval-dependency-before/<path>. Do not overwrite them.
No other production or tests may change. Accepted approval components/staging
and authored locator tests remain frozen. No Git writes, installs, downloads,
network, listeners, browser, native capture, real providers, actual installed DB,
Keychain, credentials, VPN, Reachy, process scan/kill or commissioning.
Existing venv and private synthetic SQLCipher fixtures only. apply_patch edits.
Workdir /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Adopted implementation

Owner auth: remove only concrete TYPE_CHECKING adapter import (and unused
TYPE_CHECKING name). require_uow_factory(factory: object) describes its actual
identity-only input. Keep retained-factory identity and exact TypeError message.

CoreContainer owns the exact current factory-binding invariant:
require_sqlcipher_factory_binding(self, factory: object) -> None checks
type(self) is CoreContainer, type(factory) is AsyncUnitOfWorkFactory, and
self.sqlcipher_uow_factory is factory; otherwise raises RuntimeError with
privacy_reconciliation_composition_invalid. No virtual/injected checker.

PrivacyReconciliationBoundary._require_graph explicitly imports the real
CoreContainer and calls its class implementation unbound on every use. Remove
the centralized concrete factory check from this service; stored factory types
can be object because only retained/passed/compared. Preserve every remaining
native authority/tracker/session/coordinator/guard/provider/reconciler exact
type/identity condition, scope/proof seals and repeated validation. Do not change
ClosedGlobalQuiescenceProof.require_native_current's distinct native contract.

## Tests-first and witnesses

First run unchanged dependency detector to observe the actual layering RED.
Add behavioral coverage before source changes. Existing healthy actual graph
must continue issuing/validating scopes and closed-budget proofs. Cover:
- Post-issuance duck/subclass core substitution is rejected even if it carries
  all graph attributes and a no-op method; check scope and existing proof.
- Consistently substituted callable lookalike factory across ALL retained graph
  references fails exact-factory admission (identity equality is insufficient).
- Foreign real factory replacement at core/guard/provider repository/reconciler
  invalidates current scope/proof. Restore each mutation in finally.
- A virtual checker cannot bypass the unbound class call. CoreContainer is
  slotted, so genuine exact-core instance override may be impossible; explicitly
  prove that restriction if relevant, and cover a subclass/duck override without
  inventing an impossible exact-core mutation or weakening slots.
- Actual owner auth retains identical-factory acceptance and rejects a distinct
  real factory/callable lookalike with unchanged owner_privacy_factory_mismatch.
  Use existing _owner_service and private factory helpers in the owned storage
  test, not unrelated fake route-reader fixtures.

Regression tests for retained behavior may already pass before the source fix;
report that honestly. New core-drift witness must demonstrate the missing check
behaviorally, not fail on a missing method/import. No standalone exploit utility.

Focused iterations, then final covering gate once on frozen source:
```sh
.venv/bin/pytest tests/contract/test_dependency_direction.py tests/unit/privacy/test_reconciliation_boundary.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_privacy_views.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py -q --tb=short
```
Run Ruff/check-format all five changed files and strict mypy three production
files using dedicated --cache-dir /private/tmp/tuntun-dependency-mypy. Keep
inherited diagnostics visible; no suppressions or unrelated repairs.

Report .superpowers/sdd/approval-dependency-task-report.md with exact RED/GREEN
commands/results/warnings, five final/before hashes, every witness, self-review,
concerns, all handle terminal states. Notify root immediately once production
bytes are frozen, before final gates, so nonoverlapping review can progress.
No completion until independent review plus root verification.
