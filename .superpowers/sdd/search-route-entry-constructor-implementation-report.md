# Stage B constructor singleton implementation report

## Changed source

Only the released paths were changed:

- `tests/integration/search/test_search_owned_route_entry_faults.py`
  - Added the constructor probe launcher's aliased import.
  - Replaced the public constructor test body with the fixed `tmp_path` child launch for
    `constructor_failure`.
  - Extracted the original constructor test body into
    `_run_owned_route_constructor_failure_observes_native_no_transaction(...)`.
  - Threaded only `capture_evidence` into the existing `_entry_case` call.
  - Added the specified `cleanup` evidence block immediately after the original cleanup
    request and the specified `body` evidence block after the original final snapshot
    assertion, with `body_complete` written last.
- `tests/fixtures/search_route_entry_constructor_capture_probe.py`
  - Added the constructor-specific standard-library parent launcher and child entry point.
  - Reused `run_entry_capture_child` and `run_entry_capture_probe`; no runner was cloned.
  - Saved the genuine `UnitOfWork` constructor in the child before invoking the body.

The frozen shared lifetime helper and factory validator were not modified.

## Original-body preservation

Source diff review confirms that the original constructor body retains its statements,
assertions, callback, constructor list, monkeypatch scope, cleanup request, waits, producer
handoff, final state checks, and snapshot equality. The only body changes are the released
function extraction, `capture_evidence` forwarding, and the two guarded evidence blocks.
With the alias, public wrapper, and those evidence blocks removed and the original header
and `_entry_case` call restored, the caller reconstructs the frozen beforeimage.

## Constructor assertion families

The constructor checker is strict and returns `None` only after all assertions. It covers:

- Exact C/P identity, types, arguments, note behavior, native `_Result`, and route/factory
  task identity, including the single original constructor-list object and sole owner task.
- Restored genuine constructor binding at selected close and after finalizer refusal through
  the shared repeated domain check.
- The singleton real `AsyncUnitOfWork`, its `None` transaction outcome, terminal native
  release, cleared sync/task ownership, released lock/owner claim, and unquarantined factory.
- The real entry-failed attempt: settled entry, no bind/claim/capture/seal, no transaction ID
  or retained original/candidate/capture/ownership/source fence, exact reserved cursor,
  independent settled attempt future, and genuine `no_transaction` acknowledgment.
- Cleanup lifecycle state: exact cleanup owner and settlement, no setup/fallback, cancel-only
  scope and cause generations, `CLEANUP_FAILED` closing record, released record fields,
  finished non-retired slot, one producer handoff, empty probes/network/signals, and retained
  producer completion.
- Exact inventory evolution: the saved owner prefix plus the one new original, unchanged
  adapter/setup inventories, identity and multiplicity preservation, terminal prior outcomes,
  and the new wrapper's separately asserted `None` outcome.
- Exact shared state-key interface and completion markers. The shared runner continues to
  enforce selected-close delegation, passive C-first custody, M identity/cause, manager and
  barrier containment, background-task graph, sticky coordinator/tracker failure, root and
  process-lease retention, finalizer refusal by C, and repeated post-refusal validation.

## Source-only self-review

- The caller diff contains only the released alias, wrapper/extraction, evidence forwarding,
  and two evidence blocks.
- The constructor probe has no setup hook, second constructor/factory observer, synthetic
  unwind marker, SQL action, recovery, reset, or second close.
- The probe imports native dependencies only inside child-executed functions and uses the
  exact `entry constructor` label and `constructor_failure` scenario.
- The shared helper and factory validator remain at their frozen source versions.
- No Python runtime, import, test, collection, lint, formatting, Git, network, native, or
  cleanup command was run. ROOT verification is pending; this report does not claim green.
