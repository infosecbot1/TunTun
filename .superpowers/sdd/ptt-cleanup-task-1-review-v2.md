# PTT cleanup task 1 independent review v2

Date: 2026-09-20

Reviewed the cumulative v2 diff, current production source and integration tests,
the original task brief, and the appended independent-review repair evidence.
This review supersedes the two open findings in `ptt-cleanup-task-1-review.md`.

## Spec Compliance

**Verdict: Pass.** The implementation meets the bounded cleanup ownership task.

- `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:487` retains the
  cleanup task. Lines 519-535 shield and join it while recording repeated caller
  cancellation, then retrieve its result.
- `production_ptt.py:547-601` performs provider finalization, bridge close, and
  safety-binding exit in order, carrying failures through every remaining stage.
  Provider-internal failure/cancellation remains a failure, not successful closure.
- `production_ptt.py:454-464` preserves the original operation primary, then
  caller cancellation recorded while draining, then cleanup failure. An error
  cannot produce a successful turn result.
- `production_ptt.py:488-517` closes the rejected coroutine and attempts fresh
  direct-task ownership. Ordinary creation exceptions are sanitized;
  non-`Exception` control-flow objects are retained. Fallback construction errors
  also retain control-flow semantics rather than always becoming application
  errors.
- Readiness, safety authority, Stop receipt, and outcome checks remain intact.
  Cleanup ownership stays in the adapter with no new provider or deadline policy.

## Task Quality

**Verdict: Pass; ready for the parent's final scoped verification and ledger
update.** No remaining concrete acceptance issue identified.

The implementation keeps the lifetime repair local and gives one owner the
complete ordered cleanup sequence. The integration harness exercises the real
managed wrapper, OpenAI transport/finalizer, turn runtime, and safety authority
with in-memory external boundaries. Repeated cancellation tests gate each stage
and check delayed release, terminalization, single provider close, and no live
cleanup tasks. The initial cancellation regression now reuses `_start_case` and
`_drain_case` at
`tests/integration/test_managed_reachy_ptt_cleanup.py:367-404`.

## Resolution of previous findings

### Important 1: Arbitrary secondary notes — resolved

`production_ptt.py:604-610` now adds only the fixed adapter-owned note
`additional Reachy turn cleanup failure`. It reads neither the cleanup error's
type name nor its `__notes__`.

`test_managed_reachy_ptt_cleanup.py:549-594` covers both provider-internal
`CancelledError` and an arbitrary `BaseException` carrying a synthetic note. It
checks original operation-primary identity, exact fixed notes, absence of the
synthetic detail from formatted traceback output, and completed later cleanup.

### Important 2: Task-creation control-flow semantics — resolved

`production_ptt.py:490-494` distinguishes ordinary exceptions from
non-`Exception` control flow, and lines 532-535 return the retained object after
cleanup drains. The final `_run_turn` branch at lines 461-464 propagates that
object when no higher-priority primary exists.

`test_managed_reachy_ptt_cleanup.py:682-724` checks exact identity for
`CancelledError`, `KeyboardInterrupt`, and `SystemExit`, completed single bridge
cleanup, and no live cleanup task. The ordinary `RuntimeError` rejection remains
covered by the managed integration case at lines 630-669.

## Critical

None.

## Important

None remaining.

## Minor

None raised.

## Verification and limits

Independently reran the original focused in-memory diagnostic against v2 using
the existing `.venv` with bytecode writes disabled. It exited 0: secondary notes
were fixed and sanitized; all three task-creation control-flow exceptions
retained exact identity after bridge cleanup; no cleanup task remained live.

Reviewed the implementer's recorded five-case RED/GREEN repair evidence,
16-passing-test integration run, 84-passing-test covering suite, Ruff/format, and
strict mypy results. Did not repeat those covered suites. The only reported
pytest warning is the existing LangChain pending-deprecation warning.

No production/test edits, installs, network, listeners, hardware, Keychain, real
database, secrets, provider calls, or git mutations were used. This v2 report is
the only file written during re-review. The review supports deterministic
offline cleanup behavior; it makes no physical Stop or hardware-readiness claim.
