# Local presence async — task 1 brief

Read the full code below. ROOT self-reviewed against adopted spec, resolved strict cancellation-vs-denial semantics to preserve audit, and verified actualworkerterminal gates. Scope exactly4 paths: services/auth/local_presence.py, bootstrap/action_memory.py, tests/security/test_local_presence.py, new tests/unit/auth/test_local_presence_async.py. Preserve all other source/tests; no blanketformat of unrelatedcode. The three exact beforeimages are .superpowers/sdd/local-presence-async-local_presence.before.py, local-presence-async-action_memory.before.py, local-presence-async-security-test.before.py. Baseline SHA256s respectively577854360cb4ff2378c078921e4cdb8ce447fd2499a4a61a480e981efb1502a1,4e18fd12549ebcb9d0f40f092ff217afbef73029edc5b6a6f60d8b0a365dbf3c,e1a992b3e5caf14bb390cfc3d12ba5d8ae9d60e6b588a5ad452786e18155d408. Root Ruff/format3baseline pass26678b and strict2production baselinepass9fdeef. Prior consolepostauth functionality must remain. Exclusive runtime ownership is explicitly handed to you until allterminalreport. Root/otheragents source-only. Only listed focusedtests/statics allowed, no full securitysuite. Useapply_patch, TDD with REDbeforeproduction. Report actual commands/rawrelevantresults/exitcodes/counts/warnings/hash/selfreview in .superpowers/sdd/local-presence-async-task-1-report.md. No Git writes/installs/downloads/sync/uvrun/native/network/listener/browser/installedDB/Keychain/credentials/clocksettings/devices/VPN. Tests must fakeevery native/account/consoleboundary andfixedfixturetime. NativeSDKdeclarations notactualruntimequalification. No fullphase1/home/recoverycompletionclaim. Announce all jobs terminal with runtime handback. Do not edit plans/spec/progress/beforeimages. If harnessproblem appears, askROOT ratherthan weaken productionguard. All code below complete; formatting/importsorting and test annotations allowed withinlistedfiles. Do not hold runtime handles beyondreport.

# Local presence async repair implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. One designated implementer owns runtime during explicit ROOT handoff.

**Goal:** Make backup local-presence acquisition nonblocking and cancellable without allowing late native results to issue authority.

**Architecture:** A per-observation cancellation token connects the existing synchronous inspector to a single admitted worker. Native evaluation closes and invalidates its context; only the awaiting backup callback can issue a receipt. Existing synchronous methods and two-argument evaluator injection remain compatible.

**Tech stack:** Existing Python asyncio/threading, pytest, fake LocalAuthentication module. No dependencies.

**Approved specification:** `docs/superpowers/specs/2026-09-23-local-presence-async-design.md`. This is one connected, independently testable deliverable; the steps below share one review/acceptance gate.

**Denial compatibility clarification:** Cancellation prevents delivery to `LocalPresenceService.issue`. A completed unconfirmed observation still reaches that unchanged service, which records `auth.local_presence.issue_denied` and raises `interactive_local_console_required`; it cannot mint authority. Preserve this existing audit policy.

## Global constraints

- No installs, network, native execution, Keychain, credentials, clock/device settings, or Git writes.
- Only the designated runtime owner may run checks. Keep prior 76 + 11 acceptance coverage.
- No changes to accepted before/after console comparison or first-owner/owner-recovery authority policy.
- A stuck native function cannot be killed by Python; retain busy state until its worker exits.
- Paths below are relative to `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Task 1: Connected cancellation-safe backup observation

### Step 1: Write connected synthetic tests

Create `tests/unit/auth/test_local_presence_async.py` with the following complete content. These tests invoke the real backup receipt-source factory, real inspector, real verifier, and real native evaluator against a synthetic native module. The service spy avoids any database or signing operation. `wait_for` limits failures; events establish ordering, not elapsed sleeps.

```python
from __future__ import annotations

import asyncio
import sys
import threading
from types import SimpleNamespace
from typing import Any

import pytest

from tuntun_core.bootstrap import action_memory
from tuntun_core.services.auth import local_presence as lp


class Native:
    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.started = asyncio.Event()
        self.invalidated = asyncio.Event()
        self.reply: Any = None
        self.invalidations = 0
        self.block: threading.Event | None = None
        self.capable = True
        self.start_error = False
        self.invalidate_error = False
        self.force_timeout = False
        self.immediate: list[bool] | None = None
        self.contexts = [self]

    def canEvaluatePolicy_error_(self, policy: object, error: object) -> tuple[bool, None]:
        return self.capable, None

    def evaluatePolicy_localizedReason_reply_(self, policy: object, reason: str, reply: Any) -> None:
        self.reply = reply
        if self.force_timeout:
            # Only this attempt's Event is changed; no elapsed sleep or global patch.
            reply.__self__.wake.wait = lambda timeout: False
        self.loop.call_soon_threadsafe(self.started.set)
        if self.start_error:
            raise ValueError("synthetic start failure")
        if self.immediate is not None:
            for accepted in self.immediate:
                reply(accepted, None)
        if self.block is not None:
            self.block.wait()

    def invalidate(self) -> None:
        self.invalidations += 1
        # A reentrant callback proves invalidate is outside the token lock.
        if self.reply is not None:
            self.reply(False, object())
        self.loop.call_soon_threadsafe(self.invalidated.set)
        if self.invalidate_error:
            raise ValueError("synthetic invalidation failure")


class Issuances(list[tuple[lp.LocalConsoleObservation, object, int]]):
    def __init__(self) -> None:
        super().__init__()
        self.attempted: list[lp.LocalConsoleObservation] = []


def compose(monkeypatch: pytest.MonkeyPatch) -> tuple[Native, lp.AsyncMacOSLocalConsoleInspector, Any, Any, Any, Issuances]:
    loop = asyncio.get_running_loop()
    native = Native(loop)
    allocated = 0

    def allocate() -> SimpleNamespace:
        nonlocal allocated
        context = native if allocated == 0 else Native(loop)
        if allocated:
            native.contexts.append(context)
        allocated += 1
        return SimpleNamespace(init=lambda: context)

    monkeypatch.setitem(sys.modules, "LocalAuthentication", SimpleNamespace(
        LAContext=SimpleNamespace(alloc=allocate),
        LAPolicyDeviceOwnerAuthentication=7,
    ))
    inspector = lp.MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin", environment={},
        current_user_loader=lambda: "alice", console_user_loader=lambda: "alice",
        login_session_loader=lambda: "login",
        security_session_loader=lambda: lp.MacOSSecuritySession("security", True, True, False),
        gui_session_loader=lambda: lp.MacOSGuiSession(True, True, False),
        screen_sharing_loader=lambda: False,
    )
    adapter = lp.AsyncMacOSLocalConsoleInspector(inspector, cleanup_seconds=0.0)
    monkeypatch.setattr(action_memory, "AsyncMacOSLocalConsoleInspector", lambda: adapter)
    issued = Issuances()

    async def issue(observation: lp.LocalConsoleObservation, binding: object) -> str:
        issued.attempted.append(observation)
        lp._require_local_console(observation)
        issued.append((observation, binding, threading.get_ident()))
        return "receipt"

    source = action_memory._backup_local_presence_receipt_source(SimpleNamespace(issue=issue))
    binding = object()
    proposal = SimpleNamespace(binding=binding)
    auth = SimpleNamespace(binding=binding)
    return native, adapter, source, proposal, auth, issued


async def started(native: Native) -> None:
    await asyncio.wait_for(native.started.wait(), 2)


async def drained(adapter: lp.AsyncMacOSLocalConsoleInspector) -> None:
    worker = adapter._worker
    if worker is not None:
        try:
            await asyncio.wait_for(asyncio.shield(worker), 2)
        except RuntimeError as exc:
            assert str(exc) == "macos_local_authentication_cancelled"


@pytest.mark.asyncio
async def test_backup_source_is_nonblocking_and_issues_on_event_loop(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    task = asyncio.create_task(source(proposal, auth))
    await started(native)
    assert not task.done() and issued == []
    native.reply(True, None)
    assert await asyncio.wait_for(task, 2) == "receipt"
    assert len(issued) == 1
    assert issued[0][0].os_user_confirmed is True
    assert issued[0][2] == threading.get_ident()
    assert issued.attempted == [issued[0][0]]
    assert native.invalidations == 1


@pytest.mark.asyncio
async def test_mismatch_starts_no_worker(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    auth.binding = object()
    with pytest.raises(PermissionError, match="mismatch"):
        await source(proposal, auth)
    assert adapter._worker is None
    assert native.reply is None and issued == []
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_cancel_pending_native_invalidates_and_ignores_late_success(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    task = asyncio.create_task(source(proposal, auth))
    await started(native)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await drained(adapter)
    await asyncio.wait_for(native.invalidated.wait(), 2)
    native.reply(True, None)
    assert issued == [] and native.invalidations == 1
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_cancel_before_delivery_does_not_issue(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    task = asyncio.create_task(source(proposal, auth))
    await started(native)
    # No yield between success and cancellation: event-loop delivery is not accepted.
    native.reply(True, None)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await drained(adapter)
    assert issued == []
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_cancel_before_task_start_does_not_authenticate(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    task = asyncio.create_task(source(proposal, auth))
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert native.reply is None and adapter._worker is None and issued == []
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_uninterruptible_native_call_retains_busy_slot(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    native.block = threading.Event()
    task = asyncio.create_task(source(proposal, auth))
    try:
        await started(native)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(RuntimeError, match="busy"):
            await source(proposal, auth)
        assert issued == []
    finally:
        native.block.set()
        await drained(adapter)
    native.reply(True, None)
    assert issued == [] and native.invalidations == 1
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_native_timeout_invalidates_and_closes_late_reply(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    # Zero deadline on the private evaluator is deterministic; public validation stays > 0.
    with pytest.raises(RuntimeError, match="timeout"):
        lp._evaluate_macos_local_authentication("test", 0.0)
    native.reply(True, None)
    assert native.invalidations == 1 and issued == []
    assert issued.attempted == []


@pytest.mark.asyncio
async def test_cancelled_wrapper_does_not_release_running_worker(monkeypatch):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    native.block = threading.Event()
    task = asyncio.create_task(source(proposal, auth))
    terminal = None
    try:
        await started(native)
        terminal = adapter._worker_terminal
        adapter._worker.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(RuntimeError, match="busy"):
            await source(proposal, auth)
        assert issued == []
    finally:
        native.block.set()
        if terminal is not None:
            assert await asyncio.to_thread(terminal.wait, 2)
    assert native.invalidations == 1 and issued == []
    assert issued.attempted == []


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["capability", "start", "invalidate", "timeout"])
async def test_native_failure_invalidates_without_backup_issue(monkeypatch, failure):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    native.capable = failure != "capability"
    native.start_error = failure == "start"
    native.invalidate_error = failure == "invalidate"
    native.force_timeout = failure == "timeout"
    native.immediate = None if native.force_timeout else [True]
    with pytest.raises(PermissionError, match="^interactive_local_console_required$"):
        await source(proposal, auth)
    assert native.invalidations == 1 and issued == []
    assert len(issued.attempted) == 1
    assert issued.attempted[0].os_user_confirmed is False


@pytest.mark.asyncio
@pytest.mark.parametrize("replies", [[True, False], [False, True]])
async def test_native_first_terminal_callback_wins(monkeypatch, replies):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    native.immediate = replies
    if replies[0]:
        assert await source(proposal, auth) == "receipt"
        assert len(issued) == 1
    else:
        with pytest.raises(PermissionError, match="^interactive_local_console_required$"):
            await source(proposal, auth)
        assert issued == []
        assert len(issued.attempted) == 1
        assert issued.attempted[0].os_user_confirmed is False
    assert native.invalidations == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_wrapper", [False, True])
async def test_fresh_attempt_after_actual_worker_exit(monkeypatch, cancel_wrapper):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    native.block = threading.Event()
    first = asyncio.create_task(source(proposal, auth))
    terminal = None
    try:
        await started(native)
        terminal = adapter._worker_terminal
        if cancel_wrapper:
            adapter._worker.cancel()
        else:
            first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
    finally:
        native.block.set()
        if terminal is not None:
            assert await asyncio.to_thread(terminal.wait, 2)
        if not cancel_wrapper:
            await drained(adapter)
    assert issued.attempted == []
    # A barrier scheduled by allocation publishes the new context without polling.
    allocated = asyncio.Event()
    original = sys.modules["LocalAuthentication"].LAContext.alloc

    loop = asyncio.get_running_loop()

    def notify_allocate() -> Any:
        result = original()
        loop.call_soon_threadsafe(allocated.set)
        return result

    monkeypatch.setattr(sys.modules["LocalAuthentication"].LAContext, "alloc", notify_allocate)
    second = asyncio.create_task(source(proposal, auth))
    await asyncio.wait_for(allocated.wait(), 2)
    fresh = native.contexts[1]
    await started(fresh)
    assert fresh is not native and native.invalidations == 1
    fresh.reply(True, None)
    assert await asyncio.wait_for(second, 2) == "receipt"
    assert len(issued) == 1 and fresh.invalidations == 1
    assert issued.attempted == [issued[0][0]]


def test_injected_two_argument_evaluator_remains_compatible() -> None:
    calls: list[tuple[str, float]] = []

    def evaluate(reason: str, timeout: float) -> bool:
        calls.append((reason, timeout))
        return True

    lp.MacOSLocalUserPresenceVerifier(
        localized_reason="test", timeout_seconds=1.0, evaluator=evaluate
    ).verify()
    assert calls == [("test", 1.0)]
```

- [ ] Designated implementer runs `.venv/bin/python -m pytest -q tests/unit/auth/test_local_presence_async.py --tb=short` and records the missing async adapter failure before production changes. The test annotations should use postponed evaluation as supplied, so imports remain possible before the class exists.

### Step 2: Implement the connected repair

Modify `apps/core/src/tuntun_core/services/auth/local_presence.py`. Add `import asyncio`. Insert these classes before `MacOSLocalUserPresenceVerifier`:

```python
class _PresenceAttempt:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.cancelled = False
        self.closed = False
        self.success = False

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            self.closed = True
            self.success = False
            self.wake.set()

    def check(self) -> None:
        with self.lock:
            if self.cancelled:
                raise RuntimeError("macos_local_authentication_cancelled")

    def deny(self) -> None:
        with self.lock:
            self.closed = True
            self.success = False
            self.wake.set()

    def reply(self, success: object, error: object) -> None:
        del error
        with self.lock:
            if not self.closed:
                self.success = success is True
                self.closed = True
                self.wake.set()

    def result(self) -> bool:
        with self.lock:
            return self.closed and not self.cancelled and self.success


class AsyncMacOSLocalConsoleInspector:
    def __init__(
        self,
        inspector: MacOSLocalConsoleInspector | None = None,
        *,
        cleanup_seconds: float = 0.25,
    ) -> None:
        if type(cleanup_seconds) not in {int, float} or not 0 <= cleanup_seconds <= 1:
            raise ValueError("local presence cleanup must be bounded")
        self._inspector = inspector or MacOSLocalConsoleInspector()
        self._cleanup_seconds = float(cleanup_seconds)
        self._worker: asyncio.Task[LocalConsoleObservation] | None = None
        self._worker_terminal: threading.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _finished(self, worker: asyncio.Task[LocalConsoleObservation]) -> None:
        if not worker.cancelled():
            worker.exception()
        if (self._worker is worker and self._worker_terminal is not None
                and self._worker_terminal.is_set()):
            self._worker = None
            self._worker_terminal = None

    async def observe(self) -> LocalConsoleObservation:
        loop = asyncio.get_running_loop()
        if self._loop is not None and self._loop is not loop:
            raise RuntimeError("macos_local_presence_loop_changed")
        self._loop = loop
        if self._worker is not None:
            if self._worker_terminal is None or not self._worker_terminal.is_set():
                raise RuntimeError("macos_local_presence_busy")
            if self._worker.done():
                self._finished(self._worker)
            else:
                raise RuntimeError("macos_local_presence_busy")
        attempt = _PresenceAttempt()
        terminal = threading.Event()

        def run() -> LocalConsoleObservation:
            try:
                attempt.check()
                return self._inspector._observe(attempt)
            finally:
                terminal.set()

        worker = asyncio.create_task(asyncio.to_thread(run))
        self._worker = worker
        self._worker_terminal = terminal
        worker.add_done_callback(self._finished)
        try:
            observation = await asyncio.shield(worker)
            attempt.check()
            return observation
        except asyncio.CancelledError as cancelled:
            attempt.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(worker), self._cleanup_seconds)
            except TimeoutError:
                cancelled.add_note("local presence worker drain deadline reached")
            except asyncio.CancelledError:
                cancelled.add_note("local presence worker drain interrupted")
            except RuntimeError as cleanup_error:
                if str(cleanup_error) == "macos_local_authentication_cancelled":
                    cancelled.add_note("local presence worker acknowledged cancellation")
                else:
                    cancelled.add_note("local presence worker ended with a cleanup failure")
            except Exception:
                cancelled.add_note("local presence worker ended with a cleanup failure")
            raise
```

This adapter is event-loop confined and composed once by the backup source. The worker task must remain shielded in both awaits. Admission release requires the actual worker's `finally` acknowledgement; wrapper cancellation or completion alone never releases it. If shutdown cancels the wrapper before its worker begins, the unacknowledged adapter remains unavailable conservatively. Cross-loop reuse is rejected. A worker inside an uninterruptible native function retains the slot; do not clear its reference on drain timeout.

In `MacOSLocalUserPresenceVerifier.__init__`, retain all validation and replace only assignment `self._evaluator = evaluator or _evaluate_macos_local_authentication` with `self._evaluator = evaluator`. Replace `verify` with:

```python
    def verify(self) -> None:
        self._verify(None)

    def _verify(self, attempt: _PresenceAttempt | None) -> None:
        if attempt is not None:
            attempt.check()
        if self._evaluator is None:
            accepted = _evaluate_macos_local_authentication(
                self._localized_reason, self._timeout_seconds, attempt=attempt
            )
        else:
            accepted = self._evaluator(self._localized_reason, self._timeout_seconds)
        if attempt is not None:
            attempt.check()
        if not accepted:
            raise PermissionError("macos_local_user_presence_denied")
```

Replace the inspector's `observe` method with these two methods. Constructor and `_sample` remain unchanged:

```python
    def observe(self) -> LocalConsoleObservation:
        return self._observe(None)

    def _observe(self, attempt: _PresenceAttempt | None) -> LocalConsoleObservation:
        if attempt is not None:
            attempt.check()
        before = self._sample()
        if attempt is not None:
            attempt.check()
        observation = before.observation()
        if not observation.interactive or observation.remote:
            return observation
        try:
            if attempt is not None and type(self._presence_verifier) is MacOSLocalUserPresenceVerifier:
                self._presence_verifier._verify(attempt)
            else:
                self._presence_verifier.verify()
        except (PermissionError, RuntimeError):
            if attempt is not None:
                attempt.check()
            return observation
        if attempt is not None:
            attempt.check()
        after = self._sample()
        if attempt is not None:
            attempt.check()
        return after.observation(confirmed=after == before)
```

Custom injected synchronous verifiers remain callable but cannot promise native cancellation; a blocked one retains the same busy slot. Do not call native operations from the event-loop thread to compensate.

Replace `_evaluate_macos_local_authentication` in full:

```python
def _evaluate_macos_local_authentication(
    localized_reason: str,
    timeout_seconds: float,
    *,
    attempt: _PresenceAttempt | None = None,
) -> bool:
    state = attempt or _PresenceAttempt()
    state.check()
    try:
        import LocalAuthentication
    except Exception:
        raise RuntimeError("macos_local_authentication_unavailable") from None
    context = None
    try:
        state.check()
        context = LocalAuthentication.LAContext.alloc().init()
        policy = LocalAuthentication.LAPolicyDeviceOwnerAuthentication
        can_evaluate = context.canEvaluatePolicy_error_(policy, None)
        if isinstance(can_evaluate, tuple):
            can_evaluate = can_evaluate[0]
        if can_evaluate is not True:
            raise RuntimeError("macos_local_authentication_unavailable")
        state.check()
        context.evaluatePolicy_localizedReason_reply_(policy, localized_reason, state.reply)
        if not state.wake.wait(timeout_seconds):
            state.deny()
            raise RuntimeError("macos_local_authentication_timeout")
        state.check()
        return state.result()
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError("macos_local_authentication_unavailable") from None
    finally:
        # Preserve a successful result, but seal exceptional/no-reply paths.
        with state.lock:
            state.closed = True
        if context is not None:
            try:
                context.invalidate()
            except Exception:
                state.deny()
                raise RuntimeError("macos_local_authentication_unavailable") from None
```

The native wait deadline bounds the asynchronous reply phase; it cannot bound a stuck call into the native API itself. Cancellation during that call is recorded immediately and wins when the worker regains control. Cleanup invalidates outside the lock, including capability denial and start exceptions. Invalidation failure denies the observation.

ROOT self-review correction: timeout/invalidation failure use deny(), not cancel().
Only caller cancellation sets cancelled. Otherwise the async inspector would bypass
the existing denial-audit path by mistaking ordinary native failure for cancellation.
The deterministic forced-wait fixture tests timeout through the real async source.

In `apps/core/src/tuntun_core/bootstrap/action_memory.py`, replace its imported `MacOSLocalConsoleInspector` with `AsyncMacOSLocalConsoleInspector`, change the receipt-source local to `console = AsyncMacOSLocalConsoleInspector()`, and replace its return statement with:

```python
        observation = await console.observe()
        return await local_presence.issue(observation, auth.binding)
```

Preserve the receipt service's existing denial audit path: completed unconfirmed observations reach `issue`, whose `_require_local_console` guard rejects them and records `auth.local_presence.issue_denied`. Do not add a guard in the backup source. The test spy records attempted deliveries separately from successful issuance and invokes that actual console guard; it does not fake successful authority for invalid observations. Cancellation tests assert zero attempted deliveries. These tests do not claim to execute the real audit persistence path, which remains unchanged. Drain diagnostics attach fixed, non-sensitive notes to the original CancelledError; neither callback errors nor arbitrary native exception text are published. The completion callback observes eventual worker exceptions.

In `tests/security/test_local_presence.py`, add this complete method to fake `_LAContext`:

```python
        def invalidate(self) -> None:
            calls.append(("LocalAuthentication.invalidate", None))
```

- [ ] Implement only the changes above; no exports are required for direct module imports.
- [ ] Designated implementer reruns `.venv/bin/python -m pytest -q tests/unit/auth/test_local_presence_async.py --tb=short`. Expected: all new cases pass; investigate any failure before proceeding.

### Step 3: Source review and acceptance

- [ ] Check every `issue` call remains outside worker/native callbacks; cancellation causes zero deliveries. Ordinary denied/unavailable/timeout observations follow the unchanged service denial-audit path and mint no authority.
- [ ] Review that admission clearing checks actual worker-terminal acknowledgement, including independent cancellation of the asyncio wrapper.

- [ ] Preserve the prior 76 + 11 acceptance tests with the exact safe selection below. Do not run the entire security module. No native QA is authorized.

```sh
.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py tests/security/test_local_presence.py -k 'local_console_post_auth or macos_local' --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/auth/test_local_presence_async.py tests/security/test_local_presence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/auth/test_local_presence_async.py tests/security/test_local_presence.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py
git diff --check -- apps/core/src/tuntun_core/services/auth/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/auth/test_local_presence_async.py tests/security/test_local_presence.py
```

Expected: 87 selected prior tests pass (11 deselected), new focused tests pass separately, static checks pass; retain inherited warnings. Production additions are fully annotated. Test native doubles deliberately use `Any` at PyObjC-shaped callback/module and production-composition spy seams; no real modules or native calls are reached. Formatting is routine mechanical implementation work; no new behavior may be added merely to quiet unrelated baseline errors.
- [ ] Report native lifecycle limitations: fake-module checks establish Python behavior only; a blocked native call stays busy; first-owner and PIN/code/Mac-auth owner recovery remain separate required work. No Git writes.

The SDK basis is `LAContext.h:130–139,179–187` under `/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk/System/Library/Frameworks/LocalAuthentication.framework/Versions/A/Headers`: callback threading is unspecified, the context must remain retained, and invalidation terminates policy evaluation and is idempotent. This plan introduces no claim about real PyObjC thread behavior.
