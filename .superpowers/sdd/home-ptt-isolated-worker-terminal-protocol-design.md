# Supervised home-PTT rehearsal: terminal-failure protocol

Status: **design-only candidate; major-direction approval is pending**. No source
implementation or runtime action is authorized by this document. Independently
review this specification, including the new task-exit boundary, before turning
it into an implementation plan. This addresses the specific missing boundary in
`home-ptt-harness-repair-design-v2.md` (`24cc5ce9…`); it is not a general test
isolation framework or a home-play readiness claim.

**Checkpoint:** the shortest concrete prerequisite is one supervised worker for
the existing `guest-empty` PTT case, with an actual same-owner stop point before
unreleased SQL ownership can leave a task/Runner and an externally observed
kill/reap failure result. The remaining proof gaps are task-boundary coverage,
unchanged cancellation/cleanup semantics, and parent-loss/termination evidence.
The proposal below specifies those mechanisms but has not proved them. Major
approval remains unanswered; do not implement this turn or expand it into a
shared task framework. ROOT separately reports sequential migration evidence
through B (33 passed) and small-D3 native evidence totaling 50 including 14 pure
controls; this document did not execute those checks, and those counts do not
qualify this proposed home-PTT worker.

## Outcome and non-negotiable distinction

Run one exact offline home-PTT test case per disposable, supervised worker using
the real production graph and its existing real `asyncio.run` calls. A passing
rehearsal requires every genuine resource-release oracle, completed pytest
teardown, **normal worker exit**, and the supervisor's actual wait/reap result.

If native/original/task/factory/lease release becomes irrecoverable, preserve the
owning Python stack and genuine retained resources without unwinding into
Runner shutdown. Report the failure through a private pipe, stop advancing that
worker, and let its supervisor kill/reap it. That is containment of a failed
rehearsal, **never** successful cleanup. No later case runs in the same worker.

Preserve the six existing persistent-timer cases' fault removal and recovery in
the original task. Their expected intermediate retention is not irrecoverable.
Keep missing positive installation ownership as the real unavailable/no-files
startup route; do not manufacture enrollment, a closed fence or owner-console
authority. The exact v2 private-layout/raw-SQL lifetime repair remains required.

## Existing repository seams and why none is a drop-in

- `scripts/run_scenarios.py:206–285,1584–1787` supplies the closest pattern:
  fresh supervisor/worker separation, inherited control descriptors, nonce-bound
  canonical frames, process-group containment, bounded kill and actual wait.
  The worker's no-process/no-network guards are installed before workload
  imports. Reuse these *patterns* and test cases, not its invocation API.
- Its `_run_bounded_process` derives completion from output, requests shutdown,
  and can kill a worker even after successful output. Its worker intentionally
  waits in `signal.pause()` after producing results (line 2241). Those semantics
  are incompatible with a released home-rehearsal PASS. Do not call it unchanged
  or change the scenario runner's existing contract for this task.
- `tests/fixtures/search_route_entry_capture_lifetime.py:13` supplies the small
  existing `sys.executable -B -m …`, repository cwd, separate-child, bounded
  communicate/kill/reap test seam. Those probes allow retained roots through
  normal process exit and do not prevent Runner teardown. Reuse the launcher
  shape, not its cleanup-success interpretation.
- `tests/unit/testing/test_scenario_cli.py:1176–1456` has useful expectations for
  denied process escape, malformed/forged/duplicate acknowledgements,
  non-reused process-group identities, and kill-permission failures. No existing
  source found supplies the required same-task terminal hold.

Do not extract or refactor the scenario runner into a common framework in this
slice. A small home-only implementation avoids changing an unrelated accepted
protocol, including its different definition of success.

## Process ownership and fixed limits

```text
D: home-only driver (no pytest/Core/native imports)
  └─ G: fresh stdlib-only guardian, new session/process-group leader
       └─ W: one worker, forked before G has threads or imports pytest/Core
            real pytest case → real asyncio.run phases → real production graph
```

D owns its `Popen` handle for G, the private run directory, and the final public
result. G owns the exact fork return PID for W and is the only normal `waitpid`
owner of W. W owns all fixture/native resources. W may not fork, exec, spawn,
change session/process group, open a network listener or contact any network.
W remains in G's process group. Do not fork a pytest/native-loaded process.

Use one case per invocation, no parallel workers, no automatic retry, and these
fixed initial limits: 15 seconds to arm, 150 seconds after arming for the complete
case including fixture teardown, 5 seconds for kill/reap, 1 second for worker
watchdog join on normal exit. D has a 175-second whole invocation bound; G
independently enforces the same arm/runtime deadlines. ROOT's existing outer
180-second command limit remains a separate final bound, not a success oracle.
The constants may only change through a reviewed specification change.

G is a fresh existing Python 3.12 process launched with isolated/no-site startup
and only stdlib bootstrap imports. It forks W before threads. W installs guards,
then adds the explicit existing venv dependency directory and workspace source
roots (`apps/core/src`, `apps/edge/src`, `packages/contracts/src`,
`packages/privacy_atomic/src`, `packages/testing/src`, repository root) before
pytest/Core imports. Do not process ambient `.pth`, `PYTHONPATH`, pytest options
or third-party pytest entry points. Explicit existing project conftest plugins
remain enabled. No dependency install, synchronization or package download.

The worker bootstrap must deny network/process operations through the existing
scenario audit-hook pattern as well as retain the offline fixture's boundary
patches. Permit only the loop's local socket-pair mechanism, not arbitrary Unix
socket connections/listeners. Preserve all real MockTransport, Edge-boundary
and prompt substitutions already in the offline fixture. This is isolation of
trusted test code, not a hostile-code/OS sandbox claim.

## Private channels, identity and evidence

D creates D→G control/liveness and G→D guardian-event pipes before launch.
G creates G→W control/liveness and W→G worker-event pipes before fork. Close all
unused ends immediately in
each process. In particular W must not inherit a writer that keeps D's liveness
pipe open or an end that can impersonate G's reports. No TCP socket, listener,
PID file as authority, or polling of installed files is involved.

Each canonical JSON-line frame contains version `home_ptt_worker.v1`, a fresh
256-bit nonce, monotonically increasing sequence, one fixed event code, and
exact case ID. PIDs/phase ordinal/closed reason codes and bounded integer counts
are the only additional fields permitted by that event's exact schema. Bind
worker PID using G's actual fork result, never a PID supplied only by W. Phase
ordinals are per-worker; fixtures cannot reuse an old phase completion.

Common keys are exactly `v`, `nonce`, `seq`, `case`, `event`, `worker_pid`,
`origin`; origin is exactly `D`, `G`, or `W` and must match the sending pipe or
G's validated relay route.
`case` is an allowlisted short ID of at most 48 ASCII characters, mapped to one
literal pytest node ID by the source manifest; it is not an arbitrary selector.
Sequence starts at one independently for each pipe writer. Extra keys are:

| Event / sender | Exact extra keys |
| --- | --- |
| `guardian_ready` / G | `guardian_pid` |
| `worker_ready` / W; `arm` / D or G | none |
| `phase_enter` / W | `phase_id`, `phase`, `parent_phase_id` |
| `phase_released` / W | `phase_id`, `originals`, `factories`, `core_leases` |
| `expected_retention`, `recovered`, `terminal_unresolved` / W | `phase_id`, `reason`, `retained` |
| `pytest_finished` / W | `exit_code`, `setup`, `call`, `teardown`, `phases` |
| `abort` / D | `reason` |
| `worker_reaped` / G | `wait_status`, `termination`, `reason` |

Phase names are `setup`, `activation`, `probe`, `timer_seed`, `turn`,
`timer_attempt`, `timer_recovery`, `readback`, `teardown`. Reasons are closed
codes: `normal`, `oracle_failure`, `expected_timer_fault`, `native_incomplete`,
`original_incomplete`, `factory_incomplete`, `core_incomplete`, `task_incomplete`,
`observation_incomplete`, `unknown_owner`, `channel_failure`, `abort`, `timeout`,
`output_limit`, `scratch_limit`, `abnormal_exit`, `guardian_failure`,
`kill_failed`, `reap_failed`. Counts are nonnegative integers bounded by 4096;
PIDs are positive integers from the actual process handles; `phase_id=0` is
allowed only for pre-phase terminal failure. Pytest stage values are exactly
`passed`, `failed`, `skipped`, `not_run`; only all `passed` can yield PASS.
`termination` is `normal`, `sigkill`, or `other_signal`; `wait_status` is G's raw
`waitpid` status, decoded and checked by D. G validates and forwards W frames
unchanged on its event stream, maintaining W's sequence separately from G's own
sequence by the checked origin; no nested envelope is allowed. Before D knows
the W PID from a valid ready frame, abort means closing D→G rather than sending
a frame with an invented PID. G kills only its own actual child, never that field.

`parent_phase_id=0` denotes a top-level phase; a synchronous independent readback
may name its currently active enclosing phase. That child's gate covers only
its own native interval. It does not install/restore a second loop task factory
or require its deliberately retained parent originals to be released. All child
phases must finish before their parent's final release event.

W's bootstrap watchdog is the **sole reader** of G→W control/liveness. It
validates the one `arm` frame and releases a bootstrap threading event consumed
by W's main thread; after arming it only watches for EOF/invalid extra control.
The main thread never races it reading the pipe. Its private normal-stop signal
is separate from this guardian lease. G's arm write-end stays open until W is
reaped. EOF is guardian loss, not a normal worker-stop request.

Frames are at most 512 bytes and each writer uses a single nonblocking write of
one complete frame, no larger than the pipe's checked `PIPE_BUF`. Short write,
EAGAIN, EOF, oversize, unknown keys/codes, nonce/PID/case mismatch, duplicate or
out-of-order frame is nonpassing. A failed terminal report must **not** raise
back into the owner's cleanup stack: enter terminal hold anyway; the guardian's
independent deadline supplies containment without claiming a received report.
Normal progress reporting failure also enters hold before further native work.

Handshake and result sequence:

1. G reports `guardian_ready` with its actual W PID. W reports `worker_ready`
   only after bootstrap guards, watchdog and the in-process harness capability
   are installed, before pytest collection/fixture native allocation.
2. D sends one exact `arm` and G relays permission to W through the bootstrap
   control exchange. W cannot enter the fixture without this live exchange.
   A string environment marker alone is insufficient. Direct unsupervised use
   of `installed_offline_ptt` fails before paths/migration/engine creation.
3. W runs pytest with exactly one allowlisted node ID. A local plugin rejects
   zero/multiple collected items, unexpected fixture/case or source manifest
   drift before test setup. Emit paired `phase_enter`/`phase_released` only from
   genuine phase gates. `expected_retention`/`recovered` are diagnostic events
   for the explicit timer case and do not themselves release a phase.
4. W emits `pytest_finished` only after setup/call/teardown reports and every
   owned phase are terminal, then stops/joins its own watchdog, closes its own
   protocol ends and exits normally with the actual pytest result. No
   `os._exit`, process kill, or deliberate infinite wait on the success path.
5. G waits/reaps W and emits `worker_reaped` with actual wait status. D reaps G.
   Only the complete consistent sequence, passed setup/call/teardown, all phase
   release evidence, W status zero and G status zero yields `PASS_RELEASED`.

Do not accept stdout, “N passed,” a released Core lock, a zero exit code alone,
or a worker-authored `reaped` claim as sufficient. Pipes bind reports to the
selected trusted child; the nonce is not cryptographic proof that tests are
honest. Test oracle/source review remains necessary.

## The new terminal boundary: hold the stack, not Runner

Implement one home-only **synchronous, non-returning terminal hold** callable
from the actual owner thread. It is entered only after the permitted genuine
cleanup/recovery path cannot prove release, an ownership-scope guard fails, or
the control channel fails. It retains the exact phase/original/factory/engine/
native/Core references and primary exception already captured before effect.

The hold attempts one bounded content-free `terminal_unresolved` frame and then
blocks that thread in a descriptor wait until G kills W. It must not return,
raise into `finally`, yield the event loop, cancel a task, retry arbitrary
cleanup, invoke engine/factory close, clear a registry, change terminal fields,
restore monkeypatches or close the loop. The owning task remains suspended at
the same Python stack; Runner is still executing that task and its `__exit__`
has not been entered. The event-loop thread stops scheduling additional work.
Already-running native executor work is neither joined nor falsely called
released; its exact resource state is retained until process termination.

G kills W immediately upon a valid terminal frame; there is no grace period for
new cleanup. The hold is bounded externally by G's deadline, not an asyncio
timeout. This is the explicit new containment behavior whose major-direction
approval was requested; it is not presented as an “observation-only” adapter.

### Prevent an owning child task from ending before the phase gate

A phase-tail check alone is insufficient. Install a **selected-loop task-exit
guard** at each phase entry, while keeping real `asyncio.run` untouched. Reject
an unexpected pre-existing loop task factory before resource allocation rather
than guessing how to compose it. Each ordinary task creation still constructs
one genuine `asyncio.Task` with its original context/name/result/cancellation
semantics; its coroutine delegates to the requested coroutine in that same
task, and checks that task's exact entered originals before returning/re-raising.
There is no replacement cleanup task and no foreign `aclose`.

After normal coroutine `finally` blocks have run, if its actual original
terminal release/outcome remains incomplete, invoke the synchronous hold
*before the task can complete*. If release succeeded, preserve its real return
or exact original exception/cancellation. Per-task gates check that task's
originals, not global factory shutdown or the current task's own `done()` state.
Full factory/Core/media/task proof remains the enclosing phase's responsibility.

This is a new task lifecycle adapter, not an existing primitive. Source contains
direct `asyncio.Task(...)` fallbacks (`sessions/manager.py:627`,
`turn_coordinator.py:625`, `bootstrap/lifecycle.py:325`, and Reachy adapters),
which bypass a loop task factory. Therefore also observe the exact selected
`AsyncUnitOfWork.__aenter__` boundary **before real entry**: only registered
phase-root tasks or guarded child tasks may enter originals for this fixture's
exact factories. An unknown/direct-fallback SQL owner enters terminal hold
before native entry, rather than silently escaping coverage. This deliberately
fails the harness closed; it must not be counted as production fallback behavior
coverage. Do not patch `asyncio.Task` globally or replace it with a subclass.

Apply the same registered-owner check before the selected factory's real
`run_exclusive_sync` boundary (`async_unit_of_work.py:693`), which can acquire
native publisher custody without a UoW `__aenter__`. Record its actual entered
task/invocation and native worker completion; the task-exit gate also rejects
that task's incomplete publisher/native custody. Do not mistake an empty UoW
list for proof that an exclusive operation released its resources. Capture
callbacks on a native worker thread record identities and chain real custody;
they do not perform foreign-thread closes or independently replace owner cleanup.

The root task made by real `asyncio.run` predates the loop guard. Register it
explicitly and put its final gate in the actual phase coroutine. For installed
probing, scope delegating observers around `_build_installed_access` and
`_InstalledAccess.close`: enter before original construction; on construction
failure prove original production cleanup or hold on that same probe task;
after real access close prove release or hold before returning to `probe()`.
The pinned probe source has no further resource work after access close. Do not
replace `_run_without_active_loop`, `asyncio.run`, `Runner`, the evidence probe,
factory class identity, or genuine storage cleanup.

Raw fixture-owned synchronous SQL uses `owned_connection` and the v2 capture
chain. Its final proof calls the same synchronous hold on its original thread
if release is incomplete, before the enclosing fixture/finalizer unwinds.
Partial constructor observations must root the receiver before resource
allocation; a constructor-return hook alone cannot certify partial failure.

Restore the selected-loop task factory and phase observers only after genuine
phase release and no surviving phase task. On unresolved hold they remain in
place until OS process termination. Before normal phase exit prove all tasks
created during the phase are actually done; do not invoke Runner cancellation
to make that assertion pass. Remove the current failure fallback's blanket
`all_tasks()` cancellation in favor of existing actual runtime/media shutdown
paths and explicitly owned child joins. An unclassified survivor is nonpassing.

## Concrete normal and failure paths

| Path | Required behavior and result |
| --- | --- |
| Normal one-turn completion | Real fixture setup, separate activation/probe/timer/turn loops as applicable, actual graph cleanup, detached readback and teardown; each phase released; watchdog joined; normal W exit; actual W/G reap; `PASS_RELEASED`. |
| Functional/oracle assertion fails, cleanup succeeds | Preserve the primary; complete genuine owner cleanup and phase proofs; pytest reports failure; W exits nonzero normally; G/D reap; `FAIL_RELEASED`. Do not claim the conversation passed. |
| Existing timer injected retention | Preserve intermediate exact-owner, retry-count, held-lease, no-downstream-cleanup and unchanged-data assertions. Independent snapshot closes only its own connection. Remove fault in the same task's existing `finally`, recover the exact original, stop runtime, prove final release; a passing negative test may then yield `PASS_RELEASED`. |
| Final release fails or partial custody cannot be proved | Same-stack hold; G sends SIGKILL to its exact unreaped child, then `waitpid`; `FAIL_UNRESOLVED_KILLED_REAPED`. Retained objects never become “released.” No next case/phase. |
| Worker body or genuine shutdown hangs | G's fixed deadline kills/reaps W without asking Runner to cancel anything; `FAIL_TIMEOUT_KILLED_REAPED`. No claimed release proof. |
| Worker crashes/exits without final proof | G records actual exit/reap, reports `FAIL_ABNORMAL_REAPED`; zero exit still cannot pass. Preserve artifacts. |
| D exception, interruption or control-pipe closure | D's `finally` requests abort and retains G handle; G independently treats EOF/invalid control as abort, kills/reaps W, records failure, exits. If D lives it reaps G; if D died, OS adoption of G is not reported as a D-observed reap. |
| D becomes unresponsive without closing its pipe | G's independent deadline still kills/reaps W. No heartbeat from W extends the deadline. |
| G fails/dies before confirming W reap | D must not first reap G and then signal a potentially reused group ID. While still owning its unreaped leader, signal the exact group with SIGKILL, then wait/reap G. W reap is unconfirmed: `FAIL_SUPERVISOR_REAP_UNCONFIRMED`, never killed-and-reaped success. |
| Kill permission error, wait timeout, malformed report or failed guardian write | Attempt only bounded cleanup of the exact still-owned process/group; record `FAIL_CONTAINMENT_UNCONFIRMED`; no PASS, retry, arbitrary PID signalling or artifact deletion. Surface the unresolved process condition to ROOT. |

For D's exceptional group fallback, avoid `Popen.poll()`/`wait()` reaping the
leader before the signal. Normal G reports only after it reaped W; D then waits
G with no further group signal. A reported PID from an unauthenticated/invalid
frame never becomes a kill target. G similarly does not signal W after its own
successful `waitpid`; PID reuse cannot expand the cleanup target.

W starts one daemon liveness thread before pytest/native imports, watching only
G's private lease descriptor and a private normal-stop signal. If G disappears,
it sends SIGKILL to **its own process**, without Python cleanup or signalling
any reported PID. On genuine normal completion it is explicitly stopped and
joined before W exits; join failure is terminal/nonpassing. This covers loss of
G when D cannot perform fallback, subject to the stated scheduling limit below.
It is not a substitute for G's external deadline/kill authority.

Do not catch SIGTERM/KeyboardInterrupt by calling asyncio cancellation as a
containment mechanism. D/G aborts use SIGKILL for unresolved W. Worker-level
unexpected signals either produce a normal fully-proved failure or an abnormal
nonpassing process result; they cannot turn missing release into a pass.

## Temporary data and diagnostic ownership

D creates one fresh mode-0700 directory under the approved temporary root,
records its device/inode/owner, and opens control/status/log files exclusively
with no symlink following and mode 0600. Keep controller evidence outside the
empty `case/` directory passed as pytest's private `--basetemp`; pytest must never
be pointed at a reused or broad directory. W creates only the real private
account layout and synthetic package/resources/databases below this case root.
No installed database, installed ownership directory, real Keychain, home
configuration or robot state is read to prepare the worker.

Limits: 512 MiB combined run scratch; 2 MiB per stdout/stderr log; 128 KiB total
protocol/status evidence. G checks growth every 50 ms without following symlinks
and kills on excess; W has a 32 MiB per-regular-file limit as a secondary bound.
The aggregate/log checks are monitored thresholds, not atomic filesystem quotas;
short overshoot between checks is possible and never accepted as a passing run. Logs
are private diagnostics, not content-free public proof. Never include exception
args, transcript, PCM, SQL values, credential bytes or private paths in frames.
G/D public summaries use fixed result codes, case/phase IDs and counts only.

G maintains an append-only private status record using its inherited descriptor;
it can record W's actual termination even if D dies. D writes the final result
only after its own validations. A partial status file, missing fsync or missing
terminal record is incomplete evidence, never inferred success. Record source
manifest digest, selected case, interpreter identity and packaged resource
digests; those describe the exact offline run, not current installed evidence.

Do **not** automatically delete DB/WAL/SHM, lock paths, logs or the run directory,
on either success or failure. W's genuine `close`/`dispose` remains required;
retained files are not retained native handles. After confirmed process death,
artifacts remain available for review. Later removal is a separate exact-target
operation; no finalizer unlinks storage to conceal incomplete release. Parent
death or unconfirmed containment leaves the entire directory untouched.

## Exact minimum implementation surface

Six files, no production-source changes and no scenario-runner refactor:

1. **New `scripts/run_home_ptt_rehearsal.py`:** home-only allowlisted driver,
   stdlib guardian/bootstrap, bounds/pipe schemas, kill/reap and status output.
   Single case per command. No arbitrary module/command execution option.
2. **New `tests/fixtures/home_ptt_worker.py`:** worker entry/plugin, live arm
   capability, watchdog, scoped custody and phase/task-entry/exit gates,
   synchronous terminal hold, same-thread raw ownership adapters. Keep these
   test-only; do not expose an application API.
3. **Modify `tests/integration/test_installed_guest_ptt_offline.py`:** exact
   private layout; outer custody before migration; v2 raw setup/readback ownership;
   exact installed alias/partial-allocation observations; phase gates; replace
   blanket failure cancellation; unavailable-row/no-positive-file assertions.
4. **Modify `tests/integration/test_installed_guest_ptt_timer_isolation.py`:**
   explicit phase-root gates and expected transient-retention scope, preserving
   all existing fault removal, same-task recovery and exact assertions.
5. **New `tests/unit/testing/test_home_ptt_worker_protocol.py`:** pure parser/state
   tests and stdlib-only real child-process protocol probes; no SQLCipher/Core
   imports for driver/guardian tests. Deliberate abrupt-parent probes use an
   additional test controller only to observe/reap processes, not runtime graph
   ownership.
6. **New `tests/integration/test_home_ptt_worker_custody.py`:** selected synthetic
   native negative probes for each terminal boundary, run only through this
   supervisor, plus unchanged-graph/task-identity assertions. These tests may
   expect containment of a deliberately failing child; the child rehearsal
   result remains explicitly nonpassing even when the protocol test passes.

An additional file/source modification is a review checkpoint, not permission
to expand this list automatically. In particular, if the selected production
graph requires a legitimate direct-Task SQL owner, first specify a narrow
same-task wrapper at its real spawn seam or revise this design. Do not silently
add a global `asyncio.Task`/Runner patch to make the harness pass.

## Required tests before accepting any rehearsal result

Protocol tests must demonstrate: valid normal exit; ordinary failed-but-released
exit; partial/duplicate/out-of-order/forged/oversized frames; zero exit without
proof; worker death before and after ready; abort before and after arming; D
exception/SIGKILL/pipe EOF/unresponsiveness; G early death; fixed timeout; output
and scratch bounds; kill permission and reap failure; no signalling after reap;
no arbitrary-PID target; child process escape/network denial before effect;
normal watchdog join and guardian-death self-termination; no artifact deletion.
Do not use a network listener to test this protocol's transport—it is pipe-only.

Task/custody tests must demonstrate:

- Same actual Task/context/name/result and exact cancellation/exception through
  the delegating task guard; no extra cleanup tasks or altered retry counts.
- Real selected child original failing terminal release stops before the child
  task completes, enclosing phase returns, Runner teardown starts, observers
  restore, or a later native-open sentinel runs. Check sentinels from the
  outside only after kill/reap; do not inspect/reopen the failed native DB.
- An unregistered direct-Task SQL owner is stopped before real `__aenter__`;
  a task with no SQL owner still completes through its genuine owner lifecycle.
- Fixture raw `owned_connection` exhausted close; partial access/factory
  construction; installed probe final close failure; timer final recovery still
  failing; factory shutdown blocked; Core release unproved; media child left
  pending. Each produces the correct nonpassing containment outcome, not pass.
- Every existing six-way transient timer case still removes its injected fault
  and recovers in the original task, including released independent snapshots
  while another original is retained. No permanent latch at intermediate failure.
- No registry clearing, manual foreign original close, native handle replacement,
  fake terminal flags, fabricated lease release or blanket pending-task cancel.

After protocol/native-boundary tests are reviewed, the shortest first positive
target is exactly:
`tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities[empty]`.
Run it in its own worker; retain genuine consent/budget/SDK/audio/receipt/timer
profile and new unavailable-ownership assertions. Then select the existing
nonempty-history, timer conflict/one-shot/persistent recovery, late-construction,
startup-timeout and EOF cases individually, never a broad inherited matrix by
assumption. Passing the empty case alone is only that scoped offline evidence.

## Uncertainties and review stop conditions

1. **Task guard compatibility is not established by source review.** Production
   uses direct Task fallbacks and task/cancellation-sensitive shutdown. Required
   tests must prove the one-Task wrapper preserves these selected paths; any
   legitimate unguarded SQL owner is a design checkpoint, not a bypass request.
2. The exact worker no-site import layout must be validated against the existing
   venv and native privacy extension without installation. Missing dependencies
   stop execution; do not enable ambient startup hooks as a fallback.
3. POSIX/macOS fork, pipe atomicity and process-group behavior must be qualified
   on the actual host. Fork is only from fresh single-threaded G. Windows and
   remote execution are out of scope.
4. No userspace protocol guarantees timely cleanup if the kernel denies kill,
   a process remains unkillable, or all supervisors fail simultaneously. The W
   liveness thread also requires scheduling/GIL progress. Such conditions are
   `FAIL_CONTAINMENT_UNCONFIRMED`, never successful containment/reap or a reason
   to delete artifacts. G's independent external deadline handles a wedged W
   while G remains alive; abrupt loss of all controllers remains an explicit
   operational limit, not fabricated proof.
5. Observation coverage must include all v2 construction/native/Core lifetimes.
   Missing observation is an unresolved failure, not evidence that no resource
   exists. The exact task-entry gate prevents a newly encountered SQL owner from
   opening native state outside coverage, but is not proof that a new production
   source path has already been qualified.

All of these are future qualification/review requirements. This document neither
claims a passing protocol nor authorizes its implementation while approval is
pending. Current installed resource validity, VPN/Reachy connection, read-only
installed inspection and attended physical/provider permission remain separate
home-play gates; this design does not broaden any of those authorities.

## Source pins

V2 contains the installed/PTT/native-source pins. Additional SHA-256 pins read
for this proposal:

```text
4212734f33a95eab749c65599066d1d005cfe4319f87e8405e1628bcd304d5c5  scripts/run_scenarios.py
ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4  tests/fixtures/search_route_entry_capture_lifetime.py
e20380c695a49ab1ddcfad4fc1ac19d6f0e742b6dc8c3ee570dca09f72a96234  tests/unit/testing/test_scenario_cli.py
3775a71a58adab5c013b9e34d8c88d46cd1663f7bb9480b0b871d4e609412653  tests/security/test_scenario_guard.py
948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d  apps/core/src/tuntun_core/services/sessions/manager.py
977cae8403194e49e468a768d26f6350679a02a206b483216e89318be18bd04f  apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7  apps/core/src/tuntun_core/bootstrap/lifecycle.py
```

Only shell source reads and Markdown `apply_patch` were used. No source edits,
Python/import/static/native/test/Git/network/installed actions were performed.
