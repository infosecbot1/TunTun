# Remaining nine enrollment migrations — independent evidence review

## Status: bounded final evidence accepted

**Accept the bounded 115-case evidence with no unresolved discrepancy.** Source/preservation, current pins, static artifacts, all ten new-case terminal results and the exact prior-105 regression are consistent. The final regression record closes session `69011` with exit 0, and the finalized manifest says `PASSED` / `observedCases: 115`. These are four serial completed groups, not one 115-case process. Full goal remains ACTIVE/incomplete.

This audit used read-only shell, JSON/source-text comparisons and hashing. No Python, imports, tests, native operations, Git, network or cleanup were run; no source/checkpoint file was edited. Runtime/static results below are ROOT's saved results, not new executions by this reviewer.

## Applied source and preservation

Current target hash is `a057d5b60779c93ff4b377ff8da8b593cd7821eadf179b5be2ac6f7d3653cc60`. The preserved 39,055-character original is exactly the previous accepted target hash `88471b45b94d38ace58c882754cb206a5e8fef8b28841ce22d226015acd57fbf`. The complete nine-block proposal remains `9f87d1463e0427062bff2639d5a5b8f272bce205c5ec583ddc6bcb2f548da9ef`.

Two independent pure-text reconstructions both produce the entire **41,974-character current file exactly**, including whitespace and EOF:

1. Apply all **18** recorded hunks from `enrollment-nine-applied.diff` to the original snapshot.
2. Replace precisely the nine complete decorated original definitions with their corresponding complete proposal blocks, preserving the original separators.

There are still **19 top-level definitions**, exactly nine changed and ten unchanged. Each applied changed definition equals its proposal block; all ten other decorated definitions and their following whitespace compare identically. This includes the already-accepted first roundtrip, all eight helpers, and the actual factory-reopen singleton. Imports/constants/plugin prefix are unchanged. No shared fixture, production, helper or additional test replacement is part of this delta.

Independent text comparison finds all **18 original explicit assertion lines** retained. The saved preservation script was read as source, not executed: it additionally checks the original ordered `pytest.raises` clauses, SQL call arguments and explicit `uow.commit`/`uow.rollback` calls, exactly one qualification and later canonical exercise per replacement, unchanged 10 definitions, no new engine/factory/close references in migrated bodies, and the one remaining builder expression. The prior independent applied-source review's bounded spec/quality acceptance remains consistent with these bytes; this evidence audit does not broaden that review.

The three commit-after-denial cases remain distinct from rollback cases, and the final two-request test is same-factory behavior, not actual factory reopening. The synthetic direct-service AuthContext provenance and real qualification prefix remain as previously reviewed. The true factory-reopen singleton is unchanged and excluded, not implicitly accepted because another test name contains “reopened_enrollment.” No fresh unsafe legacy RED was run or invented; the migration reuses the already test-first-verified setup helper.

## Current pin and static checks

Preparation check `9dd3bb` and fresh post-regression check **`55cc58`** each matched **all 31** saved pins. The saved ROOT closure hash result `5ffdad` also contains exactly those 31 values and no drift. Comparing the complete pin maps with `search-process-final-pins.json` finds no added/removed path and exactly one changed value: the enrollment target above. The **other 30 pins remain unchanged**, including the accepted process-only fixture/custody and production dependencies.

Saved single-file static results are AST preservation `f43a39`, Ruff `e0702f`, and format check `64730a`, each exit 0. Formatting reports one file already formatted; there is no formatter successor or new mypy/whole-suite claim.

## Serial partition evidence and selection

| Partition | Selectors / cases | Saved terminal evidence |
| --- | --- | --- |
| A | 4 / 5 | `a18bc0`, exit 0, 5 passed, 2 warnings, 71.93 seconds |
| B | 3 / 3 | `528df3`, exit 0, 3 passed, 2 warnings, 41.43 seconds |
| C | 2 / 2 | `0f7bbf`, exit 0, 2 passed, 2 warnings, 27.72 seconds |
| Exact prior regression | 60 / 105 | `44b01e`, exit 0, 105 passed, 2 warnings, 103.50 seconds |

The A launch matches its final record; each A/B/C command ends with exactly its recorded quoted nodes. The regression final record matches its launch's command, nodes and initial `883cc2`/session `69011`; its complete terminal output includes the result and both warning texts. Those 60 nodes are **byte-for-byte the prior process selection in its original order**, and its command matches the manifest's regression command. Concatenating A/B/C/regression gives exactly the finalized manifest's **69 unique selectors**, with no duplicate base-selector or whole-module/child overlap. The first nine selectors are exactly the nine migrated definitions, not the unchanged first roundtrip or actual reopen singleton. The first selected definition retains two state parameters, producing five cases in A.

The four terminal results establish the disjoint expansion **115 = 5 + 3 + 2 + 105**, comprising **96 accepted database cases + 19 non-native controls**, on the same reviewed bytes. These are separate serial bounded groups, not a single 115-case process or an assumed run under one cap. Saved records close all four handles `83969`, `86508`, `64423`, and `69011`. Historical overlapping executions are not additive. The known LangChain pending-default and pytest already-imported-support warnings remain visible in each completed partition.

The final ROOT report agrees with this selection, source and outcome boundary. A stale provisional footer in the execution plan initially said the total was not yet observed; ROOT corrected it to the observed 115 and prior process-audit closure, and I reread that correction. Chronological launch-next-group notes are not treated as pending state over the final all-terminal row/summary. No next metadata migration has been included by implication.

## Inventory and scope

Fresh `tests`/`scripts` search `7787fc` matches all saved inventory lines exactly: **39 textual full-builder calls across 22 files = 1 accepted-fixture call + 38 outstanding calls across 21 files**. The target retains exactly one call, at line 601 in the excluded actual reopen test. Nine calls were removed by nine migrated definitions, not ten merely because parametrization produces ten cases. This is a named-call inventory, not a test/bug count, all-production-reference census, or completion percentage.

Full goal remains ACTIVE/incomplete. No whole-module acceptance including actual reopen, full-suite, live biometric capture/encryption, issued/consumed grant provenance for these synthetic direct inputs, authorized child creation, installed/home readiness, public recovery/API/CLI/UI readiness or general search capture/session support follows from this selection.

## Audited artifact pins

- Applied diff: `ecc6d51d0c69d8f5889564ed6fd2d2d7266a0b9876a73149cb6f9d51c472cec8`.
- Source-pin map: `d7a0d8dbab61059480b0c0c13468ad39049cb90f0389488f8b3ae78371209139`.
- Inventory: `9912425d0d4c6ab0cfbb84f0f199e69d498cc20bf745642adaccd0dd34548d70`.
- Statics: `5243049fce51592922276b7c93c75cf90cee4270bd97578ecae30fe54f3488ab`.
- Final A: `ace13734a7abb113beaac1c1719c54abcaa7194595801ee9c5d3475db9b82481`.
- Final B: `7261504242f1beb351a80c17dcb82bba16c5ec0e877a3fc1024f31716180fdc6`.
- Final C: `17ff622fd47fdd3c0c83d2662d577b5fb8bd0786794833c883c39fc6377c21a6`.
- Final regression: `e18e7017f8ce611a738682afc906728261b19f1ba9a066b88d9dcb8dc5296020`.
- Final selection manifest: `3edb8827d29d1285dbf3e8c245271e8b468aec5490e694738e1ffa8325373c5a`.
- Closure hash record: `40c4bf0488281dbb4b788be7db7cd21e13b00ce53ab97b103a546891cf7a9d2a`.
