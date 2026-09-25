# Remaining approval-producer consumers — bounded source inventory

Source-only direct-import/reference inventory after the producer, snapshot, direct-composition, and event migrations. The six-definition / eleven-case revocation-history module is identified but excluded because it has its own active design. Counts below are static source reachability, not collection or execution claims.

## Result

Outside `test_action_approval_revocation_history.py`, **no current test signature consumes the legacy `production` fixture or `head_sqlcipher_engine`**. The prior four legacy-fixture module graph has collapsed to the separately designed revocation module alone.

Three migrated modules still carry dead compatibility aliases:

- `test_direct_memory_approval_history.py` imports/re-exports `head_sqlcipher_engine` and `production`, but no test or helper references either; no other test module imports those re-exports.
- `test_owner_approval_snapshots.py` imports both aliases, but no test signature or body references either. Its legacy `_stage_action`, `_read`, `_external`, and `_enroll_action` helpers have no callers. `_stage_memory` remains live, but uses only pure `_context_for` / `_memory` construction followed by the accepted runtime's public stage path.
- `test_owner_approval_event_storage.py` imports both aliases, but no test signature or body references either. Legacy `_stage`, `_stored`, and `_put` have no callers; all current event cases use their accepted counterparts.

These are dead-source cleanup candidates, not custody migrations. A bounded cleanup can remove the six fixture-alias imports, reduce direct-memory `__all__` to `memory_database`, remove the seven unreachable local legacy helpers, and then remove any now-only `_attach` / `_sealed` imports from snapshots. Preserve the live pure constructors/signers and accepted helpers.

The producer's legacy `production` fixture and its `head_sqlcipher_engine` import remain live only through the excluded revocation module. Retire them only after that module's six definitions are migrated and the dead aliases above are removed.

## Six helper-only graphs, revalidated

### Async SQL-opening consumers: separate custody/lifecycle design required

| Module | Actual statically reachable tests | Producer helpers | Boundary |
| --- | --- | --- | --- |
| `test_owner_approval_views.py` | `test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor`; `test_identity_enrollment_create_and_cancellation_remain_distinct` | legacy `_sealed` in the first; legacy `_attach` in the second | Both helpers allocate/finish their own UoW. The tests run on `migrated_database` plus `_owner_memory_runtime`, not an accepted lockout case. Do not mechanically substitute `owner_original`; first migrate or explicitly adapt that runtime's ownership. |
| `test_owner_approval_http.py` | `test_signed_http_projects_all_five_actual_staged_kinds_and_paginates`; `test_signed_http_projects_actual_identity_enrollment_creation`; `test_action_memory_propose_folds_with_underlying_but_delete_and_export_do_not`; `test_dangling_source_and_candidate_overflow_are_unavailable` | legacy `_attach` directly or through local `_stage_action` | These use the HTTP `_runtime`/owner-app lifecycle and real route/session graph. `_attach` opens and commits a UoW, so retirement needs an exact HTTP-local custody/transaction proposal rather than a helper rename. |
| `test_production_owner_passkeys.py` | `test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs` | legacy `_attach` and `_sealed`; pure `_action`, `_context_for`, `_open` | This one case builds and closes its own full identity/action factory over `migrated_database`, then exercises real revocation rollback/commit. It needs a separate auth/owner-scope/lifecycle migration; accepted guest production is not a drop-in replacement. |

`_attach` and `_sealed` are the only externally reachable legacy producer helpers that open async SQL ownership. They must remain until these three graphs are migrated or supplied with exact local transaction-level counterparts. The views module's other reachable producer-helper uses occur in six additional definitions—child decision, expired/closed actions, corruption overflow, final-sample, candidate-overflow, and cumulative-support tests—but those uses are pure `_context_for`, `_commitment`, `_action`, or `_signer`; they do not add producer-owned UoWs.

### Pure/non-owning consumers: no async custody migration required

| Module | Actual statically reachable tests | Use |
| --- | --- | --- |
| `test_owner_approval_identity_history.py` | `test_enrollment_event_carries_real_generated_id_and_consumed_passkey`; `test_detached_original_enrollment_is_selected_by_signed_id_and_not_replaced` | Local `_decision` calls pure `_signer().open_decision(...)`. |
| `test_owner_approval_action_history.py` | `test_initial_retained_closure_denies_before_actual_grant_consume_and_dispatch`; `test_external_acceptance_is_signed_before_any_dispatch_and_never_replaced`; `test_external_initial_acceptance_rollback_leaves_no_decision_or_consumption`; `test_cancel_after_real_acceptance_before_commit_rolls_back`; `test_format_one_replay_requires_original_decision`; `test_actual_local_memory_action_records_receipt_bound_acceptance` | Pure signer construction/open/seal only. Their SQL and fixture lifecycles are local to the action-history module, not created by the imported helper. |
| `test_owner_approval_final_boundaries.py` | `test_real_prepared_replay_rejects_validly_signed_wrong_original_grant` | Pure `_signer().seal_decision(...)` only. |

The pure helpers `_signer`, `_open`, `_context_for`, `_commitment`, `_action`, and `_memory` allocate no engine, connection, transaction, UoW, task, or cleanup policy. Their consumers do not need an async custody migration merely because the functions currently live in the producer test module. If producer-module decoupling is desired later, move or duplicate only these pure test-data/crypto constructors under a neutral support boundary; do not broaden that cleanup into the consumer modules' independent SQL graphs.

## Actionable sequence

1. Complete the separately reviewed revocation-history migration; until then retain `production`, `head_sqlcipher_engine`, and its exact seed/lifecycle.
2. Independently remove dead fixture aliases and unreachable legacy local helpers from the three already migrated modules. This is source cleanup only and should prove no indirect imports plus unchanged remaining definitions/import use.
3. Design three bounded SQL-helper migrations: views (two direct legacy-helper definitions), HTTP (four definitions, one two-case matrix), and passkey revocation (one definition). Preserve each module's actual fixture, authentication, transaction, rollback/commit, and post-state graph unless a whole-graph custody migration is explicitly approved.
4. Retain the three signer-only graphs unchanged. They are not ownership debt. After the SQL-helper consumers are migrated, `_attach` and `_sealed` can be retired; pure helpers remain live unless deliberately relocated.

## Pins

- Producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`
- Direct memory: `52abd2e225d7ae8d5ab86244735f5726c987819384eb828f24e6fcd1fce098a5`
- Snapshots: `4321e8255f9972d683a14a68c31e8ac7d816cbd75de068f9fbb459f916524a6b`
- Event storage: `47a2d37cc92a06a3a536d53b9846c594343bb0161d6efab06c0c5113f661d810`
- Excluded revocation history: `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3`
- Views / HTTP / passkeys: `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7` / `04ade1f547c6a957055479aae97c1b5c3ec57e9b925340599b30e85d2a73a081` / `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`
- Identity / action / final-boundary history: `5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924` / `90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41` / `ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9`

Review method: read-only `rg`, source slices, hashes, and JavaScript-assisted static call/signature mapping, followed by this Markdown patch. No Python, imports, collection, static checks, native tests, Git operations, or source edits were performed.
