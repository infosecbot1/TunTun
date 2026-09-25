# Offline supervised guest PTT cleanup audit

Date: 2026-09-20. Scope: installed live-cloud composition, managed Reachy turn execution, provider finalization, and the bound PTT Stop authority. Read-only audit except this report. No cloud, hardware, network/listener, real database, Keychain, install, or git mutation occurred.

## Confirmed finding: caller cancellation interrupts the owned provider close

**Priority P2; concrete missing cleanup regression, not a demonstrated physical Stop failure.** A caller cancellation delivered after a successful turn while its provider client is closing aborts that close. The runtime still releases the SSH bridge, the safety binding, and the outer context/container, and propagates cancellation, but nobody subsequently joins or retries the interrupted provider close.

This can happen on the first supervised turn: it does not require multiple turns, real cloud credentials, a provider exception, or a second cancellation.

### Exact source chain

- `bootstrap/live_cloud_poc.py:175-186` runs `runtime.run_live_cloud_turn(factory)` inside the outer managed lifecycle.
- `adapters/reachy/production_ptt.py:446-454` directly awaits `live_voice.finalize(...)` on the caller task. A cancellation at this await becomes `failure`; finalization is not resumed or awaited through another owner.
- `adapters/openai/poc_voice.py:97-107` directly awaits the client close. Cancellation before completion leaves `OpenAITurnTransport._closed` false.
- `adapters/openai/poc_voice.py:135-159` catches the interrupted transport close, cancels the session, and reraises that error. It does not complete or retry the transport close.
- `adapters/reachy/production_ptt.py:465-502` continues with bridge close and binding exit, then reraises the cancellation.
- `bootstrap/managed_live_cloud.py:205-249` shields only the subsequent context/container cleanup. Neither callback owns the turn-scoped provider client. The installed runtime's `stop()` at `bootstrap/installed_live_cloud_production.py:672-693` closes the production container and installed storage, not the lost turn finalizer.

All paths above are relative to `apps/core/src/tuntun_core/` in the audited worktree.

### Executed offline reproduction

Executed an inline Python harness using the existing `.venv`, with `PYTHONPATH` explicitly selecting this worktree's source. It used the real:

- `run_live_cloud_reachy_managed` and managed wrapper;
- `ReachyA05TalkRuntime` and `ReachyLiveVoiceTurn`;
- `OpenAITurnTransport` and `_OpenAITurnFinalizer`;
- `ReachyLivePttSafetyAuthority` and its real bind/Stop/release implementation.

All external boundaries were in-memory fakes: repository state, SSH connect/bridge, a supervisor returning `COMPLETED`, provider client, guest sessions, and production container. The fake session cancel called the real bound authority's `stop_all(turn_id)`. The fake bridge issued a complete matching `PttSafetyReceipt`.

Deterministic trigger:

1. Start one managed live Reachy turn (`turns=1`).
2. Fake provider `close()` sets `close_entered`, then awaits an unreleased `asyncio.Event` before setting `client.closed=True`.
3. Await `close_entered`; cancel the managed caller task once.
4. Await the caller task with a two-second watchdog; capture its `CancelledError`.
5. Inspect event order, `client.closed`, and the real authority's global idle receipt.

Observed output, exit code 0, with assertions verifying the incomplete provider close and the later managed cleanup:

```text
events = [
  'production.start',
  'provider.close.start',
  'provider.close.cancelled',
  'session.cancel',
  'bridge.close',
  'context.close',
  'production.stop',
  'caller.cancelled'
]
provider_client_closed = False
provider_close_release_set = False
authority_idle = True
```

The reproduction proves that cancellation escapes before the owned provider close completes. It does not prove an actual OpenAI socket leak or hardware behavior; the provider close was deliberately event-gated. The returned cancellation and completed bridge safety receipt remain correct in this reproduction.

### Existing coverage and why it misses this case

`tests/unit/poc/test_reachy_a05_talk_runtime.py:104` injects an immediately raised `CancelledError` from a fake bridge. It verifies preserving cancellation, not observing an interrupted async provider finalizer to completion.

`tests/unit/poc/test_openai_poc_voice.py:821` verifies that a provider close which itself raises `CancelledError` propagates that error. That behavior should remain distinct from cancellation of the task which owns a still-running close.

`tests/unit/poc/test_managed_live_cloud_runtime.py:617` and `:650` cover cancellation during operation/outer context cleanup using a fake operation; they do not run the actual Reachy turn finalizer. Existing PTT authority tests already cover cancellation of Stop callers, joining the authority-owned close task, and bad/incomplete receipts. Those repairs are not the missing case.

## Smallest useful follow-up

Add an event-gated offline regression using the real managed wrapper, actual Reachy runtime, and actual OpenAI turn finalizer with in-memory boundary fakes as above. After cancelling during client close, require the managed caller to remain pending until close is released; then require client close completion before context/container teardown and preserve cancellation to the caller. Assert the bridge receipt and released authority, and that no cleanup task remains owned/unobserved. Include a repeated caller-cancellation variant only if the implementation uses an owned cleanup task.

Apply a bounded repair at the turn finalization owner so caller cancellation does not abandon the already-owned finalizer. Preserve primary exception/cancellation precedence and all three cleanup attempts (provider, SSH bridge, safety binding). A provider's own close failure must still surface; do not change that into successful closure. This needs no new service, database schema, readiness gate, or hardware work. The existing shield-and-observe pattern in managed context cleanup is the local comparison, though any new cleanup task must also handle creation failure without leaking an unawaited coroutine.

Do not broaden this finding to spoken “Stop.” This audit exercised task cancellation and the existing bound control/Stop authority; it did not add or verify local speech-based stop recognition. The physical control Stop path remains separately supported by its receipt tests. No hardware readiness approval follows from these offline results.

## Verification performed

Executed with the existing interpreter and this worktree's source paths:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_managed_live_cloud_runtime.py tests/unit/poc/test_live_cloud_poc.py tests/unit/reachy/test_live_ptt_safety_authority.py
```

Result: **46 passed**, one existing LangChain pending deprecation warning, 2.01 seconds.

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_openai_poc_voice.py -k 'not simulated'
```

Result: **50 passed, 3 deselected**, the same warning, 0.65 seconds. The inline event-gated reproduction also completed with exit code 0. No production or test files were edited.
