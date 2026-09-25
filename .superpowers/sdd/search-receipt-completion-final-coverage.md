# Receipt completion — final disjoint coverage

138 distinct executed cases: 107 targeted feature and 31 retained regression. All 11 execution groups exited zero; no skipped or xfailed cases are included. The native nonchild group's 47 deselected child cases are covered exactly once by the six explicit fault groups. Intermediate failures, diagnostic repeats, the four-case recovery control run and historical UNKNOWN73 are not counted again.

Runtime snapshots precede the final whitespace-only bridge formatter change; ROOT verified the entire bridge source differs only by wrapping one unchanged awaited citation call. All production and other test bytes are unchanged. Postformat collection and style gates are recorded separately. This is local receipt-only completion and adjacent reuse qualification, not full project, restart or home readiness.

## normal5: 5

- `tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[answered_with_citations]`
- `tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[no_accepted_public_sources]`
- `tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[answer]`
- `tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[no_sources]`
- `tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[bad_citation]`

## witness15: 15

- `tests/integration/search/test_search_status_receipt_witness.py::test_witness_origin_promotion_and_retention[answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_witness_origin_promotion_and_retention[no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_real_receipt_rollback_does_not_promote_and_exact_retry_can_produce[answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_real_receipt_rollback_does_not_promote_and_exact_retry_can_produce[no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_unresolved_receipt_witness_is_held_until_child_exit[unknown]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_unresolved_receipt_witness_is_held_until_child_exit[missing_hook]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[source_set_hmac-answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[source_set_hmac-no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[result_hmac-answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[result_hmac-no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[missing_receipt-answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rejects_changed_receipt_without_repair[missing_receipt-no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_foreign_finisher_cannot_use_genuine_witness`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rollback_keeps_exact_witness_for_same_finisher_retry[answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_witness.py::test_completion_rollback_keeps_exact_witness_for_same_finisher_retry[no_accepted_public_sources]`

## reuse29: 29

- `tests/integration/search/test_search_status_receipt_reuse.py::test_adjacent_start_preserves_all_a_evidence`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_same_graph_a_and_b_each_finish_real_receipt`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rollback_retries_exact_token_and_predecessor[delete_current]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rollback_retries_exact_token_and_predecessor[insert_subject]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rollback_retries_exact_token_and_predecessor[insert_current]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rollback_retries_exact_token_and_predecessor[update_pointer]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rollback_retries_exact_token_and_predecessor[delivery]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_canonical_changed_receipt[source_set_commitment]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_canonical_changed_receipt[result_commitment]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[missing_current]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[current_revision]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[missing_index]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[index_revision]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[pointer_absent]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[pointer_changed]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[watermark_ahead]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[missing_receipt]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[missing_route]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[subject_missing]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[subject_mac]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[phase_mismatch]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[session_mismatch]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_start_rejects_changed_predecessor_proofs[transition_future]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_schema_blocks_impossible_predecessor_corruption[terminal_session]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_schema_blocks_impossible_predecessor_corruption[terminal_validation]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_schema_blocks_impossible_predecessor_corruption[watermark_delete]`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_interleaved_households_do_not_reconstruct_discarded_a_proof`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_fresh_graph_same_epoch_has_no_live_predecessor`
- `tests/integration/search/test_search_status_receipt_reuse.py::test_unknown_b_start_holds_exact_pin_until_child_exit`

## faults1: 8

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-factory]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-connect]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-entry_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-bind_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-worker_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-cancel_before_claim]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-worker_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-cas_current]`

## faults2: 8

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-cas_index]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-commit_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-commit_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-cancel_after_commit]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-exit_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-exit_recovered]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-ack_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-ack_after]`

## faults3: 8

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-unknown]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-rollback_unknown]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-incomplete]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-secondary_exit]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-secondary_recovery]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-secondary_ack]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-factory]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-connect]`

## faults4: 8

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-entry_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-bind_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-worker_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-cancel_before_claim]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-worker_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-cas_current]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-cas_index]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-commit_before]`

## faults5: 8

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-commit_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-cancel_after_commit]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-exit_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-exit_recovered]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-ack_before]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-ack_after]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-unknown]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-rollback_unknown]`

## faults6: 7

- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-incomplete]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-secondary_exit]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-secondary_recovery]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[completion-secondary_ack]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-factory_newcause]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-entry_after_newcause]`
- `tests/integration/search/test_search_status_completion_native.py::test_native_shell_fault_child[close-ack_before_newcause]`

## nativeOwners11: 11

- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[prebind]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[bound_preclaim]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[postclaim]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[route_same]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[citation_same]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[route_wide]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[citation_wide]`
- `tests/integration/search/test_search_status_completion_native.py::test_actual_close_generations_and_resource_scopes[duplicate]`
- `tests/integration/search/test_search_status_completion_native.py::test_completion_explicit_same_owner_rollback_retry`
- `tests/integration/search/test_search_status_completion_native.py::test_wrong_finishing_task_rejects_before_original`
- `tests/integration/search/test_search_status_completion_native.py::test_dead_finishing_task_cannot_be_adopted`

## regressions31: 31

- `tests/integration/search/test_search_status_answer_path.py::test_actual_dispatch_requires_acknowledged_first_pass`
- `tests/integration/search/test_search_status_answer_path.py::test_actual_source_validation_requires_settled_committed_ack`
- `tests/integration/search/test_search_status_answer_path.py::test_close_after_validation_commit_prevents_first_resolution`
- `tests/integration/search/test_search_status_answer_path.py::test_close_during_rejected_source_prevents_next_resolution`
- `tests/integration/search/test_search_status_answer_components.py::test_actual_factory_preserves_shared_status_receipt_and_attempt_graph`
- `tests/integration/search/test_search_status_answer_components.py::test_unregistered_real_registry_stops_actual_factory_before_reasoning`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_receipt_preserved_and_late_close_generation_needs_own_ack[before]`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_receipt_preserved_and_late_close_generation_needs_own_ack[after]`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_finish_without_all_scopes_or_cause_ack_keeps_pending[scope]`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_finish_without_all_scopes_or_cause_ack_keeps_pending[generation]`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over`
- `tests/integration/search/test_search_status_bridge_transactions.py::test_real_finish_failure_never_seals_completion`
- `tests/integration/search/test_search_status_validation_transitions.py::test_genuine_consumed_first_pass_then_settled_validation_is_atomic`
- `tests/integration/search/test_search_status_receipt_signing.py::test_initial_other_root_rejects_then_same_token_original_root_succeeds[A-answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_signing.py::test_initial_other_root_rejects_then_same_token_original_root_succeeds[A-no_accepted_public_sources]`
- `tests/integration/search/test_search_status_receipt_signing.py::test_initial_other_root_rejects_then_same_token_original_root_succeeds[A2-answered_with_citations]`
- `tests/integration/search/test_search_status_receipt_signing.py::test_initial_other_root_rejects_then_same_token_original_root_succeeds[A2-no_accepted_public_sources]`
- `tests/unit/search/test_status_writes.py::test_permits_are_opaque_frozen_slotted_identity_values[SearchStatusStartPermit]`
- `tests/unit/search/test_status_writes.py::test_permits_are_opaque_frozen_slotted_identity_values[SearchStatusMutationPermit]`
- `tests/unit/search/test_status_writes.py::test_private_records_have_only_the_accepted_fields`
- `tests/unit/search/test_status_writes.py::test_real_begin_captures_one_start_identity_and_trusted_time`
- `tests/unit/search/test_status_writes.py::test_record_possession_in_another_task_is_not_body_ownership`
- `tests/unit/search/test_status_writes.py::test_equal_copied_record_is_not_the_current_owner`
- `tests/unit/search/test_status_writes.py::test_unbound_ack_is_unclaimed_and_cannot_supply_an_outcome`
- `tests/unit/search/test_status_writes.py::test_private_disposition_cannot_supply_terminal_source_proof`
- `tests/unit/search/test_status_writes.py::test_failed_slot_initialization_unwinds_new_privacy_lease`
- `tests/unit/search/test_status_writes.py::test_worker_facet_exposes_only_ordinary_and_route_repository_operations`
- `tests/unit/search/test_status_writes.py::test_actual_request_keeps_six_causes_and_only_two_resource_buckets`
- `tests/unit/search/test_status_writes.py::test_unknown_close_cause_rejects_before_fencing_or_cleanup_creation`
