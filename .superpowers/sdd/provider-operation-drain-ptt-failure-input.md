# Installed offline PTT failure: bounded cause input

2026-09-21. Source trace only; no source/test edits or test execution. The root's
v1 gate remains unresolved: 749 passed / 1 failed, 221.66 seconds overall;
installed guest PTT failed in 11.381 seconds. Its subsequent isolated pass and
the diagnostic 750-pass gate (87.52 seconds) do not identify or fix the cause.
This note does not reinterpret that failure as the older SESSION_TIMEOUT
assertion. Paths below are relative to `apps/core/src/tuntun_core/` unless stated.

## What the exact notes establish

The error raised at `adapters/reachy/production_ptt.py:464` is a cleanup error
selected after `_run_turn`'s try/except, rather than necessarily the exception
thrown by the supervisor itself. `_cleanup_turn:538–601` executes, in order:

1. `live_voice.finalize(outcome)`, translating ordinary exceptions into a new
   `ReachyTalkError` and discarding the original exception details.
2. `bridge.close()`, which may create that primary error if finalization did not.
3. `safety_binding.__aexit__()`, which emits **additional live PTT safety release
   failure** only when a primary cleanup error already exists and this release
   independently raises.

That exact additional note is stronger evidence than the generic ReachyTalkError.
`ReachyLivePttSafetyAuthority._release:233–279` never consults the operation
registry. It fails on an earlier close-task creation failure, failure/cancellation
of its actual close task, failure of `_safety_receipt_from_ptt:624–646`, or failure
to insert the retired bridge in its WeakSet. The real `SshPttBridge` has stable
ordinary object identity/hash, making the WeakSet path a lower-priority hypothesis
for this fixture. Do not categorically rule it out from the flattened exception.

Receipt validation rejects missing/wrong-type outcome, CLEANUP_INCOMPLETE,
missing/wrong-turn/wrong-type receipt, or any incomplete safety bit. Importantly,
SESSION_TIMEOUT *with a complete matching receipt* passes this validation. Thus
an early startup timeout alone is insufficient to explain the additional note:
it must also lead to missing/invalid physical receipt proof or a close failure.

A registry-only failure with a successfully closed bridge and complete matching
receipt does not produce this safety-release note. Concurrent registry and
physical-proof failures remain possible; the available v1 output does not
exclude them.

## How one physical-proof failure yields all reported symptoms

`adapters/openai/poc_voice.py:130–161` closes the provider client, then calls
sessions.finish for COMPLETED or sessions.cancel otherwise. The installed factory
receives real admission.sessions at
`bootstrap/installed_live_cloud_production.py:794–806`, and its safety binding
delegates to the same live PTT safety authority (`poc_voice.py:304–312`).

Coordinator `_retry_reachy_safety` (`services/sessions/turn_coordinator.py:785–838`)
calls `stop_all`, which creates/reuses one shielded bridge-close task
(`production_ptt.py:147–172`). It revalidates the bridge receipt after close;
retries do not manufacture a new receipt. Exhaustion supplies closed failure
codes such as `reachy:error:ReachyLivePttSafetyError:1` or `reachy:timeout:1`.

The coordinator safety barrier rejects unsuccessful safety at `:663` before
reporting `operation_error` at `:673`. Consequently, absence of
`provider_operations:unproven` in the safety record does NOT establish operation
health when physical safety also failed. The new diagnostic's independent
operation fault/count fields are necessary. A zero count alone also does not
establish registry health: a latched coverage fault can coexist with zero entries.

The guest session owner (`bootstrap/live_voice.py:168–219,413–459`) attempts
manager cleanup and terminalizes durable ownership on failure. It can translate
the coordinator error into `PermissionError(live_voice_session_persistence_required)`.
The adapter finalizer propagates that, and `_cleanup_turn` flattens it into the
primary ReachyTalkError. The safety binding release then awaits/revalidates the
same failed bridge close, adding the observed safety-release note.

Finally `bootstrap/managed_live_cloud.py:227–249` calls
`admission.sessions.close_context()`. A terminal guest owner returns its pending
successful-cancel acknowledgment (`live_voice.py:221–226`); unsuccessful
terminalization leaves it false. The managed layer then raises RuntimeError for
context cleanup incomplete, attaching **managed live cloud cleanup failed:
RuntimeError** at `:292–301`. Alternatively active-context rejection or
production.stop can supply RuntimeError. The note identifies only its type, not
which branch. This final note therefore need not be a third independent bug.

## Falsifiable hypotheses in priority order

**H1: bridge receipt/ACK/close proof became incomplete.** The shared
`adapters/reachy/ssh_ptt.py` bridge records CLEANUP_INCOMPLETE on an unaccepted
SAFETY_ACK (`:162`), incomplete receipt (`:324–328`), receipt wait timeout/EOF/
frame failure (`:279–298`), or process close failure (`:246–258`). Those paths
explain the safety-release note and ensuing manager failure with a healthy
registry. Capture bridge outcome, receipt-present/turn-matches/complete booleans,
and close-task state at the original cleanup failure, before release clears its
binding. Complete receipt plus non-incomplete outcome and successful close task
falsifies the receipt branch at that observation point.

**H2: edge startup deadline expires while live factory open is still running,
then cleanup/ACK also fails.** Production connects the bridge at
`production_ptt.py:375–386`, then awaits live factory.open at `:406`; only after
that does the core supervisor start at `:429`. The offline boundary
(`tests/fixtures/offline_reachy_ptt.py:300–317`) starts the real ReachyPttSession
task immediately at connect. The edge starts its own five-second handshake
deadline before receiving SESSION_OPEN (`apps/edge/src/tuntun_edge/poc/reachy_ptt.py:2318–2370`).
Factory admission/client/context setup can therefore consume edge startup time
before the core's independent five-second handshake begins. This is a concrete
ordering risk, not evidence that it occurred in v1. The diagnostic needs edge
run-start time as well as voice_open/return and first SESSION_OPEN. An edge
timeout/error before first SESSION_OPEN supports H2; a timely SESSION_READY
followed by playback refutes the pre-open version. A later five-second absence
of accepted core frames can independently trigger the edge heartbeat watchdog
(`reachy_ptt.py:1957–1988`). Elapsed test or suite duration proves neither case.

**H3: registry coverage failure and/or outstanding body also occurs.** Inspect
the new diagnostic's fault and entry count, and take a snapshot immediately before
the coordinator calls drain.wait, not only after managed cleanup. Any fault or
pending body is real independent evidence requiring investigation. With physical
safety failing, coordinator failure-code precedence may conceal it. A successful
drain plus no latched fault at the barrier falsifies this hypothesis for that run.

**H4: close-task failure independent of receipt.** The offline
`InMemoryPttProcess.close:232–241` awaits the real edge task. An edge exception,
task cancellation, or bridge/process-close exception can poison the bridge
outcome, even if an earlier receipt was complete. Record only task
pending/done/cancelled, exception type, and bridge outcome transitions. A done,
successful close task excludes this branch; a complete receipt alone does not.

## Smallest deterministic next probes

First use a two-arm unit composition with the real PrivacyOperationTracker,
TurnCoordinator, ReachyLivePttSafetyAuthority, and `_OpenAITurnFinalizer` /
`_cleanup_turn`, plus existing in-memory budget/session and bridge fixtures.
No installed database, provider, SSH or clocks are needed for this classifier:

- Arm A: bridge.close succeeds, outcome COMPLETED and exact complete receipt;
  intentionally latch a closed registry coverage fault before finish. Expect
  coordinator operation-proof failure, primary finalizer error, but **no**
  additional safety-release failure.
- Arm B: empty healthy registry, bridge.close succeeds but outcome
  CLEANUP_INCOMPLETE (or missing receipt). Expect Reachy safety failure and the
  additional safety-release note. Also show SESSION_TIMEOUT with complete receipt
  passes safety validation, so timeout and missing proof remain distinct.

This verifies classification of the observed note; it does not reproduce v1's
initiating defect. To test H2 specifically, use the real offline boundary and
ReachyPttSession with its clock replaced only in the test by an event-controlled
monotonic clock. Hold factory.open on an Event after bridge connect, wait until
edge run has registered its handshake deadline, advance that clock beyond the
actual deadline, and wait for edge timeout/cleanup before releasing open. Retain
the real core supervisor/bridge and record whether receipt and accepted ACK
complete. Do not lower production timeouts or use a wall-clock sleep as the
condition. If this generates only SESSION_TIMEOUT with accepted complete cleanup,
H2 alone cannot explain v1 and a second receipt/ACK/close failure is required.
Then gate the edge-to-core safety receipt or ACK commit with an Event in a
separate arm to demonstrate the exact additional failure needed.

The existing diagnostic packet already captures controls, edge outcomes,
coordinator safety codes and registry fault/count. The smallest added evidence
for a naturally recurring failure is: edge run-start; supervisor return enum;
bridge final outcome and receipt booleans; safety close task terminal state and
exception type; registry state immediately before drain; and which managed
cleanup stage supplies RuntimeError. Keep this as test-boundary instrumentation,
without exception arguments, PCM, transcript, credentials or receipt contents.

No reproduction was run in this delegated task: a passing repetition would not
distinguish these hypotheses, and deterministic clock/phase injection requires
a new test that this read-only commission does not authorize editing. The
specific next probe above is more informative than another focused repeat.

## Subsequent authorized scratch classifier: actual result

The root subsequently commissioned the bounded classifier (not the edge clock
probe). Added only `.superpowers/sdd/test_ptt_safety_failure_classification.py` and
this appendix. It uses actual PrivacyOperationTracker, SessionManager,
TurnCoordinator, ReachyLivePttSafetyAuthority, OpenAITurnTransport,
_OpenAITurnFinalizer, ReachyLiveVoiceTurn, and _cleanup_turn. Existing synthetic
budget/bridge/receipt and fake pipeline fixtures supply ports; no cleanup,
coordinator, drain or finalizer logic is mocked. No pipeline execution, SQL,
provider, SSH or installed resources are used.

First direct invocation failed collection because the scratch directory does
not inherit the tests package import path (`ModuleNotFoundError: tests`); no
scenario ran. Corrected invocation without editing product or test configuration:

`PYTHONPATH=. .venv/bin/pytest -q -s .superpowers/sdd/test_ptt_safety_failure_classification.py`

Terminal result: **3 passed in 1.06s**, exit 0 (session 22877). Initial collection
handle 10554 also terminal, exit 2. No processes remain running.

| Injected scenario | Actual owner state | Exact additional notes | Barrier failure code | Retained turns / operations |
| --- | --- | --- | --- | --- |
| Registry SOURCE_CLOSE_UNPROVEN fault, valid COMPLETED bridge and complete receipt | SAFETY_BLOCKED; manager retains active turn | none | provider_operations:unproven | 1 / 0 |
| Healthy registry, bridge CLEANUP_INCOMPLETE with otherwise complete matching receipt | SAFETY_BLOCKED; manager retains active turn | additional live PTT safety release failure | reachy:error:ReachyLivePttSafetyError:1 | 1 / 0 |
| Healthy registry, SESSION_TIMEOUT and complete matching receipt | IDLE; manager releases active turn | none; cleanup returns no error | none | 0 / 0 |

All scenarios assert one real transport client close, authority binding removal,
no registry waiters or operation bodies, zero manager in-flight operations, and
no remaining newly owned tasks before asyncio.run teardown. Failed cases retain
the genuine blocked logical owner; the diagnostic does not fabricate recovery
or clear its tracker state. All waits have explicit bounds; failure-only task
cleanup is separate from the success assertions.

Observed reconciliation counts were respectively 0, 1, 1. The physical-proof
failure case reaches reconciliation with a healthy empty drain before the
coordinator's later `safety_verified` rejection; it still remains SAFETY_BLOCKED
and does not release the turn. This records actual current ordering, not approval
of a broader safety claim or a proposed change.

The classifier confirms that the v1 additional safety-release note distinguishes
physical proof failure from a registry-only fault, and that SESSION_TIMEOUT
alone does not imply unsuccessful safety release. It does not identify what
made v1 physical proof fail, rule out a concurrent registry problem, exercise
managed SQL guest cleanup, or constitute a fix. The original v1 failure remains
unresolved; startup/receipt/ACK causation still needs the independently traced
edge-clock probe or original-failure telemetry.
