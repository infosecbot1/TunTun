# Async cleanup — next diagnostic inventory

2026-09-24. Source-only inventory of the five historical failures selected by ROOT.
No implementation, fixture migration, runtime/import/collection/test/lint, Git,
network, native operation or installed-state access was performed. Only this
Markdown artifact was written. This does not select a major design or reopen any
previously asked policy question.

## Outcome

The five historical failures concern cancellation before receipt production.
The recent receipt-only completion repair does not provide their missing
nonreceipt terminal-source authority. A separate **current fixture precondition**
also exists: all five obtain the search graph from `_status_graph`, which binds the
real process/native factory but does not prepare or bind a captured subject.
Current start persistence requires that subject. A fresh diagnostic may therefore
stop before the historical policy/reservation gates, not reproduce the old failure
at its former boundary.

This is a source-supported prediction, not a claim that any of the five currently
fails or passes. The current subject requirement also exists in the saved
pre-receipt repository (`receipt-completion-before/search_status_repository.py:410–413`);
it is not introduced by this receipt patch.

## Historical evidence, kept distinct

Fully read `search-process-binding-root-verification.md` and the recorded command,
poll and terminal objects in `search-process-binding-root-terminal.json`.
The latter matches the requested historical SHA256
`80540dbbf2f3d4cf5f0b72c53826414001cf18ab2b79a53d6c3e89641f0e544a`.

That exact old selection ended at terminal `39910e`: **76 passed, 5 failed,
2 warnings, 53.51s**, exit1. The verification report separately records that an
exact historical beforeimage overlay reproduced all five before the process guard
repair. This inventory did not replay that overlay or inspect unrelated history.

Historical primary/downstream failures were:

- Privacy1: explicit search close returned `search_status_pending_recovery`, with
  retained task and provider-operation safety errors during cleanup.
- Transport1: the cancellation barrier saw `operation_coverage_unproven`, then
  `turn_safety_blocked:provider_operations_unproven`.
- Budget-drain3: the same operation-coverage/barrier failure; the first two then
  encountered `turn_safety_blocked:owner_recovery_required` in cleanup. The queued
  case preserved the barrier failure with a secondary cleanup note.

Do not reinterpret those safety refusals as successful cancellation or replace
their positive completion assertions with denial assertions.

## Exact five-case inventory

| Case | Current source boundary and retained contract | Receipt repair relevance |
| --- | --- | --- |
| Privacy1 — `test_controlled_search_pending_handoff_is_covered_before_budget_scan` | `test_global_reconciliation_runtime.py:838–965`: genuine native tracker/session/process graph, real route lifecycle, completed `decide` plan before privacy closure; budget probe must remain blocked with no reservation SELECT while the pending search lease exists, then complete only after real close. No `answer` or receipt production. | Receipt generation helper returns for nonreceipt cursor. No new receipt witness/terminal receipt can arise from closing this plan. |
| Transport1 — `test_adapter_cancellation_closes_real_controlled_search_owner` | `test_transport_reconciliation.py:622–694`: tracked owner held before delegated mode-policy decision, transport reconciliation cancels the real session and must obtain an exact effect receipt only after owner/operations/session are quiescent. Uses the explicitly recording-only `_RouteLifecycle` via handoff `_dependencies`. | New finish/completion cannot convert a pre-policy cursor or a recording-only close call into terminal source proof. |
| Budget-drain1 — `test_actual_wrapper_joins_search_reserve_worker_before_reconciliation` | `test_search_operation_budget_drain.py:328–391`: real contract wrapper and tracked join; hold actual reservation worker commit, prove no budget scan before worker/body exit, then cancelled output, closed audio, exact released/finished reservation with no provider/route and idle session/coordinator. | Cancellation precedes route/provider/receipt. The native reservation drain remains necessary; receipt completion is not a replacement. |
| Budget-drain2 — `test_unregistered_search_drain_covers_late_reserve_commit` | Same file `:395–440`: direct unregistered `decide`, actual reservation worker already claimed and blocked at commit; real TurnDrain must wait without a tracked wrapper, direct caller cancels work, then exactly one post-terminal reconciliation and settled financial state. | No receipt is produced; genuine committed reservation/source cleanup is still distinct from authenticated terminal search status. |
| Budget-drain3 — `test_unregistered_search_drain_covers_queued_reserve_before_claim` | Same file `:444–615`: queued reserve released only after real drain seals; exact `operation_turn_sealed`, zero reservation originals/SQL/provider/ledger, then real complete cancellation and one empty reconciliation. | No receipt and intentionally no reservation original exist. Do not invent a rollback, receipt or terminal source for this branch. |

All three budget tests share `search_harness` at lines 145–232, which uses the real
`SearchRouteTurnLifecycle`, shared process-leased SQL factory, tracker and session
coordinator. Their forbidden provider must remain untouched. Privacy1 likewise
uses the real lifecycle. Transport1 is different: `_dependencies` at
`test_search_operation_handoff.py:66–94` supplies `_RouteLifecycle`, whose source
at `test_controlled_search_workflow_composition.py:385–411` explicitly says success
is only call-order observation, not durable cleanup proof.

## Current authority boundary and likely earlier diagnostic stop

`test_controlled_search_workflow_composition.py:58–73` creates the common graph:
real process lease/factory/path/epoch guard plus repository, but no configured
subject source or capture preparation. None of these five test bodies supplies
the genuine captured subject setup used by the newly qualified receipt suites.

`search_status_repository.py:455–458` obtains `subject_for_start`, validates the
real process guard, then rejects `None` with `search_subject_binding_required`.
Thus merely having the correct process lease/target is insufficient. Current
`_subject_for_context` can return None for this unconfigured graph; caller-provided
provider context is not a captured subject authority substitute.

Expected diagnostic consequence, not an observed result:

- Queued budget-drain3's local `observe(event, *owners)` surfaces an owner that
  finishes before the expected boundary; it is the clearest first selector for
  distinguishing early start rejection from historical drain failure.
- Transport1's wait loop checks `owner.done()` and awaits it, so it can also expose
  the actual early exception. Its `finally` close may add further cleanup context.
- Privacy1 and the two other budget cases wait on events with finite five-second
  helpers; absent start admission may surface as an event timeout and later owner/
  cleanup errors. Read the entire exception chain and task outcomes, not only the
  final timeout or cleanup exception.

Do not “repair” this diagnostic by seeding a subject row, copying a witness,
weakening the current subject guard, switching to a foreign process/factory,
fabricating finish authority, or bypassing source validation. A genuine fixture
capture migration would be a separate reviewed task if ROOT chooses it; it would
only allow reaching the cancellation boundary, not resolve its terminal-source
contract.

## Effect of current receipt production changes

The new `_acknowledge_receipt_causes` returns without writing for missing or
nonreceipt cursor (`operation_handoff.py:757–782`). `_complete_receipt` is guarded
to receipt-terminal cursor/permit and awaited only after an actual successful
finish. `_prepare_finish` still requires terminal phase and receipt/approved-audit
source plus acknowledged generations (`status_writes.py:2107–2135`); its new
receipt-witness condition does not authorize interruption/failure without a source.

The shared cleanup routine does now call the receipt helper after resource awaits,
and secondary coverage-error reporting has been hardened. Those changes may affect
fresh traces, but cannot supply a receipt in these tests. None calls `answer`;
the answer's new same-task completion await is not directly exercised. Likewise,
adjacent completed-receipt replacement is not reached by these single pending
search cases.

The inherited terminal-authority gap remains conceptually separate from current
fixture admission drift. Real route deletion, an empty budget scan, task completion
or tracker-entry removal alone is not permission to invent a terminal interruption/
failure receipt. No audit lineage, legacy adoption or retention policy is chosen
by this inventory.

## Smallest safe fresh diagnostic selection — ROOT only

Use the existing accepted synthetic-scratch, bounded child-process launcher and
storage preflight. Prefer one selector per child so a failed owner/coverage state
and fixture cleanup cannot contaminate the next observation. Preserve existing
positive assertions and finalizers. These are the exact selectors, in useful
diagnostic order; no broader module/full historical selection is needed first:

```text
tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_queued_reserve_before_claim
tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_late_reserve_commit
tests/integration/search/test_search_operation_budget_drain.py::test_actual_wrapper_joins_search_reserve_worker_before_reconciliation
tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan
```

The smallest first pytest payload under ROOT's launcher is:

```sh
.venv/bin/python -B -m pytest -q --tb=long -p no:cacheprovider tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_queued_reserve_before_claim
```

Use the same flags with each other exact selector only if ROOT selects that
additional diagnostic. Capture exact source hashes,
terminal exit/result, earliest owner failure, whether the intended gate was
reached, and any cleanup secondary. A timeout or launcher kill is failure, never
evidence of drained custody. If the first diagnostic confirms pre-subject failure,
the remaining four are optional inventory confirmation, not evidence needed to
infer successful cancellation.

## Custody constraints for interpreting fresh results

- The shared search database holds process lease/factory/engine roots in
  `_DATABASE_CUSTODY`; recorded cleanup errors/tasks precede shutdown/disposal.
  Do not delete its scratch/evidence or clear error lists to get a terminal pass.
- Transport's `search_native_case` at lines 123–169 retains native graph and cleanup
  task in `_SEARCH_NATIVE_CUSTODY` and registers cleanup tasks/errors with the
  database. `NativeCase.aclose` joins/cancels owned tasks; return from it is not an
  authenticated search-terminal or idle-session proof.
- Privacy1's `_cleanup_native` attempts every retained owner/search/budget/session
  cleanup and preserves secondary failures on the primary. Budget-drain1/2's
  `_cleanup` can surface a later safety error after the original failure; the
  queued branch retains its primary with an explicit secondary note. These
  differences explain why the final exception alone is an unreliable root-cause
  classifier.
- `TurnDrain._sealed` checks sticky tracker health before declaring empty entries
  drained; the coordinator refuses budget reconciliation after an operation error
  and raises `provider_operations_unproven`. Removing that health requirement or
  suppressing coverage faults would be a safety regression, not a cleanup fix.

## Current source identities

```text
007df7abcd00211e0ad36039e16737681f69d36a715ed48f1bd46dcb7f9e6de8  .superpowers/sdd/search-process-binding-root-verification.md
d1a3d0d929899f74cf7795345691d2a092d5710140fcac786c49f3bf340584ff  tests/integration/privacy/test_global_reconciliation_runtime.py
0cba2df3e203efef7b64fe083a40645a3262c2296a6850e6e76f68fbf1c6168b  tests/integration/privacy/test_transport_reconciliation.py
2db443f7749fe5f167db7e0600b836fb9c272b754b8cc6175b0213d788e88143  tests/integration/search/test_search_operation_budget_drain.py
f3409f5bea22d59c92db95d6d5ecbda09d70375d05cb1017bfea15357b8c5551  tests/integration/search/test_controlled_search_workflow_composition.py
657f65464958e440c0c5679361fcf016268ea32e8413ce1f48541911b971ea3b  tests/integration/search/test_search_operation_handoff.py
45ab85f3adc1f058fef34aa609bc68c7855485875364315733d3abed140406a8  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
7cd170e1b4fa5ef4391930e197d61bd9776349a83ec0a5b510cff3c6ab5d52e9  apps/core/src/tuntun_core/services/search/operation_handoff.py
8efffa756853261ad38fc628d8b9099f061864b41d6a1bfdc055428b44c7a332  apps/core/src/tuntun_core/services/search/status_writes.py
c2a7087b8db94fde9c2dd07da3f33ca57d5260b65805f731920eacdfdd5590cd  apps/core/src/tuntun_core/services/search/workflow.py
```

No current failure/pass verdict, implementation recommendation or additional user
decision is asserted. ROOT can now select a bounded fresh diagnostic without
confusing receipt success, captured-subject admission and nonreceipt cleanup.
