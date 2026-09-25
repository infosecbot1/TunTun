# Spec Compliance

✅ Spec compliant for the Task 3 component. Both Important findings from v1 are
resolved, and the added original-Future and post-body-child controls address the
previous Task 3-local verification gaps. No new blocking findings.

⚠️ Connected obligations remain outside this component review: real production
factory and SqlGuestVoiceSessions forwarding, immediate begin_execution in both
callers, supervisor pre-bind interrupt handling, seal-driven COMPLETED
normalization, and finalizer require_closed/no transport retry. Task 4/5 and the
frozen connected acceptance gate must prove these. This approval does not assert
full Phase 1, search/router, global privacy, installed/home or production acceptance.

# Strengths and resolved findings

- `apps/core/src/tuntun_core/services/poc/ptt_execution.py:170` captures every
  BaseException within the retained close-owner coroutine and returns the original
  error as a benign task result. `close_execution` uses that result to set the
  report's error/complete fields. SystemExit and KeyboardInterrupt can no longer
  reach asyncio Task's special runner-escape handling through this close owner.
  Failed close still faults before lexical exit. **V1 scalar-close finding closed.**
- `apps/core/src/tuntun_core/services/poc/ptt_execution.py:197` preserves the
  original creation error, attempts same-body fallback once, and records first
  fallback cancellation without calling add_note or another diagnostic exception
  hook. **V1 note-hook finding closed.**
- `tests/integration/test_ptt_execution_lifetime.py:28` covers both scalar errors,
  coroutine/original-Future close, and default/eager factories in a real runner.
  It asserts exact original error identity, no spurious owner cancellation,
  remaining actual session cleanup, sticky coverage failure and no reconciliation.
- `tests/integration/test_ptt_execution_lifetime.py:85` exercises actual configured
  loop-factory failure with both RuntimeError and CancelledError subclasses whose
  diagnostic hooks raise. It verifies no hook call, exact first error/cancellation,
  one fallback in the body, one factory attempt and closed creation coroutine.
- `tests/integration/test_ptt_execution_lifetime.py:417` inspects the real retained
  record to prove the original pending Future's identity, then completes it with
  success, RuntimeError or CancelledError under both scheduling modes. Close is
  called once and success/failure session/budget outcomes remain distinct.
- `tests/integration/test_ptt_execution_lifetime.py:490` keeps a genuine gated child
  pending after phase body closure and original owner exit, then observes the real
  TurnDrain wait. Session finish and budget reconciliation remain pending until
  that child terminates; the observer delegates to the actual drain implementation.
- Manager/coordinator are unchanged from v1. Their exact registration identity,
  affinity-before-mutation, Reachy-first request ordering, failed-coverage barrier
  and synchronous disposal/body-close assessment remain valid.

# Remaining findings

No Critical or Important findings.

Minor inherited validation noise remains as reported: the LangChain pending
deprecation warning and unused macOS mypy override note. These are not introduced
by the revision. The reported warning-as-error component run checks coroutine and
unraisable warnings without hiding the inherited warning.

# Assessment

**Spec verdict:** Approved for Task 3.

**Task quality:** Approved. The minimal production changes close the two concrete
error-boundary defects, and the new tests exercise actual ownership, runner and
session behavior rather than only mocked return values.

# Scope, evidence and hashes

Read the appended Task 3 report, v1 review, complete frozen v2 incremental packet
and v2 hash manifest. Base/HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`, with the immutable dirty-baseline
comparison. No source files were reread outside the packet for this revision.
Source line anchors were calculated from its full-addition hunks.

The report records 10 focused RED failures followed by 10 GREEN passes, 175
covering passes, 35 component passes with RuntimeWarning/unraisable warnings
treated as errors, and successful Ruff/format/strict typing. These runs were not
repeated: reading the fixes and added tests raised no unanswered concrete risk
requiring another diagnostic. No Git commands, source edits, installs, network,
live systems, hardware or credentials were used.

Read-only `shasum -a 256` confirms all four live files match the frozen v2 manifest:

| Path | SHA-256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/poc/ptt_execution.py` | `900ccfd560277cabd11b13f34d4218040b7d15a9fc8fd7b1aeae604023e1fa06` |
| `apps/core/src/tuntun_core/services/sessions/manager.py` | `5c5ed04d2e6334e4db4b3fe78b65d18c7d4f4b48334ca73c17f43734bf6d83a7` |
| `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py` | `5f9d658e796d78d77d858b4072afb91cccaedbbc4548f703a6221e8e030bfb6b` |
| `tests/integration/test_ptt_execution_lifetime.py` | `e5e5b0ac38d8e47db90d7f04cb985b01bd3ef75901787d9297dd146262ad0846` |
