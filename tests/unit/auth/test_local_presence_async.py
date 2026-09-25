from __future__ import annotations

import asyncio
import logging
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

    def evaluatePolicy_localizedReason_reply_(
        self, policy: object, reason: str, reply: Any
    ) -> None:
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


def compose(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Native, lp.AsyncMacOSLocalConsoleInspector, Any, Any, Any, Issuances]:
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

    monkeypatch.setitem(
        sys.modules,
        "LocalAuthentication",
        SimpleNamespace(
            LAContext=SimpleNamespace(alloc=allocate),
            LAPolicyDeviceOwnerAuthentication=7,
        ),
    )
    inspector = lp.MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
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


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_wrapper", [False, True])
async def test_detached_worker_failure_is_reported_once_without_private_details(
    monkeypatch, caplog, cancel_wrapper
):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = threading.Event()
    caplog.set_level(logging.DEBUG, logger=lp.__name__)

    def failing_probe() -> str:
        loop.call_soon_threadsafe(entered.set)
        release.wait()
        raise ValueError("private authentication detail")

    monkeypatch.setattr(adapter._inspector, "_current_user_loader", failing_probe)
    task = asyncio.create_task(source(proposal, auth))
    worker = None
    terminal = None
    try:
        await asyncio.wait_for(entered.wait(), 2)
        worker = adapter._worker
        terminal = adapter._worker_terminal
        assert worker is not None and terminal is not None
        (worker if cancel_wrapper else task).cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(RuntimeError, match="busy"):
            await source(proposal, auth)
    finally:
        release.set()
        if terminal is not None:
            assert await asyncio.to_thread(terminal.wait, 2)
        if worker is not None:
            await asyncio.gather(worker, return_exceptions=True)
    records = [record for record in caplog.records if record.name == lp.__name__]
    assert [(record.levelno, record.getMessage()) for record in records] == [
        (logging.ERROR, "local presence worker failed")
    ]
    assert all(record.exc_info is None for record in records)
    assert "private authentication detail" not in caplog.text
    assert records[0].thread != threading.get_ident()
    assert native.reply is None and issued == [] and issued.attempted == []


@pytest.mark.asyncio
async def test_detached_expected_cancellation_is_not_reported_as_failure(monkeypatch, caplog):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = threading.Event()
    caplog.set_level(logging.DEBUG, logger=lp.__name__)

    def blocked_probe() -> str:
        loop.call_soon_threadsafe(entered.set)
        release.wait()
        return "alice"

    monkeypatch.setattr(adapter._inspector, "_current_user_loader", blocked_probe)
    task = asyncio.create_task(source(proposal, auth))
    worker = None
    terminal = None
    try:
        await asyncio.wait_for(entered.wait(), 2)
        worker = adapter._worker
        terminal = adapter._worker_terminal
        assert worker is not None and terminal is not None
        worker.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
        if terminal is not None:
            assert await asyncio.to_thread(terminal.wait, 2)
        if worker is not None:
            await asyncio.gather(worker, return_exceptions=True)
    records = [record for record in caplog.records if record.name == lp.__name__]
    assert [(record.levelno, record.getMessage()) for record in records] == [
        (logging.DEBUG, "local presence worker acknowledged cancellation")
    ]
    assert all(record.exc_info is None for record in records)
    assert native.reply is None and issued == [] and issued.attempted == []


@pytest.mark.asyncio
async def test_cancel_error_without_attempt_cancellation_is_reported_as_failure(
    monkeypatch, caplog
):
    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
    caplog.set_level(logging.DEBUG, logger=lp.__name__)

    def failing_probe() -> str:
        raise RuntimeError("macos_local_authentication_cancelled")

    monkeypatch.setattr(adapter._inspector, "_current_user_loader", failing_probe)
    with pytest.raises(RuntimeError, match="^macos_local_authentication_cancelled$"):
        await source(proposal, auth)
    records = [record for record in caplog.records if record.name == lp.__name__]
    assert [(record.levelno, record.getMessage()) for record in records] == [
        (logging.ERROR, "local presence worker failed")
    ]
    assert all(record.exc_info is None for record in records)
    assert native.reply is None and issued == [] and issued.attempted == []
