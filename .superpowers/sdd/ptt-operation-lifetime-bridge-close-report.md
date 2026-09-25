# Task 6 shared bridge cleanup report

2026-09-21. Source and unit test FROZEN for root's independent review at the
SHA256 values below. The amended covering run completed in worker-owned
`exec_command` session **49220**, exit 0: **220 passed, 1 warning in 26.10s**.
No further source/test edits without notifying root first.

## Scope and implementation

Only `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py` and
`tests/unit/poc/test_ssh_ptt.py` were edited for implementation/tests. This report
and the two covering XML files are worker evidence. Root owns the installed
regression and broader documents/gate. No Git writes, dependency installation,
provider/network/listener/SSH/Reachy/browser/credential/installed-DB access.

The bridge now publishes one gated cleanup state before owner startup. The
normal owner runs existing protocol cleanup and process close, catches
`BaseException` into a private result, and is joined through trusted base-Future
terminal observations. The same settled result is cached for later observers.
No public API, protocol, deadline, receipt qualification, or attachment API changed.

Each waiter keeps its first cancellation, continues joining despite repeated
cancellation, and restores that cancellation after settlement. Caller primary
errors remain separate. Internal non-cancellation failures map to content-free
`SshPttBridgeError`; internal cancellation remains a cached failure. Diagnostic
notes use best-effort `BaseException.add_note`, bypassing overridable hooks.

Rejected creation and cancellation before actual cleanup starts use one inline
fallback and a shared settlement Future. A setup error immediately exposes
`CLEANUP_INCOMPLETE` through the public outcome while preserving internal protocol
state for the required fallback ABORT/receipt/ACK attempt. The fallback finally
latches the underlying failed outcome and publishes failed settlement. It never
qualifies as healthy, including after a complete receipt or an interrupted close.
The fallback driver identity is held only during that inline attempt to reject
recursive self-joins; it is not used as the shared cleanup owner. There is no
task-factory retry or bypass. Only a genuinely unstarted local coroutine is
closed on creation rejection; an already-started gate is cancelled instead.

The sole revised pre-existing expectation is that the second close after a
process-close exception raises again. Its sticky outcome and one-close assertions
remain. Existing receipt/batch/decoder/late-ACK negatives were preserved.

## RED and focused GREEN evidence

All commands ran from the assigned worktree using the existing `.venv`.

Initial RED:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup
6 failed, 28 deselected, 2 warnings in 0.71s
```

EOF/explicit-close, repeated cancellation, and completion/cancellation tests failed
on the missing behavior. This first run also exposed a test-harness issue: its
factory was still installed while the test created the observer. The harness was
corrected before accepting the setup-failure RED; its coroutine warning belongs
only to this superseded attempt.

Accepted pre-implementation RED (session 71825, exit 1):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k 'shared_cleanup or close_failure_cannot_later_look_successful'
9 failed, 27 deselected, 1 warning in 1.05s
```

Observed failures: later close did not raise; explicit close returned before held
EOF cleanup; cancelled waiters finished early; process cleanup received caller
cancellation; no shared owner factory was invoked; both `SystemExit` and
`KeyboardInterrupt` escaped the actual safety authority's raw close Task. The
scalar probes safely caught those loop escapes in their synchronous test boundary;
the RED output includes the corresponding asyncio shutdown diagnostic.

Additional retained-lifetime/source-callback RED (session 45791, exit 1):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k 'shared_cleanup_retained_parent or shared_cleanup_replay_reaches'
2 failed, 36 deselected, 1 warning in 0.86s
```

The real DeadlineGuard-created retained parent finished while its cleanup was
live. A read-consumed cleanup failure was hidden from the actual supervisor's
`_register_source_close` completion-ticket callback, leaving drain incorrectly
healthy. These are actual tracker/guard/callback compositions, not replacement
retention or source-close logic.

Initial GREEN (session 72726, exit 0):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k 'shared_cleanup or close_failure_cannot_later_look_successful'
11 passed, 27 deselected, 1 warning in 1.05s
```

Further eager owner, hostile `__await__`, internal cancellation, interrupted
fallback, and hostile primary annotation coverage:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup
15 passed, 28 deselected, 1 warning in 1.98s
```

Self-review/root-review RED (session 46084, exit 1):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k 'rejected_eager_factory or rejects_owner_and_fallback_self_join'
2 failed, 1 passed, 43 deselected, 1 warning in 2.15s
```

The eager factory's live coroutine was closed prematurely; the inline fallback
driver joined itself. An earlier execution of this command had a test teardown
self-join and was stopped by SIGTERM against only the exact identified worker
pytest process (55265). The corrected RED teardown explicitly unwinds a failed
private settlement before cancelling the test caller. The accepted rerun above
ended normally and retained the two expected assertion failures.

Additional eager-gate cancellation RED (session 70329, exit 1):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k eager_owner_cancelled_at_start_gate
1 failed, 46 deselected, 1 warning in 0.89s
```

The cancelled gate previously raised `InvalidStateError` on startup publication.
After the bounded disposal/self-join/gate repairs:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup
19 passed, 28 deselected, 1 warning in 0.41s
```

Root-review fallback protocol RED (session 27291, exit 1):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k failed_setup_still_attempts_protocol
2 failed, 47 deselected, 1 warning in 1.43s
```

For rejected creation and eager prestart cancellation, expected writes were
`['abort', 'safety_ack']`; actual writes were `[]`. This demonstrated that latching
the internal final outcome before fallback wrongly skipped the protocol attempt.
The public/internal state distinction described above repairs it without allowing
healthy setup-failure qualification.

Final focused GREEN (session 8861, exit 0):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup
21 passed, 28 deselected, 1 warning in 0.31s
```

## Covering runs and static verification

First covering run, before the last fallback protocol amendment (session 2059,
exit 0), preserved as evidence:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py tests/integration/test_offline_reachy_ptt_boundary.py tests/unit/poc/test_session_supervisor.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_managed_reachy_ptt_cleanup.py --junitxml=.superpowers/sdd/ptt-operation-lifetime-bridge-close-covering.xml
218 passed, 1 warning in 67.57s (0:01:07)
```

Amended covering run (session 49220, exit 0):

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py tests/integration/test_offline_reachy_ptt_boundary.py tests/unit/poc/test_session_supervisor.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_managed_reachy_ptt_cleanup.py --junitxml=.superpowers/sdd/ptt-operation-lifetime-bridge-close-covering-v2.xml
220 passed, 1 warning in 26.10s
```

Fresh static verification of the frozen source/test, all exit 0:

```text
.venv/bin/ruff format apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
2 files left unchanged

.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
All checks passed!

.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file

git diff --check -- apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
[no output]
```

Pytest's remaining warning is the existing LangChain `allowed_objects` pending
deprecation. The accepted final focused run has no coroutine, task, cancellation,
or scalar leakage warning.

## Frozen hashes and remaining limits

```text
0c3138f9152655ec9c4e9a18c308baab0160df8e5fc829cde46e867dc2113cea  apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
8d90c81e77552623b62eed57e79b2bf9f2da1b86512a46c4df288bd5bf3b40b2  tests/unit/poc/test_ssh_ptt.py
```

Normal owner retention is transitive only because every initiating/adopting parent
strictly joins its terminal owner. The held real tracker/guard regression proves
pending drain after parent cancellation and body seal; failed replay proves the
existing source-close callback latches `SOURCE_CLOSE_UNPROVEN`. The fallback is
intentionally weaker: cancellation may interrupt inline process close, so its
wrapper settlement remains failed and never claims all resources settled.

Owner and fallback recursive joins are rejected. The first reason remains selected
by the first requester. Ordinary waiter cancellation cannot poison a successful
shared receipt/outcome; internal cleanup failures do. Actual authority scalar
containment is tested through its raw close Task. No deadline was enlarged.

Root still owns independent spec/quality review, the full connected gate and
405-path preservation audit. The original failed run's initiating interleaving
remains unproven; the installed causal reproduction and regression establish the
bounded matching race. This report makes no full-increment, Phase1, home, hardware,
or live qualification claim.
