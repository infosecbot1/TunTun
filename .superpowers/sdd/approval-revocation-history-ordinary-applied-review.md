# Approval revocation-history ordinary applied review

## Verdict

- **SPEC: PASS.** The applied source implements the accepted four-definition/nine-case proposal `c8cf9e13732245855017a6481fb874063aa621c9a646b4b82fbcfd5f6307ad37` against design `532d507c1b13f9caf74a34b46f48289376e114b56b3111e41500421c5d6658bf`.
- **QUALITY: PASS.** No blocking or advisory source-quality findings.

## Independent findings

The complete diff from frozen before-image `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3` to current target `96ddd9480bf881911c4a7e557dae7d659f6d020cdd46858fae2bc8fd3a47c5b8` is limited to the approved additive lockout/custody imports, plugin registration, two accepted helpers, and four complete definition replacements. The singleton indirect case adds no multiplier; the preserved matrices remain threshold `2`, integrity damage `5`, elapsed pending `1`, and first-event preservation `1`, totaling nine cases. The three other tests, all legacy helpers/classes, existing fixture imports/re-exports, and both deferred direct-engine definitions have no diff.

`_accepted_stage` preserves the original generation update SQL and arguments, row-count assertion, commit-before-stage order, context/draft semantics, public proposal stage, authenticated request opening, proposal identity, and optional generation oracle. Its accepted attach/sealed paths and outcome/release assertions add custody proof without changing staging semantics. `_accepted_stored` runs unchanged `_snapshot` on an owned original, unconditionally rolls back, proves transaction/terminal release, and returns only the detached tuple after exit. Legacy `_stage` and `_stored` remain unchanged for deferred consumers.

The threshold cases retain the `2**63 - 1` staged generation, both oversized positive thresholds, exact source/request slice checks, authenticated closure key/commitment/proposal oracles, unconditional rollback, and complete post-rollback baseline equality. The integrity cases retain all five corruption branches, SQL and parameters, MAC/crosslink behavior, damaged-baseline inequality, the single narrow `(TypeError, ValueError, PermissionError)` scope around `_close`, deliberately limited in-transaction `[:2]` comparison, unconditional rollback, and full stored-baseline restoration. No event-order or partial-insert oracle was invented.

The elapsed case retains expiry-plus-one timing, pending-state and closure-time checks, rollback, and complete baseline equality. The existing-first-event case retains the exact evidence fields, real immutable decision insert, put-then-commit order with no invented rollback, baseline capture, first decision bytes and authenticated value, repeated closure no-op snapshot, pending/source/request checks, sealed request read, later unconditional rollback, and final complete baseline equality.

Each replacement creates one accepted full production, keeps exactly one `h = production`, and runs inside one canonical worker with final custody observation. All directly used originals are owner-managed on that worker. No new authority, factory, worker orchestration, timeout, retry, exception scope, cleanup policy, repository facade, or production behavior is introduced.

Saved static chunk `bb1ce6` exited `0` and reports four exact normalized original bodies/nine cases, 19 assertions, one raises scope, five originals, two exact helper proposal blocks with original stage semantics, three other tests and all legacy helpers/classes/import exports unchanged, and only the approved additive imports/plugin. Ruff and format checks pass. The earlier E501 was resolved solely by splitting the source-drift SQL into adjacent literals whose concatenated runtime string and normalized AST are identical, followed by formatter normalization.

This review used source/diff/hash reads and the saved static record only. It makes no collection, runtime, or native-test claim; ROOT retains the planned native20 gate.
