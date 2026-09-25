# Spec compliance: Issues found

Bounded Task6 runtime partition only; task quality: **Needs fixes**. The nine runtime witnesses cover the authorized behavioral areas, but failure-path cleanup does not satisfy the explicit release-before-join/always-close contract, and the stale-scope witness does not establish retention of the exact cached attempt.

Review basis: base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`, uncommitted new test. Full v1 diff read once; subsequent diff queries produced line-number indexes only, not another source reading. Verified SHA-256 values:

- Diff: `e51903c87ff1a70dbfd334264697fecaf9c1b0cf90bcb2b6a9c93e2321dff295`.
- Test: `dd446359be316916d4a9196da2d9a9f5fbba1c05e950ee6f6cac9e09a1cd8ca6`.

All test references below mean `tests/integration/privacy/test_global_reconciliation_runtime.py`.

## Strengths

- Lines 260–290 construct the concrete transport/budget adapters over the native boundary, exact Core Guard, and reconciler; lines 162–187 clearly delimit synthetic global audit while forwarding durable job audit to the real adapter. The synthetic global boundary is expressly authorized.
- Lines 411–431 distinguish the historical reservation's turn from the active coordinator turn and assert real SAFETY_BLOCKED plus separate durable budget/audit/component progress. This avoids attributing ordinary turn reconciliation to the all-open sweep.
- Lines 444–464 inject the real sticky fault on an empty tracker and trace only reservation SQL, allowing independent audit/component bookkeeping.
- Lines 491–510 tag the actual budget-marker UPDATE UoW and fail its commit; lines 513–540 establish a pending original job, a fresh claim fence/owner, two concrete budget completions with distinct scopes and identical downstream identity, ledger uniqueness, SQL rescans, and stable audit rows. This is stronger than a failure at repository method entry.
- Lines 568–592 gate a delegated component until concrete transport and budget have completed, then change native generation and require final scope failure without credit. Lines 616–637 make both concurrent invocations reach the gate, record distinct scopes over the identical target, and require exactly one receipt/count.
- Lines 671–686 distinguish a physically live old Reachy owner from the logically absent active turn, while accepting a real current producer proof and denying transport.
- Qwen uses the actual native runner/tracker (lines 702–735), forwards its real authorizer, asserts privacy denial and zero provider invocations. Search uses the actual Guard/factory and pending handoff (lines 775–847); PTT retains a real attached child after lexical close (lines 873–914). None substitutes a single fake Future for the producer path.
- Reached Events, delegated methods, exact task handles, and TaskGroup wait cleanup (lines 349–358) provide useful concurrency evidence. The 925-line module is large but contains the authorized witness set; root explicitly acknowledged its growth, so size alone is not a blocking finding.

## Important findings

### I1 — Failure-path cleanup can skip owners or wait for the blocked proof before releasing its producer

Evidence: lines 849–859 gather `budget_task` before `facade.close_turn`. An assertion failure at lines 841–844 leaves the real handoff retained while finally waits for the proof that depends on closing that handoff. Existing deadlines can eventually end that wait; this is not a claim of an inevitable permanent hang. It nevertheless substitutes a timeout for the required release-before-join cleanup.

The broader cleanup obligation also starts too late: session/claim/setup work occurs before the protected body at lines 411–418, 484–512, 657–671, 702–725, 775–829, and 873–902. Finally blocks at lines 747–748, 856–859, and 924–925 call potentially failing session/facade cleanup before `native.aclose`; if an earlier cleanup raises, native graph cleanup is skipped. `NativeCase.aclose` is an explicit method, not an independently installed finalizer (focused check: `tests/integration/privacy/global_reconciliation_support.py:32–54`).

Fix within this module: establish an outer native cleanup finally immediately after successful construction; place session/claim/setup inside it; close the search handoff before joining its dependent budget task; use nested finally blocks so facade/session cleanup failures cannot bypass exact task joins or native cleanup. Preserve the original failure while making cleanup failures visible. No production edit is needed.

### I2 — Stale-scope cache assertion proves cardinality, not retention of the original attempt

Evidence: line 584 asserts only `len(runtime.worker._global_attempts) == 1`. Lines 586–592 then retry after the native generation has changed. The focused production check shows that this retry removes stale-scope entries and creates a new attempt (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:882–906`). Therefore successful current-generation retry cannot establish that the exact failed attempt remained cached, as explicitly required by the runtime preflight. Replacement of that cache value with a different same-sized entry would pass this witness.

Capture the original key and attempt object while the gate is held, assert that its receipt is the recorded concrete adapter scope's target, and after final scope failure assert the same key still maps to the same attempt. Retain the separate current-generation retry assertion. This is a missing test oracle, not a finding that production currently replaces the attempt incorrectly.

## Minor findings

- Line 635 checks only the losing result's exception type. Assert its exact `privacy_global_sweep_partial:scope` message (and optionally its consumed-attempt cause) to distinguish the intended one-credit guard from an unrelated effect failure.
- Reported pytest output contains one inherited `LangChainPendingDeprecationWarning` at `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`. This is verification noise, not a new runtime defect; dependency remediation is outside the authorized partition. Root independently reported the same warning with its fresh module run.

## Named focused checks outside the diff

- **Native cleanup guarantee:** inspected only `NativeCase.aclose` and its construction to determine whether pre-try/setup errors or sequential finally failures have another finalizer. The graph is explicitly closed only by callers; I1 remains.
- **Exact-attempt retry semantics:** inspected `global_reconcile_once` to determine whether the successful retry validates the stale cached entry. New-generation retry evicts old keys; I2 remains.
- **Search producer forwarding and release:** inspected `_ObservedBudget.reserve` (`tests/integration/search/test_search_operation_budget_drain.py:56–87`) and `ControlledSearchWorkflow.close_turn` (`apps/core/src/tuntun_core/services/search/workflow.py:984–986`). Reserve forwards to the supplied real Guard and close_turn delegates to the pending handoff; the producer graph claim is supported and I1's dependency is concrete.
- **Drain-entry oracle versus early return:** inspected `ClosedOperationDrain.wait`/`ClosedOperationProof.require_current` (`apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:261–299`), boundary drain/budget_proof (`apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:289–319`), and budget `_reconcile_scope` (`apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py:97–116`). The wrapper Event at lines 371–373 fires before the original wait, but a premature return with live entries is synchronously rejected by boundary proof validation before downstream SQL suspension. The producer tests' `not budget_task.done()` plus nonempty entries therefore reject that specific counterexample. A successful-return/producer-terminal assertion would improve directness, but the suggested early-return-then-UoW ambiguity is not a blocking finding in the actual current graph.

## Cannot verify from this diff

- Full connected/regression gates, SQL lifetime witnesses, original caller/scope issuance invariants beyond the named checks, production-container native-unbound behavior, every accepted fixture contract, and historical search-timeout qualification belong to unchanged code or other partitions. This review neither accepts them nor lifts the existing hold.
- Implementer RED/GREEN chronology, no-live-owner assertions for every failure path, and its static-check results are report claims. Root separately supplied fresh module evidence: exit 0, 9 passed / 1 inherited warning in 5.34s, XML `global-privacy-task-6-runtime-root-v1.xml`, exact terminal handles `87706 -> 99d902`. This review did not independently read that XML or rerun the suite. The fresh green run does not cover injected setup/cleanup failures or strengthen missing identity assertions.
- The diff contains only the new source test; it cannot independently prove preservation of all other dirty paths or historical execution restrictions. No repository inventory or Git command was used in this review.

## Checks and handle status

Read the brief, preflight, implementation report, reviewer template, full v1 diff, and the specifically named outside-diff methods. `shasum -a 256` matched both supplied hashes. Read/index/hash commands exited 0 except the initial focused worker lookup under nonexistent `packages/core/...`, which exited 2; the same named check was resolved under `apps/core/...`. No tests, installs, network operations, process discovery, or Git commands were run. Only this review report was written, using apply_patch.

All reviewer command handles are terminal: `5a3d2d`, `ae4cf5`, `6e5d2f`, `5ba401`, `f678ac`, `76599d`, `09f3d4` (exit 2), `efe22f`, `88cb9d`, `ee67de`, `4d88e9`, `e3f270`, `b3e4a0`, `a517b8`, `fb6569`, `15cfd9`, `67dad9`, `e950fd`. No live session_id or functions cell handle was returned.

Task quality: **Needs fixes**, limited to test cleanup and the exact-attempt oracle above. The concrete graph, durable marker injection, Event interleavings, and producer construction otherwise provide meaningful task-scoped coverage.
