# Global Privacy Task 5 — root composition preflight

2026-09-21. Read-only source inspection completed by root; this is implementation
guidance, not Task5 authorization or acceptance. Per root's documented sequencing
update, Task5 source work may start after Task2 acceptance while Tasks3/4 finish
tests/reviews. Acceptance still waits for all three. Task1 source/support remain frozen.

## Verified current composition seam

- ProductionContainer.build currently exposes the two obsolete prebuilt adapter
  inputs at container.py:2265–2266. Its existing ExpiredBudgetReconciler is created
  at 2449 from the same SQLCipher factory and core.budget_guard.
- The old privacy helper call at 2496 precedes TurnCoordinator construction at
  2506. Move it below session_manager = SessionManager(turn_coordinator), currently
  2565. Preserve surrounding Reachy WSS/lifecycle construction, action provider
  installation, process lease, exception cleanup and normal lifecycle order.
- The helper at 2947 already returns None before any enabled-runtime checks.
  Keep that early disabled return. Change its internal arguments to the exact Core,
  manager, coordinator and existing reconciler; validate authority identity through
  the actual boundary. Build no extra Guard, tracker or reconciler.
- Components retain exact ACK_NAMES and async-method validation. The missing
  adapter list must contain only components/audit. Construct the concrete boundary,
  transport and budget adapters and pass the same boundary into the required
  worker constructor after Tasks2–4 are accepted.

## Verified migration targets

A scoped source search for the two old parameter names found exactly these
production/caller files (no scripts caller):
1. bootstrap/container.py: build/helper arguments, call and missing checks.
2. tests/integration/identity/test_production_container_wiring.py:
   _build_production_container signature/forwarding and
   _build_privacy_enabled_production_container fake injections.
3. tests/integration/providers/test_gateway_runtime_wiring.py:
   _build_test_production_container fake injections.
4. packages/testing/src/tuntun_testing/privacy_supervisor_probe.py:
   _ProductionPrivacyHarness fake injections.

The corresponding four unchanged pre-task versions are already preserved under
.superpowers/sdd/global-privacy-before/. Do not overwrite those copies.

The identity fixture's _PrivacyAuditAppender inherits the now-obsolete
_PrivacyEffectReconciler. Decouple its scope-free audit methods while removing
obsolete transport/budget branches. Its old global fake returns uuid4() as job_id;
the new real global worker test must use a receipt matching the actual recovery
receipt identity, not preserve that invalid placeholder. This is a fixture
correction, not a production audit contract change.

Provider fixture _UnusedPrivacyPort presently has variadic transport/budget
methods. Remove those obsolete methods; retain only its component/audit behavior
and ensure tests inspect concrete scoped adapters instead of permissive fake
methods masking their contracts.

Probe _NoopPrivacyEffectPort mixes a scoped-effect-shaped method with
append_privacy_once. Remove the obsolete reconciliation branch and narrow its
remaining purpose to the existing synthetic audit behavior. Preserve the queued
Reachy/synthetic component boundaries. Do not execute external probe programs.

## Concrete evidence to add

- The existing native-enabled production fixture uses a migrated temporary
  SQLCipher factory and installed_test_production_openai_runtime_identity; it can
  construct production without network or installed secrets. Existing native
  provider coverage already asserts shared tracker/authority/Qwen/search ownership.
- Add exact object identity assertions from the Task5 brief, including boundary
  _guard/_uow_factory retained originals, worker adapters and manager/coordinator.
- Verify native-disabled build stays None and cannot mint a usable proof;
  reject mismatched production graph/pair without introducing test-only seams.
- Add a real worker global zero-row run. Observe actual reservation SELECTs and
  final SQL transaction completion using the existing temporary engine/UoW test
  gates. An empty factory-side counter or only adapter type assertion is not
  sufficient for this requirement. Keep audit receipt validation real.
- The existing missing-adapter test at identity:662 only matches the prefix:
  tighten its expected missing fields to components/audit, without requiring the
  removed constructor inputs.
- Run the brief's complete two wiring modules and fault scenario gate after final
  fixture migration, then source-name search and production Ruff/mypy. No live
  lifecycle/commissioning or new dependency is required.

All line numbers are pre-Task5 references and will move. Root verified the actual
code, not just earlier reports. This preflight does not alter runtime behavior.
