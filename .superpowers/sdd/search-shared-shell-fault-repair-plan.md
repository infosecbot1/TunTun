# Shared shell fault containment implementation plan

> For agentic workers: use superpowers:executing-plans after ROOT source release. ROOT owns runtime and review checkpoints; no delegation or commits are authorized.

**Goal:** Move exactly eleven deliberately unresolved/faulted cases into exact-child containment without changing their native outcomes or original assertions.

**Architecture:** One new child probe reuses the genuine database, capture, owner, and existing case helpers. One parent parameterization proves normal exit of each exact child; all faulted custody remains retained until that exit.

**Tech stack:** Python, pytest, asyncio, SQLAlchemy, subprocess.

## Evidence, scope, and beforeimages

ROOT RED `36b425` / session `90384`: 113 passed, 10 failed, 11 teardown errors. The postcondition body passed but teardown failed. Raw evidence: `.superpowers/sdd/search-shared-module-inventory-terminal.json`; manifest: `.superpowers/sdd/search-shared-module-inventory-source.sha256`. Earlier `268eee` independently covers four UNKNOWN and two validation cases.

Only proposed Python changes:

| Existing path | SHA-256 beforeimage |
| --- | --- |
| `tests/integration/search/test_search_status_budget_shell.py` | `3d35ab1b03e1f159d7aee64dc024ca050ab1a0b1cdd24bfe153c499c9bdb6690` |
| `tests/integration/search/test_search_status_route_shell.py` | `63fb10c77824337a579a07a8fda23fd1861ef0dc4bf9d72167a5c6f79ebf6183` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `327d9777f8cb7be23c4fb4449dfc05f413ee2335dc4bd8902c66ffa9266035fb` |

Create `tests/fixtures/search_shared_shell_fault_probe.py` and `tests/integration/search/test_search_shared_shell_capture_faults.py`; both verified absent. Before release, ROOT should save the three exact files under `.superpowers/sdd/shared-shell-fault-before/` and reconfirm hashes.

Immutable guards: `tests/fixtures/search_subject_capture.py` SHA `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`; `tests/fixtures/search_status_owned.py` SHA `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`. No helper, production, previously qualified probe, or unrelated edits.

## Exact removal/migration inventory

```text
tests/integration/search/test_search_status_budget_shell.py::test_actual_unknown_and_incomplete_exit_are_fenced_until_original_close[False-unknown]
tests/integration/search/test_search_status_budget_shell.py::test_actual_unknown_and_incomplete_exit_are_fenced_until_original_close[True-unknown]
tests/integration/search/test_search_status_budget_shell.py::test_close_linearizes_at_actual_worker_claim_without_later_body_write[before_claim]
tests/integration/search/test_search_status_budget_shell.py::test_close_linearizes_at_actual_worker_claim_without_later_body_write[after_claim]
tests/integration/search/test_search_status_route_shell.py::test_route_unknown_commit_and_incomplete_exit_remain_fenced[unknown-False]
tests/integration/search/test_search_status_route_shell.py::test_route_close_linearizes_at_genuine_worker_claim[before_claim]
tests/integration/search/test_search_status_route_shell.py::test_route_unknown_commit_and_incomplete_exit_remain_fenced[unknown-True]
tests/integration/search/test_search_status_route_shell.py::test_route_close_linearizes_at_genuine_worker_claim[after_claim]
tests/integration/search/test_search_status_route_shell.py::test_route_assertion_failure_restores_faults_and_drains_original[postcondition]
tests/integration/search/test_search_status_validation_transitions.py::test_real_close_before_worker_claim_fences_transition[first_pass_entered]
tests/integration/search/test_search_status_validation_transitions.py::test_real_close_before_worker_claim_fences_transition[validation_entered]
```

Keep budget `[False-committed]`, `[True-committed]`, route `[committed-True]`, and route assertion `[worker_barrier]` IDs and bodies intact. Remove the three wholly migrated two-case close callers. Do not prune shared helpers or remaining branches opportunistically.

## Task 1: Shared containment and UNKNOWN four

- [ ] Add parent `test_shared_shell_fault_retains_database_until_exact_child_exits`, with eleven explicit scenario IDs corresponding one-to-one above. Copy the qualified start-UNKNOWN parent protocol: current interpreter `-B`, bytecode disabled, absolute PYTHONPATH, repository cwd, inherited process group, communicate timeout 40s, timeout kill/reap 5s and unconditional failure. Require exact JSON scenario/PID/PGID, returncode zero inside/outside context, persistent database file; forward stderr.
- [ ] Child uses genuine `_database_at`, `_database_roots`, unchanged factory identity and capture custody lookup. Global roots retain contexts, engine/pool/lease, owners, native originals/outcomes, tasks, futures and exact errors through ordinary interpreter exit. Keep owner, route-local, setup and observation inventories distinct; validation retains its existing intentional owner-list extension.
- [ ] Implement `_budget_unknown` / `_route_unknown` by moving full original branches, including actual COMMIT-then-primary seams, close-fault scopes, exact primary identity/args, sanitized budget notes, close-call counts, worker/original counts, prior cursor, real acknowledgment/retry/resume rejections, lock/native outcome, restored same-task reclose, and budget foreign-task rejection/drain. Preserve original finally blocks. UNKNOWN persists after physical exit completes.
- [ ] Retain the genuine status attempt/original/permit and settlement. Actual non-active acknowledgment settles that future to `None` despite unresolved logical ownership; do not assert it pending. Freeze full post-fault SQL after unlocking, cursor, inventories and actual settlement across finalization.
- [ ] Scope expected capture exit precisely: exact `RuntimeError("search_capture_fixture_status_original_pending")`, before body release, with no finish task. Capture/database errors contain that same object; tasks remain empty. Real database finalizer raises that first identical error. Recheck retained roots, unchanged registration state, no shutdown, native outcomes and full snapshot. Never fabricate finish or request cleanup here.

## Task 2: Failed cleanup six

- [ ] Implement `_budget_claim_close`, `_route_claim_close`, `_validation_claim_close`. Preserve genuine claim timing (before/after saved claim), permit identities, claim counts, rolled-back/committed outcomes, original counts, zero-write probes, full SQL/cursor equality or full bound-source/index/current-row checks, and every later fenced reserve/persist/retry/resume call. Route must inspect already-delivered acknowledgment before any finalizer acknowledgment.
- [ ] Validation copies `_target`/`_attempt` usage unchanged: actual first-pass/validation setup, settled provider accounting, signed sources, mutation permit, before-claim request, PermissionError, empty SQL and complete baseline snapshot/cursor equality. No direct-row replacement.
- [ ] Retain actual cleanup/owner/settlement at request time. Preserve original finally drains verbatim: same-task close, genuine acknowledgment, lease/status suspension, producer signal, bounded wait and exact completed task/result. These helpers await `cleanup.owner` directly: cleanup settlement stays pending; do not call `handoff.failed` to settle it or manufacture primary notes.
- [ ] Assert actual cleanup result.error identity, exact type/args. Source predicts `AssertionError("these fixtures never claim resource cleanup")`; baseline did not expose args, so ROOT runtime must confirm, not broaden expectations. Require sticky cleanup failure phase/tracker fault and nonretired status. Retain cleanup even if its record slot naturally clears.
- [ ] Passively register the real owner task and error only. Budget/route drain precedes capture exit: database errors `[cleanup_error, finish_error]`. Validation's unchanged `_lifetime` drains and finishes internally: register observed cleanup error afterward, yielding `[finish_error, cleanup_error]`. In both, tasks are `[cleanup_owner, finish_task]`; exact real finish task raises `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")`. Repeated task observation returns the identical exception. Actual database finalizer raises the first retained error. Recheck all roots, native inventories, SQL/cursor and sticky failures after refusal.

## Task 3: Postcondition primary preservation

- [ ] Implement `_route_postcondition` using unchanged `_case` with the actual primary traversing its async-context exit. Preserve scoped failed Connection.close, expected secondary exception, intentional exact AssertionError, captured original, same-task aclose observer, finalizer-call list, final exit-complete, cleared `_sync`, and unlocked factory assertions.
- [ ] Native COMMIT becomes physically closed in `_case`, but its logical attempt remains unacknowledged. Do NOT add acknowledgment, retry, reset or retirement. Read-only retain attempt/permit/original/settlement/acknowledgment fields and committed outcome.
- [ ] Preserve exact primary identity/args and actual cleanup note. Capture records pending-status RuntimeError without replacing the primary; database errors contain only that cleanup error, no tasks/finish/body release. Observe authentic database finalizer raising that same cleanup error. Preserve complete post-fault snapshot/cursor and custody after refusal. This cannot reuse UNKNOWN assertions that call acknowledgment.

## Task 4: ROOT-only verification and handoff

- [ ] Review all migrated assertions against beforeimages, including nested finally blocks; no broad/type-only catches or regex dependence on exception notes. Any unexpected native error/settlement/order stops qualification for diagnosis, not weakened assertions.
- [ ] Existing RED is authoritative. ROOT GREEN command: `python -B -m pytest -q tests/integration/search/test_search_shared_shell_capture_faults.py` (11 cases), then `python -B -m pytest -q tests/integration/search/test_search_status_budget_shell.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_status_validation_transitions.py tests/integration/search/test_search_shared_shell_capture_faults.py` (all original coverage including four normal siblings). Use ROOT's qualified interpreter/environment. ROOT runs scoped lint/format and broader frozen gates afterward.
- [ ] Freeze source hashes and report only evidence actually obtained. This plan changes no Python and claims no new GREEN result.
