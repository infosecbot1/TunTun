# Pending-original policy capture ROOT verification — 2026-09-24

## Scoped result

All 21 original policy test identities now pass with every original body assertion preserved. Four pending-original cases use exact-child containment; the three native siblings use the real setup-time fixtures. Earlier accepted closed-owner remains separate. This fixes fixture lifetime handling, not missing production cleanup authority.

Final policy: 509f7d2ae8710db6bb1c765899b3849f5df72dded123491ca19ce981f9361475.
Final probe: 8387f04990c246b829a9e2db3b2756b2d4b64adc24cb7097a6342a541e47dbb6.

## Evidence

- Unchanged four-case baseline a3aa39/session19055: 4 FAIL + 4 teardown ERROR, 2.81s; original bodies return normally before exact status_original_pending.
- Initial representatives002e7a: 2 FAIL/4 PASS10.77s. Diagnostic795e67: 1 FAIL3.33s. Newly added probe incorrectly compared a pre-allocation registration flag against normal post-allocation state.
- Native factory __call__ closes registration on first original; corrected checkpoint at pre-close requires strict True and unchanged custody afterward. Diagnostic chaining retains genuine earlier failure rather than hiding it. Source correction review95586f3 fully read a082d9.
- Corrected representatives640134/session29210: 6 PASS10.15s, including two children, three native siblings and closed-owner. Independent qualification f53ef867 fully read54e618.
- Final pair2b803b/session26338: 2 PASS7.74s.
- Full policy plus reference closing e38785/session31544: 26 PASS38.70s, no deselections. Includes all21 policy identities, allseven sibling IDs and closed-owner, plus reference5.
- Direct-answer utility consumers59fe7e/session72870: full15 PASS38.40s.
- Final selected coverage is 41 distinct PASS; earlier6/2 staging checks overlap and are not added. Existing one LangChain warning per gate, no skip/xfail/deselection.
- Ruff7cd790 PASS both final files. Independent final-source reviewec6ae949 fully readaccd93; only final mappings/table added.
- Final independent qualification review9762002212ecac33908c90d7e1db01fded5c749eccdc88f7e2d51339540495bb: Spec PASS, Quality PASS; raw final gates and all45manifest entries independently checked. ROOT read full report.
- ROOT exact-text checks preserve original body after removing the three passive checkpoints, public names, all unrelated prefix/tail, and complete accepted closed-owner probe function. No original assertion changed.
- Current45-source manifest search-route-policy-pending-final-source.sha256 matches6137ef and the post-run check. No new shared helper/native source changed.
- Complete delta and raw gates saved search-route-policy-pending-final-review.patch / search-route-policy-pending-final-terminal.json. Historical baseline/initial/diagnostic artifacts retained.

## Next observed gap

Fresh three-case route-persistence baseline67ad0e/session51600: 3 FAIL + 3 teardown ERROR3.36s, original bodies return normally then genuine manager SafetyBlockedError(provider_operations_unproven), caused by operation_coverage_unproven. Sourcec48bb771 unchanged. Raw04fb47a0 saved; inventory7509e14a fully read f24ad3; original helper/bodies read89a289. Source-only bounded proposal is underway; no Python edits released. Its real resource cleanup has CLOSED disposition, DONE same-result settlement and PermissionError pending_recovery: do not reuse policy's different cleanup phase/error/future contract.

All runtime terminal. No Git/index/dependency/network/installed DB/native auth/robot/VPN changes or scratch deletion. Full Phase1/GateB/D/installed/home acceptance remains open, and no dependable completion ETA is established.
