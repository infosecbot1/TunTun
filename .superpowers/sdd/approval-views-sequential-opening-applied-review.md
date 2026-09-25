# Independent sequential owner-approval views applied review

Verdict: **SPEC — PASS. QUALITY — PASS.** No applied-source blocker or actionable finding was found. Runtime acceptance remains separate.

Reviewed applied views source `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919` against the frozen baseline `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`, exact proposal `a6c8309993e6962cb72200babfea6430ed003d8b13d6eb3d26bc9d5c2fb53213`, accepted harness, remaining inventory and `/private/tmp/tuntun-approval-views.uUCZTk/verify-opening.py` (`eed41eec265c118e6e1c9fcd34627a9afc37798c39f5f459455b8d036ec7c684`).

## SPEC

- The baseline/current diff changes only the four reviewed definitions and their fixture decorators. There are no import, helper, fixture, production, adjacent-definition or shared lifecycle changes.
- The four applied blocks match the exact proposal. Three singleton cases remain singleton and the original `reject=(False, True)` matrix remains two cases, preserving the declared four definitions/five cases.
- The pending-hint listener still begins after accepted harness setup, surrounds only the production reader call, and is removed in the original `finally` before resolver work. Every body-free/no-write assertion remains literal. Resolver use changes only to `owner_original(h.factory)`; unconditional rollback remains in `finally`, followed by exact rolled-back/exit/release proof.
- Child decision preserves the original real `_prepare`, real `_verify` WebAuthn assertion, first execution, scalar `consumed_at` read, state/filter/timestamp/handle oracles, exact receipt replay, later closure and immutability checks. Only the scalar read moves to `owner_sync_connection(h.custody)` and the closure interval to `owner_original`; SQL, parameters, clock progression and commit/rollback order are unchanged.
- Expired/closed independence retains delete/export staging before actor closure, cancellation/budget staging after closure, then the exact six-minute clock movement and every original projection/filter oracle. The closure callback and arguments are unchanged; action setup uses the accepted atomic staging helper.
- Inactive/corrupt handling retains two separate committed sync intervals. The first inactive update and rowcount assertion are unchanged; the second active reset still precedes the exact child-authority corruption; the final reader remains inside the original `(PermissionError, ValueError)` scope.
- Exactly three direct `owner_original` intervals exist across the four definitions. The resolver interval rolls back unconditionally; both closure intervals commit on success and rollback/re-raise on failure. All add only post-exit transaction-state and terminal-release assertions.
- Each definition uses exactly one `_canonical_await(case.factory, exercise())` and terminal custody observation. All production calls, explicit originals and sync connections share the accepted harness's sole factory/custody and one canonical worker. No registration occurs after the harness's first original, and no factory, scope authority, installation transition, engine/path closer, consent/receipt shortcut or cleanup primitive is added.

## QUALITY

- Independent direct source comparison found each applied replacement byte-equivalent to its proposal block. The only baseline differences are the reviewed fixture/canonical wrappers, accepted helper substitutions, owned intervals and release assertions.
- The saved structural verifier normalizes only the declared helper/ownership substitutions and removes only the added outcome assertions before comparing complete original bodies. It also checks original decorator matrices, exactly three owned intervals, one canonical await plus final observation per definition, and exact equality of every other top-level node. ROOT reports this verifier together with Ruff check/format passing in chunk `c238e1`.
- Callback results remain detached (`None`), the consumed read returns only a scalar, listener cleanup remains failure-safe, and all write intervals retain explicit rollback paths. The implementation introduces no broadened exception scope, fake authority, hidden resource owner or unnecessary capability exposure.

The parallel native-11 run was not used to reach the applied-source verdict above; its completed evidence is audited separately below. Review activity was limited to shell/JavaScript source/hash reads and this Markdown write. No Python/import, static, native/test, network, installed-tool, Git, or application-source action was performed.

## Bounded execution and pin audit

Verdict: **PASS for the exact native-11 selection and 103-path source boundary.**

- `approval-views-sequential-opening-native11.json` hashes to `384c28b6be0a262a4fd858fd8639e6ccfb1fdc19715018dfbbd0687cc5343130`. Its ten unique node selectors expand to exactly eleven cases: the four newly migrated definitions contribute `1 + 2 + 1 + 1 = 5` because only the unchanged reject matrix has two values; two previously accepted views, one passkey singleton and three composition controls contribute six more. Terminal chunk `00bf87`, session `82201`, records exit 0 and `11 passed, 2 warnings in 11.88s`.
- The warnings are the same known bounded-environment warnings: the LangChain serializer-default pending deprecation and pytest's already-imported `tests.owner_lockout_support` assertion-rewrite warning. The terminal record contains no test, timeout, teardown or cleanup failure.
- Static evidence `approval-views-sequential-opening-static.json` hashes to `767d3011063d26ae877c1ef4143c30590955ed58ce2aa728957d7e5a6d5221b7`. It preserves the meaningful structural RED `3f70f6` against the unowned baseline and GREEN `c238e1` for four complete normalized original bodies, original matrices, exactly three owned intervals, all other top-level nodes, Ruff check and format at source pin `b440aacc…`.
- `approval-views-sequential-opening-final103.json` hashes to `bd626ad4a91486628555334674755f3867d67e1e451b316b5693fe2572fbad1c`. Its before/after keysets both contain 103 paths; the sole delta is views `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e` to `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919`, with 102 paths unchanged.
- Independent shell rehashing of every listed `after` path found `103/103` matches and zero mismatches. The current views source matches the manifest's `b440aacc…` pin.

This execution evidence is intentionally bounded: prior combined-174 evidence remains historical and overlapping, not added to eleven; no full views module, full passkey module, Phase 1, physical/home or unselected remaining-inventory claim follows.
