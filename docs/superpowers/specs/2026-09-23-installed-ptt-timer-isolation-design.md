# Installed Guest/PTT timer isolation

2026-09-23. Adopted bounded internal correction under the user's delegated small
design-change authority. This is not full household timer delivery, a new runtime
trust source, a timer-retention change, or installed/hardware acceptance.

## Verified defect and intended outcome

The installed Guest/PTT composer passes a FixedPromptPlayer containing
_UnavailableFixedPromptSink to the ordinary ProductionContainer builder. The
builder unconditionally installs timer actions and starts TimerRuntimeSupervisor.
Its readiness check verifies only that the prompt asset exists. The real timer
coordinator consequently claims scheduled timers, reaches the intentionally
unavailable sink, marks the claims missed, and leaves the supervisor ready.

Root's private synthetic SQL diagnostic reproduced both an overdue timer and one
becoming due after startup. Each was durably marked missed. Two working-sink
controls announced successfully. Two identical diagnostic runs each returned
2 failed / 2 passed; failures were the precise scheduled-versus-missed invariant.
See .superpowers/sdd/installed-timer-playback-reproduction.md.

The approved A0.5 supervised PTT slice explicitly excludes tools and is not the
household service architecture. It must not consume existing household timers.
The repair must preserve empty/terminal-only PTT operation without inventing a
timer playback capability or making the ordinary household scheduler optional.

## Required composition

1. Preserve the existing public ProductionContainer.build signature, including
   its required timer_prompt_player. Preserve ordinary timer runtime/lifecycle,
   timer action registration, readiness, operational scheduler health and offline
   timer-stack behavior.
2. Introduce an explicitly named internal Guest/PTT composition entry point on
   the same container class, used only by the installed Guest/PTT composer. It
   shares the existing storage, identity, action, provider and process-lease
   construction; it does not create a second authority graph or core process.
3. The Guest/PTT entry point is a closed profile, not a generic public
   enable_timers flag or caller-configurable capability map. Its construction
   requires the existing exact ReachyLivePttSafetyAuthority used by this path.
   It exposes no WSS/device/daemon configuration knobs.
4. That profile creates neither timer runtime nor timer lifecycle, registers no
   timer action provider, publishes no successful scheduler readiness and cannot
   construct the default timer-dependent offline action stack. Existing optional
   runtime/lifecycle-pair invariants remain intact.
5. Both public construction paths delegate to one private implementation. Normal
   callers cannot omit or null out the required timer player to select Guest/PTT.
   Do not duplicate the large shared composition body or weaken exact-type checks.
6. The installed composer selects the Guest/PTT entry point and removes its
   deliberately unavailable fixed-prompt sink/player construction. This removal
   does not activate any substitute playback transport.

## Pending-timer conflict and lifetime

7. After the one real CoreProcessLease is acquired, and before container.start
   or any startup recovery, inspect the actual installed composition's SQLCipher
   factory in a rollback-only UoW. Reject if any timers row has state scheduled
   or announcing. Include future timers, overdue timers, all households/subjects
   in this one database, and previously interrupted claims. No label/content load
   or current-owner visibility inference is needed for an existence check.
8. Use the closed error installed_guest_ptt_timer_conflict. Do not print timer
   IDs, labels, counts, raw SQL exceptions or private paths. Storage failure must
   deny startup rather than be interpreted as an empty timer set.
9. Do not update/cancel/delete timers, recover announcing rows, append timer audit
   events or start a timer worker during this preflight or the Guest/PTT run.
   Completed/cancelled/missed history alone is not a conflict.
10. Retain the same core-process lease through the entire accepted PTT lifetime.
    Do not release it to permit a concurrent scheduler. Existing tool-free
    requests (allowed_tools=()) and Guest mutation denial remain unchanged; no
    timer creation/approval action becomes reachable through this profile.
11. Failure/cancellation during construction or conflict checking must release
    the owned UoW/original, container/process lease and installed resources through
    the existing managed cleanup. No provider call, Reachy process or PTT capture
    may occur before this check succeeds. Preserve primary/secondary errors.
    Use one bounded same-owning-task native original.aclose recovery after an
    incomplete exit. If native release still fails, do not claim cleanup succeeded
    or enter container/factory shutdown that would wait on the retained original.
    The installed runtime must retain that exact original, container, access and
    core lease; stop reports a closed cleanup-incomplete reason before touching
    those resources and never marks the runtime stopped. This is fail-closed
    containment requiring process restart, not an automatic recovery service.
    Only actual native release proof can permit subsequent ordinary stop.
    No forced unlock, task-ownership transfer, retry loop or new global mode is
    introduced. Tests restore the injected fault and recover the same original
    in its owning task before ending the synthetic lifetime.
12. No new mutable availability flag, fabricated sink readiness, timer retry
    policy or replay is introduced. TimerAnnouncementCoordinator's ordinary
    claim-before-play and ambiguous-failure missed semantics stay untouched.

## Verification requirements

- Behavioral RED on current production through the installed composition:
  overdue scheduled, future scheduled and genuinely claimed announcing timers
  reject before startup/recovery, preserving exact timer rows and timer audit
  history. Missing symbols/collection errors are not behavioral RED.
- Empty and each legitimate terminal-history state preserve a complete installed
  Guest/PTT offline rehearsal using the real SQL authorities and synthetic
  external boundaries, not a mocked successful container or voice turn.
- Guest/PTT has no timer runtime/lifecycle, timer provider, successful scheduler
  probe or timer task. It retains the actual core lease until managed stop, and
  rejection/cancellation releases that lease and storage without leaked tasks.
- Ordinary production still requires a valid player and retains exact runtime/
  lifecycle identity, provider registration, scheduler readiness, due playback,
  interrupted-claim recovery, receipt binding and no replay after ambiguity.
- Read failure, rollback/release failure, cancellation, and absence-to-start
  ordering are tested using the actual async UoW boundary where relevant.
- Persistent release failure both before native unlock and after unlock is
  contained without a factory-close deadlock or false stopped/closed state.
  The exact original/resources/lease remain retained until native recovery,
  and successful recovery followed by normal stop is observed in the same test.
- Source/static/regression checks and independent review cover all changed paths.
  No test changes may replace real source checks with successful empty stubs.

## Scope and authority

Expected production ownership is bootstrap/container.py and
bootstrap/installed_live_cloud_production.py. Existing operational_views.py already
accepts an absent timer lifecycle; edit it only if a concrete inconsistent default
is proved. Timer domain/repository state transitions are not owned by this repair.
Tests belong to the actual installed PTT, installed-composer and production
container wiring modules; additional focused tests must be named in the plan.

All work uses the existing qualified worktree/venv and synthetic temporary stores.
No Git writes, dependency installs, network/listeners/browser, installed database,
real keys/Keychain, provider, native capture, Reachy or VPN action is authorized.
Root releases one source/runtime owner only after reading the complete code/test
plan and capturing the dirty baseline.

The separate household prompt/media composition remains required for full Phase1.
PTT coexistence with an operating household service is not decided here. Pending
timers prohibit this disposable PTT profile; nothing silently suspends them or
pretends another scheduler exists. The pending search receipt/audit/consent/identity
major decisions remain unchanged.
