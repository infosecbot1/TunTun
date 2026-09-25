# Search Status read foundation — root verification

2026-09-23. Final bounded verification is complete. This report supports installation/read-foundation source/offline acceptance only; it is not full Task 3, home readiness or Phase 1 completion. Earlier live/blocked paragraphs below are historical checkpoints, superseded by the final results.

## Frozen v1 and source review

Root22bd2b and c1ba16 verified source78134f4dfd9531679eed9630324f9fd33acd3d14d8e3a8054e3445465639fe7c and test2a57305e4924db03290afd44adcf05d67c2bb4d2d936f164591af3fbcde7ab1c; patch417f679f and final author report01fc54e2 match. All5 accepted accounting manifest inputs match. Git index remains empty.

Root fully read the 898-line repository (eed492/c610db/d6f2a7), the final report's prior full body and changed final sections, original requirements0afd57, exact eight added corruption tests299eb9 and primitive transport adapterad9ef1. Independent source review8f5e318d was fully read d2fa1e: C0/I1/M0. It independently reconstructed the exact dirty-before patch and read all2079 test lines. Root adjudication74bdd2b0 accepts the deferred read-result error translation defect. Correctness acceptance is withheld despite the green v1 gate.

## Fresh root v1 combined gate

After author1075 terminal and explicit runtime handback, root ran in the existing linked worktree:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py tests/integration/search/test_search_accounting_verification.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_route_persistence.py --tb=short
```

Handle28717 started060406, re-polled through261730/b6055b/508156/f8dedb/950031/714245/9b9aa8/6e2d19/6adc73/802361/009fe7/b542d2/b0e23b/018ffd/2e8eef, then observed TERMINAL400175, exit0: **184 passed, 2 warnings in455.50s**. This includes all58 final-v1 persistence cases and126 real verifier/receipt/route cases, including both257-source paging interruption/rollback cases. No restart, process discovery or source edit during the gate.

Warnings remain visible: existing LangChain allowed_objects pending deprecation and tests.fixtures.provider_routes pytest assertion-rewrite note. No suppression or pristine-output claim. This gate does not cover the four not-yet-written deferred-fetch regressions and cannot establish I1 fixed.

## Current ownership and next evidence

All root runtime handles are terminal. Root explicitly handed sole Python/SQL runtime to /root/search_status_repository_read_foundation for accepted I1 correction, genuine RED/GREEN, complete updated persistence and126 affected regression, statics and frozen correction/full deltas. Root and new bridge implementation agent remain source-only. Bridge agent owns only disjoint new-test/before-image preparation until separate explicit release.

After correction freeze: same independent reviewer checks exact correction; root freshly checks affected corrected behavior and statics proportionate to the materializing-helper change. Do not recast this v1 run as corrected-source evidence. Append exact later outcomes below; preserve original failures and scope limits.

## Corrected source review and environmental failure

Root fully read the correction patch in10b8cd/f997f7. Four materializing read helpers replace the escaping CursorResult; all original SQL text/parameters/page limits and direct installer writes are preserved. Four genuine-source tests inject a deferred error only after executing/consuming an actual result; the installer case proves its prior tentative row and original rollback. Source7fe5e1a8/test3f698e83/correction5585d4fb matched12579b. Independent I1 rereview9e8eb3e0 was fully read12579b: C0/I0/M0, source closure only. Accepted accounting5 and original-outcome4 manifest inputs freshly all matched40e707; handoff baseline remains unchanged.

Author reports genuine four-case RED5742 and GREEN18064, and passing statics. Its first corrected full62 run84891 is terminal EXIT1 (5 failed,13 passed,44 setup errors,17.33s), not a green gate. Shown failures were SQLCipher disk I/O during unchanged fixture setup. Author's immediate capacity check found100% volume with114Mi free; full per-case traces were truncated, so neither every failure nor sole root cause is claimed established.

Root performed read-only capacity checks, no cleanup: dfb99a65 showed2.7Gi free,10b8cd showed5,140,524KiB, andf997f7 showed17Gi. The targeted du shell handle63018 terminated3bc7f3, exit1 because one queried temporary-root path was absent; observed task sizes were448M .superpowers,256M .venv,13M .pytest_cache and480K in the existing pytest temporary root. No unrelated storage scan, process discovery or file removal occurred. The volume's free space changed externally; root did not claim to repair the filesystem.

After all prior handles were terminal and changed capacity was verified, root explicitly authorized ONE unchanged-source full62 retry with --maxfail=1, stopping on the first failure rather than excluding tests. Author's immediate pre-dispatch df showed17,481,904KiB free. Handle11937 is now live and owned solely by that author; the126-case affected regression follows only if it passes. Root remains source-only. The failed84891 run remains part of the record regardless of rerun outcome.

Next root verification is the full corrected non-pagination selection across the same four modules (expected186 cases, two257 cases deselected), plus fresh Ruff/format/mypy and stable hashes. The author must first complete the corrected full62 suite including both257 cases and126 affected tests. This proportional root selection re-exercises all changed read-result forms without a third identical expensive paging run; no full corrected root188-case pass will be claimed.

## Final corrected gates and acceptance evidence

The author completed the authorized unchanged-source retry: handle11937 terminal d5a479, exit0, **62 passed in322.09s**, including both257-source paging/write-error rollback cases and all4 new deferred-read failures. Then handle53384 terminal ce5efb, exit0, **126 passed in42.80s**. Final author report SHA a9ff3c6bd73ace3812ee3d2503b920cb2db7b300fe64253c52561c93fa823813 records these results, the failed84891 run and its limits, statics and explicit runtime handback. Root fully read the final appended report116a11. These two runs are attributed to their implementer, not root.

After explicit handback, root independently ran:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py tests/integration/search/test_search_accounting_verification.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_route_persistence.py -k 'not 257' --tb=short --maxfail=1
```

Root handle80001 started8587aa, polled081516/e55d5a/c87591/b1ad1b, then TERMINAL dd5c86, exit0: **186 passed, 2 deselected, 2 existing warnings in96.03s**. The two deselected cases are the expensive257-source cases already passed on this exact corrected source in the author's full62 run. This is explicitly NOT a root full188-case run. It covers every changed read-result helper and all4 genuine deferred-fetch regressions plus the unchanged accounting/receipt/route regression.

Only after80001 was observed terminal, root ran serially:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_persistence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_persistence.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

Static handle59988 started3b4e74: Ruff check passed and2 files already formatted. Same handle TERMINAL ef8f6b, exit0: mypy no issues in1 source file. Existing unused LocalAuthentication/Quartz/Security override note remains. The two earlier test warnings remain visible; no suppression or pristine-output claim.

Post-gate549a59 verified exact source7fe5e1a8/test3f698e83/reporta9ff3c6b/correction5585d4fb/fullpatch84cc965d unchanged and index empty. After the turn interruption, fresh35f388 again matched source/test/report and the prepared bridge brief307149a8. No tool was interrupted with these final runtime handles live:80001 and59988 were already observed terminal. No test was restarted because of the interruption. Live-agent inventory now contains only root; prior workers are completed/unavailable, so the next task requires a fresh implementer reading the preserved source-preparation report.

Requirement checks: exact immutable/closed evidence; canonical authenticated source reopening; caller-owned atomic installation and raw write failures; independent bounded route/receipt scans; bidirectional coverage; complete-marker validation without repair; household/current/index selection and state integrity; genuine pending/failed accounting support; no late receipt splice; content-free execute/fetch failures; preserved watermark; and source-only Gate B boundary are supported by the inspected implementation, authentic source tests, both independent reviews and the gates above. No mutation/start/CAS/private ownership/producer/removal/recovery/consumer or production activation acceptance is inferred. Positive real new-operation producer evidence remains required in the following integration.

All root runtime handles are terminal. No dependency/Git/installed-system/credential/robot action or manual storage cleanup occurred. The full commissioned Phase1 goal remains active.
