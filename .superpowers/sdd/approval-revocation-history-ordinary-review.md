# Independent revocation-history ordinary proposal review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking findings.** The exact proposal implements the accepted existing-capability route for the four named definitions / nine cases. This is source-only proposal acceptance for ROOT's next application and verification gate, not a runtime claim.

Read the full proposal and design, original module (including legacy helpers and deferred definitions), accepted production composition and its attach/sealed helpers. Confirmed proposal/current-source/design/provider SHA-256 pins. The proposed scope is threshold 2 + integrity damage 5 + elapsed pending 1 + first-event preservation 1. Each added indirect guest parameter has one value; existing threshold and damage value order is unchanged. The eight pre-SQL validation cases and both deferred direct-engine definitions are excluded.

## SPEC

The four exercises each compose the accepted production once, use one `h = production`, run within one canonical worker, and require owner observation after settlement. Replacing each direct factory context with `owner_original(h.factory)` keeps allocation, entry, use, exit and close on that worker. The accepted production exposes `factory=case.factory` and already constructs the real identity/action-memory graph with `action_authorities_installed=True`; no additional authority or composition capability is proposed.

`_accepted_stage` preserves the original optional generation UPDATE, exact SQL/arguments, integer row-count assertion and real commit before context/draft creation. It adds committed/exit/release proof, uses existing owned attach/sealed counterparts, and retains the actual public `action_proposals.stage`, authenticated open, request/proposal identity and optional generation assertions. The SQL callback returns `.rowcount`, not its result/cursor. The staged and authenticated evidence values remain data objects returned by existing APIs.

`_accepted_stored` calls unchanged `_snapshot` inside an owned original and unconditionally rolls back before checking outcome, exit and release. `_snapshot` fully consumes each SQL result into tuples of scalar row values on the worker, returning a detached three-tuple. The extra outer `tuple(snapshot)` does not cause native iteration after release. No cursor, row object, connection, engine or UoW escapes. All eight uses in the four replacement tests are explicitly awaited: four baselines and four full post-rollback comparisons.

The threshold test retains `2**63 - 1`, both oversized thresholds, unchanged source/request slices and exact closure key/commitment/proposal assertions. The integrity test preserves all five corruption branches, original SQL and MAC/crosslink behavior, damaged-baseline inequality, and the exact `(TypeError, ValueError, PermissionError)` scope around `_close` only. Its deliberately limited in-transaction `[:2]` comparison remains unchanged; no partial-event/order assertion is added. Both retain unconditional rollback and complete stored-baseline equality afterward.

The elapsed-pending test preserves expiry-plus-one-second timing, pending cell check, closure timestamp and both byte comparisons. The first-event test preserves the exact evidence fields and repository, committed decision before baseline, two closure calls/timestamps, first decision bytes, authenticated decision, repeat full snapshot, unchanged source/request slices/status and sealed request read. The first original still performs put then commit with no invented rollback; the later original still unconditionally rolls back before the final complete baseline comparison.

## QUALITY and scope

Legacy `_stage` and `_stored`, `_close`, `_snapshot`, `_opened_events`, `_writer`, and both fixture re-exports remain unchanged. The additive lockout/custody imports introduce no colliding local names, and the plugin tuple registers the existing `lockout_case` provider while preserving `head_sqlcipher_engine` and `production` needed by deferred tests. Existing module-level async marking remains. This source inspection supports compatibility; collection is still ROOT's verification responsibility.

No callback, exception scope, SQL operation, commit/rollback order, event authentication or assertion condition is weakened. The commitment assertion's line wrapping is source-equivalent. Owner helpers and canonical settlement provide the already accepted close/release/error-retention behavior; no new worker orchestration, engine access, lifecycle helper, timeout, retry or cleanup policy appears. The stored approved decision remains the explicitly documented immutable-event fixture, without upgrading random grant/claim IDs into actual acceptance authority.

## Pins and next gate

| Artifact | SHA-256 |
| --- | --- |
| Exact ordinary proposal | `c8cf9e13732245855017a6481fb874063aa621c9a646b4b82fbcfd5f6307ad37` |
| Accepted design | `532d507c1b13f9caf74a34b46f48289376e114b56b3111e41500421c5d6658bf` |
| Original revocation-history module | `e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3` |
| Accepted composition/helper provider | `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36` |

ROOT should compare the applied source with these exact additions/replacements and preserve the deferred and validation bodies before its authorized collection/static/native gate. No Python/import/static/model/test/native/Git execution or source edit was performed in this review; only shell reads/hashes and this Markdown write.
