# Connected PTT operation lifetime — final integrated review v1

## Assessment

**Spec issues found / Quality needs fixes. Ready to accept this source/offline increment: No.**

The integrated design is substantially implemented, but two actual cleanup boundaries
can still reach a healthy drain without proving the original resource is terminal.
Both findings below were independently reproduced against the frozen sources with
private synthetic inputs. Passing component reviews and the full v1 gate do not
resolve those uncovered paths. No Critical finding was identified.

This verdict covers only the connected 22-path PTT operation-lifetime increment.
It does not qualify home/live commissioning, global privacy worker coverage, search
handoff/router work, or the rest of Phase 1.

## Scope, evidence and exact hashes

- Read the complete design and implementation plan, task reports 1–5, review ledger,
  applicable v2 review dispositions, the final-v1 packet, and focused current source
  and tests needed to follow registry → guards → phase/session → supervisor → actual
  factory/SQL wrapper/both callers. Used the supplied code-reviewer template.
- Packet base/HEAD is `f779ee813929fdcf142d4adc681d2704c83f3a09`. The packet compares
  the captured dirty baseline rather than treating the entire unfinished branch as
  this change. No Git command or source/test edit was performed by this reviewer.
- Independently ran `jq -r '.[] | "\(.sha256)  \(.path)"'
  .superpowers/sdd/ptt-operation-lifetime-final-v1-hashes.json | shasum -a 256 -c`.
  **All 22 current paths matched exactly**, including all 20 Python paths and both
  design/plan documents. The manifest SHA-256 is
  `ac266910a0ec9b9e9630cdc3ec897ed8cd31f65676b19927d8d5cf71134b93a0`;
  the diff packet SHA-256 is
  `37b197226cb87f124debcd46ccde169a87c8d1d58cc885a103aa5bc7f976b668`.
- Root reported terminal gate 83714: **1437 passed**, zero failures/errors/skips,
  one inherited warning; its structured comparison retains all **914 original IDs
  plus 523 new IDs**. Independently inspected the saved root-final-v1 XML header:
  `tests="1437" errors="0" failures="0" skipped="0"`. The case-ID comparison is
  root evidence, not a separately rerun audit by this reviewer.
- Root reported terminal static gate 38512: all 20 scoped Python paths pass Ruff
  and format checks, all 12 changed production sources pass strict mypy, and full
  diffcheck passes. No suites/statics were rerun or root sessions polled here.
- Executed only the two source-derived diagnostics described below. No installs,
  network, browser, live provider/device, credentials, real installed database,
  recording or hardware operations were used. The only authored file is this report.

## Strengths and alignment

- The registry is connected to the actual production path, including native
  authority `None`. The factory enters the exact active binding before client
  allocation; its pipeline and the actual supervisor receive the same attachment
  capability (`adapters/openai/poc_voice.py:355`, `:454`;
  `services/poc/session_supervisor.py:324`). Installed fixture assertions verify
  both real guards, rather than accepting an unused retention utility.
- Identity-keyed retained records use base Future descriptors. Body closure and
  retained lifetime are separate; distinct completion tickets survive actual Future
  completion until processing finishes. Live retained Tasks and ephemeral scoped
  processors authorize descendants, while stale/dead owners cannot revive entries.
  Capacity failures are sticky, and completed ticketless records are reclaimed.
  Registry self-join checks cover real retained Tasks without binding the later
  session finalizer (`services/privacy/operation_lifetime.py:352`, `:417`, `:446`,
  `:509`).
- Shared task creation gates the actual returned owner before releasing the
  coroutine, including eager/custom factories. Registry and disposal processing
  are installed before startup. Incoming guard Futures retain their actual identity
  before deadline/discard/cancellation paths; hook failures preserve ordinary
  quarantine behavior (`services/poc/operation_tasks.py:45`;
  `services/poc/deadlines.py:435`, `:469`, `:497`, `:671`, `:1218`). The remaining
  nested-discard gap is specifically identified below.
- The phase retains real transport-close work, observes repeated owner cancellation,
  preserves first cancellation/error identity and caches its report. It disposes
  registration and finishes its body synchronously before either caller's existing
  finalizer. The shared caller helper creates no Task and both callers use it.
  The production cleanup Task remains outside this operation; successful session
  finish requires a complete, unsealed, error-free report. Session retry does not
  replay phase transport closure (`services/poc/ptt_execution.py:179`;
  `adapters/reachy/production_ptt.py:483`; `adapters/openai/poc_voice.py:138`, `:558`).
- Coordinator sealing captures registration without invoking its callback. Delivery
  occurs after the first Reachy stop-attempt start gate and before tracked
  cancellation; delivery failure faults coverage while safety/join work continues.
  Normal finish also follows the barrier. Pre-bind requests retain their original
  timestamp; a drain timeout remains SAFETY_BLOCKED after late body closure rather
  than automatically reopening (`services/sessions/turn_coordinator.py:552`, `:650`,
  `:673`; `tests/integration/test_ptt_execution_lifetime.py:613`, `:751`).
- The installed SQL wrapper only forwards for its owned active durable turn and
  delegates opaque binding validation to the actual manager/coordinator. Tests
  reject unopened, foreign-binding, duplicate and terminal registrations
  (`bootstrap/live_voice.py:171`;
  `tests/integration/test_live_voice_sql_sessions.py:123`).
- Provider-result disposal has its own ticket, independent of the provider pointer.
  Successful playback transfers to the open body before ticket completion; actual
  late PCM wipe and pointer clearing occur within its processor. The real held
  callback test demonstrates pending drain after provider completion and before
  wipe. Final teardown, captured-media creation failures, late observer exceptions,
  and nested send/provider-close disposal have concrete regression coverage
  (`services/poc/session_supervisor.py:824`, `:1390`, `:2169`;
  `tests/unit/poc/test_session_supervisor.py:4632`, `:5200`, `:5280`).
- The actual phase/session/supervisor test exercises both a pre-bind request and a
  request while the final ACK is held, checking Reachy-first ordering, no early
  budget reconciliation, one final ACK and no post-ACK abort. Caller tests cover
  COMPLETED-only seal normalization, first-failure preservation and non-throwing
  diagnostic notes (`tests/unit/poc/test_session_supervisor.py:5096`;
  `tests/unit/poc/test_openai_poc_voice.py:1120`, `:1392`, `:1543`). No timeout,
  external protocol, authority, consent or physical-safety relaxation was identified
  in this increment.

## Issues

### Critical

None identified.

### Important 1 — discard-owner creation failure abandons the original coroutine

**File:** `apps/core/src/tuntun_core/services/poc/deadlines.py:1100`
(original resource cleanup is nested at `:1053`).

`_discard` delegates original-operation disposal to `dispose()` and creates that
Task without a creation-failure fallback for the original operation. If the actual
loop task factory rejects `deadline-discard-cleanup`, the shared gated helper closes
its locally owned `dispose()` wrapper, but that wrapper has never executed its
`operation.close()`. The incoming coroutine can still hold its arguments/frame.
No retained owner or coverage fault represents the remaining disposal obligation,
so body closure can qualify a healthy drain.

Independent diagnostic used real `DeadlineGuard`, real `PrivacyOperationTracker(None)`,
an unstarted coroutine taking `bytearray(b"synthetic")`, `deadline=float("nan")`,
and an actual loop task factory that raises one designated RuntimeError. After
restoring the factory, sealing and finishing the body, the output was:

```text
error RuntimeError same_rejection True
calls 1 original_state CORO_CREATED frame_live True fault None drain_qualified True
```

The diagnostic explicitly closed the original coroutine afterward. It did not
replace guard cleanup or emulate a registry outcome. The rejection identity is
correctly preserved; the resource/disposal proof is what is missing. Although the
underlying guard edge predates this work, accepting its new connected retention
path would violate this increment's task-creation/disposal and no-false-zero contract.

**Required fix:** dispose the original locally owned unstarted operation when the
discard owner cannot start, preserving original exception/cancellation precedence
and without retrying or bypassing the task factory. Reserve any asynchronous or
terminal disposal processing before startup; latch SOURCE_CLOSE_UNPROVEN when
actual disposal cannot be proved. Cover both factory rejection and cancellation
before discard startup, plus the nested original-operation obligation when normal
guard cleanup itself cannot start. Verify frame/candidate disposal and drain state,
not only wrapper completion.

### Important 2 — actual OpenAI transport hides its original close Future

**File:** `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:108`
(direct await at `:111`, healthy `_closed` assignment at `:114`).

The phase's Future handling only sees the coroutine returned by
`OpenAITurnTransport.aclose`. Inside that installed wrapper, `_close_once` obtains
the real `client.close()` result and directly awaits it without attaching the
original Future or using trusted terminal observation. A genuine Future subclass
whose `__await__` returns early makes the wrapper set `_closed=True` while the
original Future remains pending. All outer retained Tasks can then complete and
the session barrier can reconcile successfully. The raw-phase Future test does
not cover this actual transport composition.

Independent diagnostic used the real `OpenAITurnTransport`, real
`PttExecutionPhase`, and real SessionManager/coordinator/tracker from the existing
private `_composition()` fixture. The synthetic client returned a pending
`asyncio.Future` subclass with:

```python
def __await__(self):
    if False:
        yield
    return None
```

The phase installed the actual `transport.aclose`, closed from READY, then called
the real `sessions.finish(turn)`. Actual output:

```text
report_complete True original_done False coverage_fault None session_finished True budget_reconciliations 1
```

`original_done` used `asyncio.Future.done(original)`, not the subclass's hooks.
The diagnostic settled the original Future afterward. This is the same supported
adversarial-Future boundary addressed by the new guard, phase and supervisor
tests, but hidden by the real transport wrapper. The wrapper itself is inherited
code; wiring the phase above it without forwarding the actual resource leaves
the connected acceptance contract incomplete.

**Required fix:** connect the original client-close Future to the exact operation
attachments at the wrapper boundary and prove actual terminal completion/error
before declaring transport closure. Preserve legacy untracked behavior, single
close/lock semantics and borrowed-Future ownership. Exercise the actual factory →
transport → phase → session path for normal and early-returning Futures, including
late error/cancellation; session release/budget reconciliation must not precede
true close, and failures must not yield healthy zero.

### Minor

The inherited LangChain pending-deprecation warning and unused macOS mypy override
note remain disclosed in component/root evidence. They are pre-existing maintenance
items, not new regressions or additional blockers for this scoped source increment.

## Required disposition

Fix both Important findings, add the missing resource-level regressions, and freeze
a new packet/manifest. Rerun checks appropriate to the changed boundaries and the
root connected gate as required by the plan, then obtain a fresh integrated rereview.
Do not carry v1 hashes or this review across source edits silently. Root still owns
the final 405-path preservation audit and ledger updates; no whole-project or live
qualification follows from this review or the passing v1 gate.
