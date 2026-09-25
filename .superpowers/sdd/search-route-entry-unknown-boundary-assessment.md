# Held UNKNOWN route-entry boundary: source-only assessment

Scope: only `test_owned_route_unknown_commit_retains_original_without_finish_or_replay` in `tests/integration/search/test_search_owned_route_entry_faults.py:497-572`. This is a design/evidence assessment, not an implementation plan, Python release, runtime result, or cleanup-success claim. The partial-entry and SQL-fault group is separate. No source behavior was changed and no imports, collection, tests, lint, formatting, Git, installation, network, native/installed database, robot, VPN, or deletion actions were performed for this assessment.

## Observed boundary and error order

ROOT's exact singleton baseline is `.superpowers/sdd/search-route-entry-unknown-baseline-terminal.json`, SHA-256 `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54`: launch `970301`, session `80285`, terminal `06b350`, exit 1; one failure, one teardown error, one known warning in 2.47 seconds. Its normal `await anext(...)` exit trace reaches `search_subject_capture.py:330`. It does not show a body assertion failure or a manager-finish failure. The exercised caller hash still matches the source read here.

The three actual error roles must remain separate:

1. The body creates the exact route primary `_EntryFault("private original commit delivery failure")`. The injected commit wrapper calls the real commit on the lifecycle original, records the connection, then raises this object (`:501-515`). The cleanup owner retains it as its settlement/result error. `_assert_cleanup_error` checks its identity and the single opaque subtype note attached to the separately retained producer `CancelledError("original body cancellation")` (`:64-101`). Neither object is an outstanding exception delivered into capture close after normal body completion.
2. After all UNKNOWN assertions and read-only SQL verification, `_entry_case` finishes its harness checks (`:246-260`). `_real_route` performs its existing original `aclose()` loop (`test_search_route_persistence.py:1219-1221`), and `_owner` unwinds its capture (`search_status_owned.py:181-217`). On normal capture exit, `primary` is `None` (`search_subject_capture.py:389-396`). The close guard raises a new exact `RuntimeError("search_capture_fixture_status_original_pending")` because `slot.route_removal` remains installed (`:323-330`). It appends that same object once to capture and database cleanup-error lists and re-raises it (`:366-375`). This is the current outward test failure.
3. The genuine database finalizer examines its shared cleanup-error list first. With normal database-context exit, it raises the first recorded object, so the current pending-close error is also the teardown error (`test_search_status_budget_writes.py:121-125,156-164`). Repeated traceback text alone is not an identity witness; a future probe must assert the same object at both boundaries. No second close attempt or second pending error is needed.

The capture guard executes before `provider.on_turn_ended`, capture body release, lease `finish_body`, finish coroutine creation, task registration, manager completion, or custody removal (`search_subject_capture.py:331-365`). Therefore there is no actual manager error M or finish task at this boundary. Inventing either, or injecting the route primary into capture exit, would change the case being assessed.

## Minimal containment topology and retained evidence

The smallest plausible containment is a dedicated isolated child for this exact original body and its actual normal unwind. One child body task runs the genuine database context and original route fixture chain; the existing cleanup owner remains a distinct task created by the original `_request_cleanup` path. The authorized-owner pending probe already runs in that cleanup owner (`test_search_owned_route_entry_faults.py:104-126`). There is no reason to add a replacement lifecycle UoW, cleanup owner, finish task, recovery task, or synthetic manager failure.

This approach follows only the relevant shape of `search_start_unknown_capture_probe.py`: retain exact database/capture roots, observe normal case-context close refusal, then call the genuine database-context finalizer once with normal exit arguments and compare exception identity (`:186-204`). Its start-specific mutation/acknowledgment/lookup steps and `record.cleanup is None` assertions do not apply to route removal. The route case already has a completed cleanup owner, producer handoff, and a retained route-removal candidate. Copying the start probe verbatim would misstate this topology.

A future probe needs passive witnesses at three boundaries: completed original body, completed harness/native unwind immediately before actual capture close, and after the real database finalizer refusal. It must retain and compare:

- The same route primary, producer cancellation, cleanup owner and result, lifecycle original, transaction UUID, attempt, candidate and settlement; one commit, one lifecycle allocation, one authorized-owner pending probe. Distinguish that allocation from existing setup, adapter, owner, and read-only UoWs.
- UNKNOWN/full native exit and physical release alongside the still-installed `route_removal`, original reference, absent acknowledgment, pending settlement identity, unchanged cursor, no finish attempt/permit, and unretired slot. A done settlement is not permission to clear custody.
- Exact record lease/cleanup/producer/phase and capture subject/context/source/provider/bridge/session/admission roots; exact original-list identities and contents across existing unwind; no capture body release, no finish task, no session-finished flag, and no added cleanup task.
- The actual committed SQL state already checked by the original body: revocation outbox event, removed route, released/finished reservation, revision 4/closing status without route ID. Additional observation must not acknowledge, replay, mutate, or replace the held original.
- One shared pending-close error in both error lists. Database custody, engine and pool identity, factory, held process lease, and scratch database remain retained. The helper `_database_roots` (`search_capture_fault_probe.py:39-51`) expresses this retained-root shape; its checks are not cleanup proof.

The database finalizer's first-error guard prevents its cleanup-task loop, factory `aclose()` coroutine/task creation, shutdown-list append, engine disposal, scratch unlink, process-lease release, and custody removal. It must be observed directly, without substituting a stub finalizer or pre-clearing errors. Capture `finish_task is None`, empty added-task/shutdown lists, unchanged factory registration state, and retained roots are relevant evidence. The finalizer's alternative primary-present branch merely adds a note to an already active exception (`:156-162`); using that branch would obscure the normal-exit identity comparison.

Keeping the singleton in the shared test process with an expected exception is insufficient: its intentional custody hold still reaches shared fixture teardown. Clearing the attempt, removing errors, replaying, or forcing session/database cleanup would erase the tested invariant. Child containment can isolate this intentional hold, but process exit is not affirmative session or database cleanup evidence.

## Questions to qualify before a later plan or implementation

1. Where can passive evidence mark completion of the unchanged body before its `async with` returns, given that actual outer close raises? The existing `capture_evidence` plumbing records entry/harness data but the UNKNOWN body does not accept it or record body completion. The original assertions must remain intact and independently distinguished from an early exception.
2. How will the future child preserve the exact `_real_route`/`_owner` normal unwind and prove its original `aclose()` calls completed before intercepting the actual capture refusal? Catching a helper-thrown substitute or injecting an exception into `__aexit__` is not equivalent.
3. Which original collections alias in this case, and what are their exact contents and terminal outcomes at each boundary? Start-probe cardinalities and pairwise-distinct collection assertions cannot be assumed for the route case.
4. Which capture/record state has already changed through the genuine cleanup owner and producer handoff before close? Snapshot actual phase, closing, tracker fault, lease and producer identities; do not import start-case constants.
5. What child boundary will retain roots through finalizer refusal and report a bounded result without treating child termination as cleanup, introducing tasks, or changing shared lifetime helpers? That harness choice needs its own source qualification; this assessment does not authorize it or supply runtime evidence.

Recommendation: qualify a dedicated UNKNOWN containment probe around the unchanged logical body and actual close/finalizer boundaries. Preserve the deliberate UNKNOWN hold and require identity/order evidence before calling any later containment repair successful. No implementation or broader release follows from this document.

## Source fingerprints

SHA-256 values identify bytes read only:

| Source | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| `tests/fixtures/search_start_unknown_capture_probe.py` | `28d6b4e0d3116a988445e61df5c501817c9b1116611a75e3c8256d323150bd5c` |
| `tests/integration/search/test_search_status_budget_writes.py` | `2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba` |
| `.superpowers/sdd/search-route-entry-remaining-inventory.md` | `7bdf6599474c72e8ca79908c7c4de21c71981260063df3c2b710f3338057b79f` |
