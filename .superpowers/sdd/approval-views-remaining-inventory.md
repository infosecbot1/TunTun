# Remaining owner-approval views inventory

Source pin: `tests/integration/storage/test_owner_approval_views.py` SHA-256 `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`.

**27 legacy definitions / 41 cases remain.** Each explicitly takes `migrated_database` and enters `_owner_memory_runtime`. Two definitions / two cases already use the accepted harness: `test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor` and `test_identity_enrollment_create_and_cancellation_remain_distinct`. Two non-DB definitions are outside this migration: `test_finish_pending_tasks_observes_done_and_secondary_failures` (1 case), `test_reader_count_impact_mapping_only` (13 cases). Source-derived total: **31 definitions / 57 cases**; no collection was executed.

## A. Sequential history, mutation and resolver ownership: 11 definitions / 13 cases

| Exact definition | Cases |
| --- | ---: |
| `test_real_pending_child_hint_is_body_free_and_new_handle_resolves` | 1 |
| `test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure` | 2 (`reject=False/True`) |
| `test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly` | 1 |
| `test_inactive_history_stays_visible_but_corrupt_current_metadata_fails_page` | 1 |
| `test_stale_issued_hint_is_denied_by_actual_resolver_after_status_change` | 1 |
| `test_stale_issued_hint_is_denied_after_guardian_or_authority_change` | 2 (`guardian`, `authority_generation`) |
| `test_immutable_captured_operation_conflict_fails_whole_page` | 1 |
| `test_large_valid_current_authority_generation_is_ordinary_history` | 1 |
| `test_large_raw_guardian_generation_is_ordinary_without_consent_hint` | 1 |
| `test_current_schema_rejects_version_two_and_preserves_version_one_handle` | 1 |
| `test_consent_revocation_removes_hint_and_actual_resolver_authority` | 1 |

The accepted harness already supplies the genuine owner/passkey/session/child/consent/action/lifecycle graph on the bound factory. `_prepare`, `_verify` and `_decide_child` call real public services; `_prepare`/`_verify` contain no direct engine or factory allocation needing a new fixture. `_verify` retains genuine signed assertion and sign-count progression. Consent revocation uses the existing real service and scope, not a missing enrollment ceremony.

These are existing-primitives adaptations: accepted producer/stage helpers for action setup, owned sync connections for literal relational reads/mutations, `owner_original` for sequential resolver/closure originals, and one canonical exercise. Preserve transaction boundaries, expected failures, rollback, handler/service behavior, and detached row values. In the schema test, the failed version-two SQL must still be its own transaction with unchanged before/after snapshot and genuine `IntegrityError`. Do not broaden a raises block to accept harness/cleanup failure. The body-free SQL listener must retain its original reader-only interval.

## B. Sequential reader instrumentation and clock boundaries: 7 definitions / 14 cases

| Exact definition | Cases |
| --- | ---: |
| `test_same_presentation_with_changed_exact_current_facts_is_rejected` | 1 |
| `test_stage_worker_failure_never_publishes_a_model` | 2 (evidence/support loader) |
| `test_real_reader_order_keeps_publication_after_rollback_and_actual_exit` | 1 |
| `test_in_place_caller_mutation_during_read_is_rejected` | 2 (`context`, `filter`) |
| `test_post_exit_clock_movement_never_publishes` | 4 (`backward`, `non_utc`, `idle_expired`, `absolute_expired`) |
| `test_every_clock_sample_is_chained_to_its_immediate_predecessor` | 2 (original four-sample sequences) |
| `test_final_sample_cannot_equal_any_minted_token_expiry` | 2 (`handle`, `cursor`) |

These also fit the accepted harness without additional lifecycle authority. Install instrumentation only after harness/setup transactions; retain the actual production reader, original synchronous-worker failure boundary, two authentication/two consent calls and exact publication-after-real-exit ordering. Finite clock iterators must not gain extra clock reads from new helpers. In-place current-facts mutation already runs inside the reader's original and returns a primitive rowcount. Final-expiry setup can reuse `_decide_child` or `_accepted_stage_action`; do not shorten or alter its token-expiry oracle.

## C. Concurrent cancellation/exit control: 5 definitions / 9 cases

| Exact definition | Cases |
| --- | ---: |
| `test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task` | 3 (`deadline`, `contender`, `cleanup_error`) |
| `test_full_projected_pending_deadline_gates_empty_filtered_publication` | 1 |
| `test_consent_next_change_equality_after_actual_exit_never_publishes` | 1 |
| `test_cleanup_failure_or_cancellation_never_publishes_a_model` | 3 (`rollback`, `exit`, `cancel`) |
| `test_queued_contender_waits_for_real_exit_but_can_run_before_public_return` | 1 |

Reuse the accepted harness, but **do not treat these as mechanical context-manager replacements**:

- Existing raw `create_task`/`wait_for`/`_finish_pending_tasks` controllers are not fixture-worker registration or bounded release proof. Exact local controller proposals must register reader/probe/contender tasks, release every gate on every path, preserve primary exception identity and secondary diagnostics, settle once per worker, and retain real same-task exit/close before fixture shutdown. `_settle_worker` observes `worker.exception()` without propagating it; it is not by itself the test's result/error assertion. Preserve original two-second synchronization waits and genuine cancellation/exit oracles.
- `owner_original` begins with global `require_owner_observation`, which rejects any still-outstanding original. In the queued-contender test, substituting it for `h.factory()` would reject before queueing behind the reader, destroying the oracle. This is an actual additional overlapping-original composition prerequisite: independently review whether existing recorded factory allocation plus same-owner close/release primitives suffice. Do not relax the shared observation guard or add cleanup/lifecycle authority implicitly.
- The full-projected-deadline test reads SQL while the reader is paused before exit. `owner_sync_connection` has the same global precondition and cannot be dropped into that position. A narrowly justified prefetch of the unchanged deadline before launching the reader is a possible design choice, but moving this read is not a literal replacement and needs explicit oracle/order review.
- The consent-next-change test must preserve the genuine future session/credential binding, year-long consent boundary, fresh preference staging and deadline comparisons. `_accepted_stage_preference` provides the existing custody-managed FK-off receipt path; the old `_stage_preference` raw connection is not acceptable reuse. Its reader pause is after actual exit, distinct from the pre-exit cases.

No new database fixture, replacement authority or broader shared lifecycle is shown necessary by these cases. The overlap/settlement composition remains unapproved and unimplemented here.

## D. Tampered evidence and exact overflow boundaries: 4 definitions / 5 cases

| Exact definition | Cases |
| --- | ---: |
| `test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read` | 1 |
| `test_stage_two_dangling_or_tampered_support_fails_whole_read` | 2 (`detached_prepared_binding`, `changed_grant_time`) |
| `test_candidate_overflow_at_4097_fails_before_support_loading` | 1 |
| `test_cumulative_support_overflow_at_4097_uses_actual_signed_producers` | 1 |

First two: accepted staging/decision helpers plus owned, literal tamper transactions; preserve deleted-row count, MAC replacement, binding mutation and one-microsecond consumed-time change. The first test's name mentions overflow, but its actual body corrupts a signed request beyond page one; do not infer an additional count matrix.

Candidate overflow: retain exactly 4097 total candidates, current-column introspection and copied negative rows with no fabricated success evidence, plus stage-one-started/not-completed and no-selection/no-support assertions. Existing owned sync transaction is sufficient in principle.

Cumulative support: retain the real signed producer, 128-item batches, one commit per batch, 4096 evidence rows plus selected support and exact overflow error. Reuse `_accepted_producer`, unchanged `_stage_action_in_uow` and sequential owned originals; do not replace batches with per-item `_accepted_stage_action` commits or forged rows. Keep SQLAlchemy rows/connections inside their owned interval, returning detached counts/data if needed. **The existing canonical controller has a ten-second total wait:** source alone does not establish that thousands of genuine staged envelopes fit. This requires bounded execution-budget review/evidence; it is not authority to enlarge a shared timeout or reduce the fixture count. No additional authority graph is apparent.

## Scope and conclusion

Groups A/B and the small D cases are candidates for narrow exact-proposal batches using existing primitives. Group C needs explicit concurrent-ownership/settlement design; the two large D cases warrant separate bounded runtime planning. Preserve the two accepted tests, all case matrices and assertions, sole factory closer, pre-allocation custody and original same-owner release. This is an inventory, not a full migration proposal or implementation approval.

Only shell source/search/hash reads and this Markdown write were performed. No Python, import, static/model/native/test execution, Git, source edit, installed access or network access.
