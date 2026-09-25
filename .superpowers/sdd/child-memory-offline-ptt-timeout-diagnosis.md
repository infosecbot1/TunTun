# Offline installed guest PTT timeout diagnosis

## Conclusion

The single `SESSION_TIMEOUT` is not evidence of a reachable child-memory retry
regression. The current child-memory v3 source delta is confined to retrying an
already-stored memory proposal, while this guest turn has no subject and its
scripted provider response contains no memory or action proposals. The timeout
value instead identifies one of the existing five-second PTT
handshake/heartbeat boundaries. The captured failure did not record enough
phase timing to distinguish the pre-open handshake boundary from the
post-open heartbeat boundary.

No timeout increase or production relaxation is indicated. The unchanged
original prefix has now passed without the concurrent SQLCipher run.

## Direct evidence

- The original 340-case run produced `339 passed, 1 failed`; the only failure
  was
  `test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities` at
  `tests/integration/test_installed_guest_ptt_offline.py:578`, where the public
  outcome was `[SESSION_TIMEOUT]` rather than `[COMPLETED]`.
- The exact same node immediately passed alone (`1 passed` in 3.68 seconds).
  An earlier 205-case matrix also passed.
- The identical original prefix through this guest node was then rerun with no
  concurrent SQL suite and no source, test, or timeout changes: `143 passed`
  in 49.33 seconds (one inherited warning). All 23 frozen hashes remained
  stable. The 197 cases after this node had already passed in the original
  run.
- The concurrent 176-case SQLCipher matrix was active when the failing run
  began and completed about 45 seconds later. This establishes temporal
  overlap only; it does not establish causation.

## Exact deadline owners and timing boundaries

There are two independent five-second handshake/liveness owners which collapse
to the same public `SESSION_TIMEOUT` outcome:

1. **Edge (`ReachyPttSession`)**
   - `_HANDSHAKE_SECONDS` is 5.0
     (`apps/edge/src/tuntun_edge/poc/reachy_ptt.py:54`).
   - The edge anchors `_run_started_at` when `run()` starts and sets
     `handshake_deadline = run_started_at + 5.0`
     (`reachy_ptt.py:2277-2320`). It returns `SESSION_TIMEOUT` if
     `SESSION_OPEN` is not observed by that absolute deadline
     (`reachy_ptt.py:2353-2370`). A `SESSION_OPEN` arriving at or after the
     inclusive boundary is also late-discarded and latches `SESSION_TIMEOUT`
     (`reachy_ptt.py:687-772`).
   - After open, every valid Core-to-Edge frame refreshes
     `_last_valid_core_frame`; an interval of at least 5.0 seconds without one
     latches `SESSION_TIMEOUT` (`reachy_ptt.py:700-705, 756-761, 1957-1986`).

2. **Core (`CorePttSessionSupervisor`)**
   - Its `_HANDSHAKE_SECONDS` is also 5.0
     (`apps/core/src/tuntun_core/services/poc/session_supervisor.py:65`).
   - From the start of `_run_turn`, sending `SESSION_OPEN` and observing
     `SESSION_READY` share that one absolute five-second deadline
     (`session_supervisor.py:603-618`).
   - Core schedules a coalesced heartbeat every one second
     (`session_supervisor.py:72, 1619-1629`), which normally keeps the Edge
     five-second liveness deadline refreshed.

The especially exposed pre-open interval is concrete: the offline boundary
starts the Edge task when the patched `SshPttBridge.connect` creates it, but
`ReachyA05TalkRuntime` then enters the live PTT safety binding and awaits
`live_factory.open(...)` before it constructs and runs the Core supervisor
(`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:376-428`). Thus
the Edge's five-second clock can already be running while real SQL-backed live
turn admission/open work is occurring, before Core can send `SESSION_OPEN`.
After Core starts, any event-loop/scheduling gap of five seconds can instead
miss either Core's handshake or Edge's heartbeat boundary.

The 310-second whole-turn deadline and 90/120-second capture/provider/playback
deadlines are not plausible for this observed run: the entire failed 340-case
process completed in 69.99 seconds, and the same test normally completes in
3.68 seconds including setup and teardown.

## Child-memory delta reachability

The v2-to-v3 production delta in
`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py` changes only the
existing-proposal retry branch:

- it prevents a historically child-authorized proposal from retrying through
  the adult branch; and
- it permits a current K2/N1 class transition when comparing current authority
  with the authenticated stored authority.

Both changes require `LocalMemoryProposalService.stage_in_uow(...)`, an
existing proposal selected by idempotency, and child-authority data
(`local_memory.py:202-223` in the current source). None is reachable in this
guest turn:

- the installed factory is built with `subject_id=None` for guest mode;
- the scripted reasoning response explicitly contains
  `"memory_proposals": []` and `"action_proposals": []`
  (`tests/integration/test_installed_guest_ptt_offline.py:264-274`); and
- `OutputPipeline.synthesize` invokes the proposal handler only when at least
  one of those collections is non-empty
  (`apps/core/src/tuntun_core/services/providers/output_pipeline.py:340-361`).

The new migration is applied during fixture setup before `asyncio.run(rehearse())`
starts the managed turn, so migration time cannot consume the Edge session's
five-second monotonic deadline. Constructing the action-memory service makes
the changed code available but does not execute the retry branch.

## Inference and remaining uncertainty

- **Supported inference:** a transient timing/scheduling incident is more
  consistent with the evidence than a deterministic source regression: the
  same frozen source passed the node alone, passed the earlier matrix, and
  passed the unchanged 143-case prefix after the concurrent SQL suite ended.
- **Not established:** that concurrent SQLCipher activity caused the miss.
  It is a correlation and a plausible source of CPU/I/O scheduling pressure,
  not a measured causal mechanism.
- **Not recoverable from the existing failure:** whether timeout occurred
  before `SESSION_OPEN`, while waiting for `SESSION_READY`, or after open due
  to a five-second heartbeat gap. The assertion reports only the collapsed
  final outcome; no phase timestamps or last-valid-frame age were captured.

## Proportionate next step

Treat the unchanged 143-case prefix pass as the requested non-concurrent
recheck and make no source/test/timeout change. If the failure recurs, run one
focused instrumented reproduction that records monotonic timestamps for Edge
`run_started_at`, `SESSION_OPEN` acceptance, Edge `last_valid_core_frame`, Core
handshake start/`SESSION_READY`, and heartbeat enqueue/send. That single trace
would identify the owning five-second boundary without weakening production
deadlines or repeating broad suites.
