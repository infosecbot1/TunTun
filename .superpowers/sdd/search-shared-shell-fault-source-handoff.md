# Shared shell fault source handoff

Status: source implementation frozen for ROOT runtime and independent review. No Python execution, imports, tests, lint, formatter, Git operations, network, or installed-state access were performed by this worker. This is not a GREEN claim. ROOT's eleven-case RED remains the baseline.

## Frozen SHA-256 manifest

| Path | SHA-256 |
| --- | --- |
| `tests/fixtures/search_shared_shell_fault_probe.py` | `77ff88e786f8feec1c4a5955a6b94d7a55f800e0bd2af3f17cf86138cbea82c3` |
| `tests/integration/search/test_search_shared_shell_capture_faults.py` | `4273c17c059b171ab526642a3c81214f0604e445ca418f44559414e691b75e06` |
| `tests/integration/search/test_search_status_budget_shell.py` | `4903d83363daae443bb006885fbdf3751239dd08b9855a928d7d62e6684f6a29` |
| `tests/integration/search/test_search_status_route_shell.py` | `51adb870dade6e111adccff6b71dea8b484815a7f2bc52f8d7d7e4b660d42d3d` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `ecdcfc37226065b3f5443ccf2235a23528870008322a4640090dc3c2536a9e3d` |

Unchanged guards: capture helper `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`; owner helper `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`. No previous probe or production source was edited.

## Patch summary

New probe: 690 lines. New parent: 64 lines, eleven scenarios, exact normal child exit/PID/process-group checks, bounded timeout kill/reap as failure, and retained scratch database.

Existing caller changes are limited to removing the two budget/route/validation close tests, narrowing budget UNKNOWN parameters to committed, narrowing route UNKNOWN parameters to committed-incomplete, narrowing assertion stage to worker-barrier, and removing imports made unused by migration. Four normal sibling IDs and their bodies remain intact:

- Budget `[False-committed]` and `[True-committed]`.
- Route `[committed-True]` and assertion `[worker_barrier]`.

The UNKNOWN four preserve real COMMIT-delivery errors, restored same-original close, unresolved acknowledgment/retry/resume, cursor/count/SQL oracles, pending-exit checks, budget secondary-note sanitization and foreign-task rejection/drain, and route native/wrapper close count. They retain the genuine DONE status settlement and pending-status capture error without starting finish.

The six cleanup scenarios preserve original claim timing, full source/index/current checks, no-write/recheck oracles, validation's authentic accounting setup, and native finally drains. Passive registration retains actual cleanup task/error; its settlement remains pending. Budget/route database error order is cleanup then genuine finish; validation's unchanged lifetime finalizer yields genuine finish then observed cleanup. Exact native errors/arguments are asserted; database finalization must refuse with its identical first retained error.

Postcondition preserves the actual AssertionError crossing unchanged route-case teardown, exact native secondary failure, same-task finalizer observer and original close/lock assertions. Capture's pending-status error is retained without replacing the primary; no acknowledgment, retry, finish, or fault reset is added. Its settlement is observed read-only and must remain unchanged.

All groups retain exact native inventories and capture/database/engine/pool/factory/process-lease roots, and recheck full post-fault snapshots/cursors after actual database finalizer refusal. Factory identity and registration state cannot change. Global probe roots remain live until ordinary interpreter termination.

## ROOT verification

Run formatting/lint, then new parent eleven-case gate and the three original modules plus new parent as specified in the approved plan. Source predicts cleanup `AssertionError("these fixtures never claim resource cleanup")` and manager `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")`; runtime must confirm, never broaden expected exceptions.

Source reviewed against all affected beforeimage branches and nested finally blocks. Independent review and all runtime qualification remain pending. This worker will not edit frozen files again without explicit release.
