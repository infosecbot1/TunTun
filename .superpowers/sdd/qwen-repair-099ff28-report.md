# Qwen C05-C06 repair report for review 43f3080

Date: 2026-09-06

Worktree:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/feat-phase1-qwen-fallback-c05-c06`

Implementation commit: `099ff281227dbec26ea93b52bf1cf09561d77786`
(`Harden Qwen fallback production wiring`).

Review repaired:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.superpowers/sdd/qwen-review-43f3080.md`

Plan anchors read:
`docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md`,
Task C05 and Task C06 sections.

## Scope

This repair addresses the three blocking review findings without touching `README.md`:

1. `DerivedQwenFallbackGateStateStore` no longer accepts commitment-free authority
   sources. All cross-commitments are mandatory via source protocols and fail closed
   when either side is absent or mismatched.
2. SQL Qwen evaluation evidence now binds each persisted provider call request HMAC
   to the exact signed manifest, case commitment, provider, model, prompt hash, policy
   hash, and candidate snapshot.
3. Production composition now wires the default-disabled Qwen fallback runtime:
   activation store, evaluation evidence store, eligibility store, route claim store,
   derived gate, route authorizer activation prerequisite, gateway-backed OpenAI
   client, lazy activation-verified Qwen client, and `ProviderRouter`.

## Implementation notes

- Added mandatory commitment protocols for owner activation, evaluation report,
  endpoint authority, workspace probe, pricing, and FX evidence.
- Removed the old “both attributes missing means skip this commitment pair” behavior.
- Added manifest/case/provider/model request commitment derivation in
  `SqlQwenEvaluationEvidenceStore` before accepting provider usage, latency, and
  scorer evidence.
- Split `SqlQwenActivationStore.require_current_material_in_transaction()` from
  `require_current_in_transaction()` so production Qwen transport can lazily build a
  `QwenClient` only from verified current activation material.
- Allowed explicit `providers.qwen.enabled: true` in the validated defaults contract
  while keeping the checked-in default config disabled.
- Marked `OpenAISol` as a gateway-backed reasoning client.
- Extended `ProductionContainer.build()` with optional `provider_secret_provider`;
  enabled Qwen production composition requires this secret provider, while the default
  disabled runtime composes but fails closed before Qwen reservation or transport.

## RED evidence

### Missing mandatory cross-commitments

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-red-gate tests/security/test_provider_routing.py::test_derived_qwen_gate_state_store_rejects_missing_mandatory_cross_commitments -q
```

Result before implementation:

```text
5 failed
Failed: DID NOT RAISE PermissionError
```

The failures covered missing evaluation report, endpoint authority, workspace probe,
pricing schedule, and FX commitments.

### Provider request HMAC not bound to manifest case/provider

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-red-eval tests/acceptance/test_qwen_gate.py::test_sql_qwen_evaluation_evidence_rejects_provider_request_hmac_not_bound_to_manifest_case -q
```

Result before implementation:

```text
3 failed
Failed: DID NOT RAISE PermissionError
```

The failures covered a provider call request HMAC for a different case, a different
provider, and the wrong key id.

### Production Qwen runtime not composed

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-red-prod tests/integration/providers/test_gateway_runtime_wiring.py::test_provider_defaults_accept_explicit_enabled_qwen_runtime_config tests/integration/providers/test_gateway_runtime_wiring.py::test_default_production_composes_qwen_runtime_but_denies_before_qwen_reservation tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_production_composes_executable_gateway_backed_qwen_router -q
```

Result before implementation:

```text
3 failed
```

Failure causes:

- explicit `providers.qwen.enabled: true` was rejected by the defaults contract;
- `CoreContainer` had no `qwen_fallback` runtime;
- enabled production composition could not build an executable gateway-backed Qwen
  router path.

## GREEN evidence

### Final targeted RED-to-GREEN rerun

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-final-targeted tests/security/test_provider_routing.py::test_derived_qwen_gate_state_store_rejects_missing_mandatory_cross_commitments tests/acceptance/test_qwen_gate.py::test_sql_qwen_eval_rejects_provider_request_hmac_not_bound_to_manifest_case tests/integration/providers/test_gateway_runtime_wiring.py::test_provider_defaults_accept_explicit_enabled_qwen_runtime_config tests/integration/providers/test_gateway_runtime_wiring.py::test_default_production_composes_qwen_runtime_but_denies_before_qwen_reservation tests/integration/providers/test_gateway_runtime_wiring.py::test_enabled_production_composes_executable_gateway_backed_qwen_router -q
```

Result:

```text
11 passed, 1 warning in 246.49s (0:04:06)
```

### Focused Qwen/security/integration/acceptance sweep

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-focused tests/security/test_qwen_privacy.py tests/security/test_qwen_endpoint_pricing.py tests/security/test_provider_routing.py tests/integration/providers/test_route_authorization_once.py tests/integration/providers/test_failover.py tests/integration/providers/test_gateway_runtime_wiring.py tests/acceptance/test_qwen_gate.py -q
```

Result:

```text
279 passed, 1 warning, 2 errors in 520.37s (0:08:40)
```

Both errors occurred during SQLCipher fixture setup, not assertion execution:

- `sqlcipher3.dbapi2.OperationalError: disk I/O error`
- `sqlcipher3.dbapi2.OperationalError: database or disk is full`

Affected cases were rerun with a fresh basetemp.

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-route-rerun 'tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_privacy_route_receipt_scope_mismatch[attempt_id]' 'tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_privacy_route_receipt_scope_mismatch[purpose]' -q
```

Result:

```text
2 passed, 2 warnings in 14.54s
```

### Contract suite

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run pytest --basetemp=/private/tmp/tuntun-qwen-repair-contract tests/contract -q
```

Result:

```text
655 passed, 3 skipped, 1 warning in 488.70s (0:08:08)
```

### Generator checks

Commands:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run python scripts/generate_schemas.py --check
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run python scripts/generate_contract_fixtures.py --check
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run python scripts/generate_openapi.py --check
```

Result: all exited `0` with no generated output.

### Qwen corpus determinism

Commands:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run python scripts/build_qwen_eval_corpus.py
git diff --exit-code -- evals/cases/qwen-fallback.jsonl evals/cases/qwen-fallback.manifest.json evals/cases/qwen-fallback.scorer-manifest.json
```

Result: both exited `0`; no corpus or manifest diff.

### Lint, format, type, and diff gates

Commands:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run ruff check .
```

Result:

```text
All checks passed!
```

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/adapters/openai/sol.py apps/core/src/tuntun_core/services/providers/defaults.py apps/core/src/tuntun_core/services/providers/evaluation_gate.py apps/core/src/tuntun_core/services/providers/qwen_activation.py apps/core/src/tuntun_core/services/providers/qwen_evaluation_evidence.py tests/acceptance/test_qwen_gate.py tests/integration/providers/test_failover.py tests/integration/providers/test_gateway_runtime_wiring.py tests/security/test_provider_routing.py
```

Result:

```text
10 files already formatted
```

Command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src
```

Result:

```text
Success: no issues found in 297 source files
```

Command:

```bash
git diff --check
```

Result: exited `0`.

### Private-data gates

Whole-repo scanner command:

```bash
UV_CACHE_DIR=/private/tmp/tuntun-qwen-repair-uv-cache uv run python scripts/verify_private_data.py .
```

Result:

```text
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/feat-phase1-qwen-fallback-c05-c06: git-inventory-timeout
```

The script has a hard-coded short git inventory timeout and did not reach content
findings in this worktree. I therefore ran the changed-file forbidden-pattern gate
explicitly.

Command:

```bash
rg -n --pcre2 '(?:sk-proj-|AKIA)[A-Za-z0-9_-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----' apps/core/src/tuntun_core/adapters/openai/sol.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/providers/defaults.py apps/core/src/tuntun_core/services/providers/evaluation_gate.py apps/core/src/tuntun_core/services/providers/qwen_activation.py apps/core/src/tuntun_core/services/providers/qwen_evaluation_evidence.py tests/acceptance/test_qwen_gate.py tests/integration/providers/test_failover.py tests/integration/providers/test_gateway_runtime_wiring.py tests/security/test_provider_routing.py
```

Result: exit `1` with no matches.

## Residual risks and notes

- The broad focused suite encountered the same local SQLCipher temp-volume class of
  failures documented in the rejected review. The affected cases passed on isolated
  rerun with a fresh basetemp.
- The whole-repo private-data script timed out during git inventory; changed-file
  private credential/key-pattern scanning passed.
- Qwen remains disabled by the checked-in default provider configuration. An enabled
  production build now requires an explicit provider secret provider and composes the
  gateway-backed Qwen route path.
- No integration, push, or other-worktree modification was performed.
