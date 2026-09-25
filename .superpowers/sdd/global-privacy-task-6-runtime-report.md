# Global Privacy Task 6 — Runtime Partition Report

Date: 2026-09-21 (Asia/Singapore)

Status: **DONE_WITH_CONCERNS** for the bounded runtime partition. The runtime
module is complete and green; root still owns the full connected/regression gate,
independent review, SQL-partition integration, and qualification of the separately
held historical search-cancellation timing risk.

## Owned scope and frozen files

- Created only `tests/integration/privacy/test_global_reconciliation_runtime.py`.
- Created only this report, `.superpowers/sdd/global-privacy-task-6-runtime-report.md`.
- No production, accepted fixture, SQL-partition, baseline, Git, dependency, or
  live-system changes were made.
- Runtime module size: 1003 lines. Root accepted the earlier 825-line required
  witness set and was notified when exact-Core search composition plus requested
  failure-path cleanup refinements raised it to 1003. The local construction avoids an
  unauthorized shared support module and keeps cleanup explicit.
- Frozen runtime test SHA-256:
  `0c8f917d998dccf22995aa9fd69cb953155d3a464381e621e8780133267d28f7`.
- This report's SHA-256 is reported in the parent handoff after the report is
  frozen; embedding a file's own hash would change that hash.

## Witness coverage

| Node | Scope, reached gate, and durable/runtime result |
| --- | --- |
| `test_job_effects_progress_independently_when_reachy_safety_blocks` | Real claimed job, concrete transport/budget adapters, real audit adapter, shared unsafe Reachy. Coordinator reaches `SAFETY_BLOCKED`; transport and Reachy component stay unmarked, while the different-turn historical reservation is released and budget/audit plus other component markers commit. |
| `test_sticky_operation_coverage_fault_blocks_budget_sql_but_not_other_effects` | Exact tracker sticky `SOURCE_CLOSE_UNPROVEN` fault with empty entries. Actual worker reports partial budget/transport failure; reservation SQL trace is empty, budget marker stays false, real audit and all independent component markers progress. |
| `test_budget_marker_commit_failure_reclaims_original_job_without_duplicate_ledger` | Tags the exact `UPDATE ... budget_reconciled=1,budget_receipt_id` UoW and fails its actual commit once. Separate all-open accounting commit leaves exactly one ledger row; original job is reclaimed with a fresh fence, performs a second snapshot/final-absence scan, reuses downstream and audit identities, marks, and completes without a duplicate ledger row. |
| `test_final_stale_scope_keeps_global_attempt_retryable` | Both concrete transport and budget finish; a delegated real component result is retained at an Event gate. While held, the original cache key/object is captured and both concrete adapter scopes target that exact receipt. Native reopen/reclose before release makes final scope credit fail, counters stay zero, the same key still maps to the same attempt object, and a separate current-generation retry returns a new receipt and succeeds. Global audit is explicitly synthetic and scope-free because production has no global audit method. |
| `test_concurrent_same_global_attempt_credits_once_with_distinct_scopes` | Two real global calls reach a two-arrival delegated component Event gate and both concrete adapters. Captured scopes are distinct while target receipt identity/key is shared; exactly one call returns a recovery receipt, the other reports exactly `privacy_global_sweep_partial:scope`, and the global counter increments once. |
| `test_physical_reachy_orphan_allows_producer_proof_but_denies_transport` | Reuses the cancellation-resistant old Reachy attempt. With no active session and coordinator logically `IDLE`, the exact old background task remains nonterminal; concrete producer proof succeeds while concrete transport denies cleanup. The old task is explicitly released and joined. |
| `test_qwen_attempt_runner_is_covered_before_reservation_sql` | Actual `native.core.qwen_fallback.router._attempt_runner` uses the exact tracker. Its real pre-reservation authorizer is Event-gated and forwarded. CLOSED budget proof reaches the forwarding drain Event with no reservation SELECT, then the producer fails closed with `route_invalidated:privacy`; provider invocation count is exactly zero. |
| `test_controlled_search_pending_handoff_is_covered_before_budget_scan` | Accepted SQL search policy/lifecycle is built on the exact fresh NativeCase factory, Core Guard, and tracker. The actual Guard reserve commits while OPEN; the returned plan remains held by the real controlled-search handoff. CLOSED budget proof reaches the forwarding drain Event with no reconciliation SELECT until `facade.close_turn` releases the handoff; no adapter/provider invocation occurs. |
| `test_ptt_retained_close_child_is_covered_before_budget_scan` | Actual `PttExecutionPhase` attaches a real retained child, closes the lexical body, and leaves the child nonterminal. CLOSED budget proof reaches the forwarding drain Event with no reservation SELECT until the child is released and joined. |

All gate observations use `asyncio.Event`. Diagnostic waits are bounded at five
seconds and do not replace production deadlines or provide race evidence.
Forwarding wrappers call the original method. No arbitrary sleeps are present.

## Honest RED/GREEN chronology

- Independence: initial collection errored because the provider-egress fixture
  plugin was omitted; after fixture registration, the first executable behavior
  run was GREEN. No RED was manufactured.
- Sticky coverage and marker replay were first run together. Marker replay was
  first-run GREEN. Sticky coverage reached the intended behavior but its test
  state reader returned live SQLAlchemy row objects and was rejected by the UoW
  boundary; snapshotting primitive tuples fixed the test helper and the node was
  GREEN. No production change.
- Final stale-scope and concurrent-attempt nodes were first-run GREEN.
- Physical orphan reached the required denial/proof/live-owner behavior on its
  first run but failed an extra test-only `SAFETY_BLOCKED` assertion. Actual
  state was correctly `IDLE` after logical release while the physical owner was
  still live; the overconstraint was removed and the node became GREEN. This
  chronology was reported to root; no production defect.
- The initial Qwen, controlled-search, and PTT producer nodes were first-run
  GREEN. Root review correctly rejected the first search version's synthetic
  policy/Guard identity. The refined exact-Core search harness initially exposed
  test-construction ordering issues (stale permit when closure preceded handoff,
  then late commit-signal registration). It was rebuilt from a fresh factory with
  the signal registered before NativeCase construction and is GREEN.
- Qwen refinement initially expected `qwen_fallback_disabled`; the actual,
  stronger post-close denial is `route_invalidated:privacy`. The assertion now
  records that exact outcome and zero provider calls. No production defect.
- Authoritative runtime review v1 found two test-fidelity gaps and one narrow
  oracle gap despite the prior green run: setup was not uniformly under native
  cleanup, search cleanup joined the dependent budget proof before releasing its
  handoff, and stale-scope retention checked only cache cardinality. These were
  test-only corrections. Cleanup now independently attempts every exact join,
  facade/session close, and native close; expected task suppression is exact by
  exception type and message. The stale witness captures the original key/object
  and concrete receipt target, and the concurrent witness checks the exact loser
  message. The corrected module remained GREEN; no production change or defect.

## Verification evidence

All commands ran from the authorized worktree with the existing `.venv`.

1. Final complete runtime module:

   `.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_runtime.py`

   Final freeze exit 0, chunk `29f542`: `9 passed, 1 warning in 4.07s`. During review iteration,
   the six changed cleanup/fidelity nodes also passed together: `6 passed, 1
   warning in 2.37s`.

2. Accepted producer controls after runtime fixes:

   `.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py::test_production_provider_operation_tracker_is_shared_before_reservation tests/integration/search/test_search_operation_handoff.py::test_pending_body_and_rejected_admission_does_not_consume_plan tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_late_reserve_commit tests/integration/test_ptt_execution_lifetime.py::test_execution_phase_retained_child_outlives_body`

   Final freeze exit 0, chunk `002bfe`: `6 passed, 1 warning in 1.16s`.

3. Static checks:

   - `.venv/bin/ruff check tests/integration/privacy/test_global_reconciliation_runtime.py`
     — exit 0, `All checks passed!`
   - `.venv/bin/ruff format --check tests/integration/privacy/test_global_reconciliation_runtime.py`
     — exit 0, `1 file already formatted`
   - No mypy command was required: this partition changed no production module;
     the brief scopes strict mypy to changed production modules.
   - `git diff --check -- tests/integration/privacy/test_global_reconciliation_runtime.py`
     — exit 0. The new module is untracked, so content self-review used the full
     file plus targeted symbol/gate inventory rather than an empty tracked diff.

The only warning on pytest runs was the inherited
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about a future `allowed_objects` default. No runtime-test warning or pending-task
warning occurred.

## Scope, cleanup, and handle audit

- Concrete runtime claims use exact NativeCase Core/authority/tracker/Guard/
  factory/reconciler/session/coordinator identities. Standalone provider fixtures
  seed historical rows only; Qwen/search/PTT producer ownership uses the exact
  native tracker, and search reserve uses the exact Core Guard/factory.
- Real `PrivacyAuditReceiptAdapter` is used for job/replay claims. Only global
  worker isolation uses the documented synthetic validated scope-free global
  audit method; it makes no durable-global-audit claim.
- Each retained owner is created inside `try/finally` protection. Component,
  Qwen, search, PTT, physical Reachy, global invocation, child, and budget tasks
  are released before their dependent joins and joined by exact handle under a
  five-second diagnostic timeout. Search joins its producer, releases the real
  handoff, then joins the budget proof that depends on that release. Multi-Event
  waits use a bounded `TaskGroup`, so partial setup/failure cancels and joins
  sibling waiters.
- Every `NativeCase` installs its outer cleanup immediately after successful
  construction, before session/claim/setup work. The cleanup runner attempts all
  independent exact task joins, facade/session cleanup, and `native.aclose` even
  if an earlier action fails. It preserves the primary failure with cleanup-error
  notes, or raises unexpected cleanup errors when there is no primary failure;
  only exact documented task outcomes and cancellation are suppressed. SQL
  tracer changes use pytest monkeypatch restoration. Search facade close, active
  session cleanup, retained PTT child release, old Reachy release, and
  worker/global task joins are explicit.
- All command handles were terminal before freeze. Commands returned completed
  chunk IDs only; final pytest chunks were `29f542` and `002bfe`; no live
  `session_id` or cell handle exists. The interrupted
  earlier `apply_patch` returned SIGTERM with no process/session handle and made
  no partial patch.
- No process discovery/listing/killing, network, browser, listener, live system,
  install, credential, database installation, Git write, commit, stage, push, or
  PR action was performed.

## Concerns and qualification boundary

- Root must run/assess the full connected and producer-regression gates and merge
  the independently owned SQL witness module. This report does not claim those
  gates or full Phase 1 completion.
- The historical unchanged search cancellation timeout remains separately held;
  these tests do not invent an explanation or lift that hold.
- Production still has no global audit API. The global cache/scope witnesses use
  the explicitly permitted synthetic global audit boundary and claim only worker
  behavior, while job replay uses the real durable audit adapter.
