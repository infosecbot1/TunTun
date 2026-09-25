from __future__ import annotations

import asyncio
import json
import signal
import socket
import threading
from collections.abc import Iterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI, Request
from tuntun_core.config.settings import Settings
from tuntun_core.deploy import runtime_control as control
from tuntun_core.deploy.lifecycle import InstallationError, ReleaseLayout
from tuntun_core.deploy.service_application import OwnedServiceApplication


class FakeSocket:
    def __init__(self) -> None:
        self.closed = False
        self.stopping = threading.Event()

    def setsockopt(self, *args: object) -> None:
        pass

    def bind(self, address: object) -> None:
        pass

    def listen(self, backlog: int) -> None:
        pass

    def settimeout(self, timeout: float) -> None:
        pass

    def accept(self) -> Any:
        self.stopping.wait()
        raise OSError("fake listener stopped")

    def shutdown(self, how: int) -> None:
        self.stopping.set()

    def close(self) -> None:
        self.closed = True
        self.stopping.set()


class FakeConnection(FakeSocket):
    def __init__(self, path: str = "/request") -> None:
        super().__init__()
        self.raw = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
        self.response = b""

    def recv(self, size: int) -> bytes:
        raw, self.raw = self.raw, b""
        return raw

    def sendall(self, raw: bytes) -> None:
        self.response += raw


@pytest.fixture(autouse=True)
def blocked_external_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> Any:
        raise AssertionError("external boundary forbidden in installed loop tests")

    monkeypatch.setattr(control.ProductionServiceRuntime, "_storage_ready", lambda self: True)
    monkeypatch.setattr(control.ProductionServiceRuntime, "_reachy_available", lambda self: True)
    monkeypatch.setattr(control, "MacOSKeychainSecretProvider", forbidden)
    monkeypatch.setattr(control, "create_sqlcipher_engine", forbidden)
    monkeypatch.setattr(control, "discover_private_lan_address", forbidden)
    monkeypatch.setattr(control.InstalledPhase1Runtime, "reachy_available", forbidden)
    defaults = control.ProductionServiceRuntime.__init__.__kwdefaults__
    assert defaults is not None
    monkeypatch.setitem(defaults, "socket_factory", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "bind", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "listen", forbidden)


@pytest.fixture
def harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    sockets: list[FakeSocket] = []
    runtimes: list[control.ProductionServiceRuntime] = []

    def make(app: Any, *, socket_factory: Any = None, **kwargs: Any) -> Any:
        monkeypatch.setattr(
            control,
            "_installed_phase1_application_factory",
            lambda: lambda layout, settings, status: app,
        )

        def open_socket(family: int, kind: int) -> socket.socket:
            opened = FakeSocket()
            sockets.append(opened)
            return cast(socket.socket, opened)

        runtime = control.ProductionServiceRuntime(
            ReleaseLayout.for_home(tmp_path),
            Settings(),
            lan_address="192.168.1.20",
            socket_factory=socket_factory or open_socket,
            **kwargs,
        )
        runtimes.append(runtime)
        return runtime, sockets

    yield make
    for runtime in runtimes:
        runtime.stop()


def lifecycle_app(events: list[str], loops: list[asyncio.AbstractEventLoop]) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        events.append("startup")
        loops.append(asyncio.get_running_loop())
        yield
        events.append("shutdown")
        loops.append(asyncio.get_running_loop())

    app = FastAPI(lifespan=lifespan)

    @app.get("/request")
    async def request() -> dict[str, bool]:
        events.append("request")
        loops.append(asyncio.get_running_loop())
        return {"ok": True}

    return app


def test_supervisor_runs_once_only_lifespan(harness: Any) -> None:
    events: list[str] = []
    loops: list[asyncio.AbstractEventLoop] = []
    runtime, sockets = harness(lifecycle_app(events, loops))
    status = runtime.start()
    try:
        assert events == ["startup"]
        for listener in runtime._listeners:
            connection = FakeConnection()
            listener._handle(connection, ("127.0.0.1", 12345))
            assert connection.response.startswith(b"HTTP/1.1 200")
    finally:
        runtime.stop()
    assert events == ["startup", "request", "request", "shutdown"]
    assert len(set(loops)) == 1
    assert all(opened.closed for opened in sockets)
    assert status.protocol_version == "tuntun.core.phase1.service.v1"


def test_both_listeners_share_one_request_loop(harness: Any) -> None:
    loops: list[asyncio.AbstractEventLoop] = []
    runtime, _ = harness(lifecycle_app([], loops))
    runtime.start()
    try:
        for listener in runtime._listeners:
            listener._handle(FakeConnection(), ("127.0.0.1", 12345))
        assert len(set(loops)) == 1
    finally:
        runtime.stop()


@pytest.mark.parametrize("failure_stage", ["request", "response_serialization"])
def test_lifespan_failure_prevents_admitted_http_success(
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    crash = asyncio.Event()
    failed = threading.Event()
    failed_on_loop = asyncio.Event()
    primary = ValueError("private lifespan failure")

    async def app(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            await receive()
            await send({"type": "lifespan.startup.complete"})
            await crash.wait()
            raise primary
        if failure_stage == "request":
            crash.set()
            await failed_on_loop.wait()
            assert not owner.healthy
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b'{"ok":true}'})

    owner = OwnedServiceApplication(app)
    original_response = control._http_response

    def response(status: int, headers: list[tuple[bytes, bytes]], body: bytes) -> bytes:
        payload = original_response(status, headers, body)
        assert owner._loop is not None
        owner._loop.call_soon_threadsafe(crash.set)
        assert failed.wait(2)
        assert not owner.healthy
        return payload

    async def observe_failure() -> None:
        assert owner._lifespan is not None

        def done(task: asyncio.Task[None]) -> None:
            failed.set()
            failed_on_loop.set()

        owner._lifespan.add_done_callback(done)

    if failure_stage == "response_serialization":
        monkeypatch.setattr(control, "_http_response", response)
    try:
        owner.start()
        owner.call(observe_failure)
        listener = control._ASGIHTTPListener(
            control._Listener("127.0.0.1", 12345),
            app,
            lambda family, kind: cast(socket.socket, FakeSocket()),
            owner,
        )
        connection = FakeConnection()
        listener._handle(cast(socket.socket, connection), ("127.0.0.1", 12346))
        assert failed.is_set()
        assert connection.response.startswith(b"HTTP/1.1 500")
        assert b"private lifespan failure" not in connection.response
    finally:
        if owner._loop is not None and not owner._loop.is_closed():
            owner._loop.call_soon_threadsafe(crash.set)
        with suppress(BaseException):
            owner.stop()


def test_listener_interrupted_start_before_identity_retains_native_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = KeyboardInterrupt("listener bootstrap interrupted")
    bootstrap_entered = threading.Event()
    release_bootstrap = threading.Event()
    cleanup_entered = threading.Event()
    returned = threading.Event()
    native_returned = threading.Event()
    errors: list[BaseException] = []
    thread_errors: list[threading.ExceptHookArgs] = []
    original_start = threading.Thread.start
    original_set_ident = cast(Any, threading.Thread)._set_ident
    original_serve = control._ASGIHTTPListener._serve

    def set_ident(thread: threading.Thread) -> None:
        if thread.name.startswith("tuntun-asgi"):
            bootstrap_entered.set()
            release_bootstrap.wait()
        original_set_ident(thread)

    def start(thread: threading.Thread) -> None:
        if thread.name.startswith("tuntun-asgi"):

            def interrupt_wait(timeout: float | None = None) -> bool:
                assert bootstrap_entered.wait(2)
                raise primary

            monkeypatch.setattr(cast(Any, thread)._started, "wait", interrupt_wait)
        original_start(thread)

    def serve(listener: control._ASGIHTTPListener) -> None:
        try:
            original_serve(listener)
        finally:
            native_returned.set()

    monkeypatch.setattr(threading.Thread, "_set_ident", set_ident)
    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
    monkeypatch.setattr(control._ASGIHTTPListener, "_serve", serve)
    owner = OwnedServiceApplication(lifecycle_app([], []))
    owner.start()
    listener = control._ASGIHTTPListener(
        control._Listener("127.0.0.1", 12345),
        lifecycle_app([], []),
        lambda family, kind: cast(socket.socket, FakeSocket()),
        owner,
    )

    def run_start() -> None:
        try:
            listener.start()
        except BaseException as error:
            errors.append(error)
        finally:
            cleanup_entered.set()
            listener.stop()
            returned.set()

    caller = threading.Thread(target=run_start)
    caller.start()
    try:
        assert cleanup_entered.wait(2)
        assert listener._thread.ident is None
        assert not listener.closed
        assert not returned.is_set()
    finally:
        release_bootstrap.set()
        caller.join(2)
        assert native_returned.wait(2)
        listener._thread.join(2)
        listener.stop()
        owner.stop()
    assert not caller.is_alive()
    assert errors == [primary]
    assert thread_errors == []
    assert listener.closed


def test_blocked_response_send_does_not_prevent_runtime_teardown(harness: Any) -> None:
    sending = threading.Event()
    stopped = threading.Event()
    errors: list[BaseException] = []

    class BlockingConnection(FakeConnection):
        def sendall(self, raw: bytes) -> None:
            sending.set()
            self.stopping.wait()
            raise OSError("connection stopped during send")

    connection = BlockingConnection()

    class AcceptOnce(FakeSocket):
        def accept(self) -> Any:
            if not sending.is_set():
                return connection, ("127.0.0.1", 12346)
            return super().accept()

    opened: list[FakeSocket] = []

    def factory(family: int, kind: int) -> socket.socket:
        result = AcceptOnce() if not opened else FakeSocket()
        opened.append(result)
        return cast(socket.socket, result)

    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
    runtime.start()

    def stop() -> None:
        try:
            runtime.stop()
        except BaseException as error:
            errors.append(error)
        finally:
            stopped.set()

    stopper = threading.Thread(target=stop)
    try:
        assert sending.wait(2)
        stopper.start()
        assert stopped.wait(2)
        assert not errors
        assert not runtime._listeners
        assert connection.closed
    finally:
        connection.stopping.set()
        if stopper.ident is not None:
            stopper.join(2)
        runtime.stop()
    assert not stopper.is_alive()


def test_failed_startup_acquires_no_sockets_or_status(harness: Any) -> None:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        raise RuntimeError("synthetic startup failure")
        yield

    runtime, sockets = harness(FastAPI(lifespan=lifespan))
    with pytest.raises(RuntimeError, match="synthetic startup failure"):
        runtime.start()
    assert not sockets
    assert not (runtime.layout.data / "service-runtime-status.json").exists()
    assert not runtime._listeners


@pytest.mark.parametrize("failure", ["bind", "listen", "settimeout", "thread", "status"])
def test_partial_start_closes_every_acquired_socket(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    events: list[str] = []
    opened: list[FakeSocket] = []

    class FailingSocket(FakeSocket):
        def bind(self, address: object) -> None:
            if failure == "bind" and len(opened) == 2:
                raise OSError("synthetic bind failure")

        def listen(self, backlog: int) -> None:
            if failure == "listen" and len(opened) == 2:
                raise OSError("synthetic listen failure")

        def settimeout(self, timeout: float) -> None:
            if failure == "settimeout" and len(opened) == 2:
                raise OSError("synthetic settimeout failure")

    def factory(family: int, kind: int) -> socket.socket:
        result = FailingSocket()
        opened.append(result)
        return cast(socket.socket, result)

    original_start = threading.Thread.start

    def start(thread: threading.Thread) -> None:
        if failure == "thread" and thread.name.startswith("tuntun-asgi") and len(opened) == 2:
            raise RuntimeError("synthetic thread failure")
        original_start(thread)

    def write(*args: object) -> None:
        raise OSError("synthetic status failure")

    monkeypatch.setattr(threading.Thread, "start", start)
    if failure == "status":
        monkeypatch.setattr(control, "write_service_runtime_status", write)
    runtime, _ = harness(lifecycle_app(events, []), socket_factory=factory)
    with pytest.raises((RuntimeError, OSError), match=f"synthetic {failure} failure"):
        runtime.start()
    assert opened and all(item.closed for item in opened)
    assert events == ["startup", "shutdown"]
    assert not runtime._listeners
    assert not (runtime.layout.data / "service-runtime-status.json").exists()


def test_duplicate_start_preserves_running_service(harness: Any) -> None:
    events: list[str] = []
    runtime, sockets = harness(lifecycle_app(events, []))
    runtime.start()
    initial = tuple(runtime._listeners)
    with pytest.raises(RuntimeError, match="start"):
        runtime.start()
    assert tuple(runtime._listeners) == initial
    assert len(sockets) == 2
    assert events == ["startup"]
    connection = FakeConnection()
    runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
    assert connection.response.startswith(b"HTTP/1.1 200")


def test_run_forever_cleans_up_when_signal_setup_fails(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    runtime, sockets = harness(lifecycle_app(events, []))

    def install(*args: object) -> Any:
        raise RuntimeError("synthetic signal failure")

    monkeypatch.setattr(runtime, "_install_signal_handlers", install)
    with pytest.raises(RuntimeError, match="synthetic signal failure"):
        runtime.run_forever()
    assert all(item.closed for item in sockets)
    assert events == ["startup", "shutdown"]


def test_startup_precedes_acquisition_and_status_publication(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    runtime, _ = harness(lifecycle_app(events, []))
    original_factory = runtime._socket_factory
    original_write = control.write_service_runtime_status

    def factory(family: int, kind: int) -> socket.socket:
        assert events[0] == "startup"
        assert runtime._application is not None
        assert runtime._application.healthy
        assert len(runtime._listeners) >= 1
        events.append("socket")
        return cast(socket.socket, original_factory(family, kind))

    def write(layout: ReleaseLayout, status: control.ServiceRuntimeStatus) -> Path:
        assert events == ["startup", "socket", "socket"]
        events.append("status")
        return original_write(layout, status)

    runtime._socket_factory = factory
    monkeypatch.setattr(control, "write_service_runtime_status", write)
    runtime.start()
    assert events == ["startup", "socket", "socket", "status"]


def test_lifespan_state_is_copied_for_each_http_scope(harness: Any) -> None:
    shared: list[str] = []
    seen: list[object] = []

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        yield {"shared": shared, "value": "original"}

    app = FastAPI(lifespan=lifespan)

    @app.get("/request")
    async def request(request: Request) -> dict[str, bool]:
        seen.append(request.state.value)
        assert request.state.shared is shared
        request.state.value = "changed"
        request.state.shared.append("request")
        return {"ok": True}

    runtime, _ = harness(app)
    runtime.start()
    for listener in runtime._listeners:
        connection = FakeConnection()
        listener._handle(connection, ("127.0.0.1", 12345))
        assert connection.response.startswith(b"HTTP/1.1 200")
    assert seen == ["original", "original"]
    assert shared == ["request", "request"]


def test_stop_waits_for_request_finalizer_before_lifespan_shutdown(harness: Any) -> None:
    events: list[str] = []
    entered = threading.Event()
    finalizing = threading.Event()
    release: list[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = []

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        events.append("startup")
        yield
        events.append("shutdown")

    app = FastAPI(lifespan=lifespan)

    @app.get("/request")
    async def request() -> None:
        gate = asyncio.Event()
        release.append((asyncio.get_running_loop(), gate))
        entered.set()
        try:
            await asyncio.Future[None]()
        finally:
            events.append("finalizing")
            finalizing.set()
            await gate.wait()
            events.append("finalized")

    runtime, _ = harness(app)
    runtime.start()
    owner = runtime._application
    listeners = tuple(runtime._listeners)
    worker = threading.Thread(
        target=listeners[0]._handle,
        args=(FakeConnection(), ("127.0.0.1", 12345)),
    )
    errors: list[BaseException] = []

    def stop() -> None:
        try:
            runtime.stop()
        except BaseException as error:
            errors.append(error)

    stopper = threading.Thread(target=stop)
    worker.start()
    try:
        assert entered.wait(5)
        stopper.start()
        assert finalizing.wait(5)
        assert events == ["startup", "finalizing"]
        assert stopper.is_alive()
        assert all(listener._stop.is_set() for listener in listeners)
    finally:
        if release:
            loop, gate = release[0]
            loop.call_soon_threadsafe(gate.set)
        worker.join(5)
        if stopper.ident is not None:
            stopper.join(5)
    assert not worker.is_alive() and not stopper.is_alive()
    assert not errors
    assert events == ["startup", "finalizing", "finalized", "shutdown"]
    assert owner.closed
    assert all(listener.closed for listener in listeners)


def test_cleanup_attempts_every_resource_and_preserves_primary_failure(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    runtime, sockets = harness(lifecycle_app(events, []))
    original_factory = runtime._socket_factory

    def shutdown(how: int) -> None:
        raise RuntimeError("secondary shutdown failure")

    def factory(family: int, kind: int) -> socket.socket:
        result = original_factory(family, kind)
        if len(sockets) == 1:
            monkeypatch.setattr(result, "shutdown", shutdown)
        return cast(socket.socket, result)

    primary = OSError("primary status failure")

    def write(*args: object) -> None:
        raise primary

    runtime._socket_factory = factory
    monkeypatch.setattr(control, "write_service_runtime_status", write)
    with pytest.raises(OSError, match="primary status failure") as caught:
        runtime.start()
    assert caught.value is primary
    assert "secondary shutdown failure" in " ".join(primary.__notes__)
    assert all(opened.closed for opened in sockets)
    assert events == ["startup", "shutdown"]
    assert not runtime._listeners
    assert runtime._application is None


def test_startup_failure_retains_all_nested_cleanup_diagnostics(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, sockets = harness(lifecycle_app([], []))
    original_factory = runtime._socket_factory
    cleanup_failures: list[BaseException] = [
        OSError("first listener close failure"),
        RuntimeError("second listener close failure"),
    ]

    def factory(family: int, kind: int) -> socket.socket:
        opened = original_factory(family, kind)
        failure = cleanup_failures[len(sockets) - 1]
        original_close = opened.close
        attempted = False

        def close() -> None:
            nonlocal attempted
            if not attempted:
                attempted = True
                raise failure
            original_close()

        monkeypatch.setattr(opened, "close", close)
        return cast(socket.socket, opened)

    primary = OSError("primary status failure")

    def write(*args: object) -> None:
        raise primary

    runtime._socket_factory = factory
    monkeypatch.setattr(control, "write_service_runtime_status", write)
    with pytest.raises(OSError, match="primary status failure") as caught:
        runtime.start()
    assert caught.value is primary
    diagnostics = "\n".join(primary.__notes__)
    assert "first listener close failure" in diagnostics
    assert "second listener close failure" in diagnostics
    assert all(opened.closed for opened in sockets)
    assert not runtime._listeners
    assert runtime._application is None


def test_failed_close_retains_listener_until_retry(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, sockets = harness(lifecycle_app([], []))
    runtime.start()
    retained = runtime._listeners[0]
    original_close = sockets[0].close

    def fail_close() -> None:
        raise OSError("synthetic close failure")

    monkeypatch.setattr(sockets[0], "close", fail_close)
    with pytest.raises(OSError, match="synthetic close failure"):
        runtime.stop()
    assert runtime._listeners == [retained]
    assert not retained.closed
    assert sockets[1].closed
    assert runtime._application is None
    monkeypatch.setattr(sockets[0], "close", original_close)
    runtime.stop()
    assert retained.closed
    assert not runtime._listeners


def test_accepted_socket_racing_stop_closes_without_dispatch(harness: Any) -> None:
    accepted = threading.Event()
    release = threading.Event()
    connection = FakeConnection()
    events: list[str] = []

    class RacingSocket(FakeSocket):
        def accept(self) -> Any:
            accepted.set()
            assert release.wait(5)
            return connection, ("127.0.0.1", 12345)

    opened: list[FakeSocket] = []

    def factory(family: int, kind: int) -> socket.socket:
        result = RacingSocket() if not opened else FakeSocket()
        opened.append(result)
        return cast(socket.socket, result)

    runtime, _ = harness(lifecycle_app(events, []), socket_factory=factory)
    runtime.start()
    listener = runtime._listeners[0]
    try:
        assert accepted.wait(5)
        listener.request_stop()
    finally:
        release.set()
        runtime.stop()
    assert connection.closed
    assert not connection.response
    assert events == ["startup", "shutdown"]


def test_stop_unblocks_owned_accepted_socket_read(harness: Any) -> None:
    reading = threading.Event()

    class BlockedConnection(FakeConnection):
        def recv(self, size: int) -> bytes:
            reading.set()
            assert self.stopping.wait(5)
            raise OSError("connection shut down")

    connection = BlockedConnection()

    class AcceptingSocket(FakeSocket):
        def accept(self) -> Any:
            return connection, ("127.0.0.1", 12345)

    opened: list[FakeSocket] = []

    def factory(family: int, kind: int) -> socket.socket:
        result = AcceptingSocket() if not opened else FakeSocket()
        opened.append(result)
        return cast(socket.socket, result)

    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
    runtime.start()
    listeners = tuple(runtime._listeners)
    assert reading.wait(5)
    runtime.stop()
    assert connection.closed
    assert all(listener.closed for listener in listeners)


class FailingLifespanApp:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.fail: asyncio.Event | None = None
        self.ended = threading.Event()
        self.app = FastAPI()

    def add_api_route(self, *args: Any, **kwargs: Any) -> None:
        self.app.add_api_route(*args, **kwargs)

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "lifespan":
            await self.app(scope, receive, send)
            return
        self.loop = asyncio.get_running_loop()
        self.fail = asyncio.Event()
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await self.fail.wait()
        self.loop.call_soon(self.ended.set)
        raise RuntimeError("synthetic lifespan death")

    def trigger_failure(self) -> None:
        assert self.loop is not None and self.fail is not None
        self.loop.call_soon_threadsafe(self.fail.set)
        assert self.ended.wait(5)


def test_unhealthy_application_rejects_protocol_dispatch(harness: Any) -> None:
    app = FailingLifespanApp()
    runtime, sockets = harness(app)
    runtime.start()
    owner = runtime._application
    app.trigger_failure()
    try:
        connection = FakeConnection("/health/protocol")
        runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
        assert connection.response.startswith(b"HTTP/1.1 500")
        assert b"synthetic lifespan death" not in connection.response
    finally:
        with pytest.raises(RuntimeError):
            runtime.stop()
    assert all(item.closed for item in sockets)
    assert owner.closed


def test_run_forever_tears_down_after_lifespan_death(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = FailingLifespanApp()
    runtime, sockets = harness(app, sleep=lambda seconds: app.trigger_failure())
    restored: list[bool] = []
    monkeypatch.setattr(runtime, "_install_signal_handlers", lambda previous: None)
    monkeypatch.setattr(runtime, "_restore_signal_handlers", lambda previous: restored.append(True))
    with pytest.raises(InstallationError, match="service application unavailable"):
        runtime.run_forever()
    assert restored == [True]
    assert all(item.closed for item in sockets)
    assert not runtime._listeners and runtime._application is None


def test_partial_signal_install_restores_previous_handlers(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, sockets = harness(lifecycle_app([], []))
    previous: dict[int, object] = {signal.SIGINT: object(), signal.SIGTERM: object()}
    restored: list[int] = []

    def install(signum: int, handler: Any) -> None:
        if handler is previous[signum]:
            restored.append(signum)
        elif signum == signal.SIGTERM:
            raise RuntimeError("synthetic second signal failure")

    monkeypatch.setattr(signal, "getsignal", lambda signum: previous[signum])
    monkeypatch.setattr(signal, "signal", install)
    with pytest.raises(RuntimeError, match="synthetic second signal failure"):
        runtime.run_forever()
    assert restored == [signal.SIGINT, signal.SIGTERM]
    assert all(item.closed for item in sockets)


def test_default_health_and_protocol_payloads_remain_unchanged(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.bootstrap.container import production_installed_phase1_application

    runtime, _ = harness(FastAPI())
    monkeypatch.setattr(
        control,
        "_installed_phase1_application_factory",
        lambda: production_installed_phase1_application,
    )
    status = runtime.start()

    def request(path: str, code: int) -> Any:
        connection = FakeConnection(path)
        runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
        assert connection.response.startswith(f"HTTP/1.1 {code}".encode())
        assert b"cache-control: no-store" in connection.response.lower()
        return json.loads(connection.response.split(b"\r\n\r\n", 1)[1])

    assert request("/health/ready", 200) == {"status": "ok"}
    assert request("/health/protocol", 200) == {
        "pid": status.pid,
        "protocol_version": "tuntun.core.phase1.service.v1",
        "listeners": list(status.listeners),
        "admin": {"host": status.admin_host, "port": status.admin_port},
        "edge_gateway": {"host": status.edge_gateway_host, "port": status.edge_gateway_port},
        "probes": dict(status.probes),
        "reachy_available": True,
    }
    assert request("/health/probes/listener", 200) == {
        "ok": True,
        "probe": "listener",
        "failures": [],
    }
    assert request("/health/probes/reachy", 200) == {
        "ok": True,
        "probe": "reachy",
        "available": True,
    }
    assert request("/health/probes/unknown", 404) == {"ok": False, "probe": "unknown"}
    assert {route.name for route in runtime._listeners[0]._app.routes} == {
        "health.ready",
        "health.protocol",
        "health.probe",
    }


def test_stopped_listener_target_can_begin_after_socket_release(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled = threading.Event()
    release = threading.Event()
    failures: list[BaseException] = []
    original_run = threading.Thread.run

    def run(thread: threading.Thread) -> None:
        if thread.name.startswith("tuntun-asgi-127."):
            scheduled.set()
            assert release.wait(5)
        try:
            original_run(thread)
        except BaseException as error:
            failures.append(error)

    monkeypatch.setattr(threading.Thread, "run", run)
    runtime, _ = harness(lifecycle_app([], []))
    runtime.start()
    listener = runtime._listeners[0]
    try:
        assert scheduled.wait(5)
        listener.request_stop()
    finally:
        release.set()
        runtime.stop()
    assert not failures
    assert listener.closed


def test_listener_construction_does_not_acquire_socket(harness: Any) -> None:
    runtime, sockets = harness(lifecycle_app([], []))
    runtime.start()
    listener = control._ASGIHTTPListener(
        control._Listener("127.0.0.1", 8787),
        FastAPI(),
        runtime._socket_factory,
        runtime._application,
    )
    assert len(sockets) == 2
    listener.stop()
    assert listener.closed


def test_listener_stop_joins_without_timeout(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, _ = harness(lifecycle_app([], []))
    runtime.start()
    listener = runtime._listeners[0]
    observed: list[object] = []
    original_join = listener._thread.join

    def join(timeout: float | None = None) -> None:
        observed.append(timeout)
        original_join(timeout)

    monkeypatch.setattr(listener._thread, "join", join)
    listener.stop()
    assert observed == [None]
    assert listener.closed


def test_transport_failure_does_not_escape_listener_thread(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unhandled: list[object] = []
    monkeypatch.setattr(threading, "excepthook", unhandled.append)

    class FailingConnection(FakeConnection):
        def sendall(self, raw: bytes) -> None:
            raise RuntimeError("synthetic send failure")

    connection = FailingConnection()

    class AcceptingSocket(FakeSocket):
        def accept(self) -> Any:
            return connection, ("127.0.0.1", 12345)

    opened: list[FakeSocket] = []

    def factory(family: int, kind: int) -> socket.socket:
        result = AcceptingSocket() if not opened else FakeSocket()
        opened.append(result)
        return cast(socket.socket, result)

    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
    runtime.start()
    listener = runtime._listeners[0]
    listener._thread.join(5)
    assert not listener._thread.is_alive()
    assert not unhandled
    with pytest.raises(RuntimeError, match="synthetic send failure"):
        runtime.stop()
    assert connection.closed
    assert all(item.closed for item in opened)
    assert not runtime._listeners


def test_transport_failure_precedes_connection_close_failure(harness: Any) -> None:
    transport_failure = RuntimeError("primary transport failure")
    close_failure = OSError("secondary connection close failure")

    class FailingConnection(FakeConnection):
        def __init__(self) -> None:
            super().__init__()
            self.close_attempts = 0

        def sendall(self, raw: bytes) -> None:
            raise transport_failure

        def close(self) -> None:
            self.close_attempts += 1
            if self.close_attempts == 1:
                raise close_failure
            super().close()

    connection = FailingConnection()

    class AcceptingSocket(FakeSocket):
        def accept(self) -> Any:
            return connection, ("127.0.0.1", 12345)

    opened: list[FakeSocket] = []

    def factory(family: int, kind: int) -> socket.socket:
        result = AcceptingSocket() if not opened else FakeSocket()
        opened.append(result)
        return cast(socket.socket, result)

    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
    runtime.start()
    listener = runtime._listeners[0]
    listener._thread.join(5)
    assert not listener._thread.is_alive()
    with pytest.raises(RuntimeError, match="primary transport failure") as caught:
        runtime.stop()
    assert caught.value is transport_failure
    assert "secondary connection close failure" in "\n".join(transport_failure.__notes__)
    assert connection.closed
    assert all(item.closed for item in opened)
    assert not runtime._listeners


def test_application_failure_before_second_listener_prevents_status(harness: Any) -> None:
    app = FailingLifespanApp()
    runtime, sockets = harness(app)
    original_factory = runtime._socket_factory

    def factory(family: int, kind: int) -> socket.socket:
        app.trigger_failure()
        return cast(socket.socket, original_factory(family, kind))

    runtime._socket_factory = factory
    with pytest.raises(InstallationError, match="service application unavailable"):
        runtime.start()
    assert len(sockets) == 1 and sockets[0].closed
    assert not (runtime.layout.data / "service-runtime-status.json").exists()
    assert not runtime._listeners
    assert runtime._application is None


def test_signal_restoration_failure_does_not_skip_cleanup(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, sockets = harness(lifecycle_app([], []))
    runtime._sleep = lambda seconds: runtime._handle_signal(signal.SIGTERM, None)
    previous: dict[int, object] = {signal.SIGINT: object(), signal.SIGTERM: object()}
    restored: list[int] = []

    def install(signum: int, handler: Any) -> None:
        if handler is previous[signum]:
            restored.append(signum)
            if signum == signal.SIGINT:
                raise RuntimeError("synthetic restore failure")

    monkeypatch.setattr(signal, "getsignal", lambda signum: previous[signum])
    monkeypatch.setattr(signal, "signal", install)
    with pytest.raises(RuntimeError, match="synthetic restore failure"):
        runtime.run_forever()
    assert restored == [signal.SIGINT, signal.SIGTERM]
    assert all(item.closed for item in sockets)
    assert not runtime._listeners


def test_partial_thread_start_defers_join_until_application_stops(
    harness: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    runtime, sockets = harness(lifecycle_app(events, []))
    original_start = threading.Thread.start
    original_stop = control._ASGIHTTPListener.stop
    joined_while_healthy: list[bool] = []

    def start(thread: threading.Thread) -> None:
        original_start(thread)
        if thread.name.startswith("tuntun-asgi"):
            raise RuntimeError("synthetic interrupted thread start")

    def stop(listener: control._ASGIHTTPListener) -> None:
        joined_while_healthy.append(listener._application.healthy)
        original_stop(listener)

    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(control._ASGIHTTPListener, "stop", stop)
    with pytest.raises(RuntimeError, match="synthetic interrupted thread start"):
        runtime.start()
    assert joined_while_healthy == [False]
    assert events == ["startup", "shutdown"]
    assert all(item.closed for item in sockets)
    assert not runtime._listeners
