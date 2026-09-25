# Installed PTT final-gate failure: bounded causal diagnostic

2026-09-21. Read-only source investigation; only this report authored.
No source/test changes, suite reruns, Git actions, installs, live/provider/device
I/O, hardware, or credentials. The existing offline installed fixture enforced its
external-I/O denial. No other agent's process was polled. This is not acceptance.

## Result

A bounded Event-gated execution of the actual installed SQL/offline composition
reproduced the exact failure signature **after Edge consumed an accepted ACK**.
The demonstrated cause is Core reader ownership of bridge/process cleanup after
Edge stdout EOF, followed by supervisor cancellation of that reader while it awaits
the fixture's still-running Edge task. Cancellation reaches the Edge task; bridge
cleanup publishes CLEANUP_INCOMPLETE despite retaining a complete safety receipt.
Physical authority correctly refuses this incomplete bridge state.

The original XML lacks reader/close/Edge task observations, so this proves an actual
causal path matching the original signature, not the unique initiating interleaving
of the original run. It is not a flaky/inherited classification, a successful rerun
disposition, or a claim that the two fresh final-review fixes caused this ordering.

## Original evidence

Parsed /private/tmp/ptt-operation-lifetime-final-fix-combined-20260921.xml:
783 tests, 1 failure, 0 errors/skips, 28.208 seconds; therefore 782 other cases pass.
The sole failing testcase is
test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities (4.655s).

The exception is ReachyTalkError: reachy-talk-rejected, with notes:

- additional live PTT safety release failure
- managed live cloud cleanup failed: RuntimeError

Controls end with Edge safety_receipt at 3.812171 and Core safety_ack at 3.820725.
No Edge outcome was appended. Coordinator is safety_blocked with all three
reachy:error:ReachyLivePttSafetyError:1/2/3 failures, operation_fault=None and
operation_count=0. These observations are captured before failure-only fallback
cleanup (installed test:704–742). They do not establish the original Edge task's
state, ACK acceptance, or which task owned bridge/process close.

The fixture's timestamps are taken after InMemoryPttProcess.write or
_BoundaryEdgeTransport.send returns (installed test:203–218). Thus Core ACK in that
trace means bytes enqueued, not Edge acceptance. Root's previous1437-pass and
isolated5-pass results are contextual evidence only and were not rerun here.

## Source-grounded causal sequence

1. Actual Edge dispatch consumes SAFETY_ACK, sets _ack_accepted and _ack_received
   (apps/edge/src/tuntun_edge/poc/reachy_ptt.py:1109–1113). Its cleanup coordinator
   qualifies the protocol outcome, then calls _teardown_runtime (:1587–1619).
2. Edge teardown closes transport before joining its runtime tasks (:1354–1383).
   The fixture transport closes the Edge-to-Core writer and exposes EOF
   (tests/fixtures/offline_reachy_ptt.py:189–193). Edge run is not necessarily terminal.
3. Core reader awaits actual SshPttBridge.receive
   (apps/core/src/tuntun_core/services/poc/session_supervisor.py:1680).
   EOF executes _fail_closed, synchronously sets _closed=True, and awaits
   _cleanup_and_close (apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py:199–203,
   :233–242). Final ACK already published COMPLETED, so _cleanup_protocol's early
   return (:279–281) avoids another receipt/ACK. This is not the accepted retained
   receipt reuse or decoded-whole-batch defect.
4. _cleanup_and_close awaits process.close (:259–260). InMemoryPttProcess.close
   sets closed=True, enqueues Core EOF and directly awaits its Edge task
   (fixture:236–245). No shield or separate shared close owner intervenes.
5. Supervisor teardown begins explicit bridge.close (:2169), but it returns when
   _closed is already true (ssh_ptt.py:226–231). Teardown excludes only its dedicated
   bridge-close task from cancellation, then cancels tracked reader and other
   tasks (session_supervisor.py:2188–2198). The actual cleanup owner can therefore
   be the reader that it cancels.
6. Reader cancellation propagates through the unshielded fixture Edge-task await.
   Edge _await_cleanup shields/finishes local cleanup but preserves cancellation
   (reachy_ptt.py:1622–1631); run eventually raises CancelledError (:2383–2384).
   The fixture appends outcome only after edge.run returns (:304–307), explaining
   empty edge_outcomes despite ACK acceptance and completed physical cleanup.
7. process.close cancellation is caught by SshPttBridge._cleanup_and_close,
   sets sticky CLEANUP_INCOMPLETE and rethrows (:260–266). The retained receipt is
   still complete. ReachyLivePttSafetyAuthority.stop_all then validates bridge
   outcome/receipt (production_ptt.py:148–173, :661–675), correctly rejecting
   CLEANUP_INCOMPLETE. Repeated attempts cannot recover that sticky state.
   Healthy operation drain does not imply successful physical-safety release.

## Diagnostic method and actual output

One focused diagnostic was developed in memory; no standalone script was written.
Initial setup attempt 60771 failed before fixture setup because an unresolved
temporary path was rejected as unsafe; using /private/tmp and Path.resolve fixed
that setup issue.

Initial instrumented execution 61317 reproduced the signature but released its
gate only from Edge's final cancellation hook. That was too late because Edge
resists cancellation until cleanup settles; its 2s gate timeout affected the
outcome. That execution is excluded from the causal conclusion.

Corrected execution 52108 terminated exit 0 (diagnostic catches and prints the
expected failure), using actual installed fixture and rehearsal helper. It holds
Edge's transport-close return after real EOF, waits until the real Core reader
enters process.close, and then resumes actual supervisor teardown while scheduling
gate release via loop.call_soon. All protocol/deadline constants, actual guards,
SQL authority, assertions, and existing cancellation/cleanup code are unchanged.
Both diagnostic event waits have 2s bounds, neither reached in the qualifying run.
The close gate released 3.192ms after EOF. Edge still recorded COMPLETED when its
cancellation cleanup hook ran, excluding an Edge ACK/cleanup timeout as the cause.

Actual qualifying output:

```text
error ReachyTalkError reachy-talk-rejected
note additional live PTT safety release failure
note managed live cloud cleanup failed: RuntimeError

offline_ptt_controls tail:
(3.228579, 'core', 'playback_end', None)
(3.230378, 'edge', 'safety_receipt', None)
(3.237054, 'core', 'safety_ack', None)
offline_ptt_edge_outcomes: []
offline_ptt_owner_states:
state=safety_blocked restart_required=False
safety_failures=('reachy:error:ReachyLivePttSafetyError:1',
'reachy:error:ReachyLivePttSafetyError:2',
'reachy:error:ReachyLivePttSafetyError:3')
operation_fault=None operation_count=0

diagnostic_trace:
(589185.506201, 'edge_ack_consumed', True)
(589185.506900, 'edge_stdout_eof_sent')
(589185.506936, 'process_close_enter', 'core-ptt-reader', False)
(589185.509736, 'core_teardown_reader_owns_close')
(589185.510092, 'edge_close_gate_released')
(589185.510603, 'edge_cancel_cleanup', True, True, 'completed')
(589185.510682, 'process_close_exit_error', 'core-ptt-reader', 'CancelledError')
bridge_states [('cleanup_incomplete', True)]
edge_tasks [(True, True)]
```

The complete executable command for that qualifying diagnostic was:

```sh
.venv/bin/python - <<'PY'
import asyncio, tempfile
from pathlib import Path
import pytest
from tests.integration.test_installed_guest_ptt_offline import installed_offline_ptt, _rehearse_installed_guest_turn
from tests.fixtures.offline_reachy_ptt import InMemoryPttProcess, _BoundaryEdgeTransport
from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
from tuntun_edge.poc.reachy_ptt import ReachyPttSession
trace=[]
reader_close=asyncio.Event()
release_edge=asyncio.Event()
def record(*fields):
    trace.append((round(asyncio.get_running_loop().time(),6),*fields))
orig_process=InMemoryPttProcess.close
orig_edge=_BoundaryEdgeTransport.close
orig_teardown=CorePttSessionSupervisor._teardown
orig_finish=ReachyPttSession._finish_run_cleanup_resisting_cancellation
orig_dispatch=ReachyPttSession._dispatch_core_frame
async def process_close(process):
    name=asyncio.current_task().get_name()
    record('process_close_enter',name,process.closed)
    if name=='core-ptt-reader': reader_close.set()
    try: await orig_process(process)
    except BaseException as error:
        record('process_close_exit_error',name,type(error).__name__)
        raise
    else: record('process_close_exit_ok',name)
async def edge_close(transport):
    await orig_edge(transport)
    record('edge_stdout_eof_sent')
    await asyncio.wait_for(release_edge.wait(),2)
    record('edge_close_gate_released')
async def teardown(supervisor):
    await asyncio.wait_for(reader_close.wait(),2)
    record('core_teardown_reader_owns_close')
    asyncio.get_running_loop().call_soon(release_edge.set)
    return await orig_teardown(supervisor)
async def finish(edge,*args,**kwargs):
    record('edge_cancel_cleanup',edge._ack_received.is_set(),edge._ack_accepted,edge._final_outcome.value)
    return await orig_finish(edge,*args,**kwargs)
async def dispatch(edge,frame):
    await orig_dispatch(edge,frame)
    if edge._ack_received.is_set(): record('edge_ack_consumed',edge._ack_accepted)
with tempfile.TemporaryDirectory(prefix='ptt-final-gate-diagnostic-',dir='/private/tmp') as directory, pytest.MonkeyPatch.context() as patch:
    fixture=installed_offline_ptt.__wrapped__(Path(directory).resolve(),patch)
    state=next(fixture)
    patch.setattr(InMemoryPttProcess,'close',process_close)
    patch.setattr(_BoundaryEdgeTransport,'close',edge_close)
    patch.setattr(CorePttSessionSupervisor,'_teardown',teardown)
    patch.setattr(ReachyPttSession,'_finish_run_cleanup_resisting_cancellation',finish)
    patch.setattr(ReachyPttSession,'_dispatch_core_frame',dispatch)
    try:
        try: print('outcomes',_rehearse_installed_guest_turn(state))
        except BaseException as error:
            print('error',type(error).__name__,str(error))
            for note in getattr(error,'__notes__',()): print('note',note)
        print('diagnostic_trace',trace)
        print('bridge_states',[(b.final_outcome.value if b.final_outcome else None,b.final_safety_receipt is not None and b.final_safety_receipt.is_complete()) for b in state.boundary.bridges])
        print('edge_tasks',[(t.done(),t.cancelled()) for t in state.boundary.edge_tasks])
    finally:
        release_edge.set()
        fixture.close()
PY
```

## Actual SSH boundary and changed helper limits

Production SshForcedCommandProcess.close already creates one shared close Task
and awaits it with asyncio.shield (ssh_forced.py:1155–1167). The offline fixture's
direct Edge-task await does not model that cancellation isolation. That mismatch
is a demonstrated explanation for missing Edge outcome under this interleaving.

However, simply shielding the fixture is **not a proved repair**: cancellation of
a production close waiter still reaches SshPttBridge._cleanup_and_close, which
publishes CLEANUP_INCOMPLETE; concurrent bridge.close still returns on _closed
before that reader-owned close settles. The bridge's shared completion/ownership
boundary warrants a separately scoped fix/regression decision by root. Do not
weaken physical authority, deadline, or complete-receipt assertions.

The fresh guard changes add nested-unstarted disposal to deadline-discard-cleanup
and deadline-owned-cleanup (deadlines.py:1114–1117, :1443–1454).
The shared gated owner awaits its gate then directly awaits the original coroutine
(operation_tasks.py:71–78); its close_unstarted callback only disposes while
started=False (:54–69). Once started, it does not shield a reader awaiting process
cleanup. Actual supervisor cancellation at:2198 is sufficient for the demonstrated
race. Scheduling overhead may change which owner wins, but no causal attribution
to fresh guard/helper fixes is established by this diagnostic.

## Remaining original-run evidence

To identify this interleaving in the next root-owned run without repeating suites
here, the failure snapshot would need these content-free fields/events:

- bridge final_outcome, receipt-present/complete and _closed, plus close owner and
  close start/end/cancellation class;
- Edge task done/cancelled/cancelling count and exception class if terminal;
- Edge ACK accepted/received, final/semantic outcome, poison flag and cleanup stage;
- process.close caller task name, closed/close_calls, Edge EOF sent/Core EOF observed;
- supervisor final-ACK-committed, teardown start, and reader cancellation timing.

Capture before fallback cleanup mutates task states. Original existing fields cannot
distinguish this sequence from another final-close failure. The demonstrated
interleaving is nevertheless a concrete negative case that must not be dismissed
by an isolated passing run.

## Inspected source hashes

```text
3079bbc2cabf02a2e321294894f382958e3a30d77db41488d1c6a2eb7079de58 tests/fixtures/offline_reachy_ptt.py
2fc5fde109805e7c34105555ee7de747b8c63f4aa11dd79f31732d15f248b453 tests/integration/test_installed_guest_ptt_offline.py
98c15b446ca5b89936fcbcf6b6acc4d51ac9e3031ddb1b2eb23928a4afa80b1a apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
41a00ebd5b0f795791ddbc48c1ad62589add7076441d25ca9e3fb5935f7a7e3f apps/core/src/tuntun_core/services/poc/session_supervisor.py
3a95288342b523d32c87ea19686903124d7e6387ab2ba17dea24e512b9515663 apps/core/src/tuntun_core/services/poc/operation_tasks.py
6ae6e567798d1f3dc39df6fe636acba51a9ff8f146b8be23d647e12e68f22be3 apps/core/src/tuntun_core/services/poc/deadlines.py
```

Read retained-receipt checkpoint and operation-lifetime design/checkpoint/final-v1
review. Accepted receipt reuse/sticky failure/whole-batch corrections were not
reopened. No source acceptance, fix implementation, original-run root-cause
certainty, or live/home readiness claim follows from this report.
