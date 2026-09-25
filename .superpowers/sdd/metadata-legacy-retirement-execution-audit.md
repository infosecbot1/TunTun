# Metadata legacy helper retirement — execution audit

**ACCEPT for the frozen retirement successor and its exact 89-case regression.** No discrepancy found. This audit does not include the separate overview-snapshot successor.

## Frozen source and pins

Fresh independent hash check **`282571`, exit 0** matched all **44** paths in `metadata-legacy-retirement-pins.json`, with zero mismatches; ROOT was notified immediately. The metadata pin is `279000366f39aea141c50f7c8c97b6d3337d24fa7b2f6634ea61a24d89af5f1d`, 65,261 characters. Comparing the prior tail manifest shows the same 44 paths and exactly one delta: metadata `090e2de8` to `27900036`; the other 43 pins are unchanged. Saved ROOT post-run check `0ca825` agrees. The overview-snapshot target is not one of these 44 paths, so this evidence does not assert its future source remains frozen.

The complete applied diff and independent applied review `e8a63e7c` were read. Independent reconstruction again removes exactly the 73-line legacy `_enrollment` function plus two separators from the 68,059-character before-image and matches the entire 65,261-character current file. Every other source byte remains unchanged, including all test predicates, accepted helpers, imports, `Clock`, `Runtime`, the decorated legacy fixture/finalizer, `_profile` and `_metadata_sql(rt: Runtime)`. Exact-token search now finds no `_enrollment`; the retained names remain present. There is no formatter or behavior successor hidden in this deletion.

## Exact execution and accounting

`metadata-legacy-retirement-final-launch.json` contains **25 unique selectors**, exactly equal in content and order to the previously audited tail-final manifest; the command's quoted selectors also match its embedded list. The unchanged literal parameter expansion remains **89 distinct cases: 87 accepted database-backed and two non-native**. The two non-native controls remain metadata feature existence and direct-passkey authority rejection before projection.

Launch `66d55d` / session **4878** is matched by the saved terminal **`ef1619`, exit 0, 89 passed, two warnings in 79.23 seconds**. The same terminal appears as the last entry of the artifact's `polls` array and as `terminal`; these are duplicate representations of one completion, not two runs. The warnings are the retained LangChain pending deprecation and already-imported support assertion-rewriting warning. This retirement handle is complete; no pending output is inferred as success.

The prior tail-final 89, its focused 13 and the earlier 76 all overlap this fresh 89. No cases are added or summed across those runs, and dead-helper removal introduces no new scenario. No unrelated native module or cross-file legacy fixture was exercised by this selection.

Saved static evidence reports Ruff `15ea15`, format `c2cfed` and AST `7c11f8`, all exit 0. The AST output confirms that only `_enrollment` was removed and every remaining top-level node/import/helper/test/fixture/annotation is identical. These are ROOT's saved results; this reviewer did not execute statics or runtime.

## Inventory and remaining scope

The retirement inventory is structurally identical to the prior audited full-builder inventory: **38 expressions / 21 files**, comprising one accepted fixture expression and **37 outstanding expressions / 20 files**. The saved search result is `f0e912`. Removing a helper with no builder call cannot lower those counts. Local legacy metadata test consumers were already zero before this deletion; the five external importing modules and their live fixture/Clock/profile uses remain a separate migration obligation. The applied review preserves that distinction rather than claiming the shared native lifetime is retired.

Acceptance is limited to this source deletion and named regression. It establishes no whole-project/suite, external legacy runtime, installed/home, controlled-search/Gate B or Phase 1 completion. All work here was read-only artifact/source/hash inspection, pure JavaScript comparison and this Markdown report; no Python/import/static/test/native/Git/network operation or source edit was performed.
