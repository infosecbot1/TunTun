# Next action-evidence singleton — narrow regression selection

Verdict: **ten explicit definition selectors, expected 19 cases only after the singleton migration is coherently applied.** The first nine definitions / 18 cases are already accepted source; the last definition / one case is the unapplied proposal. Do not execute the last selector on its current legacy body, and do not select this mixed module wholesale.

## Source and historical evidence

Fresh read-only check `756394` confirms current module `tests/integration/storage/test_owner_approval_evidence_producers.py` SHA-256 **ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6**, 42,259 characters.

Read the proposed singleton completely, pin **cf195d4a7135817cb60c49e221feef0800e1ed31875fbbd3a9a58f19d5d0c195**. Its added indirect parameter has one value, `action_evidence`, so it remains a single original case.

Read prior `action-only-root-verification.md`, `action-only-final-evidence-review.md` and `action-only-final.json` (SHA-256 **f4652787fee22a7432952feb70328ca8c6cbda89fc12b7dafd49e17f2e3279f8**). That saved final terminal `537ada` exits 0 with 82 passes in 64.23 seconds. Pure JavaScript comparison confirms the nine currently accepted selectors below equal that result's **first nine entries exactly, in order**. Their expansion remains `5+4+1+1+1+1+1+3+1=18`. This is historical acceptance on the unchanged module, not a new execution or a claim that every dependency is unchanged since that older run.

## Current accepted definitions

Every row has the explicit indirect `lockout_case=["action_evidence"]` marker, receives `lockout_case`, and invokes the existing accepted helper inside its canonical exercise. Lines refer to the frozen source above.

| Definition | Line | Cases | Additional parameter values |
| --- | ---: | ---: | --- |
| `test_real_production_five_kinds_capture_selected_rule_and_scope` | 360 | 5 | `kind`: `memory.approve`, `identity_enrollment`, `budget`, `provider`, `sensitive_change` |
| `test_actual_reference_actions_capture_exact_original_key` | 484 | 4 | `action`: `memory.approve`, `memory.edit_approve`, `memory.reject`, `memory.expire` |
| `test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range` | 675 | 1 | Singleton |
| `test_async_existing_request_authenticates_after_primitive_worker_transfer` | 761 | 1 | Singleton |
| `test_actual_child_decision_shape_retains_existing_passkey_floor` | 841 | 1 | Singleton |
| `test_repository_rejects_subclassed_request_keys_before_lookup` | 875 | 1 | Singleton |
| `test_intended_memory_scope_mismatch_rolls_back_action_source` | 895 | 1 | Singleton |
| `test_actual_action_retry_retains_original_link_and_actor_generation` | 927 | 3 | `change`: `reference`, `version`, `generation` |
| `test_identical_repository_retry_and_conflicting_signed_value` | 967 | 1 | Singleton |
| `test_actual_action_stage_persists_request_evidence` — proposed successor only | 990, original start | 1 | No additional matrix |
| **Expected containing total** | | **19** | **10 unique definitions** |

The accepted child-decision case retains its explicit typed-draft passkey-floor limitation; it is not current guardian decision authority. The scope-mismatch case is real action staging with a nested memory draft and checks action proposal/evidence rollback; its name does not make it a legacy memory-runtime test. The prior committed source receipt remains outside that rollback assertion.

## Exact selector manifest

Use these exact function-level selectors, without the whole-file path as an additional selector and without separately adding parameter descendants:

```json
[
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_real_production_five_kinds_capture_selected_rule_and_scope",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_reference_actions_capture_exact_original_key",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_async_existing_request_authenticates_after_primitive_worker_transfer",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_child_decision_shape_retains_existing_passkey_floor",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_repository_rejects_subclassed_request_keys_before_lookup",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_intended_memory_scope_mismatch_rolls_back_action_source",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_retry_retains_original_link_and_actor_generation",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_identical_repository_retry_and_conflicting_signed_value",
  "tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_stage_persists_request_evidence"
]
```

All **19** expected cases are accepted DB-backed checks; there are **zero** non-native controls in this manifest. The proposed singleton's focused one-case run would overlap the containing 19, not increase the distinct count. Neither the old 82 nor the recently completed overview 140 is part of this narrow selection.

## Fixture boundary and exclusions

The explicit `action_evidence` branch composes real authentication/evidence on the sole accepted factory before its first original, with real proposal/receipt/claim descriptors and no full identity/memory/provider-execution composition. The helper aliases `case.evidence`, exact factory, keys and clock; it commits the established synthetic device/session and generation-seven setup. Its source issue/attach/read helpers use owned originals. A local variable named `production` in the nine bodies is merely that accepted helper result, **not** a request for the module's legacy `production` fixture.

Exclude every test requiring the legacy `production`, `memory_database`, `head_sqlcipher_engine` or `child_runtime` fixture. In particular, do not cherry-pick the `namespace="action"` parameter from mixed action/memory tests: their fixture remains `production`. The actual child-authority writer case and adjacent real memory-stage singleton remain outside this selection. No module-level autouse fixture or module-wide parametrization in this file silently adds those legacy fixtures.

The proposal replaces only the legacy action-stage singleton plus its declared import edits. Its current body still consumes `head_sqlcipher_engine`; its entry in this manifest is conditional on that reviewed replacement and fresh applied-source verification. Existing legacy fixtures/imports/helpers and mixed tests remain necessary and untouched. This selection is not authorization to retire them or to claim full module compatibility.

This audit used source/artifact reads, shell hashes and pure JavaScript text comparisons only. It performed no Python/import/static/test/native/Git/network operation, source edit or cleanup. ROOT owns application, final pinning, execution and any terminal-result claims.

