# Next ordinary snapshot batch — source-only recommendation

Recommend **5 definitions / 9 original cases together**. They share genuine accepted full-True action-memory composition, accepted real action staging, signed two-stage snapshot read and owned finally rollback. This is planning only: no implementation, imports, statics, collection or native execution performed.

## Exact batch

| Original definition | Cases | Preserved behavior |
|---|---:|---|
| `test_stage_one_does_not_filter_supported_action_kinds` (L427) | 3: budget, provider, identity_enrollment | Actual public stage for each original kind; selected row ID equals the staged action; exactly one verified request. |
| `test_elapsed_request_and_inactive_actor_are_not_silently_dropped` (L434) | 1 | Real successful initial read, then committed inactive-subject and expired-action changes; read at the original action expiry +1 second; retain expired row and exactly one verified request. |
| `test_reachable_evidence_corruption_denies_whole_snapshot` (L453) | 3: missing, legacy, cross_link | Stage two real requests; positive read; exact committed marker change or legal DELETE plus optional INSERT-SELECT crosslink; full read must raise original ValueError. |
| `test_noncanonical_source_uuid_is_not_coerced` (L481) | 1 | Positive real read; exact uppercase turn UUID mutation; subsequent real full reader raises ValueError. |
| `test_source_timestamp_storage_cannot_hide_invalid_calendar_time` (L813) | 1 | Positive real read; exact impossible month `1900-99-01T00:00:00.000000Z` remains shape/CHECK-compatible; canonical reader raises ValueError. |

The three-kind test's `identity_enrollment` label names a **pending identity.enrollment.cancel action draft**, as verified in the unchanged producer `_action` body. It does not create or cancel an enrollment, invoke identity mutation authority, seed consent/passkey/grant/support rows, or call the cancellation executor. Its `provider` case is likewise a pending `provider.review` request with no provider-call support. Preserve all three original cases together; removing the enrollment-labelled case would narrow its original matrix. These are ordinary staging cases, not the excluded enrollment/provider-support boundaries.

## Required adaptation in the later exact proposal

Use the existing `guest_identity_services_only_inputs` fixture and `_accepted_action_memory_production` once per case, inside one tracked canonical exercise. Reuse the opening proposal's `_accepted_snapshot_stage_action` and `_accepted_snapshot_read` unchanged after ROOT accepts/applies them. Existing full identity/action-memory construction, real local provenance issuance, signatures, scalar conversion, authenticated selection and final verification remain mandatory.

The four mutation definitions need only a **committed owned setup transaction** in place of each existing `production.engine.begin()`: put the original SQL body in a synchronous callback to `lockout_support._canonical_sql(production.factory, operation, commit=True)`. This is an ordinary original on the current canonical worker, not another worker. Preserve statement order, values, affected IDs and the atomic two-statement elapsed update / crosslink replacement. Callback returns None; no Row/Result/connection escapes. No raw synchronous custody window, FK mode change, observer or factory addition is needed.

Initial reads must settle and roll back before these mutations; mutations must commit and release before final reads. Each expected ValueError still comes from the actual read/verification path with finally rollback and owned exit, not from an artificial precheck. Do not change error classes, remove positive controls, hand-build signed metadata, disable immutable UPDATE triggers, backfill missing evidence, or change the global read to a filtered/per-row oracle.

The explicit observation time for elapsed history remains `action.expires_at + timedelta(seconds=1)`; do not advance or rewind the already-composed clock. Other selected tests use original relative deadlines/default runtime time. The accepted generation-seven seed is reused without adding an owner grant or current-owner authority claim.

## Deferred remainder

This batch leaves **14 definitions / 20 source cases** from the prior remaining19/29 inventory. Keep them out of the ordinary corruption batch:

- `test_other_household_candidates_are_not_included` (1): original `_seed_owner_authority(engine)` adds a second genuine household/actor/device/session seed. Requires a separate exact same-factory seed adaptation; do not drop its foreign candidate.
- `test_outer_version_two_is_rejected_by_real_schema_not_simulated` (1): real expected IntegrityError inside a caller-owned transaction, pre/post complete source bytes and successful recovery read. It is not a FK bypass, but adds a distinct failing-write/rollback preservation witness beyond this batch's committed corruptions.
- `test_stage_one_candidate_limit_probes_overflow_without_prefix_success` (2), `test_129_authenticated_ids_use_bounded_parameterized_support_batches` (1), `test_sql_observer_positive_controls_then_body_free_read` (1): capacity and/or real SQL observer lifetime/positive-control boundaries.
- `test_original_external_claim_and_later_receipt_are_both_reached` (1), `test_reached_contradiction_is_selected_before_final_denial` (3), `test_absent_independently_retained_claim_and_grant_are_not_reconstructed` (1), `test_prepared_references_expand_union_instead_of_filtering_bad_association` (1): signed historical events with grant/claim/receipt/prepared support; separate preservation of their explicit storage-only semantics.
- `test_enrollment_result_and_all_original_grant_matches_are_retained` (3), `test_cancel_targets_exact_enrollment_not_same_subject_inventory` (1): actual enrollment support selection/cancellation-target history, beyond pending action-kind staging.
- `test_cumulative_support_capacity_counts_unique_rows_and_probes_unseen_overflow` (2), `test_duplicate_enrollment_page_cannot_hide_unseen_support_at_capacity` (1): signed cloning, 4096 limits and cumulative/duplicate support accounting.
- `test_selected_enrollment_cannot_have_dangling_subject_under_enabled_foreign_keys` (1): actual enrollment support plus genuine enabled-FK rejection.

No task-cancellation test appears in these remaining snapshot definitions; none is introduced. Keep shared legacy helpers and neighboring cases unchanged.

## Evidence and limits

The entire remaining-definition bodies were source-read in bounded ranges, along with the original action-kind constructor and existing ownership APIs. Counts are original decorator expansion, with unparameterized legacy production/head fixtures; no pytest collection claim.

Pins at inspection:
- Snapshot source: `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356`.
- Producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Accepted support: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Opening proposal relied on for wrappers: `d1a8a0c22a8d67535704b67c3edadb290546f00c76b1279f3f7d671321d9f4f6`.

ROOT may now request one exact **5-definition/9-case proposal**, after opening-case verification; no additional design capability was identified for this bounded batch.

