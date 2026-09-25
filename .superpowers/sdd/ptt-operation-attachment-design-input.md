# PTT operation attachment: bounded design input

Status: read-only source trace for the next commissioned increment, 2026-09-21.
This is not implementation, acceptance of the connected AttemptRunner increment,
or completion of PTT/search/global privacy coverage. No tests or live actions were
run for this note. Line references describe the checkout at inspection time; source
paths below are relative to `apps/core/src/tuntun_core/`.

## Actual lifetime and the extra transport gap

`services/poc/session_supervisor.py:337–487`, `CorePttSessionSupervisor.run`, is
the concrete existing non-finalizer owner region. It initializes the turn, starts
children, awaits `_run_turn`, awaits cancellation-resistant `_cleanup` through
`:489`, and unconditionally awaits `_teardown` through `:438–453`. It does not call
SessionManager.finish/cancel. Its lexical execution remains live when the provider
task created at `:645` finishes and is cleared at `:706`, and when `_cleanup:1704`
later creates provider-close work and `_teardown:2019–2038` creates pipeline and
deadline quarantine observation. Registering only `_collect_playback:953` misses
that real interval. Registering the lexical `run` body is not registering the
whole task until task completion: remove its task association before returning
to the adapter finalizer.

There is a further concrete gap: normal `_run_turn:603–734` does not invoke
`_cleanup`. `_teardown` closes the bridge and input and observes pipeline work,
but does not close the provider transport. `adapters/openai/poc_voice.py:138`
therefore calls `transport.aclose()` in `_OpenAITurnFinalizer.finalize`, before
the manager finish/cancel at `:145/:149`. A plain supervisor-body lease cannot
claim coverage for this normal-success transport close. Creating a fresh close
lease there is insufficient: concurrent coordinator cancellation may already
have sealed the turn. Retrying a failed close there also creates new work after
supervisor exit. This must be explicitly resolved, not hidden in a statement
that finalization is only bookkeeping.

## Three bounded approaches

1. **Recommended: explicit execution-and-resource-close phase, followed by the
   existing session-release phase.** Use the actual `supervisor.run` lexical
   region as the inner lifetime, but keep its caller's operation body live
   through the already-existing transport-close stage, ending before *any*
   manager finish/cancel call. Split `_OpenAITurnFinalizer`'s transport stage from
   its session-release stage and call that stage from the execution phase's
   `finally`, including supervisor construction/start failures after successful
   factory open. The production caller at `production_ptt.py:420–429` and the
   simulated caller at `poc_voice.py:480–489` share that phase via the factory's
   `ReachyLiveVoiceTurn` handoff (`production_ptt.py:61`). This introduces an
   explicit phase contract but preserves the existing ordering of supervisor
   cleanup, transport close, and session release. It never tracks the outer
   finalizer task or awaits its own drain. Proposed helper/method names must be
   chosen in implementation; no such execution-phase API exists today.
2. **Supervisor owns all provider close.** Put the parent entirely inside
   `supervisor.run`, add provider close to `_teardown` on success as well as
   failure, and make post-supervisor finalization consume the already-attempted
   close outcome without retrying it. This is a smaller parent boundary but
   changes when provider close is attempted relative to edge teardown and needs
   separate pre-supervisor failure cleanup. A finalizer retry would invalidate
   the proof. Prefer approach 1 because the present ordering is already visible
   in the adapter and need not move into the PTT protocol engine.
3. **Provider child plus separate cleanup leases.** Enter a provider lease,
   finish it, then enter leases in `_cleanup`, `_teardown`, and transport close.
   Reject this as a complete solution: there is an empty registry interval and
   `enter` rejects after sealing. A fake unfinished Future or allowing lease
   resurrection only disguises the missing owner. Pre-registering those leases
   before startup is effectively an explicit phase handoff with more states.

Approach 1 still needs a precise open-to-execution handoff. Immediately after
`sessions.open` returns and admission is validated (`poc_voice.py:324–336`),
resolve the exact binding and enter before client/provider construction. Keep
the real resource owner across the returned `ReachyLiveVoiceTurn`, using an
explicit one-shot handoff if execution crosses tasks. Current lease
`suspend_body/resume_body` provides execution-association mechanics, not a full
abandonment protocol. A retained factory-created transport resource is the
reason for this ownership, not a fabricated pending Future. Failure to consume
or explicitly finalize the handoff must block drain/retirement; it must not
silently finish on factory return. Whether to require same-task production use
or allow a checked one-shot cross-task handoff is an implementation decision.

## Retained real futures and the registry extension

Current `services/privacy/operation_lifetime.py:46–84,149–154` has only lexical
body state; `finish_body` deletes the entry unconditionally. There is no passive
retain API. The next increment needs separate body-finished and retained-child
state: closing the lexical body removes its task association, but the entry
remains until all actual retained work and required completion processing have
finished. The closed-at-zero entry must never become attachable again.

The parent may attach descendants after turn sealing for cleanup of its already
owned work; this is not new operation admission and must not call `enter` or
require an active privacy permit. A still-live retained owner may spawn cleanup
after the lexical body exits. Therefore a flat public `retain(future)` on an old
lease is too weak: attachment then needs evidence of a currently retained owner,
or must conservatively latch coverage failure. Do not authorize arbitrary late
work by possession of an old TurnBinding. Deduplicate by exact future identity,
bound retention, use trusted Future base operations, and fail closed on capacity
or callback installation failure while preserving existing cleanup ownership.

Wire **both** DeadlineGuards: `live_voice_turn.py:182` and
`session_supervisor.py:316`. Their exact same per-turn attachment capability must
reach `deadlines.py:_retain:593–605` and `retain_passive:607`. Hook retention before
the caller can escape; preserve `_fallback_quarantine[id(task)]` when hashing
fails. A hook error must not skip the original guard retention/cancellation/
wiping. Latch coverage failure synchronously before returning a wrapper result.

Do not equate wrapper completion with inner completion. At
`deadlines.py:1195–1202`, an incoming Future is observed through
`_capture_asyncio_future:143`; its relay/work wrapper can complete without proving
the incoming owner done (for example callback registration failure). Bind that
actual `owned_future` at the acceptance boundary, not just the retained `work`
at `:1289`. Likewise `_wait_task` uses `shield` (`session_supervisor.py:1188`):
the provider task at `:645` is the real owner, not the shield Future. Existing
supervisor `_track:545` retains into `_tasks` but does not feed DeadlineGuard;
attach actual provider-close tasks at `:1713`, quarantine tasks at `:2027/:2035`,
and the provider task before handing it to waits. Review every `_track` use for
the same escape property; broad passive tracking is simpler than assuming
non-provider child code cannot later initiate cleanup.

Late buffer wipe at `_register_late_provider_cleanup:1211` must execute before
releasing that owner's last operation reference. A base done callback firing
before the existing wipe callback is not evidence that cleanup has completed.
Likewise a completion callback that schedules a cleanup child must attach that
child before releasing its current retained reference. Use an explicit owner
handoff or completion-processing ordering, not a `sleep(0)` proof.

## Binding and cancellation integration

The genuine installed factory already receives the shared registry:
`bootstrap/installed_live_cloud_production.py:760–777,794–806` checks identity
against `container.turn_coordinator.operations` and passes it to
`OpenAILiveVoiceTurnFactory`. `bootstrap/container.py:2315` constructs the
registry. `SessionManager._start_with_privacy:447–459` delegates admission to
`TurnCoordinator.start`, whose binding is stored at `turn_coordinator.py:320`.
Use `operations.require_active_turn(household_id=..., turn_id=...)` at the
factory admission boundary to obtain that exact opaque object. Do not admit
another turn, synthesize a permit, or infer binding from a same-number epoch.

Extend the returned exact `ReachyLiveVoiceTurn` to carry the checked handoff /
binding capability and pass it into both actual supervisor constructors named
above, and into `LiveCloudVoiceTurnPipeline` at `poc_voice.py:405–415`. Both guards
must receive the same capability, including native-authority-None composition.
Current fake/local constructors without a registry need explicit compatibility
semantics; installed production must not silently fall back to untracked work.

Correction to older design assumptions: installed live STT is already inside
AttemptRunner. `live_voice_turn.py:292` directly awaits `_stt.transcribe`, but
that call is inside `invoke_transcription`, passed to `_attempt_runner.run` at
`:305–318`. The connected runner lease covers that invocation. The PTT parent
adds factory/preparation and post-runner cleanup coverage. Standalone direct
OpenAITranscriber uses outside this pipeline are not automatically covered and
are not proved by this PTT increment.

`request_cancel` is **not an existing supervisor method**. The existing signal
path is `_latch_requested_outcome` plus `_set_signal(_Signal.CLEANUP)` at
`session_supervisor.py:896–900,1566–1569,1581,1639`. A proposed checked synchronous
`request_cancel(turn_id=...)` should delegate to that path only. It must handle
pre-run registration by latching the request until initialization (or register
after initialization before the first await), and ignore/reject stale turn
identity. It must never launch `_cleanup`, cancel retained futures itself, or
call sessions.cancel.

Add one scoped, identity-bound request registration to the coordinator/manager
surface; no such public registration currently exists. Install it before
provider startup, request the signal when coordinator cancellation seals at
`turn_coordinator.py:440`, and remove it after execution/resource close but before
the finalizer calls manager finish/cancel. Callback failure blocks proof; it
cannot silently count as delivered. Existing supervisor cancellation and close
owners perform cleanup. Preserve coordinator safety ordering at `:565–603` and
drain-before-reconciliation at `:627–653`. Exact request placement relative to
the first Reachy safety attempt needs review; this note does not authorize
changing that established ordering. Passive operation tracking makes no prompt
cancellation guarantee.

## Decisive tests for the commissioned implementation

1. Real supervisor plus real coordinator/finalizer, scripted ports: queue
   provider startup, request external cancellation, and prove the parent is
   visible before `_collect_playback` executes. Existing signal cleanup runs
   once; no outer task is registered for cancellation or joins itself.
2. Complete `_collect_playback`, then block actual transport close created by
   `_cleanup`. Seal while close is blocked: drain/reconciliation/session release
   cannot succeed. Repeat normal successful playback, where today's transport
   close occurs only at finalizer `:138`. The selected phase split must cover
   that exact path, and finalizer finish must not self-join.
3. Have each real DeadlineGuard retain a cancellation-resistant actual future;
   let its wait/quarantine wrapper return. Body completion leaves drain pending
   until the real future and its late cleanup finish. Include shield wrapper
   cancellation, callback-registration failure, unhashable Future fallback,
   capacity failure, duplicate retain, and retention after seal. Preserve all
   existing wipe/close callbacks on hook failure.
4. Retained provider completion creates a later cleanup child after supervisor
   returns. Prove a live-owner handoff covers that child without reviving a
   closed lease. Separately, attempt attachment to a zero/closed lease and
   require rejection / coverage fault. Assert late provider PCM wipe precedes
   final drain evidence.
5. Actual `OpenAILiveVoiceTurnFactory`, production Reachy and simulated
   constructors propagate the exact binding into both guards; mismatch, stale
   binding, unconsumed handoff and startup failure cannot yield success. Test
   native enabled and authority-None wiring. Observe STT's existing runner
   lease plus parent rather than asserting it bypasses the runner.
6. Repeated cancellation, teardown timeout, transport failure, finalizer
   failure and coordinator deadline expiry preserve unsuccessful drain/safety
   results. Successful late completion alone does not issue a new success
   receipt or bypass the established recovery owner.

Use existing `tests/unit/poc/test_session_supervisor.py`,
`test_session_deadlines.py`, `test_live_voice_turn.py`, `test_openai_poc_voice.py`,
`test_installed_live_cloud_production.py`, `tests/unit/privacy/test_operation_lifetime.py`,
and the coordinator/session-manager suites, with real phase composition for
the decisive tests. This note deliberately does not prescribe broad/live tests.

Open decisions requiring implementation proof are the exact execution-phase
handoff API, same-task versus checked cross-task use, retained-owner descendant
attachment and completion callback ordering, pre-supervisor failure close,
and cancellation-request placement in the existing safety sequence. These are
concrete missing contracts, not claims of APIs already present.
