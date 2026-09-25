# Post-guest next frontier — source-only inventory

## Recommendation

Take the **nine complete action-only definitions / 18 cases** below from `tests/integration/storage/test_owner_approval_evidence_producers.py` onto existing `lockout_case[action_evidence]`. This is the largest low-dependency, assertion-preserving batch identified among the compared files. It exercises actual proposal provenance, SQL staging, signed approval evidence, retained authority, and worker transfer; it does not need memory execution, a family allow, or a new native owner.

This is a source-supported next batch, **not runtime acceptance**. No Python, imports, runtime/native commands, Git operations, or production edits were performed for this inventory.

Fresh named-call search still finds **55 full-builder test expressions**, including the accepted fixture: **54 outstanding expressions across 21 legacy files**. These are expressions, not cases. Scripts have no named full-builder call. The recommended batch will **not remove** its shared `production` fixture's one expression: unchanged memory-dependent consumers still require it. Do not claim 54 becomes 53 from this batch.

## Ranked candidates

| Rank | File / concrete slice | Definitions / cases | Accepted view | Main boundary |
|---|---|---:|---|---|
| 1 | `test_owner_approval_evidence_producers.py`, action-only nodes below | 9 / 18 | `action_evidence` | Preserve generation 7 and actual signed local sources; do not migrate mixed action/memory cases by dropping their memory parameter |
| 2 | `test_subject_revocation_handlers.py`, five ordinary behavior nodes below | 5 / 5 | `identity_base` | Real budget/route cancellation case has extra asynchronous task cleanup; three malformed-constructor cases are not equivalent to using an already-composed fixture |
| 3 | `test_enrolled_face_templates.py`, two already-seeded adult reader nodes below | 2 / 2 | `guest_identity_base` | Register the real reader facade **before the first original**; `identity_base` is already too late |

### Rank 1: exact action-only batch

All nodes are in `tests/integration/storage/test_owner_approval_evidence_producers.py`.

| Original definition | Cases | Essential original oracle |
|---|---:|---|
| `test_real_production_five_kinds_capture_selected_rule_and_scope` | 5 | One registry selection; exact kind/rule digest/risk/assurance, actor generation **7** or actorless `None`, target/resource/times, unavailable sensitivity/storage fields |
| `test_actual_reference_actions_capture_exact_original_key` | 4 | Exact original memory request key, `reference` link and absent draft commitment for approve/edit-approve/reject/expire |
| `test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range` | 1 | Actual SQL generation `2**53`, sealed JSON decimal string, exact retained signed bytes on retry |
| `test_async_existing_request_authenticates_after_primitive_worker_transfer` | 1 | Exactly one real worker transfer of the exact tuple/dict primitive shape; actual authentication afterward on the caller thread |
| `test_actual_child_decision_shape_retains_existing_passkey_floor` | 1 | Existing typed-draft passkey floor and exact policy digest; retain its explicit disclaimer that this is **not current guardian decision authority** |
| `test_repository_rejects_subclassed_request_keys_before_lookup` | 1 | Actual repository rejects a derived request key before lookup |
| `test_intended_memory_scope_mismatch_rolls_back_action_source` | 1 | Actual staging rejects mismatched nested household; zero action proposal and approval-evidence rows |
| `test_actual_action_retry_retains_original_link_and_actor_generation` | 3 | Reference/version/generation substitutions denied; original signed evidence bytes unchanged |
| `test_identical_repository_retry_and_conflicting_signed_value` | 1 | Identical repository retry accepted; conflicting signed sensitivity rejected with the existing reason; original bytes retained after rollback |
| **Total** | **18** | **Nine unchanged semantic obligations** |

Source support and necessary adaptations:

- `ActionEvidenceRuntime` exposes every production collaborator these nine nodes use: `action_proposals`, `action_provenance`, `local_action_sources`, approval repository/commitments and exact factory-backed real validators. `build_sqlcipher_action_memory_runtime` calls the same `build_sqlcipher_action_evidence_runtime` and aliases those exact objects before constructing memory/execution surfaces. This is real shared production composition, not a fake replacement service. It does not establish the general action+memory composition oracle.
- Keep a small test-local view of `case.evidence`, exact factory, keys and clock. Do not replace the shared `production` fixture globally. Other callers still need `memory_proposals`, provider execution, child authority, or shared action/memory object identity.
- Existing `action_evidence` has one seeded current owner at generation 1, whereas `_seed_owner_authority` supplies generation 7. Preserve the literal 7 oracle through explicit scoped test data setup on the accepted owner: update its subject generation and matching current-owner pointer to 7, and insert the original synthetic device/active-session inputs through canonical SQL. This is the same kind of test-controlled relational input as the original, not a consumed grant, WebAuthn qualification, or attended device claim. Do not weaken 7 to 1 or create another factory/engine. The two generation-change tests then retain their original later targeted subject updates.
- Derive receipt/draft timestamps from `case.clock` consistently. `_action` already does so through its view; `_memory` overrides nested draft expiry to that clock. These nine have no absolute `_NOW` assertion or `clock._now` mutation. The adjacent `test_actual_action_stage_persists_request_evidence` is deliberately outside the batch: its imported `_stage_reachy_gesture_test` embeds the external module's `_NOW`; migrating it requires an additional explicit time/helper adaptation, not blind reuse.
- Execute each node's service flow in one `_canonical_await`; use owned originals for `_attach`, `_sealed`, repository and rollback work, and canonical SQL for setup/counts. Keep the existing actual `open_request` observation delegation and thread assertion. Never return SQLAlchemy rows across `run_sync`; sealed primitive tuples already fit the closed-data boundary.
- Leave all mixed `namespace=("action", "memory")` definitions intact, including signed-byte retry, marker corruption, staging failure and cancellation. Leave `test_production_composition_shares_exact_signer_repository_and_factory` intact: evidence-only composition cannot prove its action/memory object-identity assertions. No helper deletion or broad fixture replacement follows from migrating the nine nodes.

### Rank 2: exact revocation alternative

The following five singleton nodes in `tests/integration/identity/test_subject_revocation_handlers.py` can retain their real full-container behavior using `case.identity`, `case.services`, `case.budget_guard`, keys/clock and sole accepted factory:

1. `test_task1_sqlcipher_factory_exposes_required_identity_facades`: retain every exposed facade, exact handler-name set, non-null services and exact budget-guard identity.
2. `test_task1_production_identity_services_fail_closed_without_auth_grant`: retain both real authentication denials (`action binding required`, `auth_grant_required`) in an owned rollback transaction. No seed or fabricated grant is needed.
3. `test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback`: retain actual enrollment/template/route writes, the first transaction's implicit rollback assertions, then the explicit committed cancellation/revocation/deletion assertions. Preserve original synthetic row data; it is handler input, not enrollment authorization.
4. `test_biometric_consent_revocation_handler_revokes_live_face_authority_rows`: retain real receipt HMAC/parameter commitment, actual consent revoke, speaker clearing/activity timestamp, face enrollment cancellation/erasure, untouched voice template and exactly one erasure audit. Its manually constructed `AuthContext` is existing nonfamily consent-revoke input, not proof of family qualification; do not expand that claim.
5. `test_subject_revocation_cancels_matching_live_controlled_search_after_commit`: retain the real budget reservation, issued/consumed route and sent call; no cancellation before/at commit; target-only cancellation after the real periodic drain; other task still live; exact ambiguous/settled rows, one ledger charge, second drain zero. Keep actual task registration plus `finally` cancellation/gather; adapt raw reads to owned primitive readbacks. This is the most involved of the five, but uses already-composed genuine budget/worker collaborators.

All five are singleton definitions; migrating all five would remove five direct expressions, leaving three direct malformed-constructor calls in that file. The first four form a smaller coherent four-case batch if asynchronous worker cancellation is kept separate. No need to change the accepted services-only constructor test or unrelated runtime fixtures.

Do **not** substitute these for `test_task1_container_requires_sqlcipher_identity_facades`, `test_task1_container_rejects_ambiguous_action_authority_install_state`, or `test_task1_container_fails_stale_action_placeholder_readiness`. Those assert specific uncomposed/missing-facade/stale-schema constructor states. An already-composed fixture cannot demonstrate them; they need their own no-allocation constructor seam or an explicit precomposition plan.

### Rank 3: exact adult reader alternative

`tests/integration/storage/test_enrolled_face_templates.py`:

- `test_reader_allows_64_and_denies_instead_of_truncating_at_65` — one case; retain the real codec, real signed adult consent rows, 64 returned templates, the 65th insertion, and exact `enrolled_face_templates_limit_exceeded` denial.
- `test_approved_adult_template_survives_enrollment_ceremony_expiry` — one case; retain already-approved adult/template rows, ceremony expiry at `now - 1 second`, one returned template, and no template expiry.

These original cases seed approved adult records rather than calling a family writer. `guest_identity_base` yields the same fully composed identity services with **zero originals and open registration**. Build the real enrolled-face reader immediately, before canonical seeding or any read. Its builder registers `enrolled_face_templates` and checks the real profile/receipt facades plus consent reader. Then move the existing adult seed SQL/real HMAC+codec work into an owned callback; keep keys and clock identical. No new native owner or positive family authority is needed. Do not use `identity_base` here: its credential/reconciliation work has already closed registration.

Do not migrate the `_enrolled_child` consumers with this shortcut: their original setup calls the actual family enrollment service. Likewise, `test_builder_is_no_io_same_factory_and_denies_missing_duplicate_or_late_registration` deliberately uses a second missing-facade factory and cannot be replaced by these reader scenarios without losing an oracle.

## Why not the largest raw enrollment count next?

`test_enrollment_sql.py` has 11 full expressions in 11 definitions / 12 cases (the repository calibrating-state test has `requested`/`capturing` parameters). Every definition first calls `enrollments.request` with `_owner_passkey_auth`; production now invokes the real recovery-qualification guard before creating the enrollment. Neither base view supplies positive recovery qualification. A denial-only rewrite or manually inserted positive qualification would lose the current transition/template/atomicity obligations.

Additionally, `test_sql_enrollment_expected_template_id_survives_reopened_factory_and_transitions` explicitly closes its first factory and constructs a reopened factory. Same-factory reread is not its original persistence oracle and would not be an assertion-preserving migration. This needs separately designed genuine qualified setup and accepted reopen custody; it is not the next low-dependency batch.

## Remaining production boundary

This ranking concerns test consumers, not completion of the broader phase-1 goal. Public/runtime composition, real owner HTTP/read/mutation integration, providers, memory execution, release/home behavior and any authorized installed deployment remain separate work. The existing action-evidence extraction intentionally excludes those surfaces. A selected green test batch cannot establish whole-suite, native script, installed/home, live-device or broader-goal completion.

Source pins at inspection: approval-evidence module `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f`; revocation module `fc0a6614b01a5563f51ea3b553f82800e326d0529bbfdfcb90d1e3415318ded7`; enrollment module `b54a1696412bb38653291f74a5693e878d88843d34cce736ee106fa21f90beb5`; accepted support `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`; action composition `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`.
