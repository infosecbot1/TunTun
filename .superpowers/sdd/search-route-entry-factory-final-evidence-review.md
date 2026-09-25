# Entry factory singleton — final independent evidence review

## Verdict

**Spec: PASS. Quality: PASS.** The unchanged two-path factory singleton repair and its required controls are qualified: **63 distinct passing checks**. No actionable source or evidence finding remains within this slice. The earlier combined regression timeout remains a nonpassing execution, not a passing result or a demonstrated performance fix.

## Exact counts and execution boundaries

Read the complete final terminal JSON, complete saved timeout JSON and current ROOT report. The four successful executions all terminate with exit 0 and one known LangChain warning, with no skips, xfails or deselections:

| Passing selection | Terminal | Passed | Time |
| --- | --- | ---: | ---: |
| Exact original factory singleton | `944b07` | 1 | 20.28s |
| Full empty/released7 + persistence7 + closing5 + explicit unowned entry7 | `b5768e` | 26 | 158.24s |
| Full route-policy module | `7709ce` | 21 | 66.35s |
| Full answer-path and answer-components modules | `7f010f` | 15 | 105.07s |

The union is **1 + 26 + 21 + 15 = 63 distinct** checks. The earlier singleton evidence review covers the same one test and adds no count. The unowned entry controls are separate from the new owned singleton; the other ten owned cases are not included or implicitly accepted.

The original regression command selected exactly the policy, answer-path and answer-components modules. Its wrapper timed out after 180 seconds (`b575e8`, exit 1), without a final pytest summary. Its progress dots contribute **zero accepted passing checks**. The final split selects those same three complete modules once, as one policy module plus two answer modules, with no filtering, source change or increased per-run timeout. Thus it restores all intended regression coverage, while making no claim that the combined batch now completes within 180 seconds.

The original main/regression disk-guard refusals occurred before pytest and ran zero tests. They are excluded from both passing counts and pytest failure counts. Each successful command retains the 512 MiB prelaunch guard, distinct temporary path, 180-second process-group bound and no-bytecode/no-cache settings.

## Source and native contract

The exact complete patch is unchanged from source review `ea0f4f73`; both source hashes and all **52 manifest entries** were independently reverified. The separate immutable DB-root utility remains `e99f421b`. Rechecked the current extracted body and native-close/finalizer assertion chain. Earlier Spec/Quality source findings remain clear; no acceptance predicate was relaxed between RED, singleton GREEN and control qualification.

All original factory body assertions, native observer behavior and SQL snapshots remain intact. The optional local evidence defaults to None, so unchanged default callers do not collect evidence. The seven unowned controls pass, but are not substituted for source preservation of the ten unreleased owned callers.

The passing singleton requires genuine no-lifecycle-UoW factory failure, the exact preparation token/no-transaction DONE settlement, native cleanup owner/DONE settlement sharing `_Result(C)`, unchanged reserved cursor and CLEANUP_FAILED state. Original P and cleanup C remain distinct from native session M. Owner/adapter/setup inventories remain separate actual retained lists with exact multiplicities and native terminal release, rather than invented no-transaction originals.

Both original body and harness must complete before the selected same-task native close. Actual finish/manager/barrier task references propagate the same exact M/cause; fixed native background task results and sticky binding/drain/tracker state are checked. Ordered DB custody is `[C,M]` and `[cleanup.owner,capture.finish_task]`. The real finalizer raises first C outside the M-catching scope and retained state is checked again. Parent acceptance requires exact scenario/PID/PGID JSON and normal zero child termination/reap. This qualifies containment of genuine failed cleanup, **not successful production cleanup**.

## Frozen hashes

- Caller: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`
- Probe: `93fd69702975e8f90f4d8006e0dcfe4d1603b83ce3808a5ab3a3bee5d92488d5`
- Complete source patch: `c9f01d28c0ef49158e084a39253ac0d19319fc00344b6894d5d4339ef3d008f7`
- 52-path source manifest: `6171896967c159cb0556c76c0da910ae26d6340f8f518389e4653fe277c03dc7`
- Final terminal evidence: `fe85a5a102af9a609ade3edbdc167916ba5c5ae128979327bff4cfb006e34112`
- Excluded combined timeout: `66a029055358d1c70f4e7a176111f23dc827acf3a912d95eabc8804792529922`
- Excluded main prelaunch refusal: `89d01f14ca45a0be89c08f32cf273ea27f5e4463bce5e39019e22d48424d40ff`
- Excluded regression prelaunch refusal: `98357f48b8266f8df4361052d6d826f2c1d92dde3c61f5d85d8cfd253808b138`

Only this review report was written. No imports, runtime/tests/collection, lint/format, Git, network, deletion or Python edits were performed. Next constructor work is not released by this review; broader Phase1/Gate B/D/home and full-goal completion remain open.
