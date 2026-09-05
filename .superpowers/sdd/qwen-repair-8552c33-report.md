# Qwen C05-C06 repair report for 8552c33

Branch: `feat/phase1-qwen-fallback-c05-c06`

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/feat-phase1-qwen-fallback-c05-c06`

Base head under repair: `8552c335a258a16083580ac57c2e2e0bc227ffb8`

## Root cause

The NOT APPROVED review was correct. The candidate had several authority inversions:

- Direct callers could request `provider="qwen"` through `RouteAuthorizationRequest` and, if activation material existed, receive a Qwen route outside the C06 fallback state machine.
- The evaluation scorer accepted a caller/test-provided evidence object. It checked ordering and aggregate score thresholds, but did not independently bind each verified row to the row reference commitment or force the scorer to re-read persisted evidence.
- The OpenAI-to-Qwen route claim lifecycle was not restart-safe. An existing `openai:claimed` or `qwen:claimed` row did not force terminal ambiguity, and `openai:proven_unsent` was not the only resumable fallback entry state.
- The Qwen adapter delegated to the OpenAI-compatible SDK before enforcing response byte and structural limits, so an unbounded body could be materialized before local validation.
- Freshness checks rejected expiry but not future-issued/future-reviewed authority, probe, and evaluation receipts.
- The SQL gate-state writer HMACed caller-provided booleans, letting a caller mint an apparently current accepted Qwen fallback state.
- The read-only Qwen fallback boundary validated `AssistantTurn` shape but allowed memory/action proposals.

## Production changes

- `apps/core/src/tuntun_core/services/providers/route_authorization.py`
  - Qwen authorization now requires the durable C06 route-generation row to be `qwen:claimed` for the same request ID.
  - Direct/caller-selected Qwen route authorization fails with `route_invalidated:qwen_fallback_state`.
  - Qwen consumption/runtime revalidation repeats the same persisted fallback-state check.
- `apps/core/src/tuntun_core/services/providers/fallback.py`
  - Added `qwen:ambiguous`.
  - Added `begin_or_recover_primary()`.
  - Restart recovery resumes only `openai:proven_unsent`; `openai:claimed` and `qwen:claimed` terminalize to ambiguous without duplicate calls.
- `apps/core/src/tuntun_core/services/providers/router.py`
  - Router enters through `begin_or_recover_primary()`.
  - Resumed `openai:proven_unsent` skips primary and can proceed to gated Qwen fallback.
  - Ambiguous/terminal recovery states do not call providers.
- `apps/core/src/tuntun_core/adapters/qwen/client.py`
  - Replaced the OpenAI SDK Qwen transport with `BoundedQwenHttpTransport`.
  - The owned transport uses `httpx` with retries/redirects/env disabled, checks declared `Content-Length` before reading, caps chunked buffering at `MAX_QWEN_RESPONSE_BYTES + 1`, then parses with bounded JSON limits.
  - Parsed `BoundedQwenResponse` avoids reparsing the real transport response in usage/semantic projection.
  - Qwen read-only fallback rejects memory and action proposals.
- `apps/core/src/tuntun_core/services/providers/qwen_activation.py`
  - Rejects future-dated authority review, terms review, FX effective time, workspace probe, and evaluation report receipts.
- `apps/core/src/tuntun_core/services/providers/evaluation_gate.py`
  - Added `DerivedQwenFallbackGateStateStore`, which derives gate state from concrete authority source calls for passkey activation, Qwen activation, evaluation, endpoint, workspace probe, pricing, FX, terms, and primary health.
  - Disabled `SqlQwenFallbackGateStateStore.put_current_signed()` so callers cannot persist/HMAC arbitrary gate booleans.
- `apps/core/src/tuntun_core/services/providers/qwen_evaluation_evidence.py`
  - Added SQL-backed Qwen evaluation evidence issuer/reader.
  - Persists manifest and per-row evidence receipts keyed by manifest commitment and exact case ID.
  - Scoring re-reads persisted receipts, verifies row/receipt commitments, IDs, provider/model binding, and receipt time bounds.
- `evals/scorers/provider_comparison.py`
  - `score_report()` now verifies each returned verified row has the exact case ID and row commitment claimed by its `QwenEvaluationRowRefV1`.

## Tests added/updated

- Direct Qwen route authorization bypass rejection.
- Persisted Qwen route claim restart recovery:
  - `openai:proven_unsent` resumes.
  - `openai:claimed` terminalizes to `openai:ambiguous`.
  - `qwen:claimed` terminalizes to `qwen:ambiguous`.
- Derived gate state reads authoritative source methods instead of caller booleans.
- SQL gate-state writer rejects caller-built accepted state.
- Future-dated Qwen authority/review/probe/evaluation receipt rejection.
- SQL evaluation evidence issuer/reader persists 240 row receipts and rejects tamper after issue.
- Scorer rejects verified row/ref case mismatch and row commitment mismatch.
- Qwen transport rejects declared oversize before reading and caps chunked buffering at MAX+1.
- Qwen response validator rejects memory/action proposals at fallback boundary.

## RED evidence

All RED checks were run before the corresponding production changes.

```text
uv run pytest tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_direct_qwen_request_even_with_activation_binding -q

FAILED ... Failed: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest 'tests/security/test_qwen_privacy.py::test_malformed_qwen_response_is_closed_after_usage_is_persisted[memory_proposal]' 'tests/security/test_qwen_privacy.py::test_malformed_qwen_response_is_closed_after_usage_is_persisted[action_proposal]' tests/security/test_qwen_privacy.py::test_owned_qwen_http_transport_rejects_declared_oversize_before_read tests/security/test_qwen_privacy.py::test_owned_qwen_http_transport_caps_chunked_body_buffer_at_max_plus_one -q

ERROR ... ImportError: cannot import name 'BoundedQwenHttpTransport'
```

```text
uv run pytest tests/security/test_qwen_endpoint_pricing.py::test_future_dated_qwen_authority_review_material_is_not_current tests/security/test_qwen_endpoint_pricing.py::test_future_dated_qwen_workspace_probe_is_not_current tests/security/test_qwen_endpoint_pricing.py::test_sql_evaluation_report_store_rejects_future_dated_report_receipt -q

FF.F
future reviewed_at, future terms_reviewed_at, and future evaluation report issued_at were accepted.
future workspace probe already failed closed.
```

```text
uv run pytest tests/acceptance/test_qwen_gate.py::test_score_report_binds_verified_row_to_row_reference_commitment tests/acceptance/test_qwen_gate.py::test_score_report_rejects_verified_row_for_different_case_id tests/acceptance/test_qwen_gate.py::test_sql_qwen_evaluation_evidence_issuer_reader_scores_only_persisted_receipts -q

FAILED ... DID NOT RAISE <class 'PermissionError'>
FAILED ... DID NOT RAISE <class 'PermissionError'>
ERROR ... ModuleNotFoundError: No module named 'tuntun_core.services.providers.qwen_evaluation_evidence'
```

```text
uv run pytest tests/security/test_provider_routing.py::test_sql_provider_route_claim_store_resumes_only_proven_unsent_after_restart tests/security/test_provider_routing.py::test_sql_provider_route_claim_store_terminalizes_uncertain_restart_states tests/security/test_provider_routing.py::test_derived_qwen_gate_state_store_reads_authoritative_sources_not_booleans -q

ERROR ... ImportError: cannot import name 'DerivedQwenFallbackGateStateStore'
```

```text
uv run pytest tests/security/test_provider_routing.py::test_sql_qwen_gate_state_store_rejects_caller_built_state -q

FAILED ... Failed: DID NOT RAISE <class 'PermissionError'>
```

## GREEN evidence

Focused checks:

```text
uv run pytest tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_direct_qwen_request_even_with_activation_binding -q

1 passed, 2 warnings in 1.37s
```

```text
uv run pytest 'tests/security/test_qwen_privacy.py::test_malformed_qwen_response_is_closed_after_usage_is_persisted[memory_proposal]' 'tests/security/test_qwen_privacy.py::test_malformed_qwen_response_is_closed_after_usage_is_persisted[action_proposal]' tests/security/test_qwen_privacy.py::test_owned_qwen_http_transport_rejects_declared_oversize_before_read tests/security/test_qwen_privacy.py::test_owned_qwen_http_transport_caps_chunked_body_buffer_at_max_plus_one -q

4 passed, 1 warning in 1.46s
```

```text
uv run pytest tests/security/test_qwen_endpoint_pricing.py::test_future_dated_qwen_authority_review_material_is_not_current tests/security/test_qwen_endpoint_pricing.py::test_future_dated_qwen_workspace_probe_is_not_current tests/security/test_qwen_endpoint_pricing.py::test_sql_evaluation_report_store_rejects_future_dated_report_receipt -q

4 passed, 1 warning in 2.70s
```

```text
uv run pytest tests/acceptance/test_qwen_gate.py::test_score_report_binds_verified_row_to_row_reference_commitment tests/acceptance/test_qwen_gate.py::test_score_report_rejects_verified_row_for_different_case_id tests/acceptance/test_qwen_gate.py::test_sql_qwen_evaluation_evidence_issuer_reader_scores_only_persisted_receipts -q

3 passed, 1 warning in 49.81s
```

```text
uv run pytest tests/security/test_provider_routing.py::test_sql_provider_route_claim_store_resumes_only_proven_unsent_after_restart tests/security/test_provider_routing.py::test_sql_provider_route_claim_store_terminalizes_uncertain_restart_states tests/security/test_provider_routing.py::test_derived_qwen_gate_state_store_reads_authoritative_sources_not_booleans -q

3 passed, 1 warning in 15.57s
```

```text
uv run pytest tests/security/test_provider_routing.py::test_sql_qwen_gate_state_store_rejects_caller_built_state -q

1 passed, 1 warning in 0.32s
```

Broader serialized regression:

```text
uv run pytest tests/security/test_qwen_privacy.py tests/security/test_qwen_endpoint_pricing.py tests/security/test_provider_routing.py tests/integration/providers/test_route_authorization_once.py tests/integration/providers/test_failover.py tests/acceptance/test_qwen_gate.py -q

249 passed, 1 warning in 89.42s (0:01:29)
```

Ruff:

```text
uv run ruff check .

All checks passed!
```

Strict mypy:

```text
uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src

Success: no issues found in 297 source files
```

Qwen corpus generator and generated diff check:

```text
uv run python scripts/build_qwen_eval_corpus.py
git diff --exit-code -- evals/cases/qwen-fallback.jsonl evals/cases/qwen-fallback.manifest.json

exit 0; no generated corpus diff
```

Diff whitespace check:

```text
git diff --check

exit 0; no whitespace errors
```

Private-data checks:

```text
uv run python scripts/verify_private_data.py .

<git-index>/tests/contract/openai/test_task6_request_capture.py: credential-pattern
tests/contract/openai/test_task6_request_capture.py: credential-pattern
```

The full worktree scan fails on an existing unrelated OpenAI test fixture containing synthetic `sk-proj-...` strings. This repair did not modify that file.

Scoped fallback check over all changed/new repair files:

```text
rg -n --pcre2 '(?:sk-proj-|AKIA)[A-Za-z0-9_-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----' <changed/new repair files>

changed-file private-data pattern scan: PASS
```

## Changed files

- `apps/core/src/tuntun_core/adapters/qwen/client.py`
- `apps/core/src/tuntun_core/services/providers/evaluation_gate.py`
- `apps/core/src/tuntun_core/services/providers/fallback.py`
- `apps/core/src/tuntun_core/services/providers/qwen_activation.py`
- `apps/core/src/tuntun_core/services/providers/qwen_evaluation_evidence.py`
- `apps/core/src/tuntun_core/services/providers/route_authorization.py`
- `apps/core/src/tuntun_core/services/providers/router.py`
- `evals/scorers/provider_comparison.py`
- `tests/acceptance/test_qwen_gate.py`
- `tests/fixtures/provider_routes.py`
- `tests/integration/providers/test_failover.py`
- `tests/integration/providers/test_route_authorization_once.py`
- `tests/security/test_provider_routing.py`
- `tests/security/test_qwen_endpoint_pricing.py`
- `tests/security/test_qwen_privacy.py`

No integration/main/README or unrelated worktrees were modified.

## Residual real-world gates

- No live provider calls were made.
- Qwen remains disabled unless real current owner/workspace/model/pricing/FX/terms/source/health/evaluation evidence exists.
- This repair adds production seams for persisted evidence and authoritative derived gate state, but it does not invent live external Qwen/OpenAI evaluation receipts.
- Full private-data scan is not clean because of an unrelated pre-existing OpenAI contract test fixture; changed repair files passed a bounded forbidden-pattern scan.
- No merge was performed.

## Repair addendum — 2026-09-06 exact Qwen authority hardening

Implementation commit: `9db401e` (`Harden Qwen fallback authority`).

### Scope repaired

- Replaced caller-supplied Qwen evaluation metric rows with server-side row assembly from durable provider call, usage receipt, latency receipt, scorer receipt, request/case/model/snapshot/cost, reservation, and settled ledger records.
- Split the fallback gate’s shared sanitized-input/redaction commitment from provider-specific OpenAI/Qwen wire request commitments; the routing proof now uses the real OpenAI and Qwen wire builders.
- Bound Qwen fallback claims exactly to request id, attempt id, budget reservation id, authorization id, authorization nonce, household/subject/session/turn, model, provider wire commitment, shared sanitized-input commitment, claim id, and expiry.
- Made pending Qwen fallback claims one-shot: route authorization consumes `qwen:claimed` into `qwen:authorized`, and second/direct Qwen authorization during the same claim window fails closed.
- Removed legacy signed-boolean Qwen gate state as an activation path; runtime activation now requires the authoritative derived gate source.
- Persisted and verified the complete canonical `QwenEvaluationReportV1` body, cross-bound to activation authority fields.
- Generated and checked in the canonical Qwen scorer manifest consumed by activation/scoring.
- Added adapter-local rejection for Qwen `memory_data` input before gateway/network invocation.

### Files changed

- `apps/core/src/tuntun_core/adapters/qwen/client.py`
- `apps/core/src/tuntun_core/services/privacy/route_receipts.py`
- `apps/core/src/tuntun_core/services/providers/attempts.py`
- `apps/core/src/tuntun_core/services/providers/call_repository.py`
- `apps/core/src/tuntun_core/services/providers/evaluation_gate.py`
- `apps/core/src/tuntun_core/services/providers/fallback.py`
- `apps/core/src/tuntun_core/services/providers/qwen_activation.py`
- `apps/core/src/tuntun_core/services/providers/qwen_evaluation_evidence.py`
- `apps/core/src/tuntun_core/services/providers/route_authorization.py`
- `apps/core/src/tuntun_core/services/providers/route_verifier.py`
- `apps/core/src/tuntun_core/services/providers/router.py`
- `evals/cases/qwen-fallback.scorer-manifest.json`
- `evals/scorers/provider_comparison.py`
- `packages/contracts/fixtures/v1/provider.json`
- `packages/contracts/fixtures/v1/speech.json`
- `packages/contracts/openapi/admin-v1.yaml`
- `packages/contracts/schema/v1/contracts.schema.json`
- `packages/contracts/src/tuntun_contracts/provider.py`
- `packages/testing/src/tuntun_testing/fake_providers.py`
- `scripts/build_qwen_eval_corpus.py`
- `tests/acceptance/test_qwen_gate.py`
- `tests/contract/test_provider_route_binding.py`
- `tests/contract/test_v1_types_and_ports.py`
- `tests/integration/providers/test_failover.py`
- `tests/integration/providers/test_route_authorization_once.py`
- `tests/security/test_provider_routing.py`
- `tests/security/test_qwen_endpoint_pricing.py`
- `tests/security/test_qwen_privacy.py`

### Red evidence captured before repair

```text
uv run pytest tests/security/test_qwen_privacy.py::test_qwen_adapter_rejects_memory_data_even_with_valid_qwen_route -q

FAILED: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_caller_selected_qwen_during_claim_window -q

FAILED: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest tests/security/test_provider_routing.py::test_legacy_signed_gate_state_receipt_cannot_enable_qwen -q

FAILED: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest tests/acceptance/test_qwen_gate.py::test_sql_qwen_evaluation_evidence_rejects_caller_supplied_metric_rows_without_durable_records -q

FAILED: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest tests/security/test_qwen_endpoint_pricing.py::test_sql_evaluation_report_store_rejects_legacy_receipt_without_full_report_body -q

FAILED: DID NOT RAISE <class 'PermissionError'>
```

```text
uv run pytest tests/acceptance/test_qwen_gate.py::test_checked_in_qwen_scorer_manifest_is_the_scoring_manifest_consumed_by_activation -q

FAILED: FileNotFoundError: evals/cases/qwen-fallback.scorer-manifest.json
```

```text
uv run pytest tests/security/test_provider_routing.py::test_qwen_fallback_gate_uses_shared_sanitized_input_not_provider_wire_commitment -q

FAILED: TypeError: AttemptTemplate.__init__() got unexpected keyword argument 'sanitized_input_commitment'
```

### Green verification evidence

```text
uv run pytest tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_direct_qwen_request_even_with_activation_binding tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_rejects_caller_selected_qwen_during_claim_window tests/integration/providers/test_route_authorization_once.py::test_sql_route_authorization_consumes_exact_qwen_fallback_claim_once -q

3 passed, 2 warnings in 3.55s
```

```text
uv run pytest tests/security/test_qwen_privacy.py tests/security/test_provider_routing.py tests/integration/providers/test_failover.py -q

79 passed, 1 warning in 42.01s
```

```text
uv run pytest tests/acceptance/test_qwen_gate.py -q

44 passed, 1 warning in 36.15s
```

```text
uv run pytest tests/security/test_qwen_endpoint_pricing.py -q

60 passed, 1 warning in 28.16s
```

```text
uv run pytest tests/integration/providers/test_route_authorization_once.py -q

74 passed, 2 warnings in 227.76s (0:03:47)
```

```text
uv run pytest tests/security/test_qwen_privacy.py tests/security/test_provider_routing.py tests/integration/providers/test_failover.py tests/security/test_qwen_endpoint_pricing.py tests/integration/providers/test_route_authorization_once.py tests/acceptance/test_qwen_gate.py -q

257 passed, 1 warning in 146.16s (0:02:26)
```

```text
uv run pytest tests/contract/test_dependency_direction.py::test_domain_services_and_workflows_do_not_import_adapters tests/contract/test_provider_route_binding.py::test_private_envelope_rejects_subject_and_qwen_binding_mismatches tests/contract/test_v1_types_and_ports.py::test_route_authorization_is_attempt_and_purpose_specific -q

3 passed, 1 warning in 3.72s
```

```text
uv run pytest tests/contract -q

655 passed, 3 skipped, 1 warning in 296.31s (0:04:56)
```

Contract generator checks:

```text
uv run python scripts/generate_schemas.py --check

exit 0
```

```text
uv run python scripts/generate_contract_fixtures.py --check

exit 0
```

```text
uv run python scripts/generate_openapi.py --check

exit 0
```

Qwen evaluation manifest generator:

```text
uv run python scripts/build_qwen_eval_corpus.py

exit 0
```

Ruff:

```text
uv run ruff check .

All checks passed!
```

Touched-file Ruff format check:

```text
uv run ruff format --check <23 touched Python files>

23 files already formatted
```

Strict mypy:

```text
uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src

Success: no issues found in 297 source files
```

Whitespace check:

```text
git diff --check

exit 0; no whitespace errors
```

Private-data checks:

```text
uv run python scripts/verify_private_data.py .

<git-index>/tests/contract/openai/test_task6_request_capture.py: credential-pattern
tests/contract/openai/test_task6_request_capture.py: credential-pattern
```

The full repository scan still fails on the pre-existing, unmodified OpenAI contract fixture noted above. This repair did not modify that file.

Scoped changed-file scan using a temporary mirror of only the changed repair files:

```text
uv run python scripts/verify_private_data.py /private/tmp/qwen-repair-private-scan.f0s2N9

private-data scan: PASS
```

Temporary mirror `/private/tmp/qwen-repair-private-scan.f0s2N9` was removed after the passing scan.

Whole-repo Ruff format check was also attempted and reported unrelated pre-existing formatting drift outside this repair. To avoid broad formatting churn, the repair files were formatted and verified with the touched-file Ruff format check above.

### Remaining concerns

- No live external provider calls were made; Qwen remains default-disabled and requires real, current owner/workspace/model/pricing/FX/terms/source/health/evaluation authority before activation.
- The full repository private-data scan remains blocked by the existing unmodified `tests/contract/openai/test_task6_request_capture.py` credential-pattern fixture. Changed repair files passed the scanner in isolation.
- No merge was performed.
