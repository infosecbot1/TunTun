# Child memory proposal authority compatibility audit

Read-only bounded audit against `docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md`. No tests were run. Findings are limited to the pending-capture composition, the interim child mutation closures, and directly affected fixtures/tests.

## Exact compatibility findings

### Production composition and callers

- The only production construction of `LocalMemoryProposalService` is `apps/core/src/tuntun_core/bootstrap/action_memory.py:664`. This is the one wiring point that must provide the production `identity_services.consents` authority and the already-created `PrivateCommitmentService(keys.action_parameters)` (`action_parameter_commitments`). `AssistantProposalStager` receives this same instance at line 690, so the real provider receipt -> current mapper -> stager -> proposal/authority transaction does not need another staging API.
- All other production/script consumers construct the enclosing runtime through `build_sqlcipher_action_memory_runtime`; none constructs `LocalMemoryProposalService` directly. The builder callers in `bootstrap/container.py`, `scripts/security_gate.py`, and `scripts/release_ceremony_composition.py` therefore need no signature change if the new dependencies remain internal to the builder.
- `tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades` already proves the query service receives the real consent service. Extend that composition assertion to the proposal service's consent and commitment dependencies. A positive child-capture test must use this production composition (or the same real builder), a real `ConsentService`, a real HMAC-valid receipt, the real mapper, and `AssistantProposalStager.stage`; the handcrafted `_ChildMemoryConsentVerifier` in `test_sql_memory.py` is suitable only for its existing read-boundary fixtures, not as proof of the new production capture path.
- Repository search found no production caller of `LocalMemoryProposalService.decide`. It is exposed on `ActionMemoryRuntime`, so the concrete method still needs the interim stored-profile denial. Existing decision tests are adult-profile tests and should remain valid.
- `MemoryRepositoryPort` and `MemoryProposalServicePort` need no API change: this increment changes concrete child semantics, not the adult method signatures.

### Existing tests that currently seed child records through the public writer

These ten call sites are fixture setup for read/export behavior, not evidence of a supported child approval path. Once `SqlMemoryRepository.create` denies K2/N1 they must seed legacy child rows through an explicitly named fixture-SQL helper (for example, `_insert_child_memory_record_fixture_sql`) that returns the expected `MemoryRecord`. Keep adult calls through the public repository so adult compatibility remains exercised.

`tests/integration/memory/test_sql_memory.py`:

- `test_memory_query_service_returns_empty_without_current_child_audience` (`repository.create` at line 1468)
- `test_memory_query_service_rechecks_child_audience_after_consent_verification` (line 1508)
- `test_memory_record_body_authorization_rechecks_authority_and_liveness` (line 1543)
- `test_memory_query_service_enforces_audience_and_child_consent` (child call at line 2279; the two adult calls at 2273 and 2276 should stay public)
- `test_memory_query_service_denies_consent_revoked_between_check_and_body_read` (line 2343)
- `test_memory_query_service_denies_tampered_child_consent_before_body_read` (line 2451)

`tests/integration/data_lifecycle/test_export_delete.py` uses the public `SqlMemoryRepository.create` inside `_create_lifecycle_memory` (line 1113). Only its four child callers need explicit fixture SQL; its many adult callers should continue through the public writer:

- `test_sql_memory_export_requires_guardian_and_child_durable_consent` (call at line 3117)
- `test_sql_profile_export_final_body_revalidation_rechecks_child_consent` (line 4784)
- `test_profile_export_memory_body_authorization_uses_detached_child_consent` (line 4893)
- `test_sql_profile_export_child_memory_requires_current_guardian_consent` (line 5142)

No existing test directly calls public `replace` or `delete` on a child record. Add focused negative K2 and N1 coverage for `create`, stored-child `replace`, and stored-child `delete`, with unchanged-row assertions. For replacement, test an adult-looking caller value against an actual stored child target so the guard is demonstrably based on stored target metadata. Add K2/N1 `LocalMemoryProposalService.decide` negatives that leave proposal status and memory rows unchanged. Existing adult create/replace/delete and decide tests should remain unchanged.

The fifteen direct test constructions of `LocalMemoryProposalService` are all in `tests/integration/memory/test_sql_memory.py`. They exercise adult staging/decision behavior. Keeping the new consent/commitment constructor dependencies optional but fail-closed when a child is encountered avoids mechanically rewriting those adult tests and matches the requirement that *child* staging requires configured authorities.

### Mutation surfaces that could bypass the bounded guard

- The only record insertion/update helpers are module-private `_insert_memory_record`, `_replace_memory_record`, and `_soft_delete_memory_record` in `memory_repository.py`. Outside their defining class, only `local_memory.py` imports the insert/replace helpers.
- `LocalMemoryProposalService.decide` mutates through `_apply_approved_memory_decision`, which calls `_insert_memory_record` / `_replace_memory_record`, and through `_delete_memory_from_approved_proposal`, which issues its own soft-delete SQL. The child denial must occur from the stored proposal/subject (and stored target for replace/delete) before any of these helpers run. Guarding only `SqlMemoryRepository` is insufficient.
- `SqlMemoryRepository.replace` must classify the existing row's stored `(household_id, subject_id)` before accepting the caller-supplied `ApprovedMemory`; `delete` already loads the stored subject and should apply the child denial there. This prevents a caller-selected subject from defining the policy result.
- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` has a separate direct soft-delete used by authorized profile/data lifecycle deletion. It cannot create or approve a record and does not undermine the pending-capture boundary.
- No other production import or call of the private record mutation helpers was found. Raw SQL in tests is acceptable only when clearly named as fixture seeding; it must not be presented as a successful approval path.

## Proportionate safe final verification

Use the existing environment only (`--offline --no-sync`); all selected database tests create disposable SQLCipher databases under pytest temporary directories.

1. Core behavior and compatibility:

   ```sh
   uv run --offline --no-sync pytest -q tests/integration/memory/test_sql_memory.py
   uv run --offline --no-sync pytest -q tests/integration/data_lifecycle/test_export_delete.py -k 'sql_memory_export_requires_guardian_and_child_durable_consent or sql_profile_export_final_body_revalidation_rechecks_child_consent or profile_export_memory_body_authorization_uses_detached_child_consent or sql_profile_export_child_memory_requires_current_guardian_consent'
   ```

2. Production wiring and real positive capture: run the exact new child-capture node plus:

   ```sh
   uv run --offline --no-sync pytest -q tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades
   ```

3. Migration/package head: run the dedicated new 0018 -> 0019 migration test module (or only its new node IDs if added to the large shared migration file), then the two bounded head checks:

   ```sh
   uv run --offline --no-sync pytest -q tests/unit/test_package_smoke.py
   uv run --offline --no-sync pytest -q tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head
   ```

   Preserve `test_owner_backup_page_index.py` as the historical 0017 -> 0018 transition; do not retarget it to 0019. Do not run `make core-wheel-smoke` for this bounded verification because it builds and installs into a temporary environment; `test_package_smoke.py` checks the updated Makefile and package inventory without that expansion.

4. Cheap model/flow regression, then one accepted offline production regression if desired:

   ```sh
   uv run --offline --no-sync pytest -q tests/property/test_memory_proposal_fuzz.py
   uv run --offline --no-sync pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities
   ```

The installed-guest selector is an offline disposable test despite its name; do not broaden to the installed/live suites. No listener, credential, provider, SSH, robot, VPN, or existing database is needed for this selection.
