# Root verification — child proposal authority

## Baseline before implementation

`.venv/bin/python -m pytest -q tests/integration/memory/test_sql_memory.py tests/unit/providers/test_output_validator.py --tb=short`

100 passed,1 inherited LangChainPendingDeprecationWarning in20.12s.
This is baseline evidence, not new-code acceptance.

## Frozen packaging portion

`.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_proposal_authority_head --tb=short`

9 passed,1 inherited LangChainPendingDeprecationWarning in0.74s.
Exit0. These nine overlap the packager's eight-plus-one; do not add them together.
Only source packaging/graph assertions; no wheel build/install or installed-state
verification. Runtime authoring remains active and is not yet accepted.

`git diff --check` at this checkpoint returned exit0. Final hashes/checks pending.

## Root integration batch A

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/property/test_memory_proposal_fuzz.py tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/identity/test_production_container_wiring.py::test_production_container_builds_against_head_migrated_sqlcipher_database tests/integration/storage/test_durable_face_liveness.py::test_storage_and_public_audit_retain_no_observations_or_raw_binding tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write tests/integration/storage/test_owner_action_sessions.py::test_downgrade_refuses_admin_backed_proposals tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities --tb=short
```

105 passed,1 inherited LangChain warning in39.21s. Exit0.
Includes actual in-process production capture and the accepted complete offline
guest PTT rehearsal; no real installed/Reachy/provider/credential access.

## Root integration batch B

```sh
.venv/bin/python -m pytest -q tests/unit/memory/test_child_authority.py tests/unit/providers/test_output_validator.py tests/integration/storage/test_owner_backup_page_index.py tests/integration/data_lifecycle/test_export_delete.py::test_sql_memory_export_requires_guardian_and_child_durable_consent tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_final_body_revalidation_rechecks_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_memory_body_authorization_uses_detached_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_child_memory_requires_current_guardian_consent --tb=short
```

91 passed,1 inherited LangChain warning in2.85s. Exit0.

These two batches and the earlier9source-only checks are205distinct selected
root cases. Do not add the baseline100 or agent runs to this total.
The main worker was completing static checks/reporting during these batches;
final hash freeze and independent reviews are still required before acceptance.

## Review-fix verification on frozen task-1-v3

All 23 package hashes match after the fix lead's source/test freeze. Root reran
Ruff check and format check over all 19 Python files in task-1-v3-hashes.json:
all checks passed, 19 already formatted. The same four-source strict mypy command
above passes, retaining the existing unused LocalAuthentication override note.

The final combined root selection was:

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/property/test_memory_proposal_fuzz.py tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/identity/test_production_container_wiring.py::test_production_container_builds_against_head_migrated_sqlcipher_database tests/integration/storage/test_durable_face_liveness.py::test_storage_and_public_audit_retain_no_observations_or_raw_binding tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write tests/integration/storage/test_owner_action_sessions.py::test_downgrade_refuses_admin_backed_proposals tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities tests/unit/memory/test_child_authority.py tests/unit/providers/test_output_validator.py tests/integration/storage/test_owner_backup_page_index.py tests/integration/data_lifecycle/test_export_delete.py::test_sql_memory_export_requires_guardian_and_child_durable_consent tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_final_body_revalidation_rechecks_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_profile_export_memory_body_authorization_uses_detached_child_consent tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_export_child_memory_requires_current_guardian_consent tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/integration/storage/test_migrations.py --tb=short
```

Result: **339 passed, 1 failed, 1 inherited warning in 69.99s**, exit1. The sole
failure was the complete offline guest PTT test: SESSION_TIMEOUT rather than
COMPLETED at its outcome assertion. This is not a green combined run. An independent
agent's SQLCipher suite was active during the beginning of the run; contention is
only a hypothesis, not an established cause.

Immediate unchanged isolated diagnostic:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities --tb=short
```

Result: **1 passed, 1 inherited warning in 3.68s**, exit0. No source or test
changes, timeout increases or production guard relaxation were made. The same
original test-order prefix through this guest node is being rerun without another
SQL suite, and a separate read-only diagnosis is inspecting the exact deadline.
Task rereview proceeds independently; final integrated acceptance remains pending.

### Same-order prefix rerun

Reran the exact combined command prefix above ending at
`tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities --tb=short`,
without another SQL test suite active. **143 passed, 1 inherited warning in49.33s**,
exit0. The original combined run's remaining197 cases had already passed after
the guest node. Thus all340 distinct selected cases have passing evidence on the
same frozen source, but the original340-case invocation was not fully green and
its intermittent timeout remains disclosed. Do not add overlapping runs together.

Preservation audit:190/206 prior dirty files byte-identical;16 planned overlaps;
7 added paths;213 current dirty paths. HEAD unchanged and index empty. All4 accepted
installed-loop and all19 accepted memory-read-contract hashes unchanged; all23
task-1-v3 hashes match after testing. `git diff --check` exit0. No installs or
real-system checks were performed. Final integrated review is still required.

## Final integrated acceptance

Task1 rereview and final integrated review are Approved; no Critical/Important
finding remains. The final reviewer independently checked all23 final-v1 hashes,
190 unchanged baseline paths, unchanged HEAD and empty index. Retained Minor
observations are the unexplained one-off guest timeout and inherited diagnostic
noise, with no pristine/full-project/physical-readiness claim.

Final-v2 is the reviewed final-v1 package plus only the plan's four Task2 completion
checkboxes. All23 final-v2 hashes match; priorloop4/memoryread19 hashes remain intact.
Fresh final audit still reports190 unchanged,16authorized overlaps,7added,total213,
HEAD unchanged/index empty; whitespace check passes. Checkpoint, progress ledger,
delivery-scope report and outer RECOVERY_HANDOFF.md are updated. Existing named
linked worktree is preserved; no Git mutation or cleanup is authorized/performed.
No required work remains within pending capture. Full goal stays active because
real child approval/record/read capabilities and actual home readiness are separate
unfinished work.

## Static checks on provisional task-1-v1 package

Ran `.venv/bin/ruff check` and `ruff format --check` over the19Python files
listed in task-1-v1-hashes.json: all checks passed;19alreadyformatted.

`.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py apps/core/migrations/versions/0019_child_memory_proposal_auth.py`

Success:noissues in4sourcefiles. Existing unused LocalAuthentication override
note remains. This does not claim bootstrap or alltest strict typing.

All23task-1-v1 hashes match current files after these checks. This package is
provisional until the main implementer confirms freeze and supplies its report.
