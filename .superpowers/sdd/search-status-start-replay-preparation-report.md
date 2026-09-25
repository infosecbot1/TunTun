# Known-committed start replay — SOURCE-ONLY preparation

2026-09-23. Frozen UNEXECUTED test draft for full root review. This is one core
handoff/repository increment, not workflow, lifecycle, composition, readiness or
release acceptance. No Python, SQL, import, collection, static or test runtime
occurred. Source reads, apply_patch writes, line counting and SHA-256 hashing
only. No existing production, test, helper or ledger was edited; no children,
Git operation, install, external/network/device/credential/process operation or
cleanup was performed. The route author remains sole runtime/current-source
owner. The dispatched-subagent exception in using-superpowers was read.

## Scope and exact adopted APIs

New draft: `tests/integration/search/test_search_status_start_replay.py`, 619
lines. SHA-256:
`edb9d52def97f170cbef2d8785906d8d0c6e354d065b6a310bcfcc0568cd6ceb`.
Module docstring says UNEXECUTED and `__test__ = False`; neither is import safety.
No missing API fallback, alias, compatibility helper or synthetic issuer exists.

The direct calls target root adjudication2afd3d87:

- `handoff._status_committed_start(record, start)` returns original household,
  operation, turn, context session, admitted_at, committed SearchOperationKey.
- Its private bridge `_committed_start(slot, start)` verifies the retained slot,
  start identity, acknowledged key and cursor; tests exercise it through handoff.
- `repository.verify_started_in_uow(tx, *, key, household_id, operation_id,
  turn_id, context_session_id, admitted_at) -> None` verifies the exact stored
  operation. These methods remain absent prerequisites in inspected source.

The test-only `_read` follows lookup, one genuine fully exited read original,
second actual lookup, then loop-side result delivery. Worker callbacks return
None and never return owner, permit, candidate, key, original or coroutine.
The loop-side test tuple return is an assertion convenience; the adopted future
workflow `_read_committed_start` returns None. This helper is not production
shell validation.

## Source-counted matrix — all UNEXECUTED

Twelve test functions, 36 parameter-expanded cases counted from source, not
collected or passed. Three iterations inside each positive repeat case are not
three additional cases.

| Draft function suffix | Cases | Intended core assertion |
| --- | ---: | --- |
| start_replay_after_own_or_later_ack_is_exact_and_read_only | 2 | Genuine start alone and start followed by genuine decision ack; three reads preserve every table/cursor and original outcome; second lookup observes complete read exit. |
| exact_record_and_start_identity_rejects_without_read | 5 | Copied/field-forged start, copied record, foreign start and foreign record reject before SQL. |
| foreign_task_cannot_lookup_actual_retained_start | 1 | Actual foreign task rejects; bounded cancellation/drain in finally preserves a primary error. |
| start_without_complete_committed_ack_cannot_lookup | 5 | Issued unclaimed, bound unclaimed, claimed pending, native committed before exit/ack, explicit actual rollback. Claimed pending also exits by actual rollback. |
| native_unknown_or_incomplete_start_never_grants_lookup | 2 | Real driver commit-then-raise produces unknown; actual close fault leaves committed exit incomplete. Same-original recovery cannot resolve unknown, but complete known commit plus actual ack can grant lookup. |
| genuine_commit_lost_delivery_retains_key_only_after_exit_and_ack | 2 | Real AsyncUnitOfWork.commit completes then delivery raises error/CancelledError; exact primary retained, no inferred outcome, actual exit/ack required. |
| repository_rejects_changed_original_tuple_without_repair | 6 | Changed household, operation, turn, original session, admitted time, admission-sequence key reject with read-only SQL and identical complete snapshot/cursor. |
| independent_corruption_rejects_exact_replay_without_repair | 7 | Separate corrupted pointer, missing current row, missing coverage, changed turn/session/time and nonexistent reservation pointer; snapshot taken AFTER corruption remains unchanged. |
| real_close_between_owner_lookups_fences_delivery_after_full_read_exit | 1 | Deterministic worker/loop barrier invokes genuine `_request(stop)` after verifier; complete read exit precedes rejected second lookup; no delivered tuple. |
| tuple_changed_after_lookup_rejects_and_never_refreshes_owner_cursor | 1 | Genuine later decision ack preserves retained admission/key; subsequently corrupted session cannot replace those inputs or refresh cursor. |
| pending_later_decision_fences_start_until_its_real_ack | 3 | Later issued/claimed/native-committed-but-unacknowledged decision blocks start lookup; genuine completed decision ack restores read. |
| genuine_revision_change_at_read_exit_adds_no_lookup_authority | 1 | Same-task real decision transaction interposed after read exit advances cursor once; exactly that decision token is issued, lookup returns the unchanged original tuple/key. |

The last case deliberately permits a genuine later same-operation phase. The
adopted lookup/verifier has no expected-revision argument or revision return.
This draft does not invent a rule requiring last ordinary ack=start, freezing
revision at start, or rejecting every legitimate phase change around a read.
It checks that lookup produces no new token or refreshed revision. The session
tamper case changes source after the first lookup and before its frozen-input
verification; it is a deterministic boundary case, not a concurrent SQLite
writer inside the native BEGIN IMMEDIATE transaction. Producer-held stale
mutation-fence tests remain future integration gates.

## Genuine fixtures, negative corruption and bounded teardown

The imported shared `_owner` begins inside the actual test task and supplies its
real bridge/facet/repository, admission and lifecycle. Shared budget test module
supplies scratch database, clock and whole-table snapshot only; no financial or
kernel recipe is copied or invoked. The genuine installer commits before start.
The start callback calls actual start_in_uow; actual original commit, complete
exit and handoff acknowledgement supply the cursor. The decision callback
likewise calls real transition_in_uow. No manually populated positive rows,
status candidates, outcome flags, terminal sources or cleanup flags exist.

Read guards forbid start, mutation issuance, bind, claim, candidate recording,
ack, retry, public selection and commit. SQL recording rejects DML/DDL in the
read. Complete snapshots cover watermark, pointer/current, index, coverage and
all other scratch tables, including empty index/source tables. These source-less
start/decision cases do not prove nonempty route-index replay or source retention.

Negative tamper SQL uses a finite explicit column map; it deliberately corrupts
already genuine state. It does not count as an authorized producer, successful
terminalization, replacement or removal. Missing-row rejection is corruption
coverage only; it does not prove a genuine lifecycle removal workflow.

The imported `_worker_loop_action` uses bounded thread Event plus loop callback
and restores/releases its barrier in finally. No sleeps or helper owner tasks
are used. One actual foreign task is bounded and drained in finally. `_case`
closes captured SAME originals in SAME test task after each inner fault context
restores. It then suspends that fixture body and signals its existing quiescence
future, waits on the EXISTING cleanup owner with WAIT_SECONDS, and requires its
actual error result. Shared `_NoResources` raises intentionally. No replacement
UoW rescue, new cleanup owner, successful cleanup assertion or teardown ack can
make a test pass. Finalizer errors attach opaque notes to existing primary errors
via BaseException.add_note; they do not replace the primary/cancellation.

The test-only reader uses native context exit and same-task finalizer recovery.
It is not a copy of a production generalized transaction executor. Native
ambiguous-commit and incomplete-exit tests inspect actual transaction outcomes;
no direct mutation of those outcomes occurs. The delivery-loss cancellation case
injects CancelledError after actual async commit, not an external task.cancel
race; true in-flight producer cancellation remains a future shell gate.

## Prerequisites and required future gates

1. Root must fully review this exact source and artifact delta before any runtime
   handoff. Freeze final route source identities; the hashes below are provisional
   concurrent-source observations, not route acceptance.
2. Implement the adopted private handoff/bridge lookup and repository verifier
   with real retained identity/current/coverage/session checks. Missing methods
   are prerequisite failures, never claimed behavioral RED.
3. Explicit sole-runtime release precedes import/collection, marker change,
   source-aware statics, genuine focused RED/GREEN and proportional existing
   bridge/repository/fixture regressions. Nothing passed in this preparation.
4. Exercise actual ControlledSearchWorkflow `_start_status`, `_enter_decision`,
   `_read_committed_start` and shared graph wiring. Include real failed entry,
   failed recovery, secondary ack/exit, in-flight cancellation, original-primary
   preservation, owner revalidation and no public/automatic retry. This draft's
   core reader is not a substitute for those producer shells.
5. Authentic terminal-session minimization, replaced/removed/retired-start
   positives and terminal-retained original-session verification require real
   terminal/completion/lifecycle producers. They are explicitly UNPREPARED here.
   Never fabricate terminal rows, cleanup_complete, retired slots or replacement
   owners to count them. Source/index replay after real reservation/route writes
   needs final route fixtures and its own controlled integration increment.
6. Full first-pass/validation, receipt/signing, cleanup/restart/publication,
   owner/API/UI, Gate B, installed/home, Phase1 and existing workflow/static
   failures remain outside this bounded draft. No acceptance is inferred.

## Read-source identities

All SHA-256 values below are source observations only. Paths are worktree-relative.

| Path | SHA-256 |
| --- | --- |
| .superpowers/sdd/search-status-start-replay-preparation-brief.md | d13d55f97362d01e3059a1faedff9581728238be5141e7990dcdbf9fe1a3fc37 |
| .superpowers/sdd/search-status-workflow-validation-root-adjudication.md | 2afd3d8711af01ba825e5ddf0aafaf1dc8acb4e0bdfd75a6cecfee89fd656510 |
| .superpowers/sdd/search-status-workflow-validation-preparation-report.md §§3–4 | 5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780 |
| .superpowers/sdd/search-status-source-writer-interface-report.md §3 | ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1 |
| .superpowers/sdd/search-status-source-writer-interface-root-adjudication.md | 89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b |
| .superpowers/sdd/search-status-task3-repository-blueprint.md §§4/6/10 | b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10 |
| apps/core/src/tuntun_core/services/search/operation_handoff.py | a476218573d8cecd903db75452466d4d6252c8be109e8338ec419c45464dad4c |
| apps/core/src/tuntun_core/services/search/status_writes.py | 14c8add2001cf0b9d3250690734dcb22a96b3b741014246fddc5754141366521 |
| apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py | 2d91c25b980ec39e3ef2ca87000a7a7cae93908fb33154433cd7111de6dad914 |
| apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py | 8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700 |
| apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py | 7d9befdf92b9ba3e89403d31294f5fe2919e0750686e741106e0e57970ab77c9 |
| tests/fixtures/search_status_owned.py | e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8 |
| tests/integration/search/test_search_status_budget_writes.py | fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85 |
| tests/integration/search/test_search_status_budget_shell.py | d54ced28b64aaab8cfc645fb1d40668189aae35f06fcae10de2a5ce14e31838c |
| tests/integration/search/test_search_status_bridge_transactions.py | c710996795a67e45c68ede8d403455f07f15f344de029888e5447382962aef9f |
| tests/integration/search/test_search_status_mutations.py | 0c57d56c376fb1ea9f6b219f625cb3f234788558e3a0b88ae9f0d343220d875d |

## New-file delta and freeze

Only the named draft, this report and these uniquely named NEW artifacts were
written using apply_patch:

- `.superpowers/sdd/search-status-start-replay-preparation-v1-new-files.patch`
  contains the full new-file draft/report delta against /dev/null.
- `.superpowers/sdd/search-status-start-replay-preparation-v1.sha256`
  records the final draft/report/patch hashes. Manifest self-hash is returned in
  the handoff to avoid recursive content.

This report is itself source-only and does not authorize importing its draft.
All standing Git/install/download/sync/network/browser/listener/SSH/VPN/Reachy/
installed DB/Keychain/credentials/process discovery/kill/cleanup and major-policy
holds persist. No readiness or successful completion evidence is manufactured.
