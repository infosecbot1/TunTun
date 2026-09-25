# External producer consumers — bounded next-batch inventory

Read-only source inventory; no Python/imports, pytest collection, statics, native execution, source edits, Git writes or authority changes. Only this Markdown artifact is written. Search scope was direct references to `test_owner_approval_evidence_producers` under `tests`, followed by those exact modules and narrowly required fixture definitions.

## Finding and recommended next action

Ten direct consumer modules remain. Four import the legacy `production` fixture, totaling **54 original definitions / 189 source-expanded cases**: direct memory composition 1/1, snapshots 21/31, event storage 26/146, revocation history 6/11. The other six import helper functions or the module for helper access; they do not instantiate this legacy fixture. No shared legacy helper should be removed or changed as part of this inventory.

The **smallest coherent next batch is one definition / one case**:
`tests/integration/memory/test_direct_memory_approval_history.py::test_production_composition_shares_real_authentication_and_history_graph` (L1294).
It can compose through the genuine existing `_accepted_action_memory_production(case)` on `guest_identity_services_only_inputs`, within a tracked canonical exercise, retaining every original identity/type assertion. This is a graph-composition witness and must continue to be described that way; adding synthetic mutation authority or claiming a grant/decision occurred would change its scope. The new helper already provides `identity`, `runtime`, and the exact real authentication/history graph it inspects. No new fixture owner, factory, production policy or shared helper adaptation is necessary.

A subsequent small producer-to-reader batch is two definitions / two cases in snapshots: `test_empty_household_two_stage_snapshot_is_exact_and_rollback_only` and `test_called_action_and_memory_stage_transfer_exact_typed_scalars`. These preserve their complete typed scalar, request signature, selection, support-absence and rollback oracles. They need narrow accepted-only reader/staging wrappers using `owner_original`, the existing accepted attachment helper and tracked worker; merely renaming their fixture does not adapt transaction custody. Keep the existing `_read`, `_stage_action`, and other legacy helpers intact for remaining cases. The adjacent three-kind snapshot test is an optional later 1-definition/3-case extension, not part of the smallest batch.

## Count interpretation and fixture multipliers

These are source-derived counts, not collection or execution evidence. Decorator cardinalities were read with bounded JavaScript text processing and inspected in source. `production` has no fixture parameters and depends on unparameterized `head_sqlcipher_engine`; that fixture's decorator and complete body were read at external_execution L430. Thus the direct production totals have multiplier **1**, including the 1-case memory witness. No child-runtime k2/n1 multiplier applies to these four external production consumers.

The separately imported `migrated_database` fixture was read at storage/conftest L23 and is likewise unparameterized. `action_history` is unparameterized and uses unparameterized `head_sqlcipher_engine`. Tables for the helper-only modules below show module-level source test inventories, not claims that every test calls the imported helper. No indirect consumer crawl, global fixture override audit, dynamic collection, skip accounting or project-wide debt total was performed.

## Exact legacy-production consumers

### tests/integration/memory/test_direct_memory_approval_history.py

1 definitions / 1 cases instantiate legacy `production`.

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_production_composition_shares_real_authentication_and_history_graph` (L1294) | 1 | none |

### tests/integration/storage/test_owner_approval_event_storage.py

26 definitions / 146 cases instantiate legacy `production`.

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_actual_staged_request_event_roundtrip_and_exact_retry` (L160) | 5 | "mode": 5 |
| `test_memory_rejection_roundtrips_without_invented_execution_support` (L178) | 2 | "direct": 2 |
| `test_closure_roundtrip_and_later_invalidation_preserves_first_bytes` (L188) | 6 | "namespace": 2; "cause": 3 |
| `test_conflicting_first_decision_cannot_rewrite_bytes` (L219) | 6 | "change": 6 |
| `test_decision_survives_closure_but_new_decision_after_closure_is_denied` (L241) | 2 | "namespace": 2 |
| `test_decision_request_time_boundaries` (L271) | 10 | "namespace": 2; "boundary": 5 |
| `test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry` (L291) | 1 | none |
| `test_closure_creation_boundary` (L305) | 3 | "offset": 3 |
| `test_incoming_event_revalidates_exact_owner_and_frozen_fields` (L319) | 5 | "change": 5 |
| `test_request_aware_enrollment_and_direct_target_rules` (L356) | 4 | "mode": 4 |
| `test_events_require_actual_format1_source_and_authenticated_request` (L379) | 8 | "namespace": 2; "damage": 4 |
| `test_second_real_request_envelope_cannot_be_cross_linked_under_first_source` (L439) | 4 | "namespace": 2; "retry": 2 |
| `test_corrupt_present_slot_blocks_other_slot_and_same_slot_retry` (L551) | 36 | "namespace": 2; "slot": 2; "damage": 9 |
| `test_async_storage_uses_one_real_run_sync_and_returns_none` (L600) | 2 | "kind": 2 |
| `test_post_insert_failure_rolls_back_event_and_preserves_unrelated_request` (L624) | 4 | "namespace": 2; "kind": 2 |
| `test_actual_async_cancellation_drains_worker_and_rolls_back` (L651) | 2 | "kind": 2 |
| `test_source_request_and_event_share_exact_caller_transaction` (L701) | 4 | "namespace": 2; "commit": 2 |
| `test_schema_rejects_unsupported_outer_slots_without_disabling_constraints` (L752) | 2 | "column,value": 2 |
| `test_real_event_immutability_trigger_is_preserved` (L785) | 1 | none |
| `test_original_pair_read_returns_authenticated_original_without_writes` (L809) | 1 | none |
| `test_original_pair_async_uses_one_primitive_worker_and_opens_outside_worker` (L842) | 1 | none |
| `test_original_pair_canonical_legacy_none_and_rollback` (L917) | 4 | "namespace": 2; "reader": 2 |
| `test_initial_request_clean_format1_requires_no_event_and_never_writes` (L956) | 2 | "namespace": 2 |
| `test_initial_request_rejects_any_event_and_preserves_original_state` (L1011) | 14 | "namespace": 2; "damage": 7 |
| `test_initial_event_state_allows_executed_parent_before_first_decision` (L1075) | 1 | none |
| `test_original_pair_fails_closed_and_preserves_rollback_bytes` (L1113) | 16 | "namespace": 2; "damage": 8 |

### tests/integration/storage/test_owner_approval_snapshots.py

21 definitions / 31 cases instantiate legacy `production`.

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_empty_household_two_stage_snapshot_is_exact_and_rollback_only` (L389) | 1 | none |
| `test_called_action_and_memory_stage_transfer_exact_typed_scalars` (L399) | 1 | none |
| `test_stage_one_does_not_filter_supported_action_kinds` (L427) | 3 | "kind": 3 |
| `test_elapsed_request_and_inactive_actor_are_not_silently_dropped` (L434) | 1 | none |
| `test_reachable_evidence_corruption_denies_whole_snapshot` (L453) | 3 | "corruption": 3 |
| `test_noncanonical_source_uuid_is_not_coerced` (L481) | 1 | none |
| `test_other_household_candidates_are_not_included` (L493) | 1 | none |
| `test_stage_one_candidate_limit_probes_overflow_without_prefix_success` (L505) | 2 | "count": 2 |
| `test_129_authenticated_ids_use_bounded_parameterized_support_batches` (L565) | 1 | none |
| `test_outer_version_two_is_rejected_by_real_schema_not_simulated` (L618) | 1 | none |
| `test_sql_observer_positive_controls_then_body_free_read` (L651) | 1 | none |
| `test_original_external_claim_and_later_receipt_are_both_reached` (L711) | 1 | none |
| `test_reached_contradiction_is_selected_before_final_denial` (L741) | 3 | "corruption": 3 |
| `test_absent_independently_retained_claim_and_grant_are_not_reconstructed` (L770) | 1 | none |
| `test_prepared_references_expand_union_instead_of_filtering_bad_association` (L786) | 1 | none |
| `test_source_timestamp_storage_cannot_hide_invalid_calendar_time` (L813) | 1 | none |
| `test_enrollment_result_and_all_original_grant_matches_are_retained` (L828) | 3 | "corruption": 3 |
| `test_cancel_targets_exact_enrollment_not_same_subject_inventory` (L867) | 1 | none |
| `test_cumulative_support_capacity_counts_unique_rows_and_probes_unseen_overflow` (L925) | 2 | "extra_receipt": 2 |
| `test_duplicate_enrollment_page_cannot_hide_unseen_support_at_capacity` (L991) | 1 | none |
| `test_selected_enrollment_cannot_have_dangling_subject_under_enabled_foreign_keys` (L1050) | 1 | none |

### tests/integration/storage/test_action_approval_revocation_history.py

6 definitions / 11 cases instantiate legacy `production`.

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_exact_scope_generation_and_status_selection_without_backfill` (L159) | 1 | none |
| `test_production_identity_builder_injects_matching_action_closure_keys` (L231) | 1 | none |
| `test_threshold_above_sqlite_integer_max_preserves_positive_integer_domain` (L307) | 2 | "threshold": 2 |
| `test_selected_format_one_integrity_failure_rolls_back_all_closures` (L330) | 5 | "damage": 5 |
| `test_elapsed_but_still_pending_request_is_not_silently_excluded` (L378) | 1 | none |
| `test_existing_first_decision_and_first_closure_are_byte_preserved` (L396) | 1 | none |

## Helper-only consumers and boundaries

- `test_production_owner_passkeys.py`: exact producer helper call site is `test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs`, L773 (1 case). At L991–996 it uses `_action`, `_context_for`, `_attach`, `_sealed`, `_open` on its locally constructed full-True identity/action graph. Its seed includes actual current-owner, credentials, sessions, proofs and generation 1; existing accepted ordinary seed is generation 7. It is not a legacy-production fixture case and needs its own auth/owner-scope/lifecycle review.
- `test_owner_approval_views.py`: `_producer` L82 exposes the existing authenticated owner-memory runtime and lazily seeds device/session rows into that existing graph. `_action_draft`, `_stage_action`, and selected tests use original evidence helpers. Module contains 31 definitions / 57 source cases, including pure helper tests; that is not 57 production-fixture consumers. Its real consumed grants, child consents, reader publication ordering, cancellation and post-exit clock checks are distinct from the guest-services seed.
- `test_owner_approval_http.py`: `_stage_action` uses evidence helpers and selected HTTP tests construct real staged actions/memory using them. Module contains 10 definitions / 11 source cases. It uses the owner app, DPoP/session/request authentication and real runtime lifecycle; the separate HTTP ownership design remains a separate boundary.
- `test_owner_approval_identity_history.py`: imports only `_signer`; its `_decision` L227 verifies signed history. Module has 3 definitions / 3 cases over real child enrollment and consumed passkey operations. No legacy producer factory or fixture is imported.
- `test_owner_approval_action_history.py`: imports only `_signer`; `_decision` L66 and the initial retained-closure test use it. Module has 9 definitions / 16 cases. Its own `action_history` fixture builds the external-execution environment; the final local-memory test uses the actual owner-memory runtime. Do not replace these execution/consumption graphs with the guest seed.
- `test_owner_approval_final_boundaries.py`: imports only `_signer`, used directly at L272 in `test_real_prepared_replay_rejects_validly_signed_wrong_original_grant` (1 case). Module's 8 definitions / 10 cases are listed for context, not counted as legacy fixture consumers. Installed/current-scope enrollment and consumed prepared replay require separate design.

### Helper-only module definition inventories

#### tests/integration/actions/test_owner_approval_identity_history.py

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_enrollment_event_carries_real_generated_id_and_consumed_passkey` (L262) | 1 | none |
| `test_failing_event_insert_rolls_back_real_enrollment_and_all_action_effects` (L320) | 1 | none |
| `test_detached_original_enrollment_is_selected_by_signed_id_and_not_replaced` (L402) | 1 | none |

#### tests/integration/actions/test_owner_approval_action_history.py

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_issued_only_grant_does_not_approve` (L97) | 1 | none |
| `test_initial_retained_closure_denies_before_actual_grant_consume_and_dispatch` (L107) | 2 | "bad": 2 |
| `test_real_cleanup_requires_original_history_and_preserves_provider_failure` (L165) | 2 | "damage": 2 |
| `test_external_acceptance_is_signed_before_any_dispatch_and_never_replaced` (L212) | 1 | none |
| `test_external_initial_acceptance_rollback_leaves_no_decision_or_consumption` (L248) | 1 | none |
| `test_cancel_after_real_acceptance_before_commit_rolls_back` (L264) | 1 | none |
| `test_request_evidence_format_admission_is_not_silent_backfill` (L314) | 3 | "state": 3 |
| `test_format_one_replay_requires_original_decision` (L361) | 4 | "phase": 2; "damage": 2 |
| `test_actual_local_memory_action_records_receipt_bound_acceptance` (L395) | 1 | none |

#### tests/integration/actions/test_owner_approval_final_boundaries.py

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_direct_enrollment_cannot_leave_a_real_staged_approval_pending` (L41) | 1 | none |
| `test_direct_cancellation_cannot_bypass_a_real_staged_approval` (L80) | 1 | none |
| `test_public_enrollment_request_rejects_real_consumed_context_for_staged_action` (L121) | 2 | "scope_kind": 2 |
| `test_direct_enrollment_fails_closed_when_modern_action_table_is_missing` (L159) | 1 | none |
| `test_public_enrollment_preserves_real_sql_unstaged_row_absence` (L184) | 1 | none |
| `test_real_prepared_replay_rejects_missing_or_bad_original_decision` (L225) | 2 | "damage": 2 |
| `test_real_prepared_replay_rejects_validly_signed_wrong_original_grant` (L261) | 1 | none |
| `test_real_prepared_replay_preserves_authenticated_marker_zero_legacy` (L297) | 1 | none |

#### tests/integration/test_owner_approval_http.py

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_signed_empty_production_source_is_available` (L567) | 1 | none |
| `test_signed_empty_source_attributes_reader_rollback_separately_from_route_auth` (L607) | 1 | none |
| `test_unsigned_request_is_unauthorized_and_not_cached` (L718) | 1 | none |
| `test_signed_http_projects_all_five_actual_staged_kinds_and_paginates` (L730) | 1 | none |
| `test_signed_http_projects_actual_identity_enrollment_creation` (L823) | 1 | none |
| `test_action_memory_propose_folds_with_underlying_but_delete_and_export_do_not` (L854) | 1 | none |
| `test_child_guardian_new_and_legacy_handles_resolve_then_history_is_immutable` (L882) | 1 | none |
| `test_inactive_history_is_visible_but_corrupt_history_is_unavailable` (L984) | 1 | none |
| `test_dangling_source_and_candidate_overflow_are_unavailable` (L1022) | 2 | "damage": 2 |
| `test_final_ordinary_request_revalidation_failure_is_unauthorized` (L1084) | 1 | none |

#### tests/integration/storage/test_owner_approval_views.py

| Definition | Source cases | Parameters |
|---|---:|---|
| `test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task` (L280) | 3 | "wrapper_shape": 3 |
| `test_finish_pending_tasks_observes_done_and_secondary_failures` (L365) | 1 | none |
| `test_reader_count_impact_mapping_only` (L424) | 13 | ("count", "expected"): 13 |
| `test_real_pending_child_hint_is_body_free_and_new_handle_resolves` (L431) | 1 | none |
| `test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor` (L487) | 1 | none |
| `test_identity_enrollment_create_and_cancellation_remain_distinct` (L650) | 1 | none |
| `test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure` (L688) | 2 | "reject": 2 |
| `test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly` (L787) | 1 | none |
| `test_inactive_history_stays_visible_but_corrupt_current_metadata_fails_page` (L841) | 1 | none |
| `test_stale_issued_hint_is_denied_by_actual_resolver_after_status_change` (L867) | 1 | none |
| `test_stale_issued_hint_is_denied_after_guardian_or_authority_change` (L886) | 2 | "change": 2 |
| `test_immutable_captured_operation_conflict_fails_whole_page` (L922) | 1 | none |
| `test_large_valid_current_authority_generation_is_ordinary_history` (L939) | 1 | none |
| `test_large_raw_guardian_generation_is_ordinary_without_consent_hint` (L956) | 1 | none |
| `test_current_schema_rejects_version_two_and_preserves_version_one_handle` (L974) | 1 | none |
| `test_consent_revocation_removes_hint_and_actual_resolver_authority` (L1036) | 1 | none |
| `test_full_projected_pending_deadline_gates_empty_filtered_publication` (L1071) | 1 | none |
| `test_same_presentation_with_changed_exact_current_facts_is_rejected` (L1120) | 1 | none |
| `test_consent_next_change_equality_after_actual_exit_never_publishes` (L1160) | 1 | none |
| `test_cleanup_failure_or_cancellation_never_publishes_a_model` (L1267) | 3 | "failure": 3 |
| `test_stage_worker_failure_never_publishes_a_model` (L1341) | 2 | "operation": 2 |
| `test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read` (L1373) | 1 | none |
| `test_stage_two_dangling_or_tampered_support_fails_whole_read` (L1402) | 2 | "damage": 2 |
| `test_real_reader_order_keeps_publication_after_rollback_and_actual_exit` (L1431) | 1 | none |
| `test_in_place_caller_mutation_during_read_is_rejected` (L1524) | 2 | "mutation": 2 |
| `test_post_exit_clock_movement_never_publishes` (L1560) | 4 | "movement": 4 |
| `test_every_clock_sample_is_chained_to_its_immediate_predecessor` (L1594) | 2 | "samples": 2 |
| `test_final_sample_cannot_equal_any_minted_token_expiry` (L1608) | 2 | "minted": 2 |
| `test_queued_contender_waits_for_real_exit_but_can_run_before_public_return` (L1630) | 1 | none |
| `test_candidate_overflow_at_4097_fails_before_support_loading` (L1698) | 1 | none |
| `test_cumulative_support_overflow_at_4097_uses_actual_signed_producers` (L1782) | 1 | none |

## Differences to retain or review before expanding

1. **Clock and seed:** legacy producer uses external-execution `_Clock` at Sep 4 2026 21:30 UTC with owner generation 7; accepted helper uses the accepted case clock and generation-seven seed. The one graph-only witness has no time oracle. The two selected snapshots use `production.clock.now()` and relative deadlines, so no literal epoch change is needed in their assertions. Later hardcoded timestamps, expiry/cancellation races and profile seed differences must be reviewed individually; never rewind an already-composed graph.
2. **Scope/authentication:** the accepted graph installs real owner-lockout mutation scope and full True action revocation handling. Revocation-history's `test_production_identity_builder_injects_matching_action_closure_keys` actually calls that handler, mutates an actual credential and checks closure bytes and rollback. It is a promising subsequent 1-case witness only after reviewing its credential seed and owned transaction adaptation. It is not satisfied by only checking a handler is present.
3. **Transactions:** remaining legacy consumers directly use `engine.begin/connect` and `factory()`. Event storage also tests a caller-owned exact transaction, sync-versus-async reads, real `run_sync` count/thread identity, exception rollback, and cancellation worker draining. Their original ownership and observations must be adapted coherently; broad helper substitution or nesting canonical workers is not a bounded mechanical change.
4. **Historical evidence boundaries:** event-storage models create signed storage-only events with synthetic grant/claim/receipt references; snapshot support helpers create deliberately opaque historical support rows. They explicitly do not claim real consumed-context authority. Preserve those original claims/oracles and do not treat these rows as authenticated grants. These are different fixtures from the newly reviewed signed child orphan receipt; that FK-window permission does not automatically apply.
5. **Constraints and observer capabilities:** some snapshots mutate raw support state, seed another household, test real FK rejection, install SQL observers, or exercise 4096/4097 limits. Their exact transaction/readback and observer lifetimes require a complete proposal before execution; none is authorized by this inventory.
6. **Retention:** all external imports remain live. Preserve shared legacy production, head fixture exports, `_attach`, `_sealed`, `_memory`, `_action`, `_context_for`, `_open`, and `_signer`. Accepted-only wrappers can reuse actual pure constructors/signers but must not mutate shared ownership paths.

## Source pins

Producer at inventory: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
Accepted support: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
External fixture/clock: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
Storage fixture: `10f52a4a70d8de02758ba6c3518293558fc34621bdfd7eae0564d7d25885694d`.

| Direct consumer | SHA-256 |
|---|---|
| `tests/integration/actions/test_owner_approval_identity_history.py` | `5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924` |
| `tests/integration/test_owner_approval_http.py` | `04ade1f547c6a957055479aae97c1b5c3ec57e9b925340599b30e85d2a73a081` |
| `tests/integration/actions/test_owner_approval_action_history.py` | `90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41` |
| `tests/integration/actions/test_owner_approval_final_boundaries.py` | `ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9` |
| `tests/integration/storage/test_production_owner_passkeys.py` | `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3` |
| `tests/integration/memory/test_direct_memory_approval_history.py` | `5cd8d2ef51c9e6a7fe23b11570806dc1ac3466c3086d91280ee74d27f38c20ab` |
| `tests/integration/storage/test_owner_approval_views.py` | `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7` |
| `tests/integration/storage/test_owner_approval_event_storage.py` | `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7` |
| `tests/integration/storage/test_owner_approval_snapshots.py` | `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356` |
| `tests/integration/storage/test_action_approval_revocation_history.py` | `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3` |

ROOT's current verification is independent of this inventory. Next action is a complete exact 1-case composition-witness proposal and review; this document neither applies it nor authorizes a native run.

