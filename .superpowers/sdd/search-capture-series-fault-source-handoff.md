# SearchCaptureSeries seven-fault source handoff

Implemented only the two new Python files authorized by ROOT, after verifying both absent and reading the complete `.superpowers/sdd/search-capture-series-fault-plan.md`, the current series implementation, normal qualification test, existing standalone fault probe/parent, and relevant source preparation/session manager behavior. No helper, production, existing tests, previous route/start files, or plan file was edited. No source/spec conflict was identified by source review.

No Python execution/imports, tests, lint, formatting, Git, network, installed-state, robot, VPN, or subagent actions were run. ROOT owns all runtime and static verification. This handoff makes no qualification-pass claim.

## Frozen source

| New file | Lines | SHA-256 |
| --- | --- | --- |
| `tests/fixtures/search_capture_series_fault_probe.py` | 477 | `03f1bec11731a5e7f18c38693cf8c590f9aacb56eebb60a50ea8f3f7eda564e9` |
| `tests/integration/search/test_search_capture_series_fixture_faults.py` | 64 | `124110db7f6f1389b285cbebaa47d39233475da864adabc03e2d59cac8a78ae3` |

Unchanged helper guard: `tests/fixtures/search_subject_capture.py` SHA-256 `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`.

## Seven scenarios and actual evidence required

- `operation_original_pending`: append an actual unchanged-factory original to operation custody before entry; run real harmless household UPDATE; actual finish refuses while lock held. No concurrent SQL reader. Real rollback/exit/release precedes exactly one finish retry; original error persists.
- `setup_original_pending`: the same real native transaction is retained only in the selected turn's setup list; operation list remains unchanged, with separate identity/count/outcome witnesses through finalization.
- `open_setup_error`: only insertion of selected series turn's exact adult is faulted, after saved real insert executes and before commit. Actual rollback and full pre-open snapshot equality are required; no session/context admission is manufactured. Actual series close adds the exact setup-unproven error after the original sentinel.
- `prepare_setup_error`: only this series profile reader is faulted after genuine SQL-backed projection returns. Actual production releases subject preparation; turn context/subject remain unset, actual session admission remains active, and original native setup outcomes complete. Actual close records setup-unproven without body release or manager finish.
- `task_construction`: only the actual `_finish_series_turn` coroutine with exact series and turn frame locals is rejected; every other task creation delegates. The real coroutine must be closed, body released, and no finish task falsely registered. Restored seam permits one genuine finish task while retaining the sentinel.
- `wait_timeout`: actual child caller opens/prepares/holds the real context lease and calls unmodified finish. Passive manager-wait observation proves its distinct actual task is registered and blocked; actual 10-second timeout is required (9.5-second lower-bound observation tolerates scheduling precision). Both native tasks remain pending and uncancelled until exact lease release; retry reuses the same series task and observed manager task.
- `wait_cancel`: same actual caller/lease/native tasks, but cancellation is delivered only after manager wait is observed. The exact `CancelledError` saved in the caller is re-raised and matched by identity to turn/database errors; caller is terminal and cancelled. Neither actual finish task is cancelled. After lease release, retry observes real completion without clearing sticky custody.

For five recoverable completion scenarios, native manager result must be `True`, series task result `None`, both tasks done and uncancelled, zero manager inflight operations, exactly one recorded stop, and turn finished. Series close nevertheless rejects cleanup-held, leaves the original error list unchanged, and never removes series custody. Setup-failure variants retain `[setup_error, setup_unproven_error]` and have no finish tasks.

All seven verify reopening is denied before a factory allocation or session-open call. All actual allocated originals are passively observed from the unchanged factory and retained before return/entry, including production source read originals and SQL snapshots, without merging operation/setup inventories. Setup/operation object lists and native outcomes remain separately checked. Provider/source/session/tracker/process binding/context/subject roots remain exact. SQL snapshots are compared only after real transaction release.

The real database context finalizer is explicitly invoked outside an active exception handler and must raise the first retained actual error by identity, including the saved caller cancellation object. Database tasks/error ordering, held process lease, same engine/pool/factory/epoch, unchanged registration, zero shutdowns, unfinished series custody, and retained database file survive refused finalization. No state reset, error-list clearing, fake success, fabricated receipt, or replacement owner/factory is used.

Parent `test_series_fault_retains_database_until_exact_child_exits` has exactly seven parameters, uses only scratch path/scenario, and requires normal child return code zero, exact scenario/PID/parent-PGID JSON, reap, and retained scratch database. It preserves stderr. The 40-second timeout and kill/reap fallback always fail. Module roots survive normal interpreter termination; no `os._exit`.

Optional primary-preservation variants, weak-GC smoke, and full weak finish-permit/receipt proof are excluded as instructed. Source files are frozen at this handoff; no further edits without explicit ROOT instruction.
