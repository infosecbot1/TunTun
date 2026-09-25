# Passive retained-owner contract: bounded design input

Proposed APIs; none exists today. Source inspection, 2026-09-21; no tests run.
Paths below are relative to `apps/core/src/tuntun_core/`.

## One protocol

Give both real DeadlineGuards the same opaque `OperationAttachments` capability
for the already-entered execution/resource-close lease. Proposed operations:

```python
owner, ticket = attachments.retain(future, completion=False)
# completion=True atomically reserves one actual completion-processing obligation.
ticket.finish(process)  # synchronous process(scoped_attachments), exactly once
lease.finish_body()     # existing method, with changed retirement semantics
```

`retain` accepts only genuine asyncio Future/Task instances on this event loop;
use base Future descriptors for identity, loop, done state and callback operations.
It observes work; it never cancels, consumes/replaces its result, or starts work.
A Future owner is not its wrapper. `owner` is an opaque identity, not a general
permission to attach more work. `ticket` represents a specific reserved cleanup
or result-transfer obligation, not a placeholder Future keeping the entry alive.

An entry has separate `body_open`, body task association, retained records, and
terminal status. `finish_body` unbinds the lexical task and marks `body_open=False`.
An attached record remains until trusted Future completion AND every reserved
ticket has finished successfully; Future-done is a state, not release evidence.
Delete an entry only when body is closed and no records remain. That CLOSED
lease is permanently invalid for attachment; neither seal nor an old binding,
lease, owner, or ticket can recreate it. Existing suspend/resume keeps the body
open but changes task association; resuming a finished body must be rejected.

Authorization is checked synchronously on every attachment: the caller must be
the currently bound body task, an actually unfinished retained Task in this
entry, or execution inside `ticket.finish` for this entry. The latter supplies a
short-lived scoped capability to `process`; it expires on return. A plain Future
can authorize descendants only through its reserved completion ticket. Possession
of `OperationAttachments` alone is insufficient. Do not trust copied ContextVars
as task identity. A live child may attach cleanup after body exit or turn sealing;
this checks existing ownership, not `_active`, privacy permits, or `enter`.
Include retained Tasks in self-join detection, without associating the outer
session-finalizer Task merely because it once ran the lexical body.

Use an `id(future)` dictionary with a strong `is`-checked reference; never hash or
compare Futures. Duplicate retention shares one record across both guards and
supervisor sites. Each explicit `completion=True` creates a distinct ticket;
one consumer cannot acknowledge another consumer's obligation. Bound concurrent
records per lease and tickets per record (suggest 128 and 8, configurable/testable
with a fixed upper bound). Finished records/tickets are removed; stale handles
remain invalid. No unbounded history/tombstone set is needed for this registry.
Repeated attachment after record release is allowed only under another live
owner in the still-open entry; it is not revival of the released owner or lease.

Base done callback installation occurs after record insertion, before `retain`
returns. Already-done Futures still receive that callback; never eagerly remove
the record before a simultaneously requested ticket is reserved. On installation,
capacity, identity/authority, or processing failure, synchronously latch a closed
coverage-fault code and wake drain waiters. Add codes for capacity/attachment/
completion processing as needed; today's enum lacks them. Do not roll back into
apparently successful coverage. Successful drain/retirement remains impossible
after the fault. Existing guard retention and cleanup must still execute.

`ticket.finish(process)` checks the original Future is truly done and the ticket
is pending, runs the synchronous processor with the scoped capability, then
releases its obligation. A processor must attach every cleanup child before
returning. If it raises or returns an awaitable, latch coverage failure before
retirement; the real cleanup owner still owns its ordinary error handling.
For async processing, explicitly create and attach the real child in `process`.
Do not infer completion from callback registration order or an extra loop tick.

## Exact attachment order at existing owner sites

1. `adapters/openai/poc_voice.py:324–336`: after validated session admission,
   obtain the coordinator's exact binding and enter the execution/resource-close
   lease before client construction. Carry its same capability through the
   proposed ReachyLiveVoiceTurn phase handoff to pipeline construction at `:405`
   and both actual supervisor callers. `live_voice_turn.py:182` and
   `session_supervisor.py:316` must receive that identical capability, including
   authority-None composition. This protocol presupposes the earlier note's
   real resource handoff; finalizer transport close at `poc_voice.py:138` remains
   inside the execution phase and manager finish/cancel remains outside it.
2. `deadlines.py:_run_public_owned`: after the existing self-Future rejection,
   attach an incoming real Future before `_run_owned`'s first await of
   `_claim_entry_cancellation`. This covers invalid deadline/clock and discard
   exits too. Attach Future arguments at the equivalent acceptance point in
   cancel/cancel-many; `_discard` must not depend on its later `dispose` callback
   to discover an already-owned incoming Future. This is privacy observation,
   not insertion into cancellation quarantine or a change in cancellation policy.
3. Attach actual guard-created work/timer/disposal/cleanup Tasks immediately on
   creation, before their first possible escape. `work` at `deadlines.py:1211`
   remains distinct from `owned_future` at `:1196`; `_capture_asyncio_future` may
   return an error while the latter is still live. Guard internal cleanup Tasks
   need their own records so their post-body-exit attachments have real authority.
   Creation must prevent eager-task execution from outrunning attachment; either
   document/enforce a non-eager factory constraint or gate startup.
4. In `_retain:593`, always run the existing completion registration, passive
   marking and quarantine/fallback retention, even if the privacy hook fails.
   Invoke the privacy attachment hook synchronously before returning (including
   duplicate branches), latch failure, and preserve `_fallback_quarantine[id(task)]`
   for unhashable Futures. `_retain` alone is too late to cover accepted Futures.
5. `session_supervisor.py:_track:545`: attach each real Task with a ticket before
   installing its existing `settled` callback; that callback runs its existing
   terminal/error processing through the ticket. Preserve ordinary task tracking
   if attachment fails. This covers provider-close `:1713`, input-close `:2007`,
   pipeline/deadline quarantine `:2026/:2035`, and other existing `_track` users.
   Also attach `_teardown`'s bridge-close Task (`:1948`) and `_wait_operation`
   work/interrupt owners (`:1157`) before awaits; `_wait_task:1186` must attach
   its argument before creating shield.
   Retaining a shield does not substitute for retaining its underlying owner.
6. Provider creation `:645`: attach the actual provider Task and reserve its
   disposal ticket before `_register_completion_time` or `_wait_task`. Preserve
   the ticket independently of `_provider_task` being cleared. On normal success,
   transfer playback to the still-live body (`self._playback`) before discharging
   this ticket; body teardown owns its later wipe. On terminal failure, wipe then
   discharge. On pending teardown, `_register_late_provider_cleanup:1211` installs
   a callback that executes the actual wipe and pointer clearing inside this
   already-reserved ticket. A done callback registered earlier cannot outrun it.
   If late callback installation fails, latch failure and leave cleanup owned;
   do not acknowledge the ticket or discard the ordinary late-cleanup path.
7. Bridge `release_late_close:1926–1940` needs a separate reserved ticket before
   its callback is installed; its `_track` ticket cannot acknowledge both.
   Apply this rule to any completion processor that retains data or can spawn
   cleanup. Guard `record_completion` bookkeeping must also finish under a
   ticket when relied upon as cleanup evidence; its swallowed errors must latch
   coverage failure. Never register quarantine observation as its own child.

## Decisive tests and remaining limits

- Close body and seal with an actual pending child; completion dispatch attaches
  a blocked cleanup child. Drain stays pending across the handoff, then succeeds
  only after child completion and processing. Old owner/ticket/lease reuse fails.
- Queue provider completion before late-wipe callback registration, finish body,
  and assert final drain sees zeroed PCM. Also test the normal playback transfer
  to body ownership; early automatic wiping must not corrupt successful playback.
- Across each real guard, incoming unhashable Future outlives an errored/completed
  relay and canceled shield. Preserve fallback quarantine; registry dedupes by
  identity. Inject base-registration failure, hook failure, and tiny capacities;
  original cleanup runs and drain never reports success, even after late settling.
- Duplicate retention across both guards plus two processing tickets releases
  only after both processors. Test already-done input, processor-created child,
  processor error, wrong-loop/stale authority, and retained-task self-join.
- Verify factory-to-both-guards capability identity with real composition and
  scripted ports; wrapper-only tests do not establish genuine ownership.

Capacity defaults and eager-task policy need implementation evidence. A leaked
ticket deliberately blocks drain; no timeout may silently release it. This is
passive coverage, not prompt cancellation or proof of arbitrary unregistered
callbacks. Execution handoff/abandonment and cancellation-request placement stay
with the parent design; this note does not redesign them or claim existing APIs.
