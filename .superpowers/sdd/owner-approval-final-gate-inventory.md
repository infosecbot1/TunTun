# Owner approval Task 7 — final-gate inventory

## Root execution correction — 2026-09-22

The unchanged66-path default-mode union hit an import-name collision between the
action and memory test_approval_history modules (41993->c6e429,exit2). Importlib
mode conflicts with existing helper/plugin registration (92095->a4fce6 and
10430->59c6d6), so do not rewrite tests/config or delete caches to force it.
Run the identical union in two default-mode processes:65 paths plus the colliding
memory unit module. Every path remains included exactly once. The concrete final
commands/results are in owner-approval-root-final-verification.md. No coverage or
behavior requirement is removed; static87/strict36/OpenAPI remain unchanged.

2026-09-22. Read-only command inventory only. No import, collection, pytest, SQL,
Ruff, mypy, generator, Node, Git, network, build, or live operation was run. This
does not accept closure, reader, the whole increment, deployment, or home readiness.

## Controlling provenance

- Task 7 requires one final-byte run of the deduplicated union of every explicit
  Python gate in `owner-approval-read-plan-draft.md`, the formal display gate, the
  accepted component refinements, and the full child/direct/closure/reader gates.
- Accepted refinements used here are the display, integrated action-event,
  projection/snapshot, locator, child-memory, and direct-memory root-final reports.
  Closure is accepted by its root-final report; reader remains governed by its
  implementation brief because that full component is not yet accepted.
- The four fresh frontend-only commands are already recorded in
  `owner-approval-frontend-final-verification.md`; they are provenance, not evidence
  that the backend/final union passed.

## Accepted dependency-gate correction — 2026-09-22

Root fully read independent completeness audit2688b8ca (7330b4/a1595e).
The changed-file manifest alone was insufficient: the accepted dependency repair's
literal seven-module covering gate also controls Task7. Preserve the former61
test paths and add its missing five (one changed unit test plus four unchanged
covering modules). Add only the three missing changed Python paths to Ruff and
the two production paths to strict mypy. Totals are66/87/36. No gate has been
executed by this inventory update and no prior acceptance is broadened.

## Final Python test-path union

The union contains 66 unique paths after explicit root adjudications on 2026-09-22.
The never-created legacy-plan `test_owner_approval_history.py` is superseded by
the distributed modules mapped below, all already in this union. Full closure12
is now accepted (root256, independent final review e32ebb84); its memory-invalidation
coverage closes the last condition on that mapping. No actual replacement test is
removed. After final reader acceptance/freeze, the intended single command is:

```zsh
OWNER_APPROVAL_TEST_PATHS=(
  tests/contract/test_dependency_direction.py
  tests/contract/test_owner_admin_dtos.py
  tests/contract/test_owner_api_contract.py
  tests/contract/test_owner_api_dto_registry.py
  tests/contract/test_owner_api_lifecycle_dtos.py
  tests/contract/test_owner_api_openapi.py
  tests/integration/actions/test_action_repository.py
  tests/integration/actions/test_external_execution.py
  tests/integration/actions/test_owner_approval_action_history.py
  tests/integration/actions/test_owner_approval_identity_history.py
  tests/integration/api/test_owner_app_composition.py
  tests/integration/data_lifecycle/test_export_delete.py
  tests/integration/identity/test_consent_revocation.py
  tests/integration/identity/test_production_container_wiring.py
  tests/integration/identity/test_profile_revocation.py
  tests/integration/identity/test_subject_revocation_handlers.py
  tests/integration/memory/test_child_memory_consent_revocation.py
  tests/integration/memory/test_child_memory_decisions.py
  tests/integration/memory/test_child_memory_end_to_end.py
  tests/integration/memory/test_child_memory_proposal_authority.py
  tests/integration/memory/test_direct_memory_approval_history.py
  tests/integration/memory/test_sql_memory.py
  tests/integration/privacy/test_global_reconciliation_runtime.py
  tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
  tests/integration/storage/test_action_approval_revocation_history.py
  tests/integration/storage/test_child_memory_approval_locator_migration.py
  tests/integration/storage/test_migrations.py
  tests/integration/storage/test_owner_approval_event_storage.py
  tests/integration/storage/test_owner_approval_evidence_migration.py
  tests/integration/storage/test_owner_approval_evidence_producers.py
  tests/integration/storage/test_owner_approval_locator_compatibility.py
  tests/integration/storage/test_owner_approval_snapshots.py
  tests/integration/storage/test_owner_approval_views.py
  tests/integration/storage/test_owner_memory_mutations.py
  tests/integration/storage/test_owner_overview_snapshots.py
  tests/integration/storage/test_owner_privacy_views.py
  tests/integration/storage/test_owner_read_runtime.py
  tests/integration/storage/test_production_owner_passkeys.py
  tests/integration/test_owner_approval_http.py
  tests/integration/test_owner_offline_http.py
  tests/integration/test_owner_overview_http.py
  tests/integration/test_owner_privacy_http.py
  tests/integration/test_owner_reachy_access_http.py
  tests/security/test_action_proposal_boundary.py
  tests/security/test_action_proposal_crypto.py
  tests/unit/actions/test_approval_closures.py
  tests/unit/actions/test_approval_evidence.py
  tests/unit/actions/test_approval_history.py
  tests/unit/actions/test_approval_history_coordinator.py
  tests/unit/actions/test_coordinator.py
  tests/unit/actions/test_executor.py
  tests/unit/actions/test_external_coordinator.py
  tests/unit/actions/test_identity_provider.py
  tests/unit/actions/test_local_execution.py
  tests/unit/api/test_owner_approval_history_snapshot.py
  tests/unit/api/test_owner_approval_history_verifier.py
  tests/unit/api/test_owner_approval_projection.py
  tests/unit/api/test_owner_approval_tokens.py
  tests/unit/api/test_owner_privacy_read.py
  tests/unit/api/test_owner_read_composition.py
  tests/unit/identity/test_subject_revocation.py
  tests/unit/memory/test_approval_history.py
  tests/unit/memory/test_direct_approval_history.py
  tests/unit/privacy/test_reconciliation_boundary.py
  tests/unit/providers/test_proposal_staging.py
  tests/unit/transactions/test_mutation_scope.py
)
OWNER_APPROVAL_AGGREGATE_PATHS=()
for task_test_path in "${OWNER_APPROVAL_TEST_PATHS[@]}"; do
  if [[ "$task_test_path" != "tests/unit/memory/test_approval_history.py" ]]; then
    OWNER_APPROVAL_AGGREGATE_PATHS+=("$task_test_path")
  fi
done
.venv/bin/python -m pytest "${OWNER_APPROVAL_AGGREGATE_PATHS[@]}" -q --tb=short
.venv/bin/python -m pytest tests/unit/memory/test_approval_history.py -q --tb=short
```

Coverage reconciliation for the four late components:

- Child full gate contributes `test_approval_history.py`, child decisions/proposal
  authority, owner memory mutations, action history, and dependency direction.
- Direct full gate contributes direct pure/integration history, SQL memory, child
  decisions, evidence producers, owner memory mutations, and dependency direction.
- Closure full gate contributes approval closures, SQL memory, consent revocation,
  export/delete, overview snapshots, subject/profile revocation, child decisions,
  action revocation history, and dependency direction.
- Reader full gate contributes both new reader modules plus read composition/runtime,
  owner app composition, and all four direct HTTP callers.

## Exact Python static manifest

This is the 87-path union of the accepted Python manifests, including the
dependency repair, plus the exact reader audit paths. It is the scoped Ruff surface; it is not a
license to format any broader tree.

```zsh
OWNER_APPROVAL_STATIC_PATHS=(
  apps/core/migrations/versions/0022_owner_approval_evidence.py
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
  apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
  apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py
  apps/core/src/tuntun_core/api/owner_admin_dtos.py
  apps/core/src/tuntun_core/api/owner_approval_projection.py
  apps/core/src/tuntun_core/bootstrap/action_memory.py
  apps/core/src/tuntun_core/bootstrap/container.py
  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
  apps/core/src/tuntun_core/services/actions/approval_closure_port.py
  apps/core/src/tuntun_core/services/actions/approval_closures.py
  apps/core/src/tuntun_core/services/actions/approval_evidence.py
  apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
  apps/core/src/tuntun_core/services/actions/approval_history.py
  apps/core/src/tuntun_core/services/actions/executor.py
  apps/core/src/tuntun_core/services/actions/local_execution.py
  apps/core/src/tuntun_core/services/actions/proposals.py
  apps/core/src/tuntun_core/services/actions/providers/identity.py
  apps/core/src/tuntun_core/services/actions/validator.py
  apps/core/src/tuntun_core/services/auth/local.py
  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
  apps/core/src/tuntun_core/services/identity/revocation_handlers.py
  apps/core/src/tuntun_core/services/identity/runtime.py
  apps/core/src/tuntun_core/services/identity/subject_revocation.py
  apps/core/src/tuntun_core/services/memory/approval_history.py
  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
  apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
  apps/core/src/tuntun_core/services/transactions/mutation_scope.py
  tests/contract/test_owner_admin_dtos.py
  tests/contract/test_owner_api_lifecycle_dtos.py
  tests/contract/test_owner_api_openapi.py
  tests/integration/actions/test_action_repository.py
  tests/integration/actions/test_external_execution.py
  tests/integration/actions/test_owner_approval_action_history.py
  tests/integration/actions/test_owner_approval_identity_history.py
  tests/integration/api/test_owner_app_composition.py
  tests/integration/data_lifecycle/test_export_delete.py
  tests/integration/identity/test_production_container_wiring.py
  tests/integration/identity/test_subject_revocation_handlers.py
  tests/integration/memory/test_child_memory_consent_revocation.py
  tests/integration/memory/test_child_memory_decisions.py
  tests/integration/memory/test_direct_memory_approval_history.py
  tests/integration/memory/test_sql_memory.py
  tests/integration/storage/test_action_approval_revocation_history.py
  tests/integration/storage/test_migrations.py
  tests/integration/storage/test_owner_approval_event_storage.py
  tests/integration/storage/test_owner_approval_evidence_migration.py
  tests/integration/storage/test_owner_approval_evidence_producers.py
  tests/integration/storage/test_owner_approval_locator_compatibility.py
  tests/integration/storage/test_owner_approval_snapshots.py
  tests/integration/storage/test_owner_approval_views.py
  tests/integration/storage/test_owner_overview_snapshots.py
  tests/integration/storage/test_owner_read_runtime.py
  tests/integration/storage/test_production_owner_passkeys.py
  tests/integration/test_owner_approval_http.py
  tests/integration/test_owner_offline_http.py
  tests/integration/test_owner_overview_http.py
  tests/integration/test_owner_privacy_http.py
  tests/integration/test_owner_reachy_access_http.py
  tests/security/test_action_proposal_boundary.py
  tests/unit/actions/test_approval_closures.py
  tests/unit/actions/test_approval_evidence.py
  tests/unit/actions/test_approval_history.py
  tests/unit/actions/test_approval_history_coordinator.py
  tests/unit/actions/test_coordinator.py
  tests/unit/actions/test_executor.py
  tests/unit/actions/test_external_coordinator.py
  tests/unit/actions/test_identity_provider.py
  tests/unit/actions/test_local_execution.py
  tests/unit/api/test_owner_approval_history_snapshot.py
  tests/unit/api/test_owner_approval_history_verifier.py
  tests/unit/api/test_owner_approval_projection.py
  tests/unit/api/test_owner_approval_tokens.py
  tests/unit/api/test_owner_read_composition.py
  tests/unit/identity/test_subject_revocation.py
  tests/unit/memory/test_approval_history.py
  tests/unit/memory/test_direct_approval_history.py
  tests/unit/privacy/test_reconciliation_boundary.py
  tests/unit/transactions/test_mutation_scope.py
)
.venv/bin/ruff check "${OWNER_APPROVAL_STATIC_PATHS[@]}"
.venv/bin/ruff format --check "${OWNER_APPROVAL_STATIC_PATHS[@]}"
```

The strict production subset is 36 paths:

```zsh
OWNER_APPROVAL_PRODUCTION_PATHS=(
  apps/core/migrations/versions/0022_owner_approval_evidence.py
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
  apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
  apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py
  apps/core/src/tuntun_core/api/owner_admin_dtos.py
  apps/core/src/tuntun_core/api/owner_approval_projection.py
  apps/core/src/tuntun_core/bootstrap/action_memory.py
  apps/core/src/tuntun_core/bootstrap/container.py
  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
  apps/core/src/tuntun_core/services/actions/approval_closure_port.py
  apps/core/src/tuntun_core/services/actions/approval_closures.py
  apps/core/src/tuntun_core/services/actions/approval_evidence.py
  apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
  apps/core/src/tuntun_core/services/actions/approval_history.py
  apps/core/src/tuntun_core/services/actions/executor.py
  apps/core/src/tuntun_core/services/actions/local_execution.py
  apps/core/src/tuntun_core/services/actions/proposals.py
  apps/core/src/tuntun_core/services/actions/providers/identity.py
  apps/core/src/tuntun_core/services/actions/validator.py
  apps/core/src/tuntun_core/services/auth/local.py
  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
  apps/core/src/tuntun_core/services/identity/revocation_handlers.py
  apps/core/src/tuntun_core/services/identity/runtime.py
  apps/core/src/tuntun_core/services/identity/subject_revocation.py
  apps/core/src/tuntun_core/services/memory/approval_history.py
  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
  apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
  apps/core/src/tuntun_core/services/transactions/mutation_scope.py
)
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-final-mypy "${OWNER_APPROVAL_PRODUCTION_PATHS[@]}"
```

## Generator and frontend commands

The final-byte OpenAPI parity command remains pending with the backend freeze:

```sh
.venv/bin/python scripts/generate_openapi.py --check
```

The formal display plan's `--write` and `openapi-typescript` commands are generation
steps, not final acceptance checks; Task 7 calls for `--check` on final bytes.

Frontend-only verification is already fresh and separately recorded; do not infer a
backend pass or rerun merely to populate this inventory:

- From `apps/admin`: `node ../../node_modules/vitest/vitest.mjs run` — exit 0,
  17 files / 484 tests, provenance `50235 -> c8aeb3`.
- From worktree root: `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`
  — exit 0, provenance `55478 -> cd0391`.
- From worktree root: `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`
  — exit 0, provenance `95492 -> 002081`.
- From `apps/admin`: `node ../../node_modules/vite/bin/vite.js build --config vite.config.ts --outDir /private/tmp/tuntun-approval-final-build.HqjhA4`
  — exit 0, provenance `68839 -> 0d8062`; the expected fresh external-outDir warning
  was retained and no `emptyOutDir` override was used.

## Filesystem preflight and unresolved gates

- Test union: all 66 listed paths exist. Root explicitly superseded the never-created
  `tests/integration/storage/test_owner_approval_history.py` after full closure12
  acceptance. See `owner-approval-memory-closure-root-final.md` and the requirement
  mapping below; this is not runtime proof of the final union.
- Static manifest: all 87 paths exist, including the new reader source.
- The reader is implemented and undergoing its full storage/HTTP matrix; source
  is still author-owned, not frozen or accepted. Closure12 is accepted source/offline.
  Final-byte union, Ruff, mypy, and generator execution wait for reader acceptance
  and release of the sole Python/SQL lane.
- Path existence was checked only with filesystem reads. No claim is made about
  hashes, imports, collection, schema readiness, behavior, or live-handle status.

After reader is accepted, root should freeze exact bytes, confirm no owned test
handles remain, then run
the Python union, Ruff, format check, strict mypy, and OpenAPI check exactly once on
that final byte set. The independent final reviewer and preservation/hash audit
remain mandatory afterward; this inventory does not replace either.

## Missing legacy history-module supersession analysis

The Task 3 draft originally proposed one new integration module,
`tests/integration/storage/test_owner_approval_history.py`, for signed format-1
history verification plus real writer retention. Task 5 later referenced that same
planned module as an upstream history input. The path was never created because the
accepted implementation split its responsibilities across closed scalar
normalization, pure verification/support selection, two-stage SQL selection, pure
projection, and producer/writer integration modules. The current source confirms
that split at `owner_approval_history.py:323,361,403`,
`owner_approval_snapshots.py:207,313`, and
`owner_approval_projection.py:73`; there is no replacement monolith.

| Legacy-plan requirement | Actual replacement tests / nodes | Acceptance evidence and qualification |
|---|---|---|
| Reconstruct exact closed primitive history without authenticating or coercing it; preserve format-0 as unsupported and enforce candidate/support bounds. | `tests/unit/api/test_owner_approval_history_snapshot.py::test_each_closed_row_preserves_exact_typed_metadata` (`:166`), `::test_format_zero_normalizes_without_claiming_legacy_verification` (`:223`), `::test_candidate_and_support_caps_are_independent_inclusive_4096` (`:513`), `::test_one_over_either_independent_cap_fails` (`:519`), and exact commitment grammar (`:603`). | `owner-approval-history-normalization-root-final.md`: accepted closed normalization, fresh 201-pass pure gate. |
| Authenticate every format-1 request/event before using references; cross-match source identity/version/metadata; reconcile retained prepared/claim/receipt/grant/enrollment support; fail the whole set on missing, orphaned, tampered, cross-linked, or contradictory evidence; retain exact unsupported legacy limits. | `tests/unit/api/test_owner_approval_history_verifier.py::test_local_action_uses_signed_request_decision_and_exact_support` (`:352`), `::test_authenticated_stage_one_selection_is_exact_sorted_and_keeps_signed_ids` (`:602`), `::test_evidence_is_authenticated_before_payload_or_references_are_used` (`:769`), `::test_missing_or_orphan_evidence_never_returns_a_successful_subset` (`:791`), `::test_event_commitment_must_bind_the_exact_request_envelope` (`:800`), `::test_retained_original_grant_is_exact_or_may_be_absent` (`:842`), and full-draft commitment checks (`:1332`). | `owner-approval-history-verifier-root-final.md`: accepted complete pure verification/support selection, fresh 489-pass gate; explicitly excludes SQL and actual writers. |
| Load the full household candidate set and only authenticated support IDs through body-free, bounded, parameterized SQL; include inactive/elapsed rows; reject corruption, dangling relations, contradictions, and overflow instead of returning a subset. | `tests/integration/storage/test_owner_approval_snapshots.py::test_called_action_and_memory_stage_transfer_exact_typed_scalars` (`:399`), `::test_elapsed_request_and_inactive_actor_are_not_silently_dropped` (`:434`), `::test_reachable_evidence_corruption_denies_whole_snapshot` (`:453`), `::test_stage_one_candidate_limit_probes_overflow_without_prefix_success` (`:505`), `::test_sql_observer_positive_controls_then_body_free_read` (`:651`), `::test_reached_contradiction_is_selected_before_final_denial` (`:741`), and cumulative-support overflow (`:925`). | `owner-approval-projection-snapshot-root-final.md`: accepted selector with fresh 82-pass SQL gate, plus corrected verifier/projection 640-pass pure gate. |
| Produce deterministic finite history for all kinds/states; keep immutable human decisions ahead of later closures; preserve nullable historical review; fold only exact underlying-memory support; reject malformed rows before filtering/paging. | `tests/unit/api/test_owner_approval_projection.py::test_all_action_kinds_keep_signed_metadata_and_finite_copy` (`:237`), `::test_memory_lifecycle_and_unknown_signed_bands` (`:248`), `::test_original_approval_review_survives_deadline_and_later_observation` (`:280`), `::test_expiry_equality_and_nullable_known_historical_review` (`:288`), `::test_multiple_exact_support_actions_fold_without_overriding_memory_state` (`:303`), `::test_deterministic_ordering_over_input_permutations_and_namespaces` (`:402`), and whole-input rejection (`:435`). | `owner-approval-projection-snapshot-root-final.md`: projection and SQL snapshot component accepted; pagination/token/current-owner publication remains Task 6. |
| Prove request evidence comes from called staging writers and retains original bytes/time across retries; format-0 is never silently backfilled; failed/cancelled staging is atomic. | `tests/integration/storage/test_owner_approval_evidence_producers.py::test_real_production_five_kinds_capture_selected_rule_and_scope` (`:243`), `::test_real_underlying_memory_records_exact_facts_and_full_draft` (`:279`), `::test_retry_preserves_signed_bytes_and_original_time` (`:416`), `::test_retry_marker_integrity_and_legacy_no_backfill` (`:447`), and staging failure/cancellation (`:489,566`). | `owner-approval-evidence-producers-root-final.md`: accepted called request producers, fresh 288-pass covering gate and 112-pass compatibility gate. |
| Prove original action decisions use consumed authentication, survive later failure/closure, preserve first bytes on replay, and roll back with their caller transaction. | `tests/unit/actions/test_approval_history.py` semantic matrix (`:89-576`), `tests/integration/storage/test_owner_approval_event_storage.py` immutable pair/transaction matrix (`:160-1113`), and `tests/integration/actions/test_owner_approval_action_history.py` actual local/external/replay paths (`:97-395`). | `owner-approval-event-storage-root-final.md`: accepted 158-case SQL storage gate. `owner-approval-action-event-integrated-root-final.md`: accepted all four action-writer tasks with 679 distinct fresh cases. |
| Prove underlying memory decisions and expiry semantics through actual mutation owners: original grant time, exact request/version, eventless deadline expiry, immutable replay, corruption and rollback. | Child nodes in `tests/integration/memory/test_child_memory_decisions.py` (`:347,366,457,495,536,655,705,783`) and direct nodes in `tests/integration/memory/test_direct_memory_approval_history.py` (`:296,376,753,844,916,955,1055,1123,1228`). | `owner-approval-child-memory-event-root-final.md` and `owner-approval-direct-memory-event-root-final.md`: accepted source/offline with fresh final-byte root gates. |
| Prove subject-, consent-, and profile-driven invalidation preserves the first closure, excludes terminal decisions, and rolls back source plus evidence atomically. | Accepted actor-generation coverage is in `tests/integration/storage/test_action_approval_revocation_history.py` (`:159,330,378,396`). Authored consent closure nodes are in `tests/integration/memory/test_child_memory_consent_revocation.py` (`:858,898,943,990,1105,1160,1241`); profile coverage is assigned to `tests/integration/data_lifecycle/test_export_delete.py` by the full closure brief. | Actor-generation action closure is accepted by `owner-approval-action-event-integrated-root-final.md`. Consent/profile memory closure is accepted by `owner-approval-memory-closure-root-final.md`: root256 covering cases, author258 companion cases, clean independent review and frozen final bytes. |
| Task 5's dependency on verified history before projection. | The production chain is now explicit: `approval_history_snapshot_from_data` → `approval_history_support_selection` → `load_approval_support_data` → reconstructed snapshot → `verify_approval_history` → `project_approval_requests`. Its tests are the snapshot, verifier, SQL selector, and projection modules named above, all already present in the 66-path union. | Normalization, verifier, and projection/snapshot root-final reports accept these separate components. The future reader brief consumes exactly these interfaces and adds no replacement history test path. |

### Root adjudication — 2026-09-22

Full closure12 is accepted in `owner-approval-memory-closure-root-final.md`:
root final256 tests, author companion258, exact statics/strict, and independent
Spec/Quality Approved with the sole documentation Minor corrected. Subject,
consent and profile coverage includes real signed events, selected malformed-row
atomicity, actual cancellation and all four profile helper routes including the
cascade tombstone retry. This satisfies the final memory-invalidation condition
in the mapping above. Exactly the nonexistent planning filename was removed;
all distributed replacement modules remain. Final union execution is still pending
Task6, so no whole-increment pass is inferred.

This mapping was established by narrow source/test reads and accepted component
brief/root-final evidence only. No import, collection, pytest, SQL, Git, network, or
source/test change was performed.
