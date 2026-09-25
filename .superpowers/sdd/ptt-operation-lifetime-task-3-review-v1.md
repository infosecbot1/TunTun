# Spec Compliance

❌ Issues found. Task 3 implements the ownership, registration and ordering
requirements, but two terminal-close error paths violate the required report
boundary and original-error preservation (findings below).

⚠️ Cannot verify from this task diff: actual production factory/wrapper/caller
wiring, immediate begin_execution in both callers, supervisor pre-bind interrupt
behavior, COMPLETED normalization after a seal, finalizer require_closed and no
transport retry. These require the connected Task 4/5 gate. Phase child retention
after lexical exit and original Future-returning close behavior also need the
connected gate; the Task 3 integration packet does not exercise those directly.

# Strengths

- `services/poc/ptt_execution.py:63` enters the exact operation before synchronous
  registration; constructor failure faults and closes that lease. Owner/state
  checks guard preparation/execution mutation, while finalizer require_closed
  needs the correct loop and a cached report rather than the original Task.
- `services/sessions/turn_coordinator.py:528` validates exact active binding and
  registry affinity before slot mutation. Registration disposal is identity based
  and idempotent, and seal stores state without executing the callback.
- `services/sessions/turn_coordinator.py:682` delivers only after the existing
  Reachy attempt-start witness and before tracked cancellations. The surrounding
  barrier preserves later safety/join work and blocks reconciliation on coverage
  failure.
- `services/poc/ptt_execution.py:221` disposes registration and finishes the body
  without an await gap; cached reports prevent repeated transport-close attempts.
- `tests/integration/test_ptt_execution_lifetime.py:10` uses the real manager,
  coordinator and registry with offline dependencies. Tests include delivery
  ordering, exact first cancellation, wrong-task use, stale registration, pending
  transport close and the lack of automatic recovery after drain timeout.

# Issues

## Important — capture scalar close failures inside the task owner

`apps/core/src/tuntun_core/services/poc/ptt_execution.py:183`

The created Task runs `_close_transport()` directly. A transport coroutine that
raises `SystemExit` or `KeyboardInterrupt` reaches asyncio Task's special handling
and is reraised out of the event loop before the parent can contain it using
`Future.result()` at line 214. The catch at line 216 therefore does not establish
the promised terminal-outcome report boundary. This can start runner shutdown and
cancel unrelated cleanup before the caller completes its remaining finalization.

Focused offline diagnostic, with the real `_composition()` and
`PttExecutionPhase`, installed a close coroutine raising
`SystemExit("synthetic-scalar-close")`. `asyncio.run(probe())` escaped with
`SystemExit`; the phase report was produced only while runner shutdown cancelled
the parent. Observed output:

```text
escaped_runner=SystemExit
reports=1
report_error=SystemExit
```

Capture BaseException inside the retained task into a benign result, then build
the report from that result without letting the task itself terminate with the
scalar exception. Preserve its exact error object and keep failed-close coverage
sticky. Add controls for both SystemExit and KeyboardInterrupt that prove remaining
caller cleanup executes before any outward propagation.

## Important — a diagnostic note must not replace the factory failure

`apps/core/src/tuntun_core/services/poc/ptt_execution.py:199`

After task creation and same-body fallback both fail, `error.add_note(...)`
invokes an overridable method on the factory's exception. If that method raises,
`close_execution()` raises the note-hook error instead of returning its report,
replacing the original factory error despite the required error/report semantics.
The finally block still caches the original error, so callers see inconsistent
results between the first close and require_closed/retry.

A focused actual-loop factory diagnostic raised a RuntimeError subclass whose
`add_note` raises, then made the installed fallback close raise a separate error.
Observed output:

```text
escaped_close=synthetic-note-hook
replaced_original=True
cached_original=True
```

Remove the nonessential note or make note addition strictly best-effort without
allowing any exception hook to escape or replace the original error/cancellation.
Keep the fallback's failed-close coverage fault.

## Minor — inherited validation noise

`.superpowers/sdd/ptt-operation-lifetime-task-3-report.md` reports one inherited
LangChainPendingDeprecationWarning and the unused macOS mypy override note.
These are nonblocking existing environment/configuration issues, not regressions
introduced by this task; the reported output is not completely pristine.

# Assessment

**Spec verdict:** Needs fixes.

**Task quality:** Needs fixes. The ownership and session-boundary design is clear,
with useful real-composition tests, but close error containment needs correction
before this component can support the connected acceptance claim.

# Review scope and checks

- Reviewed the incremental packet once against the immutable 405-path baseline;
  Base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. No Git commands used.
- Named focused outside check: the diff cuts `_run_cancellation_barrier` into
  separate hunks. Read its surrounding body to determine whether cleanup request
  failure preserves safety/join and prevents budget reconciliation; confirmed.
- Named focused fixture check: inspected the existing `_composition` constructor
  to confirm the two diagnostics use only private offline scheduling fakes.
- Used a narrow numbered phase excerpt to anchor the findings' exact line numbers;
  no broader source crawl and no reported test suites rerun.
- Ran only the two focused diagnostics above. No source fixes, installs, live
  systems, network, hardware or credential access.

All four reviewed live files matched the supplied SHA-256 manifest:

| Path | SHA-256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/poc/ptt_execution.py` | `ede6d2f4e0a12b3360929fd4f7c5d7757c05c3b52ca97618fd37075913b16a3e` |
| `apps/core/src/tuntun_core/services/sessions/manager.py` | `5c5ed04d2e6334e4db4b3fe78b65d18c7d4f4b48334ca73c17f43734bf6d83a7` |
| `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py` | `5f9d658e796d78d77d858b4072afb91cccaedbbc4548f703a6221e8e030bfb6b` |
| `tests/integration/test_ptt_execution_lifetime.py` | `2dca8c0301f7238242e72d89cbe5e6fa21d7026e086038c4df047425f14fdaef` |
