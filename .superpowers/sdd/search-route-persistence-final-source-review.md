# Route-persistence final activation: source review

**Spec: PASS. Quality: PASS.** No actionable finding. The source gate permits the released new-pair and scoped final runtime gates; no final GREEN is inferred.

Read the binding final brief, body handoff, complete 659-line original-to-final patch, and both final deltas against accepted representative beforeimages in `route-persistence-final-before/`. Verified exact source hashes.

## Findings

- **Exact public migration:** module `:798–804` retains the unsent public name, asyncio marker and False/True parameter identities; only `tmp_path, consumed` are required and the correct literal child is selected. The in-flight public node `:990–995` keeps its name/marker and requires only `tmp_path`. The temporary representative node is removed. The module retains seven original identities: three child lifecycle cases plus four unchanged native controls.
- **Default helpers and original oracles unchanged:** the representative-to-final module diff contains only the two wrapper migrations and temporary-node removal. Both private original bodies, passive checkpoints, `_real_route`, `_close_through_actual_cleanup`, defaults/finally blocks and unrelated tests remain byte-identical. The complete initial-to-final patch preserves the original positive finance, route/index, marker, signed-source, provider-call and snapshot assertions; none is replaced with finalizer-error acceptance.
- **Only released probe branches added:** probe `:14`, `:64–79`, `:343–361` adds the two exact scenario literals and selects the correct existing body/signature. `consumed` is true only for `unsent_consumed`; in-flight does not receive a consumed argument. Native imports remain child-local and launcher acceptance remains exact/bounded.
- **Correct scenario-specific fields:** probe `:387–394` reads `before`/normalized `after` only for in-flight, requires equality, no removed sources/wrong-owner request, and cursor revision 3/phase `reserved`. Unsent requires the exact consumed boolean, inverse wrong-owner flag, identical removed-source object and revision 4/phase `closing`. It never accesses unsent-only fields in the in-flight branch. The original bodies remain responsible for the complete row/source/event assertions.
- **Common native contract unchanged:** all graph, registration, original/subset custody, same-task delegation, helper/body completion, P/C identities, DONE identical `_Result` settlement, CLOSED/unretired status, exact M/cause/native tasks/background results, `[C,M]` DB errors, real first-C finalizer refusal and exact normal child termination checks are unchanged from the qualified representative. No additional cleanup, SQL read, acknowledgment, reset, retry or accepted exception alternative was introduced.

## Qualification boundary

ROOT reports no-cache Ruff/format `fbae30` PASS for both final files. Final activation has no runtime result yet. Required next gates are the two new scenarios, then 19 selections (full persistence 7 + reference closing 5 + unowned entry-fault/default controls 7) and 36 selections (policy 21 + direct-answer 15). If all pass, those final selections are 55 distinct tests; earlier representative/new-pair runs overlap them and are not additive.

The separate empty-route baseline is an authentic failing scope, not part of these passing claims or an implementation release. Wider Phase 1/Gate B/D/installed/home acceptance remains open.

## SHA-256

- Final module: `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`
- Final probe: `114f503ae962835c91c4091359d928ae7eaebddfa4907b9d052bc3e1cfbc2be8`
- Complete patch: `455da39fb7662a74772f8c8607bbd550b17062522ca8c1f4732a2d3ea7c47430`
- Representative beforeimages: module `7250a54e677acbcb438a961169e86e8916f08e18c897fe4ccb8a51c1ae4a3e72`; probe `491276865c3a265e1459c2709a11a1bb1dc695163a309ceaf9890d0c0b0c3ef1`.

Source review only; no reviewer imports, runtime, lint, formatting, Git or implementation edits.
