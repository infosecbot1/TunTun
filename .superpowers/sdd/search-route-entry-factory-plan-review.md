# Entry factory capture — independent plan review

## Verdict

**Spec: PASS (plan only). Quality: PASS (plan only).** No actionable source/API mismatch found in the frozen proposal. It is eligible for ROOT's explicit two-path source release, not implementation acceptance or authorization for the other ten owned entry cases.

## Source-grounded assessment

- The original singleton at `test_search_owned_route_entry_faults.py:229–250` retains all body assertions, SQL snapshots and the actual producer handoff. Its existing factory observer at :182–195 records the real cleanup owner and preparation, then raises the same body-created C before calling the saved factory. Requiring an empty **local lifecycle** inventory is correct; requiring globally empty owner/adapter/setup inventories would not be. The plan explicitly preserves those separate actual lists and multiplicities.
- Native `route_authorization.py:609–628` prepares the attempt before invoking the factory, abandons that same attempt on C, and rethrows C. `status_writes.py:398–420,2486–2507` supports the proposed unset proof fields, no-transaction acknowledgment and distinct DONE/None attempt settlement. No entered or recovered lifecycle UoW is available to claim.
- `operation_handoff.py:576–606,674–839` supports the fixed failed-cleanup contract: the early owned-route failure is retained while the real producer settles; scopes are not applied; the native owner returns `_Result(C)`; the cleanup settlement receives that same result; finish releases the body with `CLEANUP_FAILED`, not a successful finish permit. The later native capture/session error M must remain distinct from both C and the body cancellation P. This is not the CLOSED/pending-recovery contract of prior slices.
- The local `_entry_case` finally at :213–226 can execute after an earlier body error. Requiring both separately placed body and harness completion markers, primary None at the selected close seam, and actual released external inventories prevents that finally from being mistaken for successful body completion. Delegating all earlier/nonselected paths unchanged preserves exceptional exits.
- The external `_real_route` already accepts optional evidence and drains its real owner/adapter originals on unwind. The proposed explicit None forwarding preserves its existing omitted-default behavior. The complete-module reconstruction gate is necessary and correctly stated: seven unowned runtime controls alone do not prove all ten unreleased owned callers' default behavior.
- The saved module-global capture-close seam permits same-task, same-argument delegation without changing lifecycle ownership. Retaining actual C and cleanup owner only after successful original body/harness execution, then allowing native close to retain M and its real finish task, gives the specified ordered DB custody `[C,M]` and `[cleanup.owner,capture.finish_task]`. The actual DB finalizer must raise first C before releasing roots. No reset, invented outcome or replacement error is proposed.
- Reusing only the immutable narrow native-task helpers and DB-root observer is compatible with the real captured subject's sessions/tracker/admission fields. Selection is installed before native finish construction; exact task references/results, not names alone, remain required. The plan does not import a different domain runner or duplicate the original route/factory observers.

## Evidence and qualification limits

The saved ROOT baseline contains **1 failure + 1 teardown error in 3.19s**, both traversing normal `contextlib.__aexit__`/`await anext` through the original body/harness into genuine capture finish. The observed M is `SafetyBlockedError('turn_safety_blocked:provider_operations_unproven')`, caused by `RuntimeError('operation_coverage_unproven')`. This supports direct singleton migration without an extra temporary representative node. The added C-first custody, exact task multiplicities and additional fixed state predicates are still source predictions requiring the new child qualification; the baseline does not establish them.

Source review must precede the first runtime. A strict new singleton pass followed by the accepted 62 controls yields **63 distinct** checks, not a whole-entry-module result. Parent acceptance additionally requires the exact scenario/PID/process-group identity and normal successful child termination/reap. Unexpected state, task or error results must stop qualification rather than broaden acceptance. Production cleanup success, broader lifecycle acceptance, Gate B and home completion remain outside scope.

No code, runtime, imports, collection, lint/format, Git, network or native state changes were performed for this review.

## Independently checked freeze

- Plan: `cc93a58b2669d1cd31f13a818de40ee417779a3d773dbf9ad034a60412897164`
- Existing entry module: `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28`
- Saved baseline terminal JSON: `a596bea7c2f0969a79b7c25f4d94d476ef32568ee7ea41536163f6c389d65192`

ROOT must recheck the proposed new probe's absence and all accepted source guards at release, as the plan requires.
