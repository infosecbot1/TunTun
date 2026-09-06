# Qwen C05-C06 repair v2 report

Date: 2026-09-06

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/feat-phase1-qwen-fallback-c05-c06`

Base reviewer report: `.superpowers/sdd/qwen-review-c5faa2b.md`

Starting candidate HEAD: `c5faa2b185d4ea13627d98ee5f190e5b462856b3`

Merge-base reviewed by the independent report: `4a9af98b3851ac97f04c391454a0a2712f41cb4b`

## Summary

This repair addresses all four blocking/important findings from the independent Qwen C05-C06 review while preserving default-disabled behavior and the existing route, redaction, budget, gateway, and derived-gate invariants.

The production Qwen fallback router is now executable with real provider templates. Qwen activation now requires an independent current owner-passkey activation receipt stored outside the endpoint authority. Qwen activation material is rechecked immediately before Qwen fallback budget reservation. Enabled production provider secrets now require macOS Keychain unless the caller explicitly uses the test-only override.

## Repairs by finding

### 1. Production router executable end to end

- Removed `_UnavailableReasoningTemplateFactory` from production composition.
- Added `ProductionReasoningTemplateFactory` in `tuntun_core.services.providers.fallback`.
- Extended `ReasoningRequestDraft` with the route/budget/privacy fields required to build real `AttemptTemplate`s:
  household, subject, session, turn, consent receipts, sensitivity, month key, and input ceilings.
- Moved the Qwen wire request builder into `tuntun_core.services.providers.reasoning_wire` so both the adapter and production template factory use the same canonical Qwen wire bytes.
- The production factory now builds canonical OpenAI and Qwen request bodies, sanitized-input commitments, provider request commitments, usage ceilings, privacy receipt IDs, consent receipt IDs, and budgetable input/output units.
- Added/updated integration coverage that calls the production-built router end to end with fake gateway clients: OpenAI fails with a proven `never_sent` transport outcome, Qwen fallback is gate-checked, claim-authorized, budget-reserved, sent, and parsed into an `AssistantTurn`.

### 2. Independent owner-passkey activation verification

- Added `QwenOwnerPasskeyActivationReceiptV1`.
- Added `SqlQwenOwnerPasskeyActivationReceiptStore`, keyed by `provider.qwen.owner-passkey-activation.{receipt_id}`.
- `QwenActivationMaterialVerifier` now requires an owner-passkey activation store and verifies the receipt before returning verified activation material.
- The receipt verifier requires:
  - exact receipt type and canonical/HMAC-backed storage;
  - current window;
  - unused receipt state (`consumed_at is None`);
  - `action_name == "provider.configure"`;
  - `provider == "qwen"`;
  - `purpose == "cloud_reasoning"`;
  - matching owner activation, endpoint authority, evaluation report, pricing schedule, workspace probe, FX, and terms-review material;
  - receipt expiry that covers the authority expiry.
- `SqlQwenActivationStore.put_current_authority_in_transaction(...)` and `require_current_material_in_transaction(...)` now both instantiate the SQL owner-passkey receipt store.
- The derived production gate source now derives `owner_passkey_verified` from the independent owner-passkey receipt verifier rather than from the route activation binding.
- Added regressions for missing, stale, consumed, and mismatched owner-passkey receipts.

### 3. No Qwen budget reservation before activation drift denial

- Added an optional `pre_reservation_authorizer` hook to `AttemptRunner`.
- Production Qwen fallback wiring installs `_ProductionQwenPreReservationAuthorizer`.
- The hook is a no-op for non-Qwen templates and fail-closed for Qwen:
  it rechecks current Qwen activation material inside the fallback attempt preparation boundary before an attempt ID or budget reservation is created.
- Added focused regression coverage proving a pre-reservation Qwen activation denial calls the hook before budget reserve and leaves no tracked/reserved attempt.
- Added production-runtime coverage where activation material drifts after the gate check and before fallback attempt preparation; the router denies with zero Qwen reservations and zero Qwen transport attempts.

### 4. Production secrets constrained to macOS Keychain

- Added `_production_provider_secret_provider(...)`.
- When Qwen is disabled and no provider secret provider is injected, production remains default-disabled and does not require credentials.
- When Qwen is enabled and no provider secret provider is injected, production constructs `MacOSKeychainSecretProvider()`, which attests the Darwin/macOS Keychain backend.
- When a provider secret provider is injected into enabled production, production requires the exact `MacOSKeychainSecretProvider` type unless `allow_test_provider_secret_provider=True` is explicitly supplied.
- Updated tests that intentionally use `InMemorySecretProvider` to pass the explicit test-only override.
- Added a regression that enabled production rejects `InMemorySecretProvider` without the test override.

## RED evidence captured during repair

The new tests failed before their corresponding production changes:

- Pre-reservation drift hook regression failed with:
  `TypeError: AttemptRunner.__init__() got an unexpected keyword argument 'pre_reservation_authorizer'`.
- Production reasoning-template factory regression failed because:
  `ProductionReasoningTemplateFactory` did not exist.
- Owner-passkey receipt regressions failed because:
  `QwenOwnerPasskeyActivationReceiptV1` and `SqlQwenOwnerPasskeyActivationReceiptStore` did not exist.
- Keychain backend regression failed with:
  `Failed: DID NOT RAISE RuntimeError`.
- Production router execution initially exposed SQL worker-boundary issues when returning service-layer objects directly across the unit-of-work boundary. The gate source now snapshots only inert typed evidence or primitive values after verification has happened inside the transaction.

## GREEN verification evidence

All commands were run from this worktree with `UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-v2-uv-cache`.

- Focused RED-to-GREEN repair cases:
  - Command:
    `uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-v2-green3-rerun tests/security/test_provider_routing.py::test_production_reasoning_template_factory_builds_provider_templates tests/integration/providers/test_attempt_runner.py::test_qwen_pre_reservation_authorizer_runs_before_budget_reserve tests/security/test_qwen_endpoint_pricing.py::test_qwen_material_verifier_requires_independent_owner_passkey_receipt tests/security/test_qwen_endpoint_pricing.py::test_qwen_owner_passkey_receipt_must_bind_exact_activation_material tests/security/test_qwen_endpoint_pricing.py::test_sql_activation_store_rejects_authority_without_owner_passkey_receipt tests/security/test_qwen_endpoint_pricing.py::test_sql_activation_store_rejects_owner_passkey_receipt_for_other_material tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_production_rejects_in_memory_secret_provider_without_test_attestation -q`
  - Result:
    `7 passed, 1 warning in 2.82s`

- Final production-router execution and drift-fence cases:
  - Command:
    `uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-v2-router-final tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_production_composes_executable_gateway_backed_qwen_router tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_runtime_router_executes_qwen_fallback_after_primary_never_sent tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_runtime_router_rechecks_qwen_activation_before_reservation -q`
  - Result:
    `3 passed, 2 warnings in 34.94s`

- Added stale/consumed owner-passkey receipt cases:
  - Command:
    `uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-v2-owner-receipt tests/security/test_qwen_endpoint_pricing.py::test_qwen_owner_passkey_receipt_must_be_current_and_unused -q`
  - Result:
    `2 passed, 1 warning in 2.48s`

- Final broad provider/Qwen regression sweep:
  - Command:
    `uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-v2-provider-files-final2 tests/security/test_provider_routing.py tests/security/test_qwen_endpoint_pricing.py tests/security/test_qwen_privacy.py tests/acceptance/test_qwen_gate.py tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/providers/test_failover.py tests/integration/providers/test_route_authorization_once.py -q`
  - Result:
    `328 passed, 1 warning in 504.58s (0:08:24)`

- Contract/generator sanity:
  - Command:
    `make test-contract`
  - Result:
    `655 passed, 3 skipped, 1 warning in 621.08s (0:10:21)`

- Python lint:
  - Command:
    `uv run ruff check .`
  - Result:
    `All checks passed!`

- Source/package typecheck:
  - Command:
    `uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src`
  - Result:
    `Success: no issues found in 297 source files`

- Diff hygiene:
  - Command:
    `git diff --check`
  - Result:
    no whitespace errors

## Notes

- `make lint` and `make typecheck` both ran their Python portions successfully, but the full Make targets could not complete because the admin app has no local `node_modules` in this worktree:
  - `make lint` failed after `uv run ruff check .` passed because `./apps/admin/node_modules/.bin/eslint` was missing.
  - `make typecheck` failed after Python mypy passed because `tsc` was missing.
- No README files were modified.
- No sibling worktrees were modified.
- No push or merge was performed.
