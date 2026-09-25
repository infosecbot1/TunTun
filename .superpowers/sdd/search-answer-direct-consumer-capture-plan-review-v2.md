# Direct answer consumers — revised plan review

## Spec verdict: outcome-contract gap closed; representative release still needs a stage-safe source recipe

Reviewed plan SHA-256 `6ffe4d268b80a43b16314cfc9715025e8b7791a33c039716b28a774c3a165500`, the original caller bodies/shared functions, and native handoff, status, tracker, manager, coordinator, capture and database-finalizer seams. No known native prediction mismatch was found in the fixed F/S contracts. One concrete implementation-stage contradiction remains before author release.

### P2 — Do not migrate shared public/helper entry points before the representative gate

Plan lines 36–38 describe converting public nodes to child parents and unconditionally changing `_planned_and_citations` to captured context. The later representative-only gate permits only dispatch, factory, positive `answer`, and close-after-validation, explicitly excluding the other five. The earlier mechanical recipe cannot safely implement that stage:

- `test_all_actual_two_pass_branches_forward_owned_receipt` (`test_search_status_answer_path.py:223–231`) is one parameterized function with database/catalog/evidence fixtures. Switching only its `answer` branch to a child leaves an unused parent database open; dropping those fixture arguments changes the two still-unreleased branches. Switching all three activates two unapproved paths.
- `_planned_and_citations` (`test_search_status_answer_components.py:185–186`) is used by both the representative factory case and the unreleased unregistered case (`:265`). An unconditional `f.provider_context` change breaks the latter's default fixture, which intentionally does not expose captured context.

Specify this stage-safe route before release (or another equally explicit bounded recipe): extract the relevant unchanged original bodies into private helpers with narrow, explicit fixture/context selection inputs whose defaults preserve the original unprepared behavior; keep **all original public wrappers, fixture arguments, parameter IDs and effective behavior** unchanged during representative qualification. Add four separately named temporary qualification nodes **inside the existing two modules**, accepting only `tmp_path`, and route their children to those same bodies with explicit captured inputs. No additional file is needed beyond the already planned probe. Give `_planned_and_citations` an explicit optional context input with its exact old default, supplying captured context only from the representative helper. Do not infer captured mode from incidental fields.

After strict representative results, source freeze, independent review and ROOT approval, separately release the full public-parent migration and remove the temporary qualification nodes. The final selectors/counts must return to the original nine start-reaching plus six default cases. Preserve the six default function bodies byte-for-byte throughout. The stage plan should enumerate those temporary selectors so ROOT cannot accidentally select unreleased cases.

### Clarify observation-only additions while preserving body assertions

The nine-row table now requires exact P retention and a checkpoint inside the body before fixture exit. This necessarily exceeds line 38's literal “Only replace” edits. Explicitly permit passive evidence assignments/checkpoint notification after the last original assertion, plus `as stopped` on existing `pytest.raises` where no caught binding exists (rejected-source close at answer-path `:464`, registry denial at components `:274`). Keep the same exception type/match, scope, native call and every original assertion. No exception may be swallowed by the checkpoint observer or substituted for successful body completion. This is not a change to those bodies' substantive contract, but should be unambiguous in the author release.

## Quality verdict: fixed native contracts sound; resolve the stage topology before release

The prior ambiguity is materially resolved. F correctly distinguishes a cleanup owner that returns `_Result(C)` from native manager/barrier/capture tasks that raise M. `_wait` settles the actual result; cleanup C faults operation coverage; the native drain raises `operation_coverage_unproven`, which the barrier wraps in the specified `SafetyBlockedError`. Accepted capture records M first, and the observer's later audit records C without replacing M, supporting the predicted `[M, C]` database order. The first four caught body primaries do not become database cleanup errors. The two planning bodies reach their original final assertions before the accepted PENDING_PLAN close creates C.

S also matches the source distinction: public answer calls `finish(..., "SUCCEEDED")`; status release creates an unbound finish attempt whose settlement can remain pending without an original-bound SQL wait. That alone does not fault/drain the separate privacy tracker. The fixed ordinary native success prediction, successful database finalization, same retained pending SQL permit, and prohibition on treating session release as D proof are coherent. Unexpected attachments, task construction, timeout or native failure must fail qualification, not select F dynamically.

Pre-completion native task observation, original inventories and exact PID/PGID/normal-reap requirements are preserved. The mandatory representative → freeze/reconcile/review/ROOT approval → remaining-five gate is explicit. Extraction remains accepted and must not be reopened. This review approves the fixed outcome contracts as **source predictions**, not their runtime truth, and does not yet approve representative implementation until the source-stage recipe above is incorporated.

## Evidence boundary

No runtime, imports, lint/format, Git/network, production/helper/caller mutations or installed-state action. Only this report was written. ROOT reports extraction qualification 25 passing and a matching 40-path manifest; these are not downstream F/S results. No caller activation or Gate B/D/ordinary-close acceptance is granted.
