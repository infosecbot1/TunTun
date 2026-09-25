# Owner approval lifecycle observation — final gate rerun

FINAL UPDATE 2026-09-22:70760 is TERMINAL f4396c,exit0,2883 passed,
2warnings in1248.09s. Full123 posthash check6612d1 matches. Combined71 modules
2931 passes. Root reconciliation/acceptance is owner-approval-source-acceptance.md.
No live approval process remains; original timeout cause still unexplained.

2026-09-22. Prepared after independent diagnostic source review and exact123-input
verification c34bb8. Manifest `owner-approval-lifecycle-root-inputs.sha256`
SHA256 cbc5b744cda34835b0847b5a647c98d03949f286206b2aac9d0dc3a9112d46aa.
Full scope remains71 Python modules (69+1+1),95 static paths and39 strict
production paths; this is NOT full Phase1 or installed/live acceptance.

The original full69 failed at an unchanged2-second startup barrier. Its cause is
unestablished. Test-local stage/task/worker observation is independently reviewed;
it preserves all assertions. No production repair is claimed. Diagnostic prefix
runs cannot replace this complete unabridged gate.

## Execution ownership

At document creation the diagnostic agent owns sole Python/SQL; LIVE52775 runs
the full collection/prefix execution discriminator. Root has NOT executed the
commands below. Root must obtain an explicit terminal result and lane release,
then run static and small gates before the full69 to avoid concurrent test load.
Do not run tests or edit their imported graph concurrently.

## Exact commands

### aggregate

```zsh
.venv/bin/python -m pytest tests/contract/test_dependency_direction.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/actions/test_owner_approval_action_history.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/api/test_owner_app_composition.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_consent_revocation.py tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_profile_revocation.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_end_to_end.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/storage/test_action_approval_revocation_history.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_privacy_views.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py tests/unit/actions/test_approval_closures.py tests/unit/actions/test_approval_evidence.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_executor.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_identity_provider.py tests/unit/actions/test_local_execution.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py tests/unit/api/test_owner_approval_projection.py tests/unit/api/test_owner_approval_tokens.py tests/unit/api/test_owner_mutation_coordinator.py tests/unit/api/test_owner_privacy_read.py tests/unit/api/test_owner_read_composition.py tests/unit/identity/test_enrollment.py tests/unit/identity/test_subject_revocation.py tests/unit/memory/test_direct_approval_history.py tests/unit/privacy/test_reconciliation_boundary.py tests/unit/providers/test_proposal_staging.py tests/unit/transactions/test_mutation_scope.py -q --tb=long --capture=tee-sys
```

### memory

```zsh
.venv/bin/python -m pytest tests/unit/memory/test_approval_history.py -q --tb=short
```

### e2e

```zsh
.venv/bin/python -m pytest tests/e2e/test_privacy_interrupt.py -q --tb=short
```

### ruff

```zsh
.venv/bin/ruff check apps/core/migrations/versions/0022_owner_approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/api/owner_admin_dtos.py apps/core/src/tuntun_core/api/owner_approval_projection.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/actions/local_execution.py apps/core/src/tuntun_core/services/actions/proposals.py apps/core/src/tuntun_core/services/actions/providers/identity.py apps/core/src/tuntun_core/services/actions/validator.py apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/services/identity/enrollment.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/services/identity/runtime.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/memory/approval_history.py apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py apps/core/src/tuntun_core/services/transactions/mutation_scope.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/identity_support.py tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/actions/test_owner_approval_action_history.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/api/test_owner_app_composition.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_action_approval_revocation_history.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/security/test_action_proposal_boundary.py tests/unit/actions/test_approval_closures.py tests/unit/actions/test_approval_evidence.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_executor.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_identity_provider.py tests/unit/actions/test_local_execution.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py tests/unit/api/test_owner_approval_projection.py tests/unit/api/test_owner_approval_tokens.py tests/unit/api/test_owner_mutation_coordinator.py tests/unit/api/test_owner_read_composition.py tests/unit/identity/test_enrollment.py tests/unit/identity/test_subject_revocation.py tests/unit/memory/test_approval_history.py tests/unit/memory/test_direct_approval_history.py tests/unit/privacy/test_reconciliation_boundary.py tests/unit/transactions/test_mutation_scope.py tests/e2e/test_privacy_interrupt.py
```

### format

```zsh
.venv/bin/ruff format --check apps/core/migrations/versions/0022_owner_approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/api/owner_admin_dtos.py apps/core/src/tuntun_core/api/owner_approval_projection.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/actions/local_execution.py apps/core/src/tuntun_core/services/actions/proposals.py apps/core/src/tuntun_core/services/actions/providers/identity.py apps/core/src/tuntun_core/services/actions/validator.py apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/services/identity/enrollment.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/services/identity/runtime.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/memory/approval_history.py apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py apps/core/src/tuntun_core/services/transactions/mutation_scope.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/identity_support.py tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/actions/test_owner_approval_action_history.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/api/test_owner_app_composition.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_action_approval_revocation_history.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/security/test_action_proposal_boundary.py tests/unit/actions/test_approval_closures.py tests/unit/actions/test_approval_evidence.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_executor.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_identity_provider.py tests/unit/actions/test_local_execution.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py tests/unit/api/test_owner_approval_projection.py tests/unit/api/test_owner_approval_tokens.py tests/unit/api/test_owner_mutation_coordinator.py tests/unit/api/test_owner_read_composition.py tests/unit/identity/test_enrollment.py tests/unit/identity/test_subject_revocation.py tests/unit/memory/test_approval_history.py tests/unit/memory/test_direct_approval_history.py tests/unit/privacy/test_reconciliation_boundary.py tests/unit/transactions/test_mutation_scope.py tests/e2e/test_privacy_interrupt.py
```

### openapi

```zsh
.venv/bin/python scripts/generate_openapi.py --check
```

## Strict and frontend evidence

The current change is confined to one test function. All39 production inputs
match the already passing strict gate48012/f3d028; no production byte changed.
Original exact strict command is retained in
`owner-approval-correction-root-verification.md`.

Root90d73a rechecked all49 frontend inputs unchanged, preserving the completed
484-test, TypeScript, ESLint and isolated Vite evidence for those exact bytes.
No browser or physical evidence is inferred.

## Outcomes

All listed root runtime commands were NOT RUN at creation. The updates below
record subsequent authoritative handles and results.

## Root execution started after diagnostic handoff

Diagnostic52775 ->1e939a exited0:442 passed,2441 diagnostic-only deselected,
1 warning,111.89s. Root read final report tail aa8515; report SHA256
2259f7685f53828320cabf6b27574635a5cb45fb9c12f62b3501c1904437df71.
All author runtime terminal; explicit lane release received. Root now owns sole
Python/SQL. No source edits or concurrent runtime.

Root command outcomes on exact manifest123:

- Ruff95:b8ff25 exit0,All checks passed.
- Format95:321481 exit0,95 files already formatted.
- Memory61683/af552f ->951344 exit0:36 passed,1 warning,0.72s.
- Privacy E2E69311/d4d48d ->bda899 exit0:12 passed,1 warning,3.78s.
- OpenAPI79140/a0662e ->d50605 exit0,no output.
- Fresh pre-aggregate123-input check818866:all match.
- Full unabridged69 aggregate LIVE70760/start7d12f4. No deselections. Current
  sole runtime handle. Await terminal and read full output before accepting.
  Do not edit its source graph or restart merely because output is quiet.

Both small-test warnings are the existing unsuppressed LangChain deprecation.
No new strict run is claimed; exact39 production bytes remain unchanged from
48012/f3d028. Full123-input postcheck remains required after aggregate terminal.

Latest exact aggregate observations: e69944 still live/passing2%; c2dc76 still
live/passing12%; e1265a still live after lifecycle witness and beyond14%.
Literal diagnostic in the full69 run: initial drain returned0.028957s;
second factory entered0.121935s; stop requested0.122029s; cancellation0.122310s;
drain finished0.124026s; lease release0.124319s; cleanup0.124835s;
releases=[(True,True,False)]. The target passed without any timeout/assertion
change. Full gate remains unfinished; original timeout cause remains unknown.
