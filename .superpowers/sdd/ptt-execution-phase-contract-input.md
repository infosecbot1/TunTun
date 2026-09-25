# PTT execution phase and cleanup-request contract

Bounded design input, 2026-09-21. Proposed APIs below do not exist today.
Source inspection only; no implementation, tests, or live actions performed.
Paths are relative to `apps/core/src/tuntun_core/`; retention/ticket semantics
remain those of `ptt-retained-owner-contract-input.md`.

## Concrete choice: same-task ownership through resource close

Use one proposed `PttExecutionPhase`, carried as `ReachyLiveVoiceTurn.execution`.
The factory enters its operation lease immediately after validated admission
(`adapters/openai/poc_voice.py:324–336`), before client construction at `:338`.
Resolve the exact `require_active_turn` binding, never admit another binding.
The phase records the actual current Task, loop, binding, lease and transport.
Its states are FACTORY -> READY -> RUNNING -> CLOSING -> CLOSED; failure may
go from FACTORY or READY directly to CLOSING. No suspension on factory return.

Proposed minimal surface:

```python
phase.begin_execution()                     # READY -> RUNNING, once, same Task
phase.attachments                          # shared opaque capability
phase.bind_supervisor(supervisor, turn_id)  # once, initialized exact supervisor
await phase.close_execution()              # resource close, then body exit
await live_voice.finalize(outcome)          # session release; requires CLOSED
```

`begin_execution`, binding and close check actual Task identity and loop, not
ContextVars. Repeated begin, another Task, or another supervisor is rejected
without releasing the original body. Close is idempotent after CLOSED; there
is no API to reopen or retry transport after CLOSED. Only session-release
retry retains the present finalizer's idempotency policy. This deliberately
rejects cross-task factory-return consumption; both genuine callers use the
same Task today. A future transfer API needs an explicit checked one-shot
recipient and abandonment protocol; `suspend_body/resume_body` alone is not it.

Keep the body associated with the factory caller while the returned resource
is unconsumed. Dropping the object, omitting close, or returning from that Task
cannot drain: the entry remains and the existing owner-exit callback latches
`OWNER_EXIT_WITH_OPEN_BODY` (`services/privacy/operation_lifetime.py:313–345`).
Do not add a GC finalizer or timeout which silently finishes this body. Explicit
close from READY is the abandonment cleanup path, followed by `finalize(None)`.

## Exact caller and finalizer changes

- At production `adapters/reachy/production_ptt.py:410`, assign the candidate,
  then begin execution before clock validation, input creation and supervisor
  construction. Pass the phase to the constructor at `:420`. In its outer
  `finally:446`, close execution in this SAME caller before invoking
  `_run_turn_cleanup_uninterrupted:447`. Preserve existing error aggregation.
  That helper creates another Task at `:487/:503`; `_cleanup_turn:549` may keep
  calling `finalize`, because resource ownership is already closed/unbound.
- At simulated `poc_voice.py:477`, begin before clock validation and the awaited
  bridge spawn at `:480`; pass the phase at `:486`. Its `finally:503` closes
  execution before `finalize:506`. Failed bridge spawn and constructor/run
  startup failure therefore still close the factory-owned transport.
- Feed the same `phase.attachments` into pipeline construction at
  `poc_voice.py:405`, pipeline guard `services/poc/live_voice_turn.py:182`, and
  supervisor guard `services/poc/session_supervisor.py:316`. Installed wiring
  must require it even when native privacy authority is None. Explicit local
  fake composition can retain a separate no-registry mode; it is not proof of
  installed coverage. Update the returned-turn protocol and affected fakes.
- Move `_OpenAITurnFinalizer.finalize:138` transport work into phase close.
  Preserve its order: supervisor run/teardown, final transport close attempt,
  session finish/cancel. Supervisor cleanup may already have called transport
  close (`session_supervisor.py:1704`); the final phase close still uses the
  existing `OpenAITurnTransport` lock/idempotency behavior (`poc_voice.py:98`).
  Cache close outcome and the registration's seal-requested bit. Session success
  requires completed outcome, successful close and no request; otherwise cancel.
- Close must withstand repeated caller cancellation: start and attach a real
  transport-close Task under the still-bound body, shield and observe it to
  completion, preserve cancellation for the caller, then synchronously remove
  the request registration and `finish_body`. Task creation failure must close
  its coroutine and use a defined same-task close fallback, or latch coverage
  failure; it cannot skip close. Failed/unproven resource closure latches
  `SOURCE_CLOSE_UNPROVEN`; body exit does not turn that into successful drain.
  Retained children can outlive body exit under the separate retention contract.

Never register the production cleanup/finalizer Task as a retained child or
coordinator tracked task. The manager checks the ORIGINAL requester before
spawning session operations (`services/sessions/manager.py:213/:273`); coordinator
also checks (`turn_coordinator.py:415/:429`). Closing/unbinding before either
call avoids self-join without weakening those checks. A retained child must
never initiate session finish/cancel itself.

Factory errors after admission follow the same close/unbind sequence BEFORE
existing `_cancel_open:438`. Binding/entry/registration failure creates no client
and then cancels the admitted turn. Invalid admission keeps current rejection
cleanup (`:329–335`). `sessions.open` rejection precedes ownership and stays with
manager admission cleanup (`manager.py:207`); do not invent an admitted handle.
If client creation returns an object which cannot be wrapped/closed, latch
unproven closure; current `transport is None` must not silently prove cleanup.
Resources allocated internally by a client factory that raises remain that
factory's contract, not something the phase can discover.

## Identity-bound request, preserving the Reachy-first barrier

Add synchronous `SessionManager.register_ptt_cleanup(binding, request)` forwarding
to a coordinator-owned, single-slot registration. It verifies exact active
`_operation_binding is binding` and returns an opaque disposable registration;
removal compares registration identity. No UUID-only replacement or late new
registration after seal. Factory registers `phase.request_cleanup` immediately
after lease entry, before construction. The phase latches requests until a real
initialized supervisor binds; thus simulated bridge-spawn awaits have no gap.

In supervisor `run`, after initialization through `:367`, inside its existing
try and before its first await, bind the exact supervisor. Apply any pending
request before `_run_turn`; preserve required writer/reader cleanup machinery
but do not start provider/capture work after a pending request. Proposed
`request_cancel(turn_id=...)` checks initialized identity, is idempotent, latches
CANCELLED and trigger time, closes normal-output admission and sets interrupt.
Respect stronger existing signals and finalizing/ended state. It must create
no Task: current `_set_signal:1639` also spawns lane cleanup at `:1657`, so do not
call it wholesale from the coordinator Task. Factor its synchronous CLEANUP
latch, leaving lane cleanup with existing `_cleanup:1725` and normal run unwind.
The existing `_raise_interrupt:1226` maps this state into cleanup. No callback
cancels provider Futures, invokes sessions.cancel, or runs `_cleanup` itself.

At coordinator seal (`turn_coordinator.py:440`; normal finish also `:421`),
snapshot/latch the exact registration as requested, but do not deliver yet.
In `_run_cancellation_barrier`, deliver synchronously after the successful
first-attempt-start check at `:583–593`, immediately before tracked cancellations
at `:595`. This preserves `_invoke_reachy_stop:837–839` beginning the first stop
attempt before requesting provider cleanup; it does not require a successful
Reachy receipt first. If phase close disposed the captured registration, skip
delivery only because that exact phase has completed resource close/body exit.
Registration/delivery failure latches coverage failure and a barrier failure
code while still allowing existing safety/join work; it cannot permit drain,
reconciliation (`:622–648`) or retirement. Safety task startup failure retains
the existing blocked result, without pretending the cleanup request was sent.

## Decisive focused regressions and scope

1. Real factory + both runners: exact capability identity; success blocks in
   final transport close; sealed drain stays pending; manager release has no
   self-join, including production's separate cleanup Task and authority-None.
2. Wrong-task/double begin, unconsumed return, creator Task exit, clock mismatch,
   bridge spawn and supervisor construction failure: cleanup or explicit fault,
   never empty successful drain. Include both close-task creation failures.
3. Cancel during simulated bridge spawn, before provider startup, during provider
   wait and during final close: first Reachy attempt precedes request, supervisor
   cleanup remains single-owner, repeated/stale callbacks cannot affect a new turn.
4. Unproven close, request callback failure, omitted close or a live retained
   child prevents reconciliation/release. Cancellation racing completed playback
   selects cancel; proven cleanup may release. Retry starts no transport work.

Same-task restriction, phase placement and task-free request are bounded API
choices in the commissioned ownership integration. They do not authorize new
provider work, new cancellation owners, earlier-than-Reachy cleanup, bypassing
drain, or automatic recovery. Those would be material authority changes.
