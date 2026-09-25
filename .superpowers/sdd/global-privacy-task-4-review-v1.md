# Spec compliance: Issues found

- The reviewed worker implementation satisfies the scoped Task 4 behavior, but the new tests miss the explicit requirement to join every gate owner in `finally` (I1). Task quality: **Needs fixes** (I1, I2).
- Reviewed the brief first, the implementer report, and all 2,808 lines of `global-privacy-task-4-v1.diff`. The supplied packet is the review baseline; no Git commands or source mutations were used. Base/HEAD identity is a packet claim, not independently reverified.

## Strengths

- Original-caller preflight precedes the completed-claim shortcut and global attempt work; constructor/global authority identity checks are explicit (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:188`, `:772`, `:871`).
- Job observation acquisition catches ordinary exceptions only, occurs after pending-component acquisition, and issues one scope and actual loop deadline (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:522`, `:536`, `:538`). The four required effect calls pass that attempt's scope (`:572`, `:578`, `:939`, `:944`). Components and audit retain scope-free calls in these same functions.
- Absolute-deadline collection retains factory-by-factory scheduling and ownership/cancellation behavior (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:436`). The marker loop validates scope in each transport/budget marker's own error boundary, so independent markers continue (`:646`).
- Exact observation validation, four-part attempt keys, stale-attempt orphan adoption, and fresh per-call scope issuance are visible in the global entry (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:91`, `:879`, `:890`, `:913`). Registered attempt identity, receipt/scope identity, current scope, cache removal, counters and return are checked/updated without an intervening await (`:999`). No transport/budget success cache was introduced.
- Behavioral tests assert real worker outcomes for stale native state, duplicate credit, independent audit/components, actual loop deadlines, retained old scopes, and historical marker semantics (`tests/unit/privacy/test_post_response_worker_supervisor.py:1201`, `:1234`, `:1294`, `:1383`, `:1538`, `:1605`). Required effect keywords have no permissive `scope=None` default; audit helpers do not manufacture fake scopes (`:559`, `:660`; `tests/e2e/test_privacy_interrupt.py:499`; `tests/integration/privacy/test_post_response_audit_replay.py:76`; `tests/integration/faults/state_boundary_support.py:755`, `:777`).

## Critical findings

None identified within Task 4.

## Important findings

### I1 — New gate-owning tests do not guarantee cleanup or join retained tasks

`tests/unit/privacy/test_post_response_worker_supervisor.py:1221` and `:1252`: both new global behavioral tests create reconciliation tasks, then await the start gate and perform operations/assertions without a `try/finally`. A gate timeout or native-transition failure skips release and joining of the reconciliation tasks; their noncancelable Reachy children can remain parked. This is precisely the failure path where cleanup must be reliable and directly misses the brief's “Join all gate owners in finally” requirement.

The retained-child test's `finally` at `tests/unit/privacy/test_post_response_worker_supervisor.py:1600` sets the event and yields once, but never awaits the saved child or other outstanding worker tasks. A scheduler yield is not a task join.

Wrap each new task-owning test from immediately after task creation in `try/finally`; release gates unconditionally and explicitly gather the exact reconciliation/retained child handles and any remaining owned descendants. Preserve the assertions and do not depend on pytest teardown to drain tasks. Initialize handles so cleanup also works when an earlier wait/assertion fails.

### I2 — Three new fixtures copy the same boundary validation implementation

`tests/e2e/test_privacy_interrupt.py:550`, `tests/integration/privacy/test_post_response_audit_replay.py:94`, and `tests/integration/faults/state_boundary_support.py:715` introduce the same scope dataclass and effectively verbatim boundary logic, including identical `issue_scope` and `require_current` checks (`:566`/`:575`, `:110`/`:119`, `:730`/`:739`, respectively). This is newly added duplication of a substantive validation block, classified Important by the supplied reviewer rubric. A later contract correction can silently update only some fixture families.

Use one shared, explicitly worker-only test boundary implementation for these matching fixtures. The unit fixture's producer/health/issued-scope controls can remain a specialized extension. Coordinate a support-path ownership expansion with root if needed; keep these doubles ineligible as concrete production boundaries.

## Minor findings

- M1: The reported verification is not pristine: both pytest commands emitted the inherited LangGraph/LangChain pending-deprecation warning, and mypy reported unused platform configuration sections (`.superpowers/sdd/global-privacy-task-4-report.md:149`). These are reported baseline noise, not demonstrated Task 4 regressions; root should track their existing disposition. No dependency/configuration change is requested within this task.

## Cannot verify from this diff

- Production construction and concrete database-boundary rejection of worker doubles remain Task 5/6 gates, as explicitly scoped by root (`.superpowers/sdd/global-privacy-task-4-report.md:185`). The fixture boundary checks demonstrate worker plumbing, not production quiescence/database coverage.
- Reported RED chronology, subsequent GREEN counts, and absence of retained implementer test tasks are evidence claims, not replayed results (`.superpowers/sdd/global-privacy-task-4-report.md:55`, `:127`, `:194`). I1 means successful runs do not establish cleanup on assertion/timeout failure.
- The older-job test explicitly changes the current generation, but does not explicitly select a new process epoch (`tests/unit/privacy/test_post_response_worker_supervisor.py:1383`). This packet therefore does not independently establish the requested old-job/new-process-epoch case; root should retain that assertion in connected acceptance.
- The historical search cancellation timing hold is unchanged and unresolved by this task (`.superpowers/sdd/global-privacy-task-4-report.md:192`). No overall connected/global acceptance is implied.

## Focused checks and handle status

- Named outside-diff risk: real boundary issuance might reject an unavailable observation or unhealthy tracker before independent factories can start. Inspected only `PrivacyReconciliationBoundary`'s constructor/preflight/issuance/current-check contract (`apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:99`, `:224`, `:271`) and the directly invoked tracker affinity helper (`apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:368`). Job issuance permits `None`; affinity does not test health. This supports the worker independence path without claiming connected coverage.
- No changed source files were reread; packet context was sufficient. No suites or diagnostics were run, because the findings are established directly by source. Every read-only command completed; no live tool/session handles were created or remain. No OS process discovery, network, installed database, or external service access occurred.
- Sole write: this frozen review report, using `apply_patch`.
