# Genuine owned search-budget tests: source-only preparation

2026-09-23. DONE for the bounded preparation assignment; UNEXECUTED.
This is neither behavioral RED nor a passing gate. Missing callable dependencies
must be staged and the sole runtime owner must release execution before import,
collection, formatting, or test execution.

Owned files only:

- `tests/integration/search/test_search_status_budget_writes.py`
- `.superpowers/sdd/search-status-budget-tests-preparation-report.md`

Test file SHA-256:
`fec7ca9923d55966ee7993636f3a5fcfc80c4a2a3c8f7f8043c51445024e7a0b`.

## Adopted requirements and inspected dependencies

Read the preparation brief `e1c7e06e28d342772f6e6c6da576be7145f3c042f9d70f90b9d89d9a0a25e1cb`,
the adopted source-writer interface report
`ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1`,
root adjudication `89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b`,
and repository blueprint sections 4, 6 and 10, including claim/original-UoW,
denial, exact verification and state-relation requirements. Used the TDD skill
and its testing-anti-patterns reference, subject to the explicit source-only hold.

Inspected actual guard reserve/signing/rowcounts, consent budget construction,
handoff/bridge issuance, current review parser and runtime identity verification,
canonical contract parser, signed catalog/evidence fixtures, FakeClock, actual
async UoW outcomes/result boundary and the existing source-less mutation fixture.
The unit budget boundary tests supply the canonical reviewed-fixture recipe.
The new module does not import another test module. Current repository evidence
shape and table names were read; the concurrent mutation implementation was not
adopted as accepted behavior or edited.

## Exact source-counted cases

15 `async def test_...` functions; 40 expanded cases counted from source literals,
NOT collected. No module-level skip/xfail turns missing APIs into apparent success.

| Test function suffix | Cases | Prepared assertion |
| --- | ---: | --- |
| `public_service_binds_every_real_financial_outcome` | 5 | allow, soft warning, hard limit, unknown price, cloud freeze; exact source, authentic/absent pricing as appropriate, canonical turn binding, deciding r1 to reserved/deciding r2 |
| `status_cas_failure_rolls_back_already_written_source_binding_and_warning` | 1 | genuine source/binding/warning visible inside original transaction at status CAS; original rolled back/exited; whole database and cursor unchanged |
| `financial_cursor_advances_only_after_actual_original_commit_exit_and_ack` | 1 | real original commit and exit observed transparently; cursor remains prior at both boundaries, then agrees with selection after shell acknowledgment |
| `real_source_rowcount_failure_rolls_back_whole_transaction` | 3 | ignored reservation, turn-binding and warning INSERT; exact existing rowcount errors, whole database rollback and unchanged cursor |
| `immutable_same_owner_retry_preserves_signed_source_uuid_and_times` | 1 | real rolled_back acknowledgment, actual same-task retry of identical prepared object/permit, distinct original UoW, whole source-row equality including signed pricing/creation/expiry |
| `rollback_retry_rejects_changed_input_or_token_before_source_insert` | 4 | changed request ID, attempt ID, reservation ID or copied permit; no source INSERT or database/cursor change |
| `same_prepared_retry_rechecks_current_authorization_and_budget` | 7 | expired reservation, changed Singapore month, missing/expired/wrong-purpose real review reject; current freeze/hard commitments create genuine denial |
| `malformed_actual_ownership_rejects_before_any_source_insert` | 5 | copied token, foreign actual record, foreign actual handoff, foreign task or mismatched reservation ID |
| `rollback_retry_is_rejected_in_another_task` | 1 | same retained rollback token cannot be retried by a different task |
| `generic_search_reserve_cannot_bypass_owned_status` | 1 | generic reserve(web_search) rejects without source SQL |
| `generic_non_search_reserve_preserves_authentic_finance_without_status_mutation` | 1 | genuine signed LLM reservation and turn binding, all status tables/cursor unchanged |
| `one_call_ceiling_cannot_be_changed_by_request` | 3 | zero, two and sixteen search calls rejected by the existing exact-one-call contract |
| `same_phase_refresh_preserves_real_bound_reservation_and_advances_once` | 2 | allowed reserved and denied deciding real sources persist unchanged while r2 advances exactly to r3 |
| `known_committed_exact_verifier_is_read_only_and_never_repairs_source` | 3 | intact source verifies; deleted source or changed canonical turn binding rejects; genuine original committed acknowledgment, no rebind/claim/INSERT/repair |
| `fresh_service_invocation_cannot_rebind_an_existing_reservation` | 2 | allowed and denied first binds cannot be followed by a new public reservation invocation |
| Total | 40 | Source count only |

## Fixtures, original ownership and fault points

Each case uses a private mode-0700 synthetic SQLCipher directory under its test
tmp_path, head migration, real engine, actual AsyncUnitOfWorkFactory and actual
original UoWs. Fixture teardown closes its factory/engine and removes only its
own DB/WAL/SHM files. This describes prepared code, not executed cleanup.

The synchronous `_owner` context begins the real PrivacyOperationTracker,
SessionAdmission and handoff inside the test task. It constructs exactly one
bridge worker facet and supplies that same instance to the repository/service.
`_ready` installs real empty coverage and commits/exits/acknowledges actual start
and decision_entered repository mutations. No slot cursor, `_Candidate`, positive
status SQL row, financial source row or fake successful accounting proof is seeded.
Final lease release is fixture lifetime release only; resource stubs raise if
called and never pretend cleanup completed.

The guard receives a factory closure that records actual original objects and
returns those objects unchanged. It does not wrap a UoW or furnish outcome proof.
The boundary test temporarily observes the actual class's commit and exit methods,
awaiting their original implementations without modifying outcome, transaction,
callback or authority. Its cursor observations run on the original task, not on
the SQL worker. All worker results are primitives/ordinary permitted contracts;
loop owner/record references and mutable private keys are not returned or captured
by test SQL callbacks. The test evidence root is the real fixture's immutable bytes.

The review recipe uses the real SqlcipherCurrentProviderReviews and canonical
review document with a recomputed hard-limit settings digest and matching
synthetic RuntimeProviderIdentity. No CurrentReviews no-op authorizes positives.
The stock signed catalog/evidence fixtures derive the real 15,036-micro-SGD
one-call amount. An empty real catalog creates unknown-price denial. Month drift
uses an extended real catalog/FX validity interval and crosses 23:59:59 Singapore
by two seconds, isolating month from the still-valid 900-second reservation expiry.
Current commitments come from a genuine 6,000-micro-SGD LLM reservation, never
invented ledger rows.

The exact-CAS driver listener runs at UPDATE search_status_current, reopens the
already-written real source/binding (and warning when applicable) using that
same connection, then raises a dedicated injected error. It does not replace
claim, source verification, accounting or repository success. Whole database data
snapshots before/after distinguish real transaction rollback from pre-SQL rejection.
Scratch RAISE(IGNORE) triggers exercise actual zero-row INSERT handling; every
listener/trigger has finally removal. Foreign-task tests cancel/join in finally;
there are no sleeps or unbounded barriers.

## Callable prerequisites and interface concerns

1. Mandatory `SearchBudgetService(budget, *, status, status_repository)` and
   `reserve_one_call(..., handoff, record)` must exist. Ordinary guard.reserve
   must reject web_search while preserving ordinary categories.
2. Real `_prepare_reservation(request, *, reservation_id)` and mandatory
   `_reserve_search(prepared, *, handoff, record, ownership, status,
   status_repository)` must exist, retain immutable initial input for retry,
   and run actual claim/source insertion/repository bind in one callback.
   The tests deliberately assume no private prepared storage layout. They retain
   object identity and compare the complete real pre-rollback source row with
   the committed row. Changed request/attempt IDs use fresh malicious preparation
   only in negative cases. Checking UUID alone is insufficient for that requirement.
3. The repository must support mandatory facet construction, genuine start and
   transitions, `bind_reservation_in_uow` with the exact adopted key/revision/
   ownership/reservation/time signature, and source-aware allowed/denied refresh.
   Caller/source snapshots and verifier assertions must survive real result
   quarantine. Missing constructors/methods are prerequisite failures, not RED.
4. `verify_bound_reservation_in_uow(db, *, key, resulting_revision,
   reservation_id, recorded_at)` is the adopted explicit read-only interface.
   Tests select it only after actual _reserve_search and original committed ack;
   they do not invent committed=True, claim again, or repair source/index links.
5. Retry must recheck current time/review/month, not immutable created_at as live
   authorization. Existing missing/exact-purpose review rejection is PermissionError.
   Newly required expired-reservation/current-month failures assert only the closed
   PermissionError family; no new error strings are invented. Frozen/hard-limit
   changes intentionally remain real denial rows. Unknown/frozen denial preserves
   its intentionally absent signed pricing columns and must still pass canonical
   accounting/source selection.
6. Transparent driver hooks match the actual unquoted status UPDATE/source INSERT
   forms inspected in this repository. If real factoring changes SQL spelling,
   adjust only these observation predicates to the real statements; do not replace
   authoritative verification with fake success. Source review corrected bounded
   canonical parser arguments to encoded bytes, max_bytes=1024 and canonical=True.

## Remaining unprepared cases and release boundary

The scoped cases do not cover cancellation/lost callback delivery during commit,
unknown/incomplete original exit, source claim versus live close, or a stale
known-commit verifier after a later source-aware refresh retires the prior ack.
They do not cover an already-committed search-source recovery invocation's exact
async delivery entry point; the adopted explicit verifier itself is exercised
read-only from a real retained acknowledged permit. No new async replay API is
invented. Exact signed-input alteration with unchanged request/attempt/UUID and
unmodified object identity is not constructed; immutable retry proves complete
row equality, while altered canonical request/attempt inputs are covered.

Those are additional preparation/execution obligations if selected for the writer
gate, not claims of coverage. Route/receipt/provider execution, lifecycle/restart,
real no_web audit proof, cleanup completion, installed data and Gate B are outside
this bounded file. No denial is projected as no_web or successful cleanup.

Only source reads/searches, SHA inspection, scoped diff inspection and apply_patch
edits were performed. No Python/SQL/Node execution, imports, collection, test run,
formatter, network, browser, provider, installed DB, credentials, listener process,
Git write, child agent, or other-file edit was performed. The SQL and event hooks
above exist only as unexecuted test source. Runtime remains with the designated
repository/mutation execution owner. Root source review and explicit runtime
release are still required before any behavioral RED/GREEN claim.
