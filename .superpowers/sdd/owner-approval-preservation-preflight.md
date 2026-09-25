# Approval whole-increment preservation preflight

2026-09-22. Read-only preservation audit while Task6 reader author owns the
mutable implementation and sole Python/SQL lane. This is not final acceptance.

## Original before-image reconciliation

All 42 currently changed original-dirty paths now have exact original beforecopies:
the four previously missing images are in approval-dependency-before, freshly
verified d43b0a. The full review map includes 95 code/test/contract paths:
44 original-dirty, 11 originally clean tracked, and 40 new paths. All 55 existing
paths have an exact beforecopy. The eleven clean-tracked copies also match HEAD
bytes, and HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 (973b28).
See owner-approval-final-review-base-map.json, SHA1f101e95. New path provenance
combines the recorded complete original dirty/untracked inventory and HEAD tracked
inventory; absence from only one list is not treated as proof.

Current tracked/untracked name inventories (ffc80d/405980) add only the three
formal approval design/plan documents beyond the accepted/released code manifest.
The Git index is empty (6ee939). Final after-hashes/diff still await reader freeze.

## Current dirty-baseline comparison

The original dirty baseline contains 489 paths. Fresh hash command
5b56da exited 0: 489 hashed, 447 unchanged,
42 changed, 0 missing. All changed paths are in the
accepted approval/dependency increments or exact released reader existing paths.
There are 0 unexplained changes against that explicit allowlist.
Re-run after reader freeze; current graph is still mutable.

The prior narrow allowlist omitted three accepted dependency repairs:
- apps/core/src/tuntun_core/services/auth/owner_passkeys.py
- apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
- tests/unit/privacy/test_reconciliation_boundary.py

All three exactly match approval-dependency-accepted.sha256, fresh check8ff9cb
and explicit hashesb7f369. Root read approval-dependency-root-final.md completely
(c78f18), establishing provenance rather than assuming these changes are expected.

The dependency manifest itself retains two historical overlapping hashes:
- bootstrap/container.py: current644729b2 is the accepted closure12 version.
- test_production_owner_passkeys.py: current0e53f573 is accepted action-event
  Task4/integrated version. Root read its full report432a55 and integrated
  root-finalc8fedb; later accepted manifests agree625b70.

No source was restored, no historical manifest silently rewritten. This audit
does not cover new paths or prove all originally clean tracked paths unchanged;
the final before-relative review must include those and exact beforecopy lineage.
The read/run-only test_owner_app_composition.py remains outside the change allowlist.

Current changed original-dirty paths:
- apps/admin/src/api/generated/admin-v1.ts
- apps/admin/src/api/owner-console-client.test.ts
- apps/admin/src/api/owner-console-client.ts
- apps/admin/src/app.test.tsx
- apps/admin/src/app.tsx
- apps/admin/src/i18n.test.ts
- apps/admin/src/i18n.ts
- apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
- apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
- apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
- apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
- apps/core/src/tuntun_core/bootstrap/action_memory.py
- apps/core/src/tuntun_core/bootstrap/container.py
- apps/core/src/tuntun_core/bootstrap/owner_mutations.py
- apps/core/src/tuntun_core/bootstrap/owner_read_views.py
- apps/core/src/tuntun_core/services/actions/executor.py
- apps/core/src/tuntun_core/services/actions/validator.py
- apps/core/src/tuntun_core/services/auth/local.py
- apps/core/src/tuntun_core/services/auth/owner_passkeys.py
- apps/core/src/tuntun_core/services/identity/revocation_handlers.py
- apps/core/src/tuntun_core/services/identity/runtime.py
- apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
- packages/contracts/openapi/admin-v1.yaml
- tests/contract/test_owner_admin_dtos.py
- tests/contract/test_owner_api_lifecycle_dtos.py
- tests/contract/test_owner_api_openapi.py
- tests/integration/actions/test_action_repository.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/identity/test_production_container_wiring.py
- tests/integration/memory/test_child_memory_consent_revocation.py
- tests/integration/memory/test_child_memory_decisions.py
- tests/integration/memory/test_sql_memory.py
- tests/integration/storage/test_migrations.py
- tests/integration/storage/test_owner_overview_snapshots.py
- tests/integration/storage/test_production_owner_passkeys.py
- tests/integration/test_owner_offline_http.py
- tests/integration/test_owner_overview_http.py
- tests/integration/test_owner_privacy_http.py
- tests/integration/test_owner_reachy_access_http.py
- tests/unit/actions/test_executor.py
- tests/unit/api/test_owner_read_composition.py
- tests/unit/privacy/test_reconciliation_boundary.py
