# Borrowed capture — source handoff

## Stage 2: append-only helper implementation frozen

ROOT observed genuine test-body RED `17f7f7`, session `54629`, exit 1: **1 failed in 0.66s**, missing `prepare_borrowed_search_subject_capture`, not a collection error. ROOT then explicitly released helper implementation. This is ROOT-reported evidence, not an agent-run test.

Current frozen manifest:

```text
f08e7b45c3024a6821994f5c1b348713f6886faa7f5424f929019388d10bb77a  tests/fixtures/search_subject_capture.py
2c8d05fdad128bd9452d41aa4bd9f0a27335a75404f3c3b15f7e48b0d9f05f42  tests/integration/search/test_search_borrowed_subject_capture_fixture.py
02b5099e246e96959187b5bb2e6428b40b202002ca98a95bc1051484cecb68b3  tests/fixtures/search_borrowed_capture_fault_probe.py
0a674adece4c244a4acfece93d2977b15ee2c6ed5a62fb5c3206e48653b779e8  tests/integration/search/test_search_borrowed_capture_fixture_faults.py
```

Only helper append-only code and this report were edited by this agent in Stage 2. The helper is 1,344 lines: **431 appended lines**, with one unified-diff append hunk. A read-only hash of the first **39,098 bytes** equals saved beforeimage `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`; all accepted existing bytes remain unchanged. ROOT mechanically formatted the three frozen qualification files and reports no-cache Ruff/format PASS `33e6fe`; current test hashes above match ROOT's supplied manifest. The agent did not edit those tests after Stage 1 freeze.

Implementation summary: separate borrowed owner and custody list; correlation checks before native affinity/release validators; strict sole setup insertion before entry; borrowed-only profile seed/projection routines with unchanged source/provider/factory identities; scoped observation of actual manager/barrier/reconciliation/auxiliary tasks and health errors; separate intentionally cancelled bodies; explicit producer-only release; observational close with required native task results, actual terminal originals, no faults/errors and record-free roots. Any record/slot refuses. Missing manager evidence after native inline fallback refuses. No helper session admission, finish/cancel, authority reopen, tracker retirement, reset, terminal receipt or substitute task is introduced.

Implementation self-review notes for ROOT qualification:

- New imports sit in the appended section with E402 exemptions solely to preserve the accepted byte prefix. ROOT should preserve that prefix while formatting this addition.
- The observation scope explicitly rejects a non-default loop task factory rather than allowing eager execution before its native return witnesses or swapping a task factory.
- Native manager-kind metadata (`manager_kinds`) records actual cancel/finish returns: cancel must return None, finish True, and barrier None. Caller errors remain exact objects. Duplicate original/task custody raises instead of deduplicating.
- Native construction errors stay in capture/database custody even when native fallback completes. The helper never clears sticky errors on late completion or repeated close.
- The frozen tests' native outcomes, callback timing and error ordering still require ROOT execution. No test-contract correction was made and no GREEN is claimed. The five callers/Gate B remain out of scope.

The four Python paths are now frozen pending ROOT verification/review. No runtime/import/collection/lint/format was run by this agent; helper verification remains ROOT-owned.

## Stage 1 historical tests-only handoff

Stage: frozen qualification source awaiting ROOT's genuine missing-API RED. No helper implementation is released or present. Read against `search-borrowed-session-capture-task1-brief.md` and approved plan `e8a47028f77635bbd13af4192b8b080729af2c878c769f3870486e7789aaadfc`.

## Frozen files

```text
4edc6798d1d256961c4f95d77106deb67a0578c6024edda7ff89b27e15830ba4  tests/integration/search/test_search_borrowed_subject_capture_fixture.py
ab32f745a4595cf6613e50c6791159caa9f4ca861a2e4a8e9f7d5a45d347d3d1  tests/fixtures/search_borrowed_capture_fault_probe.py
7cbc2b39566bf5b50532323836582bae6d5ca77bf4416905c44bf14d9c080675  tests/integration/search/test_search_borrowed_capture_fixture_faults.py
```

The existing helper was checked before and after writing: `tests/fixtures/search_subject_capture.py` remains exactly `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`. All three new paths were absent at the initial read-only check. No other Python, caller, production, shared owner/database, or previous qualification path was edited.

## Expected RED and finite selectors

First ROOT target:

```text
tests/integration/search/test_search_borrowed_subject_capture_fixture.py::test_borrowed_capture_keeps_exact_native_roots[one_turn]
```

Expected genuine assertion failure: `missing borrowed capture API: prepare_borrowed_search_subject_capture`. `_require_api()` runs in the test body before opening a native session; there is no collection-time import of a nonexistent symbol, no skip/xfail, and no helper substitute. ROOT must inspect the actual terminal result before releasing implementation.

Full proposed source inventory (not collected or run):

- Positive family `test_borrowed_capture_keeps_exact_native_roots`: two cases, `one_turn` and `context_session`. Real SQL capture and encrypted-profile read; passive complete pre-entry allocation audit (three native setup originals, exactly one insertion each); borrowed roots and source/provider/factory identity; copied-context denial; explicitly cancelled body task separated from database cleanup tasks; caller-owned genuine native cancellation and separate context-session end; native task capture before registry removal; helper lifecycle calls forbidden during prepare/release/close.
- `test_borrowed_capture_rejects_uncorrelated_roots_before_mutation`: eight cases, `sessions`, `coordinator`, `tracker`, `privacy`, `admission`, `process_binding`, `none_authority`, `unbound_tracker`. Supplied and actual roots, including tracker loop/thread and turn-state drain, are snapshotted with full SQL before/after.
- `test_borrowed_capture_rejects_closed_authority_without_reopening`: actual closed authority, exact native permission error, unchanged observation/source/SQL, caller-owned cleanup.
- Parent `test_borrowed_fault_retains_database_until_exact_child_exits`: exactly six scenarios `source_read_release_error`, `prepare_caller_cancel`, `operation_original_pending`, `native_cancel_failure`, `native_cancel_pending`, `duplicate_setup_original`.
- Separate parent `test_borrowed_native_manager_constructor_fallback`: `returned_task`, `inline_after_two_failures`. One-shot faults match the actual manager coroutine code/frame, not task names; unchanged native direct-Task/inline branches, real health callback, preserved constructor errors and required missing-manager-task refusal.

Predicted inventory is 11 normal-process cases plus eight exact children; this is source counting, not a pytest collection/pass claim. Each child drives the actual `_database_at` finalizer outside the API-error handler and requires its exact first retained error; native originals/outcomes, errors/tasks and database/factory/lease remain held through matching PID/PGID/JSON/zero-status exit and reap. Timeout is failure.

## Explicit test-side API shape for implementation review

Beyond the brief's function/method names, the qualification reads a separate `_BORROWED_CAPTURE_CUSTODY` list and these borrowed-owner fields: `database`, `clock`, `bridge`, `sessions`, `coordinator`, `tracker`, `source_privacy`, `admission`, `turn_binding`, `originals`, `setup_originals`, `source`, `provider`, `adult`, `context`, `subject`, `record`, `setup_complete`, `setup_error`, `cleanup_errors`, `body_released`, `closed`, `cleanup_tasks` (dict of role lists: outer/manager/barrier/reconciliation), `auxiliary_tasks`, and `body_tasks`. These are new test-helper contract choices, not changes to accepted owners.

Exact new refusal expectations: preflight `AssertionError("search_borrowed_capture_roots_mismatch")`; pending native task `RuntimeError("search_borrowed_capture_cleanup_pending")`; sticky reclose `RuntimeError("search_borrowed_capture_cleanup_held")`; inline missing manager task `RuntimeError("search_borrowed_capture_manager_task_unproven")`. Existing pending-original argument remains `search_capture_fixture_original_pending`. Closed authority and copied context preserve native `privacy_authority_closed` and `search_status_write_rejected` arguments. Duplicate injection's passive pre-entry witness raises and retains its exact assertion object with argument `search_borrowed_capture_setup_original_multiplicity`; its actual original remains twice in custody and never enters.

## Self-review / boundaries requiring ROOT evidence

- Every source-predicted native result remains asserted, including unsafe-reachy manager/barrier failure identity and direct-Task versus inline outcomes. None has been executed. A different native result is a source-contract issue to investigate, not authorization to broaden catches or invent success.
- Constructor errors are witnessed at the actual health recorder before its argument is discarded. The future helper must retain those exact errors while allowing native fallback behavior; it may not convert completed fallback into clean fixture custody.
- The positive task witness deliberately requires separate genuine outer, manager, barrier and reconciliation task evidence. The captured native callback lists are observations, not alternate task owners or replacement cancellation implementations.
- Deliberate sticky faults occur only in child probes. No normal positive injects duplicate custody or asserts a deliberate teardown failure. Scope is record-free; implementation must still refuse non-None record/occupied slot as specified in the brief. This source stage does not activate or weaken any of the five native callers and supplies no Gate B completion proof.
- Formatting/lint may require mechanical adjustment by ROOT; neither was run here. No claim of passing compilation, collection, RED, GREEN or final verification is made.

Runtime/import/collection/lint/format remain ROOT-owned and have **not been run by this agent**. All three qualification paths are frozen after this handoff; helper append-only implementation awaits explicit post-RED release.
