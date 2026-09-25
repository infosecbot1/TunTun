# Frozen accounting diff provenance audit — 2026-09-23

Root independently compared each exact changed-file section of the frozen
`search-revocation-accounting-review.diff` (SHA-256
`c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea`)
with read-only `diff -u -L a/<path> -L b/<path> <before> <current>` output.
Trailing final newline normalization only; no substantive normalization.
At that audit checkpoint all 35 exact sections matched; zero failures/truncations.
Exit1 from diff means differences found, not a failed comparison. This record
persists the already-observed per-path results; it does not claim that files
remain unchanged after subsequent authorized review corrections.

These are source provenance checks, NOT runtime or full accounting acceptance.
The unchanged expiry test has a captured baseline but no diff section.
`tests/identity_support.py` older-reference appendix was deliberately excluded:
its exact pre-accounting dirty bytes were not captured. The two ordinary search
test omissions are covered separately by known-hash-verified reconstructed
baselines and a forthcoming supplemental diff. Neither is silently included
in the 35/35 result.

| Changed path | Captured baseline | Exact section match |
| --- | --- | --- |
| `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py` | `.superpowers/sdd/search-revocation-accounting-before/apps__core__src__tuntun_core__adapters__sqlcipher__identity_repositories.py` | yes |
| `apps/core/src/tuntun_core/bootstrap/container.py` | `.superpowers/sdd/search-revocation-accounting-before/apps__core__src__tuntun_core__bootstrap__container.py` | yes |
| `apps/core/src/tuntun_core/services/budget/guard.py` | `.superpowers/sdd/search-revocation-accounting-before/apps__core__src__tuntun_core__services__budget__guard.py` | yes |
| `apps/core/src/tuntun_core/services/budget/reconciler.py` | `.superpowers/sdd/search-revocation-accounting-before/apps__core__src__tuntun_core__services__budget__reconciler.py` | yes |
| `apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py` | `.superpowers/sdd/search-revocation-accounting-before/apps__core__src__tuntun_core__services__identity__subject_revocation_handlers.py` | yes |
| `scripts/release_ceremony_composition.py` | `.superpowers/sdd/search-revocation-accounting-before/scripts__release_ceremony_composition.py` | yes |
| `scripts/security_gate.py` | `.superpowers/sdd/search-revocation-accounting-before/scripts__security_gate.py` | yes |
| `tests/integration/identity/test_production_container_wiring.py` | `.superpowers/sdd/search-revocation-accounting-before/tests__integration__identity__test_production_container_wiring.py` | yes |
| `tests/integration/identity/test_subject_revocation_handlers.py` | `.superpowers/sdd/search-revocation-accounting-before/tests__integration__identity__test_subject_revocation_handlers.py` | yes |
| `tests/integration/search/test_search_revocation_accounting.py` | `.superpowers/sdd/search-revocation-accounting-before/tests__integration__search__test_search_revocation_accounting.py` | yes |
| `tests/unit/budget/test_settlement.py` | `.superpowers/sdd/search-revocation-accounting-before/tests__unit__budget__test_settlement.py` | yes |
| `tests/integration/actions/test_action_repository.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/actions/test_action_repository.py` | yes |
| `tests/integration/actions/test_external_execution.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/actions/test_external_execution.py` | yes |
| `tests/integration/data_lifecycle/test_export_delete.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/data_lifecycle/test_export_delete.py` | yes |
| `tests/integration/faults/state_boundary_support.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/faults/state_boundary_support.py` | yes |
| `tests/integration/identity/test_enrollment_sql.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/identity/test_enrollment_sql.py` | yes |
| `tests/integration/identity/test_local_authentication.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/identity/test_local_authentication.py` | yes |
| `tests/integration/identity/test_profile_consent_migration.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/identity/test_profile_consent_migration.py` | yes |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/memory/test_child_memory_proposal_authority.py` | yes |
| `tests/integration/storage/test_child_trial_consent.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/storage/test_child_trial_consent.py` | yes |
| `tests/integration/storage/test_enrolled_face_templates.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/storage/test_enrolled_face_templates.py` | yes |
| `tests/integration/storage/test_family_consent_release_runtime.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/storage/test_family_consent_release_runtime.py` | yes |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | `.superpowers/sdd/accounting-caller-slice-a-before/tests/integration/storage/test_owner_approval_evidence_producers.py` | yes |
| `tests/integration/storage/test_owner_consent_views.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_consent_views.py` | yes |
| `tests/integration/storage/test_owner_memory_mutations.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_memory_mutations.py` | yes |
| `tests/integration/storage/test_owner_metadata_views.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_metadata_views.py` | yes |
| `tests/integration/storage/test_owner_profile_mutations.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_profile_mutations.py` | yes |
| `tests/integration/storage/test_owner_profile_results.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_profile_results.py` | yes |
| `tests/integration/storage/test_owner_read_runtime.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_read_runtime.py` | yes |
| `tests/integration/storage/test_owner_recovery_runtime.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_owner_recovery_runtime.py` | yes |
| `tests/integration/storage/test_production_owner_passkeys.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_production_owner_passkeys.py` | yes |
| `tests/integration/storage/test_profile_persona_version_coherence.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/storage/test_profile_persona_version_coherence.py` | yes |
| `tests/integration/test_owner_provider_budget_http.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/integration/test_owner_provider_budget_http.py` | yes |
| `tests/security/test_persisted_suppression_receipts.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/security/test_persisted_suppression_receipts.py` | yes |
| `tests/security/test_recovery.py` | `.superpowers/sdd/accounting-caller-slice-b-before/tests/security/test_recovery.py` | yes |

