# Series ordering qualification source handoff

Implemented only the new `tests/integration/search/test_search_capture_series_ordering.py` and this report. The module was confirmed absent before creation. No existing fixture, helper, test, production, or configuration file was edited. No Python execution/import, pytest, lint, formatter, Git, network, installed-state, robot, VPN, or subagent action was performed. ROOT owns all runtime and static-tool verification.

Frozen new-module SHA-256: `d7ef24617a0f19ff01612aaead30dd4a2b66a79369bb2f92d057e0a552eeb812`.

The approved proposal and independent review supply the design. The test-driven-development guidance informed real-behavior assertions and narrow expected-exception scopes; this source-only handoff makes no fresh RED/GREEN claim. Existing implementation and first-normal-test hashes remain, respectively, `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b` and `937d45bfb9d1aaf839495f5e7dc22547dae6c5768cbf56bebc5e1e8e8773c800`.

## Intended seven cases

`test_series_rejects_wrong_turn_without_mutating_either_owner` has six cases: `prepare` and `finish`, each against `foreign`, `copied`, and `finished` turns.

- Foreign turns come from a second genuine series with its own actual source/provider/manager/tracker and an actual SQL-backed capture. Both owners are observed and normally finalized.
- Copied turns are deliberate invalid arguments copied from the actual current turn; their captured context remains the same native object. Neither the valid owner nor the rejected copy may mutate.
- Finished turns remain the series' actual current turn. This exercises the finished-turn guard itself, rather than obtaining rejection only because a successor became current.
- Each call must raise the exact native `RuntimeError` with args `("search_capture_series_wrong_or_closed_turn",)`. Observations require unchanged custody, current admission, source/provider/manager/tracker, database roots/epoch, task/error inventories, captured turn fields, native original identities/outcomes, and full SQL rows. Transparent allocation/admission wrappers return real results and require no work occurred during rejection.

`test_series_predecessor_prepare_refusal_preserves_slot_permit_source_and_sql` adds one ordering case:

- Prepare an actual captured turn, call actual `_OperationHandoff.begin` with its real context, and retain the actual `status_start` permit from its unretired slot.
- Finish only the actual manager lifetime through `series.finish_turn`, requiring the real finish task's successful result. No durable completion or cleanup is fabricated. The existing `_NoResources` ports would raise if accidentally invoked; this test does not request handoff cleanup.
- Open the genuine replacement admission, then require its context preparation to raise exact `PermissionError("search_capture_series_predecessor_pending")` before allocation, admission, identity/profile calls, context creation, or subject creation.
- Preserve the exact predecessor record, all slot field identities, issued start permit, cursor/attempt/finish-permit references, source/preparation, operation and setup originals, captured states, full SQL rows, and empty cleanup errors. Normal series close must retain the old unretired slot and issued start permit unchanged.

## Custody and scope

All test-owned SQL observations allocate the exact existing database factory's original, append it to the actual series operation-original list before entry, run the existing complete `_snapshot_in_uow` reader, and require real rollback/exit/terminal release. Handoff SQL allocation is wired through the same retaining function. No database proxy or replacement factory is installed. Setup captures continue through the unchanged production source and new series helper.

The before/after SQL observations intentionally add their own terminal originals. State/original equality assertions bracket only the denied API call, before the second observation; passive allocation hooks make transient denied-call allocation observable. Cleanup uses actual `series.close`, preserves any primary exception, and verifies all normal finish tasks are successful and present in database custody.

No source-deducible contract conflict was found. The predecessor case uses a genuine issued **start permit**, not an invented cursor or completion candidate. It qualifies unretired-slot ordering only. Pending weak finish-permit/dead-child proof, retained-original and setup failures, finish-task construction/timeout/cancellation holds, and receipt plumbing/activation remain separate required work.

ROOT's supplied compatibility result is 104 passed (`75701e`, session `2889`, exit 0, 107.38 seconds). That predates these unexecuted cases and does not establish full series acceptance. Suggested next ROOT-owned bounded invocation is this new module (expected seven cases), followed by any source corrections justified by actual results; do not relax the ordering or identity assertions to obtain GREEN.
