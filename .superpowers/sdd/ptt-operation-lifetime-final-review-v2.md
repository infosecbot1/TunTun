# Connected PTT operation lifetime — final integrated review v2

2026-09-21. Frozen final-v2 packet, base/HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Verdicts

**Spec: issues found. Quality: needs fixes.**

One Important finding remains in the shared task-start helper. No Critical or
additional Minor finding was identified. The new Task 6 bridge implementation
and installed regression satisfy their bounded requirements on the reviewed
hashes; that approval does not remove the integrated helper defect below.

The two original final-v1 findings and the scalar-precedence followup retain their
independent final-fix-v2 approval. The new finding concerns a different creation
failure schedule not covered by those regressions. Existing LangChain warning
and unused platform mypy configuration noise remain disclosed, not new defects.

## Important finding: rejected eager creation closes a live wrapper and strands its Task

**Location:** `apps/core/src/tuntun_core/services/poc/operation_tasks.py:80–86`,
especially the unconditional `wrapper.close()` at line 84.

A custom task factory can construct an eager Task from the supplied wrapper and
then raise. The wrapper has then started and is suspended at the initially pending
startup gate (`:74`), although `create(wrapper)` never returns its Task identity.
The exception branch closes that live wrapper directly and disposes the original
operation, but never completes or cancels the gate. The factory-created Task
therefore remains pending indefinitely on that gate. It was never registered with
the operation tracker, and no coverage failure is recorded.

The bounded diagnostic below observed the real helper, real tracker and real eager
Task: after a loop turn, the original operation and the Task's coroutine were both
`CORO_CLOSED`, the Task was still pending, and sealing/closing the body allowed
`drain.require_drained()` to succeed with `_fault is None`. Explicit diagnostic
cleanup then cancelled that Task and received `RuntimeError: cannot reuse already
awaited coroutine`. Without that cleanup it cannot settle on its unresolved gate.
This is not evidence that provider work ran: the original candidate was correctly
disposed. It is a concrete stranded actual owner and false healthy terminal
coverage on a supported startup-failure path.

The helper is shared by the actual guard (`deadlines.py:446`) and phase close
(`ptt_execution.py:190`), and is newly responsible for nested original disposal.
The design explicitly requires closing only locally owned **unstarted** wrappers
and preserving eager/custom-factory behavior without retries. Task 6 already
handles the same creation-failure class locally in `ssh_ptt.py:318–324` by cancelling
its start gate and checking coroutine state before closing. That local repair does
not cover the generic helper.

**Required correction:** on failed creation, terminate the startup-gate path
without closing a running/suspended wrapper; retain once-only disposal of the
unstarted original and its nested cleanup hook; preserve the original creation
exception/cancellation; do not retry or bypass the factory. Where a factory has
started an owner whose identity was not returned and terminal coverage cannot be
established, fail coverage rather than qualifying a healthy drain. Add a behavioral
regression that preserves the diagnostic's actual eager Task witness, checks its
terminal cleanup without loop-shutdown cancellation, and verifies primary identity,
once-only original/hook disposition and the appropriate drain outcome. Keep the
existing non-eager rejection and prestart-cancellation controls.

## Reproducible bounded diagnostic

Run from the assigned worktree with the existing `.venv`. No files are created or
modified; the script uses synthetic coroutine work only and restores the factory.
The final `finally` explicitly terminates and consumes the diagnostic's created Task.

```sh
.venv/bin/python -u - <<'PY'
import asyncio, inspect
from uuid import uuid4
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.poc.operation_tasks import _create_attached_task

async def scenario():
    loop = asyncio.get_running_loop()
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
    lease = tracker.enter(binding)
    created = []
    old = loop.get_task_factory()
    async def operation():
        await asyncio.sleep(0)
    candidate = operation()
    def rejecting_factory(loop, coroutine, **kwargs):
        loop.set_task_factory(old)
        created.append(asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs))
        raise RuntimeError('synthetic factory rejection')
    loop.set_task_factory(rejecting_factory)
    try:
        try:
            _create_attached_task(candidate, operation_attachments=lease.attachments)
        except RuntimeError as error:
            print('propagated:', str(error))
        loop.set_task_factory(old)
        await asyncio.sleep(0)
        print('candidate:', inspect.getcoroutinestate(candidate))
        print('task_pending_after_loop_turn:', not created[0].done())
        print('wrapper:', inspect.getcoroutinestate(created[0].get_coro()))
        drain = tracker.seal_turn(binding)
        lease.finish_body()
        drain.require_drained()
        print('drain: qualified; coverage_fault:', tracker._fault)
    finally:
        loop.set_task_factory(old)
        for task in created:
            if not task.done():
                task.cancel()
        results = await asyncio.gather(*created, return_exceptions=True)
        print('cleanup_results:', [(type(result).__name__, str(result)) for result in results])
        print('all_created_tasks_terminal:', all(task.done() for task in created))

asyncio.run(scenario())
PY
```

Actual result, exit 0:

```text
propagated: synthetic factory rejection
candidate: CORO_CLOSED
task_pending_after_loop_turn: True
wrapper: CORO_CLOSED
drain: qualified; coverage_fault: None
cleanup_results: [('RuntimeError', 'cannot reuse already awaited coroutine')]
all_created_tasks_terminal: True
```

An initial version used `gather` without cancelling the stranded Task in teardown.
It printed the same pending/closed/qualified observations and remained pending.
Only that reviewer-owned diagnostic session 34734 was interrupted with the tool's
Ctrl-C, terminal exit 130. The corrected script above supplies the explicit cleanup
and completed normally. A read-only `ps` attempt was sandbox-denied; no escalation
was requested. No root process was polled, interrupted or restarted.

## Integrated checks and Task 6 assessment

- Registry retention remains passive, identity-based and terminal/ticket based.
  The new capacities are exact downward-configurable 128 retained records and
  eight pending processors, without changing the existing defaults. Closing the
  lexical body unbinds its Task and leaves real retained obligations alive.
  Retained live Tasks participate in requester self-join checks. No finalizer
  registration or registry-owned cancellation was added.
- Factory construction establishes the phase before client allocation, and the
  actual transport and pipeline receive its exact attachments. The supervisor
  constructs its guard from that same phase. The installed assertions at
  `test_installed_guest_ptt_offline.py:291–309` check the actual identity chain.
  Explicit legacy None-phase behavior remains distinct from production tracking
  with a tracker whose native authority is None.
- Both callers begin the phase before subsequent preparation and directly await
  the shared execution-close fold before session finalization. The production
  separate cleanup Task is outside the retained operation. The finalizer requires
  the cached closed report and does not retry transport closure. Seal normalization
  changes only COMPLETED. Coordinator registration disposal/body closure has no
  await gap; Reachy-first request delivery and original requester checks remain.
- The current OpenAI transport retains and caches the substantive returned close
  Future and observes trusted terminal state. The prior original-Future and
  original-discard fixes remain present, including scalar-primary precedence.
  Their precise prior independent evidence is in final-fix-review-v2; the new
  helper finding above is not a reversal of those bounded fixes.
- `ssh_ptt.py:257–305` joins the actual cleanup owner and then its cached settlement.
  Every ordinary acquiring/adopting caller waits until terminal state despite
  repeated cancellation; the first cancellation is restored afterward. This
  preserves the retained reader/dedicated-close parent lifetime. The bridge does
  not need a new attachment API for this bounded transitive relationship.
- `ssh_ptt.py:307–343` publishes state before releasing its start gate and captures
  internal BaseException into a benign result. Public non-cancellation failure
  replay is content-free. The actual safety authority's raw close Task therefore
  receives `SshPttBridgeError`, not SystemExit/KeyboardInterrupt. The unit tests
  exercise the real authority boundary, retained guard parent and source-close
  completion-ticket callback, not replacement completion logic.
- Failed setup is immediately public as CLEANUP_INCOMPLETE, while private protocol
  state remains available for the required one ABORT/receipt/ACK attempt. The one
  inline fallback publishes failed settlement in `finally`, including interruption.
  Its driver cannot self-join. It does not claim isolated or proven process cleanup.
  Internal cancellation remains a cached failure; ordinary waiter cancellation
  cannot by itself poison a successful shared cleanup result.
- Failed replay reaches `session_supervisor.py:601–609`; its actual registered
  source-close processor faults coverage on error. That processor is registered
  before the dedicated close Task starts (`:2134–2153`). Timeout cancellation leaves
  an existing retained waiter pending until shared cleanup settles, and a failed
  close does not become healthy session release.
- The installed regression at `test_installed_guest_ptt_offline.py:676–753` performs
  the original Edge close to publish EOF, holds its return, waits for actual reader
  cleanup and process-close entry, then resumes the actual supervisor teardown
  while releasing Edge through `call_soon`. It neither shields the fixture nor
  extends a production deadline. It asserts reader cancellation, accepted ACK,
  uncancelled completed Edge, exactly one ACK/process close, completed bridge,
  idle coordinator and healthy empty tracker. The unchanged managed rehearsal's
  success checks at `:769–787` establish real SQL/client/transport/input/process
  lease and task release before event-loop shutdown. Failure-only cleanup follows
  these observations and cannot make their success assertions pass.

The installed RED/GREEN report records actual pre-bridge-edit failure and post-fix
success of that same causal ordering, not merely a passing rerun. The original
combined failure's exact initiating interleaving remains unproved; the regression
establishes and repairs a demonstrated matching defect.

## Evidence and limits

Read the final-v2 brief first, the frozen packet's affected component boundaries,
current relevant implementations/tests, design/plan requirements, prior component
review reports, final-fix-v2 review, bridge implementation/installed reports and
source-only design input/installed failure diagnostic. Prior accepted unchanged
component scope was reused as directed, with current integrated boundaries checked
independently. No blanket rereview of the unrelated dirty workspace was performed.

Independently checked every current final-v2 manifest entry using:

```sh
jq -r '.[] | "\(.sha256)  \(.path)"' .superpowers/sdd/ptt-operation-lifetime-final-v2-hashes.json | shasum -a 256 -c
```

All 24 entries matched, exit 0. Packet and manifest hashes are included below.
The bridge report records 21 focused GREEN cases and the final 220-pass covering
run; the installed report records genuine installed RED then GREEN. These are
reported execution evidence, not suites rerun by this reviewer. Root separately
reported its terminal full gate as 1501 passed, one inherited warning, 140.99s,
and passing scoped Ruff/format/13-source strict mypy/full diffcheck. Those results
do not resolve the independently reproduced missing startup case.

No broad suite/static reruns, high-count loops, source/test edits, Git commands,
installs, dependency changes, network/listener/live/hardware/provider/credential
or installed database actions were performed. This report is the only authored
file. Root retains the original-914-ID and immutable405-path preservation audits,
the fix wave and final acceptance. This review does not qualify full Phase 1,
search handoff/router, global privacy, home or live use.

## Independently verified SHA-256

```text
8957aaafabd04269c0ec6422edb2b202c3dfb99071db4fc41763b68a7762df2d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
eee912a80b9f02e57946d27901ec5cbd6f6235fa7b6ee1b427b206de830d4cdf  apps/core/src/tuntun_core/services/poc/deadlines.py
b35f8322da42296f7b3456fe02de559e7d21a0f242df55772cc60559cd81b48b  apps/core/src/tuntun_core/services/poc/voice_turn.py
3a95288342b523d32c87ea19686903124d7e6387ab2ba17dea24e512b9515663  apps/core/src/tuntun_core/services/poc/operation_tasks.py
900ccfd560277cabd11b13f34d4218040b7d15a9fc8fd7b1aeae604023e1fa06  apps/core/src/tuntun_core/services/poc/ptt_execution.py
5c5ed04d2e6334e4db4b3fe78b65d18c7d4f4b48334ca73c17f43734bf6d83a7  apps/core/src/tuntun_core/services/sessions/manager.py
5f9d658e796d78d77d858b4072afb91cccaedbbc4548f703a6221e8e030bfb6b  apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
41a00ebd5b0f795791ddbc48c1ad62589add7076441d25ca9e3fb5935f7a7e3f  apps/core/src/tuntun_core/services/poc/session_supervisor.py
56a6cc063a4849b6d45b6704b5fe91afac91ab38e5e4bd5132d9461f39a87094  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
0914f8b58a49f1cbca8cea2afe0e0ebb53ff00a34671ca7058f70b78847c7c28  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
4e7a1bf2b45bbd02704f060350bf739ff59e7171254dedbb8b7647b2d6ef6e8e  apps/core/src/tuntun_core/services/poc/live_voice_turn.py
7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426  apps/core/src/tuntun_core/bootstrap/live_voice.py
0c3138f9152655ec9c4e9a18c308baab0160df8e5fc829cde46e867dc2113cea  apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
94324041eb1d3584f1e0f62e69d8ecb5edce6fc56adf71b49e2e87db0175e81c  tests/unit/privacy/test_operation_lifetime.py
189b7f35bcb5010e7433e3a58001255926a6efa79f44efbcc811c07fd196a4d7  tests/unit/poc/test_session_deadlines.py
0a00a3ccc374d0ff32dafd493b98ae90cec4216154812a7273a9479fdd99336a  tests/unit/poc/test_voice_turn.py
e5e5b0ac38d8e47db90d7f04cb985b01bd3ef75901787d9297dd146262ad0846  tests/integration/test_ptt_execution_lifetime.py
002636650797444ee94e3d12ab6e20d54bd1ab90d8fa1dca603c68380d2b1072  tests/unit/poc/test_session_supervisor.py
32bb7b7f96f88fc05a001cbf2f75db25bc6976a489c530ee54ac4c1ded41d061  tests/unit/poc/test_openai_poc_voice.py
1080b96c7a97c0b20ae9b6ba39591368e9436aac31aa227ed5b50cd9ccc4edb9  tests/integration/test_live_voice_sql_sessions.py
e1170e6b63619ec518f22e770c80604fb1b8d3579d38288a7a2d8c2883602136  tests/integration/test_installed_guest_ptt_offline.py
8d90c81e77552623b62eed57e79b2bf9f2da1b86512a46c4df288bd5bf3b40b2  tests/unit/poc/test_ssh_ptt.py
1d4913f43ca6e8b0d13d373dafef5272342c91d16fb0bbb94807ce3ea604db84  docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
de6ce199b4f5ce5d9b6a3afe7f217fb8ea50c7a961ee37a971583e1426a53735  docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
712eb9753efd2969b0edf74acb7ce30bdd8d10dcdd66e871f0f8992242a554c5  .superpowers/sdd/ptt-operation-lifetime-final-v2-diff.md
08e5588925f463f653147896d7f79e2f10d1b1a70ff2b8fded25c5aee67a456d  .superpowers/sdd/ptt-operation-lifetime-final-v2-hashes.json
```
