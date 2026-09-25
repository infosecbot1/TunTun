# Entry factory singleton — independent source gate

## Verdict

**Spec: PASS. Quality: PASS.** No actionable findings in the frozen two-path implementation against plan `cc93a58b` and binding brief `cf3de269`. This is a source gate eligible for ROOT's targeted qualification, not a runtime result or full entry-module acceptance.

## Spec review

- The complete caller diff against `entry-factory-before/` contains only the launcher import, optional local evidence forwarding, four guarded passive blocks, exact private-body extraction and tmp-path-only original public wrapper. All original body statements/assertions—including the final SQL snapshot comparison—remain in order. The constructor-through-end tail is outside every diff hunk. At caller :125–133 and :218–311, None remains the default and all new evidence blocks are skipped for ordinary callers; the external helper's existing optional default is unchanged.
- Probe :109–202 checks the actual body/harness/case graph, P/C distinction and exact arguments, preserved opaque cancellation note, native cleanup owner and same `_Result(C)` in both owner and DONE settlement. Its distinct route preparation settlement is DONE/None, with the same token/no-transaction acknowledgment and unset entry/capture/proof fields. The local original inventory is genuinely empty, while :126–128 and :245–258 preserve the nonempty external owner/adapter/setup lists, multiplicity, actual native outcomes and terminal release. No fake no-transaction UoW or cleanup proof is supplied.
- The fixed CLEANUP_FAILED, unapplied cancel scope, cause generations, unretired slot, unchanged reserved revision/source cursor and real producer completion match the native factory-abandonment and handoff path. The original route/factory observers remain the only such observers. Restored factory identity is checked at probe :129 after the original local patch context exits.
- Probe :262–313 observes the actual capture-close binding. Earlier/nonselected/incomplete paths delegate unchanged; the selected path requires both completion markers, primary None, the exact capture/record/owner-list identity and same body task. It checks the actual released inventories after unchanged real-route unwind, then records C and its cleanup owner once before delegating saved native close with identical arguments. It neither drives cleanup again nor replaces the native close result.
- Probe :315–377 installs the immutable narrow native observers before body execution, selects the actual captured subject before finish construction, and retains returned task references before native registry removal. The exact native manager/barrier/finish M and cause, three background roles/results, absence of reconciliation/fallback, sticky tracker fault and retained binding/drain are required. DB custody must be exactly `[C,M]` and `[cleanup.owner,capture.finish_task]`; capture custody contains only M.
- Probe :378–385 runs the actual DB finalizer outside the M-catching body scope, requires the same first C, and repeats native state/root/task/error checks after refusal. The source of `_database_at` raises that recorded error before shutdown/disposal/lease release. `_PROBE_ROOTS` retains the real context, database, inventories, errors, native observations and graph; no reset or successful-cleanup substitution appears.

## Quality review

The parent-facing module imports only the standard library; lazy child imports avoid activating the caller during parent import. The fixed one-literal dispatcher and exact JSON scenario/PID/PGID check at :21–48 require a normal zero child exit and reap; timeout is failure. The surviving database file is also checked. The child prints its sentinel only after all body/native/finalizer assertions.

The body catch is not broad acceptance: missing checkpoints raise a chained diagnostic at :332–339, and the later checker accepts only the actual finish-task M with exact type/arguments/cause and identities. Assertion failures cannot satisfy that contract. Separate short checkers are reused before and after genuine finalizer refusal, without duplicating or mutating the native route/factory observers. No production or accepted helper changes are present.

## Frozen evidence and remaining gates

Independently read the complete two-path patch, complete new probe and caller diff; checked the named unchanged close, task-observation, real-route and DB-finalizer seams. Independently verified all **52** source-manifest entries match. No imports, runtime/tests/collection, lint/format, Git, network, deletion or Python changes were performed by this review.

- Caller: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`
- Probe: `93fd69702975e8f90f4d8006e0dcfe4d1603b83ce3808a5ab3a3bee5d92488d5`
- Complete review patch: `c9f01d28c0ef49158e084a39253ac0d19319fc00344b6894d5d4339ef3d008f7`
- 52-path manifest: `6171896967c159cb0556c76c0da910ae26d6340f8f518389e4653fe277c03dc7`

ROOT's post-change runtime is still pending. Required gates remain the exact singleton, then the accepted 26 + 36 controls: **63 distinct checks if all pass**, not a result asserted here. The other ten owned cases remain held. This slice proves genuine failed-close containment only; it does not claim successful production cleanup, broader lifecycle/Gate B acceptance or goal completion.
