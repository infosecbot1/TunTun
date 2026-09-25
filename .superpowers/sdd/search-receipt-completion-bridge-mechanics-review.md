# Receipt completion bridge mechanics migration — independent review

2026-09-24. Source-only review of complete plan `f672d1c6` against the actual
unchanged bridge test source and saved beforeimage `501837f9`, the relevant
production owner/resource/finish paths, and ROOT's recorded regression terminal.

## Disposition

No concrete P1/P2 finding. The plan is ready for ROOT's narrowly scoped two-script,
four-hunk application and finite runtime qualification. This reviewer has not
applied Python, run/imported tests, used Git or performed network/native actions.
Only this Markdown report is written. This is **bridge-mechanics compatibility**,
not durable real cleanup, completion/replacement acceptance or a production fix.

## Diagnosis and preservation checks

The recorded `b0a1a2` failures match source: `_direct_owned` now invokes real receipt
cause acknowledgment after resource awaits (`operation_handoff.py:957`). In the
late-generation `before` case this acknowledges generation2, contrary to the
deliberately unacknowledged probe. In `after`, the probe has advanced the live
cursor to7 without changing durable revision6, so the real writer rejects
`current_cursor_mismatch`. In the blocked-generation case the real writer removes
the missing-ack condition and permits finish. The three custody teardown errors
follow these primary script failures; the plan does not suppress or repair them.

The proposed boundary change is appropriately local:

- `_receipt_owner` (`test_search_status_bridge_transactions.py:166`) supplies the
  existing `_Resources` instances, not `SearchRouteTurnLifecycle`. Their source
  (`:98`) explicitly describes mechanics-only behavior. `close_owned_turn` checks
  the actual cleanup owner and the route instance; citation `close_turn` is the
  existing no-mutation hook. No new successful resource implementation is supplied.
- Both changed loops call the real `_cleanup_owner(record, cleanup)` and the same
  route/citation hooks in order, marking a scope applied only after both awaits
  return. They omit only the now-persistence-owning orchestration boundary in these
  two scripts. The route/citation hooks do not raise in these scenarios, so this
  does not claim coverage of `_direct_owned`'s error aggregation; that production
  behavior and its independent tests remain unchanged.
- `_ScriptedCleanup` (`:1535`) still waits for actual pending-attempt/producer
  quiescence, executes in the real cleanup owner and retains its failure-finally
  behavior. `_receipt_cursor`, `_receipt_apply_candidate` and all candidate shapes,
  actual original selection/bind/worker/claim/commit/rollback/ack paths are unchanged.
  The genuine receipt/witness origin is not replaced by a seeded receipt or witness.
- The late-generation test (`:1829`) strengthens the old inequality to exact
  cause2/ack0-or1 on both record and cleanup, exact probe revision6-or7 and unchanged
  receipt/source/validation/cleanup state. It checks that the direct resource calls
  do not advance that cursor or acknowledgment. The follow-up permit remains
  generation2 with the exact error/privacy-shield cause set; actual probe ack must
  bring both acknowledgment counters to2 before real `finish(..., "CLOSED")`.
  Existing probe completion, weak-owner clearing, session finish and exact durable
  receipt/current/index/authenticated-sidecar equality remain.
- The negative-finish test (`:1940`) keeps its `scope` probe branch unchanged and
  isolates two separate failures: scope missing with ack1, or all scopes applied
  with ack0. Added assertions require exact revision/source/cause state, no finish
  permit, no weak finish owner, no retirement or completed predecessor, and cursor
  identity preservation. Actual `finish` still performs its native lease/body
  release without inventing successful completion authority.
- `_open_replacement` and `_assert_pending_receipt_replacement` (`:228`, `:329`)
  remain unchanged: real next admission has no prepared subject/context and fails
  at `search_operation_already_used`, with the original slot/cursor/source unchanged
  and independently authenticated durable snapshots exactly equal. These are
  missing-authority rejection checks, not a successful same-household replacement.

The proposed patch artifact was also read: its four hunks implement exactly the
two replacement blocks and two added assertion blocks from the plan, confined to
the two named test functions. No global `_direct_owned` rewrite, helper/fixture
change, SQL-refresh authority, altered candidate, direct cause assignment, cleanup
error clearing or exception suppression appears.

## Qualification boundary

ROOT should retain the beforeimage and verify the specified narrow inverse after
application. The exact four-case partition includes both late-generation orderings
and both missing-gate siblings, followed by the unchanged recorded regression node
list. Passing these would qualify the migrated mechanics contracts only. Genuine
durable lifecycle/cause/close/completion acceptance remains owned by the separate
SQL-backed native and ordinary-close suites. This source review makes no GREEN
claim and does not reclassify historical failures.

## Reviewed identities

```text
f672d1c6d88a256030c220e439af875c3262a303e65f251d1469a53e7d0dd368  .superpowers/sdd/search-receipt-completion-bridge-mechanics-migration-plan.md
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  tests/integration/search/test_search_status_bridge_transactions.py
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  .superpowers/sdd/receipt-completion-before/test_search_status_bridge_transactions.py
7cd170e1b4fa5ef4391930e197d61bd9776349a83ec0a5b510cff3c6ab5d52e9  apps/core/src/tuntun_core/services/search/operation_handoff.py
d7d3111641a4574a0cc8364641200320497ed4b3e7f3fd8443b8b1aefd619202  .superpowers/sdd/search-receipt-completion-final-groups-first-terminal.json
```

## Applied-source and inverse confirmation

ROOT applied the reviewed patch during this review. Independently read the entire
actual current-to-beforeimage diff: it contains exactly the planned two replacement
blocks and two assertion additions, confined to the two named scripts. No helper,
fixture, import, other call site, candidate/native path, SQL snapshot, custody or
failure-propagation changes appear. The unchanged `scope` probe branch and all
postscript source/negative-replacement assertions remain byte-preserved.

Current test SHA-256 is
`44406889b62a0bcb8ae2adb30916b49b999b1c94355d754258022cd3107c6e05`.
The prepared four-hunk patch is
`34823d2ad5ffe4dab8cbab71ceb196d57e1c55d5ebda4262b6ace80e75c2d353`.
Independently hashed both ROOT's saved
`receipt-completion-inverse/test_search_status_bridge_transactions.py` and
`receipt-completion-before/test_search_status_bridge_transactions.py`; each is
exactly `501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41`.

No source finding is introduced by application. The mechanics-only disposition
above also applies to these exact actual bytes. ROOT's collection counts and
ongoing regression runtime remain separately owned evidence, not results claimed
by this reviewer. No Python/runtime/Git actions were taken during this extension.
