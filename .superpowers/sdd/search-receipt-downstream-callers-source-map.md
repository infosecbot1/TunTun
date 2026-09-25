# Downstream search receipt callers: frozen source-only migration map

2026-09-23. This NEW report is the only authored file. No tests, imports,
collection, Python, SQL execution, statics, children, external actions or Git
writes. Existing writer remains sole runtime owner. No migration is implemented
or released here; no RED/GREEN/final acceptance is claimed. All four requested
modules and the complete current `test_search_receipts.py` were read as source.
The other receipt preparer's patch is not assumed applied or accepted.

## 1. Exact dependency inventory

Repository-wide Python import/alias search found these direct imports of
`tests/integration/search/test_search_receipts.py` (no other direct imports found):

| Caller | Imported names / affected helper |
| --- | --- |
| `tests/integration/search/test_search_accounting_verification.py:31` | `_accounting_snapshot`, `_draft`, `_settled_route`, `_store`; top success test plus `source_case` receipt consumers |
| `tests/integration/data_lifecycle/test_profile_search_integrity.py:14` | `_draft`, `_settled_route`, `_store`; `_settled_receipt:45`, direct route-only test at 250 |
| `tests/integration/data_lifecycle/test_profile_search_transaction.py:38` | `_draft`, `_store`; `_authentic_search_chain:50`, transitively `_profile_case:191` |
| `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py:73` | `_draft as _search_receipt_draft`; `_persist_settled_target_search:368` constructs its own unowned store |
| `tests/integration/search/test_search_revocation_successful_replay.py:18` | `_settled_route`; unrelated chain in `test_successful_terminal_replay_uses_historical_proof_after_unrelated_commitment:299` |

`tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py:33`
imports `_authentic_search_chain` and `_seed_owner_profile` from transaction;
its `_settled_chain:97` calls the former. `tests/integration/data_lifecycle/test_export_delete.py`
has nine local transaction imports at 7450, 7526, 7568, 7621, 7680, 7720, 7779,
7825, 7990. Their union is `_profile_case`, `_chain_snapshot`, `_complete_rows`,
`_full_snapshot`, `_profile_state`, `_one`. No direct imports of the accounting,
integrity or pending modules were found. Local snapshot/mutation helpers remain
important assertions, not obsolete setup to discard.

Read-only observed SHA-256s, not a freeze of another writer's files:

- accounting: `ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e`
- integrity: `6ed1d806c61d7e95d2af8b533a953bc7805f9a9952924e9e0384a3f18bebc305`
- transaction: `98c784e5b56a1e075d3ade22ed8abb4066a53de79fef585f20f230acff0267d3`
- pending: `f1d1076582094217557ff655904fa010d3293898d8cc9f52442b8decdaf2cb7a`
- receipt helper source: `3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`

The names above identify the full paths in the inventory. `_settled_route`,
`_draft` and `_excerpt` remain unchanged under the other draft's hold. Do not
silently change their lifetime/signature while migrating their external callers.
Do not reintroduce `_store` as a compatibility escape hatch for these imports.

## 2. Two independent signature breaks, and the required real graph

This is not just a receipt constructor update:

- `apps/core/src/tuntun_core/services/search/route_authorization.py:1606`
  `persist_issued_in_uow` now requires `key`, `expected_revision`, `ownership`,
  `status`, `status_repository`. It claims the actual permit and atomically
  inserts route source plus index/current binding. `_settled_route`, accounting
  `source_case`, integrity's unconsumed-route test, transaction's chain, and the
  no-resurrection chain all still call it with only `(uow, route)`.
- `apps/core/src/tuntun_core/services/search/receipts.py:916` constructor requires
  `status` and `status_repository`; `record:1059` requires keyword-only `handoff`,
  `record`, `ownership`. Old `_store` lacks dependencies, and every old receipt
  caller lacks its actual owner. A TypeError here proves no receipt behavior.

Authentic installed-schema recipe for a subsequently released helper:

1. Use ONE actual scratch factory, clock, budget evidence, guard, route repository,
   status bridge/repository and admission/handoff graph throughout each source
   chain. Enter body ownership in the calling test task, not in a pytest fixture
   task; keep it alive through any receipt preparation/write/retry. A helper that
   returns a naked store after dropping its owner cannot satisfy this contract.
2. Establish the intended profile/household and allowed route prerequisites before
   issuing the route. For a policy-level fixture, reuse the genuine active adult,
   self-consent and reviewed-policy graph from `tests/fixtures/search_answer_path.py:169`,
   not another randomly invented subject/consent. That graph is explicitly bounded:
   it does not establish durable identified-speaker or settled probe provenance.
   The existing repository-only `_owner`/route helpers below have synthetic route
   subject/consent values; they prove owned persistence/finance, NOT policy consent
   or current-turn authentication. Do not relabel that boundary as full permission.
3. In a quiesced real original transaction call the actual status repository's
   `install_legacy_index_in_uow` and commit/exit. For empty scratch state this
   proves empty coverage; never insert coverage/current/index rows directly.
   Begin/start and decision writes must be actual same-owner mutations; issue and
   bind the real signed reservation before sealing/persisting the route. Never
   retrofit an unowned previously settled route into an installed current row.
4. Use actual `handoff.publish_plan` then `handoff.answer` for the same plan and
   admission; owner must reach `ANSWERING`, `plan is None`, active body lease.
   `apps/core/src/tuntun_core/services/search/operation_handoff.py:372–408` enforces
   task/admission/plan identity. A manual phase/cursor assignment is not equivalent.
5. Acknowledge `first_pass_entered`; perform real consume, mark-sent, invocation,
   signed usage finish and settlement to the precise requested stage. Preserve
   original usage 11/7/1 and charge assertions where tests depend on them. The
   real source verifier supplies call/ledger IDs, not UUID guesses.
6. For successful receipts only, verify settled/finished/succeeded and absent
   receipt, capture `_SourceIds(reservation, route, call, ledger)`, then commit,
   fully exit and acknowledge actual `validation_entered`. Preserve its exact
   operation key/revision fence. Failure/cancelled/ambiguous/unsettled sources must
   fail at the genuine validation/preparation gate; do not mint a valid permit
   just so a later store call can fail.
7. Call real store `_prepare_input(draft, validation_sources=...)` and require its
   rolled-back original to finish exiting. Recheck handoff. Issue real
   `handoff.status_receipt` with the returned sealed bytes and derived receipt ID;
   require matching validation key/revision. Call `record` with that same handoff,
   record and permit. The store owns its actual write original, commit, exit and
   acknowledgment; success is not a `commit()` call observed before exit.
8. Assert actual receipt source and both projections agree after acknowledgment;
   terminal phase is answered/rejected, validation true, cleanup false. Retain
   original receipt/source/finance assertions. Capture baseline snapshots only
   after setup; include all four status tables in added rollback/no-write checks.
   Lifetime drainage may release actual test resources, but cannot claim D success,
   remove current ownership, fake cleanup flags or authorize a next operation.

Source precedents (read, not automatically released for reuse):
`tests/fixtures/search_status_owned.py:120,178,197` actual owner/start/exit-ack;
`tests/integration/search/test_search_status_budget_writes.py:117,147,195` owned
reserve; `tests/integration/search/test_search_status_route_writes.py:189,256,268,285`
sealed route producer/adapter; `tests/integration/search/test_search_status_validation_transitions.py:58,106,157,265,308`
lifetime/ANSWERING/transitions/finance/source IDs; and
`tests/integration/search/test_search_status_receipt_signing.py:88,108,129,163,191`
validation/stores/sealed preparation/record/bound proof. Its `_draft` is NOT the
old `_draft`: it takes `(route, now, decision)` and has two source/citation entries.
Blind replacement would invalidate old count/commitment/sentinel coverage.

Production flow is explicit at
`apps/core/src/tuntun_core/services/search/two_pass.py:400–460,509–592`.
Store preparation/rebuild/write/resume are at
`apps/core/src/tuntun_core/services/search/receipts.py:959–1243`;
real binding/current+index update at
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:838–952`.
No new prompt/model/speaker metadata is required for this bounded receipt store
test; that does not waive the separate real second-pass requirements.

## 3. Accounting module: complete family migration map

Path: `tests/integration/search/test_search_accounting_verification.py`.
`source_case:122` returns an async creator; receipt consumers need an explicitly
owned lifetime, not a hidden closed owner cached in SimpleNamespace. Keep genuine
finance stage creation, TEMP corruption of genuine outputs, and read-only checks.
Preserve temporal meaning when adapting fixtures: the provider-routes clock is
2026-08-27, while owned status fixtures use 2026-09-23. The existing corrupted
ledger month `2026-09` must remain a WRONG month; blindly adopting the newer clock
would turn that negative into valid data. Either retain the original compatible
clock/catalog or derive an explicitly different month and document the equivalent
negative. Keep all canonical/malformed/future timestamps and +120-day history
assertions semantically intact; do not drop failing parameters as fixture noise.

| Function (all start `test_`) | Required setup and preserved assertion |
| --- | --- |
| `real_success_reopens_in_caller_uow_without_writes` (False/True) | Owned settled route; True adds full receipt recipe. Keep exact immutable accounting/receipt types, UUID/time fields, charge/ledger/outcome, None for False, full before/after finance equality. |
| `real_state_chains_stay_read_only` (16 stage/outcome tuples) | Preserve each reserved/sent/finished/settled/released/denied stage; owned route only where route exists. No receipt or forced success. Keep provider phase/outcome, conservative charge and denied pricing quarantine. |
| `genuine_route_less_states` (not_claimed/released_zero) | Existing real reserve/release needs no route/receipt owner migration; retain no-call proof. |
| `receipt_stays_success_only` (failed/cancelled/ambiguous) | Real owned route + exact unsuccessful settlement, then real validation/preparation rejection. Preserve subsequent source verifier `accounting_unavailable`; wrong signature/owner rejection is not success-only proof. |
| `corrupt_genuine_success_is_closed_and_does_not_write` (every existing table/column/value) | Owned settled route, no receipt necessary; retain TEMP shadow corruption, closed reason and unchanged snapshot. |
| `extra_wrong_attempt_call_or_ledger_is_not_filtered_away` (2 tables) | Keep duplicate wrong-attempt corruption of genuine sources, rejection and no mutation. |
| `canonical_full_route_and_turn_binding` (7 changes) | Keep household/turn/full-route/JSON/missing source binding failures and unchanged snapshots. |
| `receipt_reopening_checks_all_retained_bindings` (12 field/value cases) | Genuine sealed receipt first; only then corrupt existing receipt value. Preserve all original retained ID/cost/count/outcome/time checks and no writes. |
| `historical_success_ignores_current_policy_month_and_expiry` | Commit receipt before +120 days and policy deletion. Use read-only verifier after clock change, not new preparation requiring current excerpts. Keep equality and historical proof. |
| `no_accepted_sources_receipt_is_verified` | Same successful finance, genuine zero-source draft/receipt; retain zero citations and explicit limitation outcome. |
| `unsupported_multipass_receipt_is_explicit` | Corrupt only after genuine controlled receipt; keep exact unsupported-source error, not invalid-owner error. |
| `evidence_values_reject_non_exact_primitives` (9 cases) | Real settled route; preserve each nonexact UUID/time rejection. |
| `source_error_reason_is_closed` | Pure exception contract; independent of source setup. |
| `another_attempt_for_same_request_is_not_this_reservations_call` | Two genuine attempts retaining same request ID and different reservation/call; original helper uses different households/turns, so no same-household replacement required. Preserve selected first call. |
| `normal_pricing_missing_reserved_field_stays_quarantined` | Genuine quote then remove one field; preserve BudgetEvidenceQuarantined. |
| `other_state_contradictions_are_closed` (12 tuples) | Keep precise stage + TEMP contradiction + read-only rejection, not a single success fixture for all. |
| `denied_quote_recomputes_signed_amount_and_bounds` (5 amounts) | Genuine hard-limit denial; keep genuinely signed changed amounts and bound/type rejection. No route/receipt needed. |
| `recorded_hard_cap_flag_is_not_recomputed` | Real settlement then TEMP flag=1; keep historical proof accepted and no writes. |

These are independently migratable bounded source/verifier tests after explicit
shared-helper release. None requires D merely to read immutable financial/receipt
evidence. Missing route ownership currently blocks many before their intended
assertion; do not claim they already pass. Expanding snapshots to status evidence
is additive, not removal of the original finance/idempotency/runtime tables.

## 4. Integrity module: every family stays read-only

Path: `tests/integration/data_lifecycle/test_profile_search_integrity.py`.
`_settled_receipt:45` must be an owned receipt producer, returning source values
only after real acknowledgment. Its caller may later deliberately corrupt sources;
the status owner must not perform further positive writes after corruption.
Keep `_source_snapshot:66`, `_mutate_one:95` exact rowcounts,
`_require_integrity_with_read_only_trace:141`, `_assert_pending_without_mutation:174`.
Add status tables to snapshots without weakening existing source-byte comparisons.

Independently unaffected setup: classifier at 202 (three unknown-write prefixes),
empty graph at 207. Independently migratable after genuine graph production:

- `test_genuine_target_settled_graph_is_retained_evidence:224`: exact retained reason.
- `test_target_route_without_receipt_is_found_independently:250` (marker kept/removed):
  owned route+settlement, intentionally NO receipt; preserve retained vs integrity.
- `test_valid_receipt_without_route_or_marker_is_orphan_unassignable:283`: authentic
  receipt then two deletions; preserve unrelated-target orphan reason.
- `test_malformed_or_wrong_key_receipt_is_integrity_failure:312` (two mutations).
- `test_valid_shaped_receipt_with_mixed_genuine_routes_is_integrity_failure:352`:
  two real distinct-household/distinct-turn chains; combine only as negative
  corruption afterward. No same-household D dependency for these two chains.
- `test_receipt_referenced_route_requires_exact_marker:414` (missing/wrong expiry).
- `test_orphan_consume_marker_is_unassignable_regardless_of_expiry:455` (two ages).
- `test_complete_unrelated_graph_passes_and_preserves_exact_source_bytes:495`:
  keep all five source categories nonempty and byte equality.
- `test_bound_search_call_without_marker_or_receipt_still_requires_integrity:525`
  (matching/mismatched call): preserve detection even without discovery artifacts.
- `test_genuine_unconsumed_route_is_retained_only_for_its_target:562` (target/unrelated):
  replace its separate naked route persistence with owned reserve/route, stop before
  consume; preserve one route/reservation and empty marker/call/ledger assertions.

These prove `SqlProfileDeletionSourceIntegrity`'s existing source-graph read contract,
not whole installed status cleanup or profile deletion success. New status rows
must remain unchanged by these read-only checks, including intentional corruption.

## 5. Transaction and pending cases: actual lifecycle dependencies

Path: `tests/integration/data_lifecycle/test_profile_search_transaction.py`.
`_authentic_search_chain:50` creates `_store` even for `decision_code=None` and
`record_receipt=False`; merely avoiding record does not remove constructor failure.
Its recipe must accept/use a real admitted owner in the SAME graph, retain requested
household/subject/turn/phase, and derive `receipt_key` without an unowned fallback.
`_profile_case:191` creates target AND unrelated chains then seeds only target at
`:238`; policy-level migration must establish both profiles first. The explicit
legacy `_seed_owner_profile:170` writes speaker and owner rows: do not reuse it as
authenticated current-turn identity evidence or introduce new seeded speaker rows.
Keep deletion-auth/lifecycle fixture claims distinct from genuine search admission.
Do not silently use `search_feature_state='absent'` or remove installed revocation
handlers to make deletion tests pass.

Preserve all four families, not greener substitutes:

- `test_profile_delete_removes_settled_search_source_atomically_and_replays:372`
  (two decisions): exact target source deletion, original financial bytes, unrelated
  preservation, profile `(0,2,4)`/revocation time, pending job, tombstone replay.
- `test_profile_delete_finalizes_inflight_search_before_source_removal_and_worker_drain:422`
  (marked_sent/network_invocation_starting): real ambiguous full-reservation charge,
  null provider usage evidence, target source deletion, unrelated preservation,
  worker drain 1 then 0 without later changes.
- `test_profile_delete_ledger_insert_failure_rolls_back_every_source_and_profile_row:470`:
  actual trigger fault and exact budget error; preserve all-source/profile rollback,
  active `(1,1,3)` and open job.
- `test_profile_delete_terminal_ledger_contradiction_rolls_back_every_source_and_profile_row:521`:
  genuine terminal source then corruption; preserve terminal-unproven error and
  complete rollback.

These are NOT independently completed by receipt helper migration. The actual
destroyer at `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2853–2979`
finalizes finance, deletes search sources, verifies cleanup, then runs revocation.
`apps/core/src/tuntun_core/services/search/route_authorization.py:1182–1263`
currently deletes receipt/route runtime_settings and consume markers without any
status current/index/household integration. Installed-schema success would leave
projection/source disagreement. Genuine D/source-removal fence/profile-revocation
integration and same-transaction rollback evidence remain required. Add status
coverage/current/index/household to `_full_snapshot` and appropriate chain evidence;
do not hand-delete projections or ignore their dangling sources.

Path: `tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py`.
`_pending_case:47` directly marks pending then revokes target; `_settled_chain:97`
subsequently creates a route for that revoked target in the target test. Installed
positive route setup must occur before actual revocation/crash boundary, or be
explicitly genuine predecessor history. It cannot authenticate a revoked subject.
Unrelated graphs need their own actual active profile and owned route chain.

- `test_upgrade_pending_target_graph_blocks_before_every_downstream_effect:351`:
  preserve retained-target reason, no destroy, no downstream calls, unchanged job
  and sources. Requires explicit pre-revocation history/pending-fixture staging.
- `test_upgrade_pending_receipt_graph_blocks_before_downstream_effects:372`
  (orphan/malformed/missing/mixed): preserve each original reason and total no-effect
  snapshot. The mixed branch creates a second route with SAME turn, DIFFERENT
  household/subject and no second receipt AFTER first receipt. New `start_in_uow`
  rejects an existing receipt for the turn at
  `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:345–353`.
  This exact ordering cannot migrate mechanically. A separately reviewed producer
  could stage two genuine owned route chains before the first receipt if actual
  admission contracts permit it; schema alone is not identity permission. Otherwise
  retain as predecessor mixed history. Never erase the first receipt to mint owner2.
- `test_upgrade_pending_orphan_marker_blocks_regardless_of_expiry:437` (two ages):
  real unrelated receipt then source removals, same no-effects/pending proof.
- `test_upgrade_pending_complete_unrelated_graph_preserves_source_and_orders_completion:466`:
  preserve complete job and exact downstream sequence sessions, action_results,
  backups.delete, database.checkpoint, post_delete_archive, backups.create; all
  nonjob snapshots unchanged. Its ordered downstream objects are labeled service
  test doubles, not physical backup or D proof. Completion requires the real
  installed source-integrity/lifecycle contract, not omission of status rows.

Same-household repeated source creation remains separately blocked by
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:315–319`:
any existing current operation rejects until the real terminal/completion writer
chain exists. Different-household corruption cases do not automatically need that
replacement contract. Do not conflate lifetime release with current-pointer removal.

## 6. Additional transitive assertions that must remain scheduled

In `tests/integration/data_lifecycle/test_export_delete.py`, all nine imported
`_profile_case` families inherit its migration/lifecycle requirements:

- `test_authentic_search_profile_service_completes_and_replays_preserving_audit:7443`
  (two decisions x cascade True/False): audit bytes, financial retention, replay.
- `test_profile_search_consumed_proven_unsent_finalizes_before_route_loss:7522`
  (cascade): released/cancelled, no ledger, optional worker drain.
- `test_profile_search_exact_delete_row_count_failure_rolls_back_service:7564`
  (route/receipt/marker): exact-delete trigger rollback, except intentionally
  precommitted session revocation; open job.
- `test_profile_search_failed_accounting_never_completes_service:7616`
  (ledger_insert/terminal_verification/settlement): retain each original reason.
- `test_profile_search_inflight_service_completes_then_worker_drains:7676`
  (two phases): conservative settlement, complete job, exact drain/replay.
- `test_profile_search_unassignable_graph_rolls_back_active_service:7716`
  (four corruptions): exact pending errors, unchanged non-session rows/open job.
- `test_profile_search_destroyer_requires_same_factory_and_clock:7778`: retain
  both constructor mismatch checks; can later isolate setup without weakening them.
- `test_profile_search_metadata_failure_uses_pending_contract:7818`
  (cascade x target/unrelated x six corruption/source pairs): exact pending type
  and reason, preserve non-session rollback; no source-discovery omissions.
- `test_profile_search_diagnosis_preserves_real_non_search_metadata_failure:7986`
  (cascade): retain genuine non-search metadata corruption's RuntimeError, rather
  than misdiagnosing it as search corruption, plus original rollback expectations.

`tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py:368`
independently constructs an old route/store and imports only the draft alias.
It must use the same genuine owned graph as deletion/archives, not another store
with copied authority. Its consumers are
`test_startup_reconciliation_finishes_delete_after_process_kill_boundaries:868`
(after_tombstone/after_first_backup_delete/after_wal_checkpoint/before_post_backup)
and `test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash:961`.
Keep actual crash/restart, deleted archives, post-deletion identity/financial/source
archive checks, creating-row adoption and WAL sentinel absence. These cannot be
replaced by in-memory mocks or a receipt-only pass. Their runtime includes process
and file effects and needs an explicit later release; this map grants none.

`tests/integration/search/test_search_revocation_successful_replay.py:299` needs
an owned unrelated settled route compatible with the existing actual guard.
Keep read-only replay after the unrelated commitment and byte-exact target chain.
Its own `_successful_case` uses `_started_revocation_case` from
`tests/integration/search/test_search_revocation_accounting.py`; that separate
producer also requires caller review before declaring the entire module ready.

## 7. Predecessor history is not an installed fallback

All requested fixtures currently migrate to head:
`tests/fixtures/provider_routes.py:32–40`,
`tests/integration/storage/conftest.py:24–32`; no-resurrection does so at :94–97.
`tests/fixtures/provider_egress.py:1707` merely aliases the real route factory.
Migration `apps/core/migrations/versions/0023_search_status_lifecycle.py:6–8,55–61`
creates incomplete coverage, not authenticated history or completed installation.

The sole existing predecessor recipe is
`tests/integration/search/test_search_status_persistence.py:60,127–145,209–235`:
it migrates to `0022_owner_approval_evidence`, asserts that exact revision and
ABSENCE of every search_status table, produces real route/finance/receipt history,
then migrates to head and uses actual installation. `_predecessor_receipt` explicitly
forbids installed compatibility use. `install_legacy_index_in_uow` at
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:1051`
authenticates and indexes history under its quiesced transaction; it does not
legitimize newly fabricated installed sources. Reclassifying an existing test as
legacy requires root acceptance of that claim and real before-schema production;
it does not replace installed-schema deletion/receipt obligations.

## 8. Intended selectors and release order (NOT executed)

After root review/explicit transfer, first migrate independently owned route/source
and receipt setup; then run whole accounting and integrity modules so no corruption
parameter is silently dropped. Exact commands from worktree root:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py --tb=short
.venv/bin/pytest -q tests/integration/data_lifecycle/test_profile_search_integrity.py --tb=short
```

For a small unchanged-boundary diagnostic only, this selector avoids route/store
creation; passing it would NOT establish migrated family acceptance:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py::test_genuine_route_less_states tests/integration/search/test_search_accounting_verification.py::test_source_error_reason_is_closed tests/integration/search/test_search_accounting_verification.py::test_denied_quote_recomputes_signed_amount_and_bounds tests/integration/data_lifecycle/test_profile_search_integrity.py::test_statement_classifier_rejects_unclassified_write_prefixes tests/integration/data_lifecycle/test_profile_search_integrity.py::test_empty_search_graph_passes_without_changes --tb=short
```

Only after the explicit lifecycle/history/repeated-owner dependencies are handled:

```sh
.venv/bin/pytest -q tests/integration/data_lifecycle/test_profile_search_transaction.py tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py --tb=short
.venv/bin/pytest -q tests/integration/data_lifecycle/test_export_delete.py -k 'authentic_search_profile_service or profile_search' --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_revocation_successful_replay.py::test_successful_terminal_replay_uses_historical_proof_after_unrelated_commitment --tb=short
.venv/bin/pytest -q tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_startup_reconciliation_finishes_delete_after_process_kill_boundaries tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash --tb=short
```

These are intended selectors, not promises they currently reach assertions or
authorization to execute process/backup work. Existing original receipt families
remain assigned to the other preparer. Full second-pass identity/privacy/probe,
required C positives, D cleanup and Phase1 acceptance remain unfulfilled unless
separately proven; none is waived by an independent verifier pass.

This report was fully read back, hashed and frozen for root review. No old file
or other artifact was edited. Report hash is returned separately to avoid a
self-reference. Stop after handback.
