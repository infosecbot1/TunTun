# First-pass / validation repository draft — HELD / UNEXECUTED

2026-09-23. This is source preparation under the exact bounded brief. The new
target was confirmed absent before creation. Only the new test file, this report,
the full-source new-file patch and the hash manifest were authored. No existing
test, fixture, production source or controlling brief was edited.

**49 planned cases in 10 test functions.** This is a manual source enumeration,
not collection, a RED result, or passing evidence. No Python, SQL, import,
collection, static checker, runtime or test command was executed. Shell reads,
SHA-256 hashing, textual diff generation and apply_patch authorship only were
used. No Git operation, child agent, process discovery/cleanup, installation,
external network, installed database, credential, device or VPN action occurred.
The existing A author retains sole Python/SQL/runtime ownership.

## Artifacts and exact identities

Paths below are relative to this worktree.

| Artifact | SHA-256 |
| --- | --- |
| tests/integration/search/test_search_status_validation_transitions.py | e441d9c1bede5a6b0514b7afccbf8d76ad329968163b168c3cab77aece0e2bf7 |
| .superpowers/sdd/search-status-firstpass-validation-preparation.new-file.patch | 5b02cddcd1f62c82536faf9c5d4d80ca6b1ce00a64b48d95e54e8647ae0dca6b |

The patch is the entire new file against /dev/null, not a context-only summary.
The sibling search-status-firstpass-validation-preparation-manifest.sha256
records these two artifacts plus this report. Its report entry supplies the
report's non-self-referential exact identity. No module `__test__` flag, skip or
xfail grants runtime permission or hides missing support.

## Helper provenance and original-resource ownership

The controlling inputs were read: workflow-validation root adjudication;
workflow-validation preparation sections 3 and 5–7; source-writer interface
section 4; repository blueprint sections 4, 6 and 10.3; the exact bounded brief.
The dispatched-subagent exemption in using-superpowers was inspected; it grants
no additional execution authority.

1. `_owner`, `_cursor`, `start_deciding`, `_commit_status`, `_review`, `_setting`
   and the actual fixture constructor were read in tests/fixtures/search_status_owned.py.
   Each test invokes the synchronous owner inside its own actual async test task.
   This uses the real handoff/bridge/worker facet/repository/BudgetGuard and native
   factory. The real installer/start/decision transactions are reused through
   `_ready`; no cursor, record phase, permit field or candidate is assigned.
2. `_reserved_route -> _seal -> _adapter -> _persist`, `_canonical_route`,
   `_commitment`, `_sql` and `_writes` were read in test_search_status_route_writes.py.
   Their dependencies `_ready`, `_request`, `_prepare`, `_reserve`, `_snapshot`
   and `_snapshot_in_uow`, plus the scratch `database` and `route_clock` fixtures,
   were read in test_search_status_budget_writes.py. `_reserve` invokes the
   mandatory owned BudgetGuard._reserve_search, and `_persist` invokes the
   mandatory _SqlSearchRoutePersistence.persist_issued. The authentic wrapper
   implementations, route persistence callback and actual signatures were read.
3. The budget fixture's catalog and synthetic BudgetEvidenceService constructor
   were inspected. Usage is deliberately 1 input token, 1 output token and 1
   search, matching the genuine owned reservation ceiling; this does not induce
   an unrelated estimate-overrun freeze on the donor/subject fixture sequence.
4. `_route` constructs the exact ControlledSearchPlannedBranch/WebModeDecision
   containing that persisted route, calls real publish_plan and answer, and then
   real SqlSearchRouteAuthorizations.consume_for_adapter_in_uow. The typed plan
   contract, handoff issuance/bind/retry/ack/resume/close and real consume producer
   were read. Consume creates the authentic claim_begun call and marker. No
   provider network invocation occurs; mark_network_invocation_starting is the
   real durable accounting producer method, not a network client.
5. `_advance_accounting` uses real BudgetGuard.mark_sent, ProviderCallRepository
   .mark_network_invocation_starting, authenticated BudgetEvidenceService usage
   attestation, calls.finish and guard.settle. Their actual implementations were
   read, including conservative non-success settlement and proven-unsent release.
   The older test_search_provider_execution.py was read only for this downstream
   sequence: its unowned reserve/persist fixture is neither imported nor reused.
   RedactionReceiptRepository is the actual constructor dependency; no redaction
   row is seeded for search. Donor call/ledger IDs come from another genuinely
   owned and settled source chain in the same scratch database.
6. `_validation_sources` reads canonical route, genuine accounting and exact
   receipt absence in one original read transaction. It obtains call/ledger IDs
   from actual verification, returns only those IDs across run_sync, fully exits
   and constructs the actual _SourceIds on the owning loop. Both accounting and
   receipt verifiers and their source predicates were read. No fabricated
   VerifiedSearchAccounting, receipt, call or ledger row supplies positive proof.
7. `_attempt` is a test-only native-UoW exerciser, not a production shell/API.
   It uses accepted transition_in_uow arguments verbatim. Repository claim and
   candidate recording are untouched; both projection rows are compared inside
   the original transaction, including exact key, reservation/route, phase, v
   and revision. Private cursor assertions bracket run_sync, commit and full
   exit; only the real acknowledged candidate advances it. Repository _prove,
   _state, transition_in_uow, bridge _body_event/_candidate/_ack/_retry, native
   async/sync entry, run_sync, commit/rollback/exit/aclose were read. Worker
   callbacks use repository/evidence/source values, not handoff issuance.
8. `_lifetime` closes retained actual originals and, in close-race cases, drains
   the existing cleanup owner created by the real handoff._request. It suspends
   the actual producer lifetime and signals its existing quiescence future,
   never constructs a replacement cleanup owner. The fixture's _NoResources
   remains deliberately failing; the drained cleanup result must contain an
   error. No cleanup_complete write or successful durable finish is asserted.
   Primary exceptions are preserved; secondary notes call BaseException.add_note
   directly with a fixed content-free string, never exception repr or an override.
   Each secondary note addition is narrowly guarded by suppress(BaseException),
   so note storage/allocation failure cannot replace the original primary. Actual
   cleanup faults are still raised when there is no primary exception. This
   incorporates root's provisional review request before final source freeze.

The fixture owner deliberately does not establish privacy/live consent/provider
authorization readiness. The route source/consume/financial producers are real;
the complete workflow authorizer and provider dispatch ordering remain separate
B integration requirements.

## Planned case matrix

All rows below are **HELD / UNEXECUTED**.

| Test function suffix | Parameter combinations | Count | Intended evidence |
| --- | --- | ---: | --- |
| genuine_consumed_first_pass_then_settled_validation_is_atomic | single | 1 | Actual claim_begun call accepted at first-pass; current/index atomicity; cursor unchanged before exit/ack; genuine finished succeeded settlement; exact four source IDs and v=true. |
| first_pass_invalid_issuance_never_writes | prior_phase, no_route, reservation, route | 4 | Wrong prior phase, absent bound route, altered source tuple reject before SQL writes. |
| captured_owner_and_fence_reject_without_writes | two entry events × key, revision, copied_token, foreign_task | 8 | Exact retained key/revision, token identity and actual task ownership; no durable changes. |
| real_close_before_worker_claim_fences_transition | two entry events | 2 | Actual close after native binding, before worker claim; no transition writes; native rollback and retained lifetime drainage. |
| validation_rejects_actual_incomplete_or_non_success_accounting | outstanding, claim_begun, marked_sent, network_unsettled, finished_unsettled, failed, cancelled, ambiguous, unsent_released | 9 | Real producer states verified before rejection. Outstanding/not_claimed remains reserved and is rejected by issuance; the remaining eight use authentic first_pass state. |
| validation_rejects_each_foreign_genuine_source_id | reservation, route, call, ledger | 4 | Each mismatched tuple member comes from real donor sources. Reservation/route fail issuance; call/ledger require repository rejection. |
| validation_rejects_unexpected_receipt_key_without_fabricating_a_receipt | single | 1 | Mutation rechecks receipt absence after valid preflight; deliberate malformed key content rejects. This is corruption, not a successful receipt producer. |
| real_sql_fault_rolls_back_both_and_same_token_retry_keeps_fence | two entry events × current_zero, index_zero, index_abort | 6 | Real SQLite trigger zero-row/current CAS and index faults; actual driver rowcounts; first current UPDATE rolled back after index failure; affirmative rollback/full exit/ack before same-token retry. |
| active_refresh_preserves_exact_phase_validation_and_sources | first_pass, validating × none, validation_bit, source, phase_jump | 8 | Valid refresh advances both revisions exactly once and preserves exact tuple/phase/v; altered v/source/phase rejects. |
| negative_sql_drift_is_rejected_without_observer_repair | two entry events × current, index, source | 6 | Deliberate current/index revision divergence or malformed canonical source stays damaged; no observer repair or refreshed cursor rescues the permit. |
| Total | 10 functions | 49 | Source enumeration only. |

For incomplete accounting there cannot be an authentic own ledger ID. Those
negative inputs use the genuine donor ledger (and donor call only for not_claimed)
without inserting any substitute row. Non-success settled cases use their own
authentic call/ledger pair, isolating the successful-outcome prerequisite.
The outstanding/not_claimed case intentionally asserts early issuance rejection;
it is not described as an executed validation repository accounting branch.

The SQL fault triggers are created inside the original test mutation transaction.
Native BEGIN IMMEDIATE and rollback govern both trigger DDL and projection writes;
the test additionally asserts the trigger is absent afterward. No fabricated
rowcount or fake original outcome supplies retry permission. Retry passes the
identical token, key, captured revision and tuple after affirmative rollback.

## Missing prerequisites and requirements outside this draft

The inspected repository implementation accepts only decision_entered and
active_phase_refresh for starting/deciding/reserved, hardcodes v=false in its
active candidate helper, and mirrors only reserved metadata. It does **not yet
implement B first_pass_entered, validation_entered or their required active
refresh relation**. Root must release that implementation and later runtime
ownership explicitly; these source drafts are not observed behavioral failures.
The bridge already knows those events, but that does not supply repository SQL,
source proof or candidate support.

Full workflow `_enter_first_pass` and `_enter_validation`, mandatory orchestrator
dependencies/run fences, real authorizer/request bindings, no dispatch before
first-pass ack, no source validation before validation ack, captured-fence drift
across preflight awaits, cancellation/partial-entry/unknown-commit shell cases,
and all branch forwarding remain B integration work. This file does not exercise
those production lexical shells; its `_attempt` helper is explicitly test-only.

An authentic unexpected *successful* SearchReceipt requires the still-pending C
owned receipt producer/signing/bind path. No successful receipt is fabricated to
cover that missing path. Only malformed unexpected source-key presence is drafted
here. The normal answered branch and both limitation branches, signed receipt
preparation/retry/committed replay, and terminal source binding remain C.

Authentic terminal replacement, approved audit/no_web/failure/interruption,
successful completion, lifecycle publication, startup recovery, full owner/API/UI
integration, full caller migration and acceptance remain D (with the existing
Gate B prerequisites where required). No terminal/receipt/completion rows are
seeded for positives. No installed/home/Phase1 gate or deployment is authorized.

## Read-source identity ledger

These are observed read-source anchors, not a frozen replacement for A's
independent acceptance hashes. Root must compare current shared sources before
transferring this held draft. All paths use their actual filenames.

| Source | SHA-256 |
| --- | --- |
| .superpowers/sdd/search-status-firstpass-validation-preparation-brief.md | 101ecdf62378260bbbe5c4b431f51afe4153592cb418f0b74b9f33b5d5ccb13a |
| .superpowers/sdd/search-status-workflow-validation-root-adjudication.md | 2afd3d8711af01ba825e5ddf0aafaf1dc8acb4e0bdfd75a6cecfee89fd656510 |
| .superpowers/sdd/search-status-workflow-validation-preparation-report.md | 5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780 |
| .superpowers/sdd/search-status-source-writer-interface-report.md | ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1 |
| .superpowers/sdd/search-status-task3-repository-blueprint.md | b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10 |
| tests/fixtures/search_status_owned.py | e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8 |
| tests/fixtures/budget.py | 2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2 |
| tests/integration/search/test_search_status_route_writes.py | 1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f |
| tests/integration/search/test_search_status_budget_writes.py | fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85 |
| apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py | 9d94854de1fc0d512b0cf517937441ef1c92213b23af35e8c077f8b01451bf42 |
| apps/core/src/tuntun_core/services/search/status_writes.py | b11abe9a092bb43cd9fb5bc41d7abd98308fd3775cfb7e8f061e11bae27e521a |
| apps/core/src/tuntun_core/services/search/operation_handoff.py | de4bf6bc77db1669f2b4dbd340ead315289a1b1927abae447d51aee492c75009 |
| apps/core/src/tuntun_core/services/search/route_authorization.py | 5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba |
| apps/core/src/tuntun_core/services/search/receipts.py | 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 |
| apps/core/src/tuntun_core/services/budget/guard.py | 382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1 |
| apps/core/src/tuntun_core/services/budget/evidence.py | 8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273 |
| apps/core/src/tuntun_core/services/providers/call_repository.py | a1275b26547cf52b7bf7509b63facc6e0efe28b9eeafc22e665bdfac32053a2d |
| apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py | 8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700 |
| apps/core/src/tuntun_core/bootstrap/container.py | 775f3de48b9afe8a93aecef53af5d2ea9a811b6ac9e16eefcd91342e7f35ff4a |

## Ownership handback

Source ownership of the new held test and all three companion artifacts returns
to root at handback. This author will not edit them afterward without an explicit
new transfer. Root owns full review, corrections, scope acceptance and any future
runtime transfer. A's existing production/runtime ownership and every standing
hold remain in force.
