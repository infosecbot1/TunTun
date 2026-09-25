# Owner backup list: root verification (in progress)

Baseline:171 dirty files copied/hashed before source edits. Existing linkedbranch
feat/live-cloud-production-composition, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09,
empty index. No installs/commits/real-system actions. Local dependency links and
baselineTS/123JS/38Python are in backup-view-start-checkpoint.md; not included in
new final verification counts below.

## Batch A: stable token/index/migration compatibility

After Task1 missing-slot correction (v2 hashes) and Task3 final code, root ran:

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py tests/unit/api/test_owner_profile_cursor.py tests/integration/storage/test_owner_backup_page_index.py tests/integration/storage/test_failed_backup_creation_migration.py tests/integration/storage/test_migrations.py tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/storage/test_durable_face_liveness.py::test_storage_and_public_audit_retain_no_observations_or_raw_binding tests/integration/storage/test_owner_action_sessions.py::test_downgrade_refuses_admin_backed_proposals tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write
```

Session87986 terminal, exit0:244passed,18.50s, one inherited LangChain pending
deprecation warning. No skips/failures. Selected tests inspected for process/network
side effects; root did not select fakeuv/scenario or full deploy tests. Task1v2 and
Task3 hashrecords must remain stable for this result to count as final. Independent
reviews still pending; passing tests alone do not accept the slice.

## Batch B: API/DTO contract and transport

```text
.venv/bin/pytest -q tests/contract/test_owner_backup_list_dtos.py tests/integration/api/test_owner_backup_list_routes.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py
```

Session47178 terminal, exit0:163passed,17.31s, one inherited LangChain warning,
no failures/skips. Disjoint from BatchA:407totaldistinctPython tests so far. Task2
frozenhashes in backup-view-task-2-hashes.json must remain stable. Independent
Task2 review is still pending; production SQL composition/UI acceptance not claimed.

## Batch C: SQL projection, neighboring metadata and installed offline conversation

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_views.py tests/integration/storage/test_owner_metadata_views.py tests/integration/test_installed_guest_ptt_offline.py
```

Session1464 terminal,exit0:122passed,48.64s,one inheritedLangChainwarning,no failures
or skips. Disjoint from A/B:529distinctPython tests. This includes full installed
offline guestPTT after0018; still notactualinstalled/hardware/provider readiness.
All3Task4files formatted. Source hashrecord backup-view-task-4-hashes.json frozen;
independentreview pending.

Task3test-only review correction now explicitly requires SEARCH with exactindex
in each queryplan. Root reran its2tests after correction:2passed0.77s,one inherited
warning; notadded to distincttotal because these replace the2BatchA index tests.
Session33013 terminal,also OpenAPI --check exited0. No production change inTask3v2.

Root strictmypy --strict --follow-imports=silent with MYPYPATH over6stablemodules
(token,4API,0018) passed; only existingunusedDarwinmoduleoverride note. Session58105
terminal. Root Ruff check overthese6passed.

## UI revision1: tests pass, review requires corrections

Session55553 terminal: TypeScript passed and4targetedJSfiles139tests passed4.87s,
no warnings. This is superseded as finalUIevidence by requiredfixes: observable
same-facadesession invalidation, publicDTO expiry/empty/none compatibility and
backuphandleminimum. Task5 implementer is correctingall3; do notclaimUIaccepted.

## Batch D: final production composition and current-authority regressions

```text
.venv/bin/pytest -q tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_profile_routes.py tests/integration/storage/test_production_owner_passkeys.py
```

Session33441 terminal, exit0:118 passed in61.27s, one inherited LangChain warning,
no failures/skips. Disjoint from A/B/C:647 distinct Python cases. Runtime revision2
opens randomized handles and checks exact expected UUID/state sets, so nonces
cannot disguise duplication. All six task reviews now Approved; integrated review
and final hash audit remain pending.

## Final UI and generated/static checks

Session83473 terminal, exit0: TypeScript noEmit passed; four targeted files142 JS
tests passed in5.42s. Includes same-facade observer regressions without App rerender,
late session outcomes, legacy public DTO compatibility and handle minimum.
Session19239 terminal, exit0: full scoped admin ESLint --max-warnings0 and Python
OpenAPI --check passed with no diagnostics. Session30039 terminal: Ruff check and
format --check over all28 changed Python files passed. Full42-file source review
package and frozen hashes created as backup-view-task-final-diff.md / -hashes.json.

One strict-mypy invocation used an incorrect migration path and stopped before
checking; corrected nine-file invocation and generated TypeScript byte comparison
are running. This was a command-path mistake, not a product/test failure.

Corrected session63222 exited0: strict mypy reports no issues in9 source files;
only the inherited unused LocalAuthentication module-override note. Session97473
exited0: OpenAPI TypeScript regenerated into a fresh temporary directory and is
byte-identical to apps/admin/src/api/generated/admin-v1.ts. No source regeneration
write or dependency install occurred during that comparison.

## Preservation guard

Root checked all latest task manifests and the final review manifest against disk:
42 unique reviewed files,42 final files,zero hash drift. Of171 prior dirty files,
147 are byte-identical;24 changed only within assigned/reviewed paths. Current
191 dirty paths exactly equal the union of the original baseline,42 reviewed paths,
and the two new spec/plan documents. No unexpected paths, missing paths, unauthorized
prior edits, staged changes or HEAD change. All accumulated earlier work preserved.

Linked worktree remains feat/live-cloud-production-composition. Git common dir is
Project_TunTun/.git, worktree gitdir ends worktrees/live-cloud-production-composition;
main merge-base is b6e4a1433c8a81739413bd55864d44adc7cd4a37. No cleanup, merge,
push, staging, commit or release is authorized/performed.

## Cross-task closure evidence

- Task1 key source: SqlOwnerBackupReader constructs the codec from the existing
  keys.profile.root_key/key_id. Bootstrap supplies the same key bundle, factory,
  household, clock and production auth object as metadata. No key-store I/O.
- Task2/4 query and shape: source selects only nine columns, fixed LIMIT101,
  household predicate and row-value cursor under DESC created_at/backup_id;
  validates all returned rows including sentinel. Public models preserve broad
  lifecycle compatibility, required-nullable summaries and non-null detail/restore.
- Current authorization: reader requires current authority inside its UoW before
  cursor/select; route still calls require_exact_owner_filtered_read_model, which
  post-await revalidates. BatchD exercises real credential/session revocation and
  publication denial through the backup route.
- Worker result is a tuple of bounded primitive nine-tuples, not dataclass pages
  or raw manifest JSON. Existing worker implementation/limits are unchanged.
- Source emits only six persisted writer states with explicit NULL expiry; public
  DTO/client accept their wider compatible state/band/expiry domain. No source
  verification/restore/detail implementation or privilege was added.
- Task3 tests demonstrate indexed SEARCH without temporary sort for both query
  forms and new0018 upgrade/downgrade. BatchA checks migration chain and source wheel
  inventory; no actual wheel build/install claimed.
- Task5 root browser/type/lint and generated drift checks passed on frozenv2.
  Integrated reviewer is checking cross-request low-level session invalidation as
  an additional concrete UI risk; do not claim final acceptance until reviewed.

All root test processes are terminal.647 Python and142 JS are distinct final
test counts, not a sum of repeated baseline/agent/review runs. No physical readiness,
real provider/recording, VPN/SSH, installed DB/Keychain access or app listener used.

## Final review repair verification (authoritative)

Only seven source/test files changed after final-v1: five admin client/test files
and the two storage reader/runtime tests. Backend production, migrations, API,
generated artifacts and all other35 files remain byte-identical to tested versions.
Root reran the complete four-file admin selection with TypeScript first:
session96402 exit0,147 JS passed in4.93s, no TS diagnostics. Scoped full admin
ESLint and git diff --check passed (session69109 exit0).

Root reran both modified Python test files:45 passed in16.67s with the inherited
LangChain warning. Ruff check passed; format check caught two multiline list
comprehensions in test_owner_read_runtime.py. Root ran Ruff format on that one
file; both modified files now pass Ruff check/format. Its seven runtime cases were
rerun after formatting. These45 cases replace already counted BatchC/D cases,
so final total is647 distinct Python and147 JS, not692 Python. No final skips.

Final integrated reviewer Approved, no remaining findings, explicitly including
the formatting-only delta. Original error-preserving observer regression, real
facade non-backup cleanup, stale old-client rejection, exact-once revisions,
failure rollback and full decoded order are covered. Final manifests are Task1-v2,
Task2,Task3-v2,Task4-v2,Task5-v3,Task6-v4 and complete final-v3.

Post-format session17352 exit0:7 runtime cases passed in5.16s with the inherited
warning. Final-v3 preservation guard passed after all source changes:42 stable
hashes,147/171 prior files byte-identical,24 authorized overlaps,191 expected paths,
empty index and unchanged HEAD. Full-slice offline acceptance complete; worktree
and branch retained as-is under the no-commit/no-release constraint. Full Phase1
goal remains active and incomplete. No test process remains running.
