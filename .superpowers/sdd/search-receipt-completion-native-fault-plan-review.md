# Receipt completion native fault plan — independent source review

2026-09-24. Reviewed the complete 805-line, 58-case native fault plan
`029965fe7c968d40665421b63d9a09d74249ed4b528cae874480e7e77546ea78` against the binding
adjudication, current component plans and actual native/fixture source. No Python,
imports, runtime, collection, tests, lint, Git, native operations or installed-state
access occurred. This Markdown review is the sole changed file.

## Disposition

Two concrete P2 **test-oracle gaps** remain. They are not findings of a production
defect. Correct the assertions in this unreleased plan before accepting its native
boundary coverage. No P1 was identified. There is no broad coherent-plan or runtime
acceptance here; reuse/replacement review remains independently owned, and ROOT's
15-case witness-only RED release does not release this 58-case module or production.

## P2-1 — Assert every native boundary and its exact forwarding count

Plan lines 261–266 initialize `enters`, `workers`, `commits`, `exits` and `recoveries`,
but lines 485–520 never assert the first four and assert `recoveries` only for four
faults. The connect branch checks only `terminal_release_complete`, omitting the
actual `not_started` outcome and full exit. Consequently a regression that replaces
lexical `__aexit__` with `aclose` on ordinary worker/commit-error branches can pass
their terminal-state assertions. Extra recovery calls on those branches can also
pass. The selected design explicitly requires the real lexical exit followed by
recovery only if incomplete, with no arbitrary native retries.

The current native source establishes the oracle: successful `__aenter__` sets the
original task/transaction ownership (`async_unit_of_work.py:327–365`); failed connect
terminates a real `not_started` sync original (`unit_of_work.py:88–112`); lexical exit
and `aclose` both reach original-owned terminal release (:433–466), but they are not
interchangeable evidence of the shell's intended control flow. `NativeTerminal.close_once`
(:98–131) retains a wrapper whose close throws before forwarding, so the proposed
`incomplete` injection really must keep the original incomplete through finalization.

### Exact counter correction

Assert this vector **inside `_inject`, before fixture teardown, snapshot helpers that
could add unrelated calls, or patch restoration**. Every selected row has
`state.factories == 1`. For every non-factory row, also keep exactly one passive
capture-original and one passive entry-attempt observation. These are separate from
`state.enters`, which counts successful native entry returns only.

Columns below are exactly the existing counter meanings:
`E=enters`, `B=successful binds`, `W=run_sync wrapper calls`, `C=commit wrapper calls`,
`X=__aexit__ wrapper calls`, `R=aclose wrapper calls`, `A=ack wrapper calls`.

| Fault | E | B | W | C | X | R | A | Native outcome | Full exit/release |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `factory` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | no original | no original |
| `connect` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `not_started` | true / true |
| `entry_after` | 1 | 0 | 0 | 0 | 0 | 1 | 0 | `rolled_back` | true / true |
| `bind_before` | 1 | 0 | 0 | 0 | 1 | 0 | 0 | `rolled_back` | true / true |
| `worker_before` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `cancel_before_claim` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `worker_after` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `cas_current` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `cas_index` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `commit_before` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `rolled_back` | true / true |
| `commit_after` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `committed` | true / true |
| `cancel_after_commit` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `committed` | true / true |
| `exit_after` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `committed` | true / true |
| `exit_recovered` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | `committed` | true / true |
| `ack_before` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `committed` | true / true |
| `ack_after` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `committed` | true / true |
| `unknown` | 1 | 1 | 1 | 1 | 1 | 0 | 1 | `unknown` | true / true |
| `rollback_unknown` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `unknown` | true / true |
| `incomplete` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | `committed` | false / false |
| `secondary_exit` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |
| `secondary_recovery` | 1 | 1 | 1 | 0 | 1 | 1 | 1 | `rolled_back` | true / true |
| `secondary_ack` | 1 | 1 | 1 | 0 | 1 | 0 | 1 | `rolled_back` | true / true |

The three `_newcause` cases use their base row unchanged, plus existing exact
generation `2`, acknowledged generation `0`, original cleanup-owner identity and
one selected close invocation. A new cause never turns an independent native fault
into successful supersession/retry.

Counts of wrapper invocation must not be confused with actual forwarding. Add passive
forward counters immediately around calls to captured originals, preserving their
exact return values and errors:

- `__aenter__` is actually called once whenever an original exists, including
  connect failure; it returns successfully only in the rows with E=1.
- Bind is attempted once except factory/connect/entry_after; `bind_before` does not
  forward and B=0. All other attempted binds forward once to the real handoff.
- Worker forwarding is zero for `worker_before`/`cancel_before_claim`, otherwise W.
- Commit forwarding is zero for `commit_before`, otherwise C. `unknown` forwards
  real driver commit before losing its result; never synthesize its outcome.
- Lexical exit forwarding is zero for `exit_recovered`/`secondary_recovery`, otherwise
  X. Both intercepted exits must be followed by exactly one actual same-original
  `aclose`. Recovery forwards once for every R=1 row, even when the wrapper later
  raises its secondary.
- Acknowledgment forwarding is zero for `ack_before`/`secondary_ack`, otherwise A.
  `ack_after` must call the real acknowledgment before raising the primary.

At each ack invocation capture the same original's complete `TransactionOutcome`,
transaction ID, terminal-release flag and actual task. Assert that snapshot equals
the expected outcome above, not merely that a later read is complete. The task must
be the real completing task or cleanup owner, as the existing assertions already
require. `incomplete` must present false exit/release to ack and remain unresolved.
For connect assert a non-null `not_started` outcome with true exit/release, `_sync`
cleared, factory lock released and active owner absent. Factory creates no original.

Retain exact `caught.value is state.primary`, including the actual caught
`CancelledError` instance. For secondary faults, record which exact `state.secondary`
instance was raised at exit/recovery/ack and assert the expected injection hits;
keep built-in opaque notes and never use message equality as secondary identity.
For `secondary_recovery` the same secondary is raised at both wrapper sites while
the actual recovery forwards and finishes. A nonempty unrelated note alone is not
proof that the intended secondary boundary ran.

## P2-2 — Assert durable current/index rows separately from bridge acknowledgment

Plan lines 543–547 deliberately exclude `search_status_current` and
`search_status_route_index` in `_sources` and skip complete snapshot equality for
all committed-delivery faults, `ack_before` and `unknown`. Those rows are exactly
the proposed mutation. Bridge revision/retirement alone does not independently
prove their actual SQL values or agreement; particularly, `unknown` is supposed
to have real committed SQL while the live bridge remains unchanged/pending.

Add direct `_rows(f)` assertions, after native full release and before fixture
teardown, using the genuine IDs already captured. The receipt baseline is revision6.
For this fixture its phase is `answered` and its genuine receipt ID is fixed by the
producer; the selected path determines only cleanup completeness.

| Fault partition | Actual SQL current row | Actual SQL index row | Bridge expectation |
| --- | --- | --- | --- |
| `commit_after`, `cancel_after_commit`, `exit_after`, `exit_recovered`, `ack_after` | `(7, "answered", 1, int(path == "completion"), None, receipt_id.bytes)` | `(7, "answered", 1, receipt_id.bytes)` | Real ack advances close or retires completion, while original error is re-raised. |
| `ack_before` (including `_newcause`) | same revision7 row | same revision7 row | Unchanged revision6 cursor, pending exact original, no retirement/predecessor promotion. |
| `unknown` after real driver commit | same revision7 row | same revision7 row | Outcome UNKNOWN, unchanged revision6 cursor and pending exact original. No SQL refresh into authority. |
| `rollback_unknown` | Exact full baseline snapshot, including both revision6 status rows | Exact baseline | Outcome UNKNOWN despite real rollback; pending original remains held. |
| All other fully released faults | Exact full baseline snapshot | Exact baseline | Existing rolled-back or unbound behavior; no durable progress. |
| `incomplete` | **Do not open a read UoW while its original holds the factory.** | No read attempt | Retain committed outcome with false exit/release, exact original/candidate, unchanged live cursor, no retirement and genuine B denial for completion. |

Keep equality of every other source table for every readable partition. For
`rollback_unknown`, the current plan correctly requires full equality: driver
rollback forwards before raising, so this is different from the committed UNKNOWN
case even though their reported outcome enum matches.

Strengthen the two CAS selectors to prove the intended SQL fault was reached: retain
the actual `exec_driver_sql` result, observe its rowcount, and return that unchanged
result. Require `SearchStatusWriteConflict("write_predicate_mismatch")`, not just the
exception class. `cas_current` must hit exactly one current CAS returning0 and no
index CAS; `cas_index` must observe current CAS rowcount1, then exactly one index CAS
returning0. Its whole original must roll back to the exact baseline. Otherwise an
earlier unrelated repository `SearchStatusWriteConflict` could satisfy the present
fault test without ever testing the injected predicate.

## Independently checked behavior that should remain

- `_genuine` calls the actual `ControlledSearchReceiptStore.record` with the genuine
  permit prepared by `_case`; setup uses captured production subject/process binding,
  real provider/accounting source paths and real route lifecycle. It fabricates no
  witness, candidate, transaction outcome or successful finish.
- All fault wrappers retain captured originals and forward outside their selected
  boundary. Matching by the selected original/connection confines faults; the new
  cause cases use actual `_request`. Factory failure remains unbound, and entry-result
  loss needs actual owner recovery before returning.
- The source-confirmed committed UNKNOWN arises because native commit occurred but
  `UnitOfWork.commit` never received success. Later rollback cannot convert its
  `unknown` state into affirmative rollback. The separate rollback UNKNOWN also
  retains uncertainty despite SQL baseline restoration.
- The current `_case` has a teardown `aclose` loop (:149–169). The proposed fault
  assertions precede it and keep incomplete injection armed. Captured subject
  teardown (:310–370) rejects held original/route attempts before releasing body or
  session. The database finalizer checks recorded cleanup errors before any factory
  shutdown/disposal/deletion. `_ROOTS` and `_database_roots` retain the actual graph,
  factory, engine/pool and process lease through normal child exit. Do not move the
  corrected counter/row assertions after these finalizers.
- For pending completion the real A finish has already released its tracker lease;
  `_assert_real_b_denied` finishes A's real session, opens B through the same manager,
  proves a new active binding, then sees the existing `handoff.begin` pre-subject
  `search_operation_already_used` guard. It neither seeds B subject authority nor
  pretends A's capture fixture owns B. Pending close instead observes real unhealthy
  tracker rejection; bypassing that gate to manufacture B would be wrong.
- The eight cause cases select real prebind/bound-preclaim/postclaim and route/citation
  await boundaries. They assert exact generation acknowledgment, revisions8/9 and
  resource call order; duplicate causes preserve generation and new same-scope causes
  do not repeat resources. Real route lifecycle and citation methods still execute.
- Same-owner rollback retry uses actual rolled-back/full-exit acknowledgment before
  `status_retry` and another real completion. Wrong/dead finishing tasks reject before
  original construction. The dead-task setup finishes no bound incomplete original;
  its ordinary capture teardown is not substituting recovery for the later assertions.
- The parent child launcher already uses explicit `_MODULE`, bounded communicate,
  normal zero child exit and exact one JSON result; timeout/kill remains failure.

## Nonblocking source alignment

The plan records stale native-shell hash `c6b76b55` at line34. Review used current
`cbe94637`, which contains the accepted retired-slot assertion and setup-error
corrections; refresh the dependency hash without reverting those corrections.
Move the child-only direct `tests.fixtures.budget` imports (line91) into `_fault_child`,
as the now-current witness plan does, to avoid eager plugin import/rewrite warnings.
The module's declared `pytest_plugins` supplies the ordinary test fixtures. These
are source alignment fixes, not grounds to claim an environmental warning is the
intended behavioral RED.

## Reviewed source identities

```text
029965fe7c968d40665421b63d9a09d74249ed4b528cae874480e7e77546ea78  search-receipt-completion-native-fault-plan.md
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  search-receipt-completion-root-design-adjudication.md
cfbf93e97f7b382f0b2c2ab93105770ea3cd2e7e26dc58d408697e7b3bfaa5ba  search-receipt-completion-core-plan-review.md
cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9  search-receipt-completion-native-shells-plan.md
ca5c518f84b99d758121c2af7cf1a58f5ea5e0c94436e514cb0575294f512885  search-receipt-completion-witness-plan.md
ece48423245053ed19afc2b99706c5c50c49d97402cb6b9e119dc21fbb1434f7  search-receipt-completion-repository-plan.md
b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0  C/adapters/sqlcipher/unit_of_work.py
cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687  C/adapters/sqlcipher/native_terminal.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  C/adapters/sqlcipher/async_unit_of_work.py
748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff  tests/integration/search/test_search_status_answer_shells.py
ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759  tests/fixtures/search_subject_capture.py
580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880  tests/fixtures/search_answer_capture_observation.py
```

Plan/review paths are under `.superpowers/sdd`; `C/` means
`apps/core/src/tuntun_core/`. These are source identities, not runtime evidence.

## Correction re-review — both P2 findings closed in the source plan

2026-09-24. Independently read the complete corrected 937-line plan, SHA-256
`085296ff36fbebdd498741aff73d72ceed842fc3bae71998aa5adb42ba0c04d7`, against the
review beforeimage `5647d0086899c19f4fea0fc1523046c14b7c200cafb0e50dd9c303fddc3878f7`.
Rechecked the relevant native termination source and the current native-shell plan
`cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9`. No runtime,
Python/imports, code changes, Git or installed-state access was performed.

**P2-1 is closed.** `_NATIVE_EXPECTED` and `_assert_native_boundary` implement all
22 base-fault invocation vectors above, with the three new-cause selectors using
their base vector. Separate forwarding observations distinguish intercepted entry,
bind, worker, commit, exit, recovery and acknowledgment boundaries. Actual selected
connection commit calls, connect's `not_started`/full release, one captured original
and entry attempt, bound task/transaction identity, and the immutable outcome seen
at each acknowledgment are asserted before any diagnostic read or fixture teardown.
The secondary-site lists retain and compare the exact injected exception instance;
primary identity and opaque-note checks remain in place. The incomplete selector
still asserts committed-but-not-released native state and holds the original through
the armed finalizer, rather than allowing teardown to supply the recovery oracle.

**P2-2 is closed.** `_fault_child` now checks both actual SQL rows independently of
the bridge before B admission or teardown. Committed-delivery, `ack_before` and
commit-`unknown` cases require revision7 and cleanup equal to the completion path;
the latter two still require the old cursor and pending original. `rollback_unknown`
requires the exact revision6 baseline and unchanged complete snapshot despite its
UNKNOWN outcome. Incomplete skips all new database reads while the original holds
the factory. Other source tables remain equal. CAS injection retains and returns the
real SQL result, records exact table/rowcount order, and requires the precise
`SearchStatusWriteConflict("write_predicate_mismatch")` exception: current0/no index,
or current1/index0 followed by full rollback.

The explicit same-owner rollback selector is internally consistent: it injects
`worker_after`, passes `worker_after` to the shared boundary oracle, checks genuine
`rolled_back`/full-exit acknowledgment and unchanged SQL/live cursor, then invokes
the existing same-owner `status_retry` and real completion. It does **not** confuse
that affirmative rollback with the separate `rollback_unknown` selector. The latter
forwards the actual connection rollback once, raises the recorded secondary after
rollback delivery, preserves the worker primary, and must not gain retry authority.
This matches `UnitOfWork.rollback` and `_terminate` behavior, not a synthetic state.

The dependency hash now matches the reviewed shell plan; the child-only budget
imports are local to `_fault_child`. Explicit `_MODULE` child launch, the 58-case
partition, genuine cause/resource calls, wrong/dead-owner rejection, pre-subject B
denial and normal-child-exit custody requirements remain intact.

### Narrow staging disposition

No remaining P1/P2 issue was found in this bounded correction. The native fault
plan is acceptable **as source for ROOT's narrowly released new-test staging and
finite behavioral RED gate**, subject to ROOT's coherent-plan release. This review
does not itself authorize execution, apply production changes, certify GREEN or
accept the broader receipt/reuse integration. Existing runtime evidence is not
reclassified; any later run must independently establish the planned assertions on
the exact staged bytes without weakening custody or using finalizers as repair.
