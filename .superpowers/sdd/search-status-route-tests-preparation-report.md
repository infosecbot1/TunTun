# Route source tests — frozen source-only preparation

2026-09-23. All 53 cases below are **UNEXECUTED**. No Python, pytest, imports,
collection, statics, SQL, Node, installs, Git writes, external actions or children
were run. Source inspection, apply_patch and SHA-256 reads only. This is a draft
for root review, not RED/GREEN, acceptance or release of route implementation.
Owned only the new route module and this prefix's new artifacts; ownership is
released to root at handoff. No existing production, helper or test was edited.

## Inputs and genuine source recipe

Read the full adopted route retry adjudication f13d216f and preparation report
96cae518, source-writer interface report sections 1/3/4, and blueprint sections
4/6/10. Brief SHA-256:
`776a27aa2ab944e3d3222b4e60d9c4d8d34030f846f99635ac1adae647f71c1f`.

The new file is `tests/integration/search/test_search_status_route_writes.py`.
It imports only `_owner`, `_cursor`, `_commit_status` from the extracted actual
same-TEST-TASK fixture; `_ready`, `_request`, `_prepare`, `_reserve`, `_snapshot`,
`_no_new_preparation`, `database`, `route_clock` remain imported from the writer's
preserved budget module. `tests.fixtures.budget` supplies `catalog` and
`budget_evidence`. Financial setup is reused, never copied. `_ready` calls the
real installer and original-UoW start/decision; `_reserve` executes signed owned
budget preparation/reservation before every route case.

Observed helper hashes (concurrent budget writer may subsequently change them):
`tests/fixtures/search_status_owned.py`:
`e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8`;
budget test module:
`e7f30a438cdd1e791adf457f627cd31a17c9bb3a80e2635d1c89ca82334a21e8`.

The source contract binds real request/attempt, reservation, household/turn and
context-session, uses the reservation pricing version and captured source time,
and constructs request commitments with actual `commit_private` under a scratch
root. It is a canonical source-writer fixture, **not** live consent/review/provider
activation. The financial provider-review/accounting fixture remains genuine.
The adapter factory returns real original `AsyncUnitOfWork` instances, retaining
identities only. No UoW wrapper, Db fake, candidate or positive status/index/source
injection is used. Explicit SQL damage/equal-unindexed injection is confined to
rejection fixtures after genuine reservation or genuine route commit.

## Source-counted matrix (not collected)

| Function suffix | Cases | State |
| --- | ---: | --- |
| route_source_index_current_commit_and_exit_before_delivery | 1 | UNEXECUTED |
| source_insert_then_cas_fault_is_complete_rollback_and_same_token_resume | 1 | UNEXECUTED |
| exact_real_driver_rowcount_zero_rolls_back_all_route_writes | 3 | UNEXECUTED |
| independently_valid_changed_canonical_input_rejects_before_open_or_insert | 19 | UNEXECUTED |
| wrong_authentic_owner_or_forged_capability_rejects_without_source_write | 6 | UNEXECUTED |
| actual_source_entry_rechecks_sealed_bytes_before_insert | 1 | UNEXECUTED |
| committed_adapter_continuation_reads_only_exact_source_and_revision | 1 | UNEXECUTED |
| committed_resume_rejects_source_or_index_damage_without_repair | 4 | UNEXECUTED |
| equal_preexisting_source_is_not_adopted_by_first_write | 2 | UNEXECUTED |
| committed_read_exit_rechecks_exact_retained_route_attempt | 2 | UNEXECUTED |
| generic_route_issuance_cannot_bypass_sealed_input | 1 | UNEXECUTED |
| route_lookup_requires_current_unsuperseded_deciding_body | 10 | UNEXECUTED |
| unchanged_rollback_input_cannot_insert_after_expiry_or_real_budget_release | 2 | UNEXECUTED |
| **13 functions total** | **53** | **ALL UNEXECUTED** |

Substitution variants independently validate canonical contracts before entering
the writer-rejection block: valid shifted issue/expiry, idempotency, three review/
policy versions, cap, genuine alternate HMAC commitment, household/turn/session,
subject/authority/consent/privacy fields and route/reservation/request/attempt IDs.
The rollback continuation observes the actual adapter call using identical token,
bytes and owner, distinct original UoW, and no repeat reservation/policy/UUID/time
preparation. Live verifier clock reads remain permitted; route decision-time
preparation is prohibited. Driver triggers produce actual rowcount zero for
source INSERT, index INSERT and current CAS. Complete database snapshots and
the process cursor are compared after rollback. Source/index/current positive
agreement is checked through the adopted exact verifier and independent SQL reads.

The committed path forbids claim, bind, ack, retry, first-write and preparation,
asserts no INSERT/UPDATE/DELETE, exact canonical bytes/key/r+1 and actual read exit.
Post-read close/supersession rejects delivery. Owner cases include actual plan
publication and answer-body resume (fixture plan only), foreign tasks and copies.
All spawned negative tasks are finally-drained. Actual close tests finally await
`handoff.failed`; `_NoResources` intentionally fails cleanup and these tests make
no successful cleanup, terminal state or completion claim.

## Exact implementation prerequisites and adaptations

`__test__ = False` is a **temporary future-only collection guard**. It is not a
skip-based test result. The future route writer MUST remove/change the guard
before genuine TDD, assert expected collection, and run all required cases in the
released group. No passing gate may silently skip these cases under that guard.
The active budget writer must not collect/import this module. Merely collecting
the new file can import dependencies even while `__test__` suppresses tests.

At source inspection, the actual `_SqlSearchRoutePersistence` constructor lacks
mandatory `status` / `status_repository`; `persist_issued` lacks owner/token;
`_resume_issued` / `_read_committed_issued`, `status_route` /
`_status_route_attempt`, and repository `bind_route_in_uow` /
`verify_bound_route_in_uow` remain route-group prerequisites. The inner source
entry must accept exactly adopted key/revision/ownership/status/repository
keywords, independently compare sealed bytes, claim, require genuine absence,
insert and bind in one original transaction. Missing signatures are not RED.
No alternate owner DTO, worker facet method or test-only production seam was
invented to bridge these gaps.

The source insertion currently has no route-expiry check. The unchanged-input
expiry case explicitly requires the adopted live authorization rule; it is an
implementation prerequisite, not a demonstrated failure. The new route kernel
and repository must use the existing trusted clock/source verification as
adopted, preserving historical committed reads without expiry reclassification.

Helpers are assumed to keep the documented preserved exports after extraction.
If the budget writer moves `database`, `route_clock` or any imported helper,
adapt these import paths to its accepted final exports; do not duplicate finance
or edit shared helper ownership. Constructor-level wrong-facet rejection may be
moved inside the negative expectation if final mandatory wiring validates the
pair at construction; never require a later failure when earlier rejection is
already correct. Exact errors for route/source rowcount paths are not yet adopted;
tests require real zero plus PermissionError/RuntimeError, not invented strings.

## Mandatory remaining gates (not implemented by this bounded draft)

- Route shell/claim-close/lost-delivery: both claim/close orderings and late queued
  callbacks; cancellation before/after real callback and commit, commit/result
  delivery loss, unknown outcome, entry failure, incomplete original exit,
  exception preservation and cleanup handoff. Do not duplicate the parallel
  budget shell fault matrix as a claimed route proof; exercise actual route shell.
- Outcome-specific policy abandonment with actual policy+adapter: affirmative
  completed rollback and active owner plus never-sent proof may deliberately
  release; committed/unknown/unclaimed/pending/incomplete/closed cannot release
  merely from persistence exception. Preserve primary error if release fails.
- Legitimate owned route removal followed by replay rejection without recreation;
  damage deletion here is only a negative corruption fixture. Add removed/current
  replacement/retired-token cases through real lifecycle owners, no fabricated
  cleanup proof or terminal state.
- Full production owner forwarding/composition and required-port/call-site
  migration; exact current budget bridge, route kernel extraction and mandatory
  status dependencies. Complete phase/source chain and retained receipt-input
  dependency remain separate required work, not satisfied by private continuation.
- Predecessor 0022 fixture through shared genuine source kernels, migration to
  current schema, complete installer coverage, post-barrier mandatory ownership,
  and genuine retained source/index compatibility.
- Future root-reviewed writer brief; production prerequisites; guard removal and
  expected collection; real focused RED/GREEN; independent spec/quality review;
  proportional fresh tests/statics and full required route/shell/policy gates.

Full Task3/Phase1, Gate B, retention policy, commissioning/soak/trial/release and
all standing Git/install/external/installed/credential/robot holds are unchanged.

## Freeze

New module SHA-256:
`65d5841a925b6fa1434b2b651269091c9d86a24156c3fee034edab296c583924`.
Full-context 790-line new-file patch:
`.superpowers/sdd/search-status-route-tests-preparation-new-file.patch`.
The accompanying `search-status-route-tests-preparation-sha256.txt` records final
module/report/patch hashes. No runtime verification claim accompanies this freeze.
