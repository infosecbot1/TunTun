# Owner metadata legacy enrollment helper retirement Implementation Plan

> **For agentic workers:** ROOT alone applies Python and executes the reviewed change under the existing subagent-driven/executing-plan workflow. This source-only audit performed no Python/import/runtime/native/Git/network/source edit or cleanup. ROOT's artifact location and execution restrictions override skill defaults.

**Goal:** After the final six enrollment migrations are verified, remove only the unused legacy `_enrollment` helper without breaking cross-file users of the still-live legacy fixture.

**Architecture:** Keep `Clock`, `Runtime`, `runtime`, `_profile`, every current import and both accepted helpers unchanged. Delete one now-unreferenced raw-SQL seeding helper; do not migrate or silently replace any external fixture consumer.

**Tech Stack:** Read-only source/caller analysis, existing pytest fixture aliases, ROOT's already accepted thirteen-case selection and source-preservation checks.

## Global constraints and verdict

**Do not retire the whole legacy fixture.** Five other test modules import this module, two explicitly re-export its `runtime` fixture, two construct its `Clock`, and all five call its synchronous `_profile`. ROOT acknowledged these concrete callers. The safe scope is exactly `_enrollment`, conditional on the final six replacements and their verification.

Initial audit source: `7adddda7aee47e9206768d8d9cd540b05c3f02c5c376967555240c06dcb7c85a`. During this read-only audit ROOT applied tail13, producing the pre-format successor `cc09c814f3c193b820a42d03536bc5b919ab0c924e2d6cf699dd0a54e48de693`. This proposal was subsequently rechecked against ROOT's final formatted source **`090e2de800bfd33e4abb93ddab0960277e24ff66549316c4458575a0284203f1`** (68,059 characters). In that final source, exact-token `_enrollment` still occurs once, at its definition, no local test signature requests `runtime`, and all five external import/alias/caller sets below remain unchanged. The exact helper-deletion hunk is unchanged. This is source evidence only, not confirmation that ROOT's thirteen runtime cases have passed.

No native or full-builder caller count is reduced by this deletion: `_enrollment` contains no factory constructor, and the cross-file-used legacy fixture remains. Do not describe this as eliminating the shared legacy native lifetime.

## Caller evidence and fixture resolution

Repository Python-source search for `test_owner_metadata_views` found exactly these five importing files. Their concrete uses are:

| Importing file | Still-live dependency, with source lines at audit |
| --- | --- |
| `tests/integration/storage/test_owner_overview_views.py` | Import as `metadata_support` at 24; `metadata_runtime = metadata_support.runtime` at 28; `_profile` calls at 168, 195, 196. |
| `tests/integration/storage/test_owner_overview_snapshots.py` | Import as `support` at 63; `metadata_runtime = support.runtime` at 65; `_profile` calls at 223, 251, 264, 340, 623, 636. |
| `tests/integration/test_owner_overview_http.py` | Import at 39; `metadata_support.Clock()` at 107; `_profile` calls at 257, 258, 266, 284, 401. |
| `tests/integration/test_owner_search_http.py` | Import at 35; `metadata_support.Clock()` at 102; `_profile` call at 243. |
| `tests/integration/storage/test_owner_search_views.py` | Import at 32; `_profile` calls at 333, 342, 362, 363, 364, 419, 463. |

That is **two fixture aliases, two direct Clock constructions and 22 external `_profile` call expressions**, not 22 tests. No importing file refers to `_enrollment`, and no direct/wildcard import or string-based import of it from the metadata module was found. Searches included the full module name, its observed aliases and concrete attribute uses; unrelated similarly named enrollment helpers and historical Markdown proposals are not callers of this function.

The fixture aliases are material: the overview-view module has **18 definitions / 75 literal parameter cases** requesting `metadata_runtime`; the overview-snapshot module has **19 definitions / 43 cases** requesting it. These aliases reference the decorated fixture object itself, not an unused annotation. Its dependency is still `migrated_database`, resolved by `tests/integration/storage/conftest.py`, which declares that fixture. Root `tests/conftest.py` registers `tests.identity_support`; no conftest declares or redirects this `metadata_runtime` alias or removes its dependency. Repository configuration sets `testpaths = ["tests"]`, so these modules remain in normal discovery scope. There is no source basis for deleting the exported fixture because only its own module stopped requesting it.

The accepted alias `persona_metadata_runtime = consent_support.metadata_runtime` is different and must remain unchanged. It resolves the real accepted `lockout_case[identity_base]` view and its existing current-authority setup; do not point the external legacy aliases at it as a side effect.

### Names and imports that must remain

| Name/import | Concrete continuing reason |
| --- | --- |
| `Clock` | Legacy `runtime` constructs it; both HTTP modules also construct it directly. |
| `Runtime`, `dataclass` | Legacy fixture yields that exact dataclass; legacy `_profile` and `_metadata_sql` annotate it. |
| `runtime`, `pytest_asyncio`, `AsyncIterator` | Two external fixture aliases still depend on the existing decorated async generator and its unchanged finalizer. |
| `_profile` | All five external modules still call its synchronous raw-SQL interface. |
| `ec`, `build_test_task1_accounting_factory` | Still used by the cross-file-live legacy fixture's genuine setup and factory construction. |
| `task1_test_identity_keys` | Used by that fixture **and independently** by `test_real_child_approvals_keep_independent_schedules_then_real_expiry`; never remove the genuine approval dependency. |
| `replace` | Accepted cursor-key mutation test still changes actual profile keys/key IDs. Keep the existing combined dataclasses import. |
| `UUID`, `uuid4`, `timedelta`, `utc_storage`, `auth` | Still used by accepted helpers/tests and/or the retained legacy fixture/profile helper. |
| `owner_original`, canonical helpers, `Any`, SQLAlchemy `sa`, `ProfileCrypto` | Still used by accepted tests, observers, actual revocation and seeding. |

**No import deletion is warranted.** Keep `def _metadata_sql(rt: Runtime) -> list[str]` exactly as-is: `Runtime` remains defined, so its annotation is valid. This retirement does not need a new protocol, annotation broadening or a shim. Keep `_accepted_profile`, `_accepted_enrollment`, the accepted metadata fixture alias and both genuine persona/approval coverage definitions byte-identical.

## Single exact deletion

Modify only `tests/integration/storage/test_owner_metadata_views.py`. This hunk removes the complete 73-line legacy function plus its separators; it leaves the adjacent accepted helper untouched.

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_metadata_views.py
@@
-def _enrollment(
-    rt: Runtime,
-    subject: UUID,
-    *,
-    state: str = "approved",
-    modality: str = "face",
-    child: bool = True,
-    days: int = 180,
-    offset: int = 0,
-    linked: bool = True,
-) -> tuple[UUID, UUID, UUID]:
-    enrollment, template, consent = uuid4(), uuid4(), uuid4()
-    created = auth._NOW + timedelta(seconds=offset)
-    expiry = created + timedelta(minutes=10)
-    closed = expiry if state == "expired" else created + timedelta(minutes=1)
-    with rt.engine.begin() as tx:
-        tx.exec_driver_sql(
-            "INSERT INTO consent_receipts (id,household_id,subject_id,actor_id,guardian_id,"
-            "guardian_generation,purpose,granted,policy_version,disclosure_version,commitment_key_id,"
-            "receipt_hmac,created_at,expires_at) "
-            "VALUES(?,?,?,?,NULL,NULL,?,1,'p','d','k',?,?,NULL)",
-            (
-                str(consent),
-                str(rt.household),
-                str(subject),
-                str(rt.owner),
-                modality,
-                b"c" * 32,
-                utc_storage(created),
-            ),
-        )
-        tx.exec_driver_sql(
-            "INSERT INTO enrollment_sessions (id,subject_id,modality,state,auth_receipt_id,"
-            "consent_receipt_id,reenrollment_days,created_at,expires_at,closed_at,"
-            "synthetic_template_id) "
-            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
-            (
-                str(enrollment),
-                str(subject),
-                modality,
-                state,
-                str(uuid4()),
-                str(consent),
-                days,
-                utc_storage(created),
-                utc_storage(expiry),
-                utc_storage(closed) if state in {"approved", "cancelled", "expired"} else None,
-                str(template) if linked else None,
-            ),
-        )
-        if linked:
-            tx.exec_driver_sql(
-                "INSERT INTO biometric_templates (id,subject_id,modality,model_version,ciphertext,"
-                "nonce,wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at,"
-                "enrollment_session_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,?)",
-                (
-                    str(template),
-                    str(subject),
-                    modality,
-                    str(template),
-                    b"not-read",
-                    b"not-read",
-                    b"not-read",
-                    "not-read",
-                    str(consent),
-                    utc_storage(created),
-                    utc_storage(closed + timedelta(days=365))
-                    if child and state == "approved"
-                    else None,
-                    str(enrollment),
-                ),
-            )
-    return enrollment, template, consent
-
-
 async def _accepted_enrollment(
*** End Patch
```

### ROOT's bounded application gates

- [ ] Verify tail13 was coherently applied and its accepted selection passed; preserve any actual failure evidence before correction. Do not remove the helper while an unmigrated local call remains.
- [ ] Repeat exact-token `_enrollment` search in the target and the module/alias caller search. Before removal, target output must be only the definition. If a new caller appears, stop this deletion and report it.
- [ ] Apply only the exact helper-deletion hunk. No fixture/import/annotation/test changes.
- [ ] Compare complete source against the prior image with only this exact span removed. In particular preserve all tests, the whole shared legacy fixture and closer, both accepted helpers and every import.
- [ ] Run ROOT's normal static checks and the same six accepted definition selectors from `metadata-enrollment-tail-proposal.md` (13 cases), or record their inclusion in a containing accepted regression selection. Overlapping runs are not additive.
- [ ] Recheck no target-module `_enrollment` definition/reference remains and all five external imports/fixture aliases still resolve by source. Do not execute the unrelated legacy native modules merely to validate removal of an unreferenced helper.

No manufactured missing-helper RED, new test matrix or external module migration is required for this dead-code deletion. Runtime verification remains ROOT-only; this report claims none.

## Finite remaining caller inventory — selection only

Counts below are **source expansion of existing literal parameters**, not collected, passing, newly authorized or immediately migratable cases. They identify why shared retirement remains blocked. No broad implementation is proposed.

| Existing file | Relevant definitions / cases | Qualification |
| --- | ---: | --- |
| `test_owner_overview_views.py` | 18 / 75 | Every definition requests the exported legacy `metadata_runtime`. |
| `test_owner_overview_snapshots.py` | 19 / 43 | Requests that same fixture; module total is 21 / 45, with a separate raw-database empty-scope singleton and a pure reconstruction singleton excluded here. |
| `test_owner_overview_http.py` | 8 / 12 | All use its own async-context-manager runtime, which constructs the shared Clock; several call shared `_profile`. |
| `test_owner_search_http.py` | 9 / 20 | All request its own `search_runtime`, which constructs shared Clock; one test calls shared `_profile`. |
| `test_owner_search_views.py` | 15 / 66 | Own legacy runtime; seven shared-profile call expressions across several tests, plus independent cancellation/cleanup behavior. Includes the statically finite `range(4)` clock matrix. |

### Exact exported-fixture consumers

The following count map makes the two fixture-alias blockers explicit without expanding their implementation scope.

`tests/integration/storage/test_owner_overview_views.py` — 18 definitions / 75 cases:

| Definition | Cases |
| --- | ---: |
| `test_earliest_real_preparation_or_consent_boundary` | 6 |
| `test_review_health_does_not_require_optional_grants` | 1 |
| `test_signed_consent_states` | 6 |
| `test_complete_applicability_and_inactive_total_without_decryption` | 2 |
| `test_corruption_after_attention_is_not_hidden` | 1 |
| `test_actual_authority_denies_before_overview` | 6 |
| `test_exact_constructor_dependencies` | 5 |
| `test_real_factory_identity_is_required` | 1 |
| `test_original_context_is_not_replaced_by_mutated_request` | 3 |
| `test_terminal_authorization_exact_result_and_factory` | 3 |
| `test_real_terminal_authority_checks_current_sql` | 3 |
| `test_source_inconsistency_fails_without_success` | 4 |
| `test_rollback_cleanup_fault_never_returns_model` | 2 |
| `test_invalid_context_precedes_sql` | 5 |
| `test_assessment_scope_and_shape` | 5 |
| `test_checks_after_awaited_boundaries` | 15 |
| `test_clock_is_sampled_after_actual_lock_wait` | 1 |
| `test_actual_worker_exit_finishes_before_publication` | 6 |

`tests/integration/storage/test_owner_overview_snapshots.py` — 19 exported-fixture definitions / 43 cases:

| Definition | Cases |
| --- | ---: |
| `test_real_household_totals_do_not_decrypt` | 1 |
| `test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical` | 1 |
| `test_selector_rejects_dangling_operation_join` | 2 |
| `test_selector_excludes_fully_linked_foreign_operation_and_rejects_disagreement` | 1 |
| `test_actual_external_dispatch_counts_before_owner_finalization` | 4 |
| `test_selector_returns_exact_detached_snapshot` | 1 |
| `test_subject_boundaries` | 2 |
| `test_seventeen_subjects_fail_closed` | 1 |
| `test_open_preparation_counts_until_exact_expiry` | 1 |
| `test_terminal_preparation_is_excluded` | 1 |
| `test_old_revoked_session_operation_remains_visible` | 1 |
| `test_pending_operation_public_bound` | 2 |
| `test_elapsed_open_rows_are_validated_but_not_counted` | 1 |
| `test_internal_inspection_boundary_is_4096_not_public_pending_bound` | 1 |
| `test_external_pending_is_retained_after_preparation_expiry` | 5 |
| `test_actual_writer_allows_later_proposal_creation_and_longer_expiry` | 1 |
| `test_corrupt_subject_metadata_fails_closed_and_restores_constraints` | 1 |
| `test_subject_projection_rejects_malformed_metadata` | 6 |
| `test_operation_projection_rejects_broken_bindings_and_state` | 10 |

The two non-fixture definitions excluded from that count are `test_zero_subject_scope_is_successful_empty_snapshot` and `test_snapshot_data_reconstruction_is_strict` (one case each). Do not replace an empty-scope oracle with an accepted owner row.

### Exact HTTP consumers

`tests/integration/test_owner_overview_http.py` — 8 definitions / 12 cases:

| Definition | Cases |
| --- | ---: |
| `test_signed_overview_uses_actual_production_reader` | 1 |
| `test_no_auth_is_401` | 1 |
| `test_actual_signed_consent_health` | 2 |
| `test_total_active_and_foreign_scope_without_labels` | 1 |
| `test_source_fault_is_generic_unavailable` | 3 |
| `test_terminal_route_auth_revocation_is_401` | 1 |
| `test_nonce_writes_preserved_reader_uow_rolls_back` | 1 |
| `test_real_preparation_and_external_pending_after_expiry` | 2 |

`tests/integration/test_owner_search_http.py` — 9 definitions / 20 cases:

| Definition | Cases |
| --- | ---: |
| `test_authenticated_production_owner_search_is_available` | 1 |
| `test_authenticated_search_returns_all_eligible_source_classes` | 1 |
| `test_normalized_empty_query_returns_exact_empty_200` | 1 |
| `test_registered_capability_remains_true_when_search_health_returns_503` | 1 |
| `test_noncanonical_duplicate_unknown_or_body_query_never_calls_reader` | 9 |
| `test_corrupt_source_returns_no_store_503_without_partial_json` | 2 |
| `test_revoked_rotated_or_expired_owner_cannot_publish_search` | 3 |
| `test_route_layer_final_revalidation_rejects_late_context_change` | 1 |
| `test_web_search_status_remains_a_separate_unavailable_port` | 1 |

### Smallest useful next selection, not an implementation

Prefer the existing overview-snapshot **subject-only** group: `test_real_household_totals_do_not_decrypt` (1), `test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical` (1), `test_selector_returns_exact_detached_snapshot` (1), `test_subject_boundaries` (2) and `test_seventeen_subjects_fail_closed` (1): **five definitions / six cases**. They exercise actual snapshot selection, no decryption/forbidden-column exposure, foreign exclusion/zero canonical UUID, detached tuple shape and the exact 16/17-subject limit, without action dispatch or HTTP/native listener setup. An independently reviewed later proposal can assess the existing accepted metadata/identity base and exact profile helper, owned SQL and primitive data return; do not alter `metadata_runtime = support.runtime` module-wide.

The larger overview reader group is not a drop-in alias change: current `consent_support._receipt` is async and `_service` reads `rt.consents`, while these legacy bodies call receipt helpers synchronously and the old Runtime lacks that field. Existing direct `rt.clock.current` mutations also require the actual accepted clock API. These are concrete source mismatches to preserve/repair deliberately in a future bounded migration, not evidence that the tests currently pass or permission to change their expected policy outcomes. Action/preparation registration, worker-exit/cancellation tests and HTTP production/auth/nonce lifetime are separate prerequisites; this audit does not approve their migration.

## Reproducible read-only audit commands

```text
rg -n --glob '*.py' 'test_owner_metadata_views' .
rg -n 'metadata_support\.(Clock|Runtime|runtime|_profile|_enrollment|_metadata_sql)|support\.(Clock|Runtime|runtime|_profile|_enrollment|_metadata_sql)' tests/integration/test_owner_overview_http.py tests/integration/storage/test_owner_overview_views.py tests/integration/test_owner_search_http.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_search_views.py
rg -n --glob '*conftest.py' 'test_owner_metadata_views|metadata_runtime|pytest_plugins|autouse|usefixtures|getfixturevalue|runtime' tests
rg -n '\b_enrollment\b|\bRuntime\b|\bruntime\b' tests/integration/storage/test_owner_metadata_views.py
```

External source pins at audit: overview views `ee31938740dfb001b233509167e828f1f55d6a203e413787cac1f9f99e8c5a68`; overview snapshots `e980a9ab61811d59000d038bcaa8bdab1c13b874fa715fda8915e95de2e6012c`; overview HTTP `fdb0b7cf6b1521c01068bb04607f51c84826131f47a7f584dc09e61a575ac622`; search HTTP `5971e99e2d34e324d9a7b7eb6284be6771b4b7e1da833338d600a181842cd0ca`; search views `118106bc62a8b0ad8ae495cf80e0e3e0e04c6ce97f0ffaeaf409ae0a6ea6f56a`.

**Conclusion:** safe future deletion is only the legacy `_enrollment` function. Shared fixture and construction imports stay. Full goal and cross-module native-lifetime work remain open.
