# Installed loop incremental review task-2-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/deploy/runtime_control.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/runtime_control.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/runtime_control.py
index ee19928..7310989 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/runtime_control.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/runtime_control.py
@@ -1,13 +1,12 @@
 from __future__ import annotations
 
-import asyncio
 import ipaddress
 import json
 import os
 import signal
 import socket
 import threading
 import time
 import urllib.error
 import urllib.request
 from collections.abc import Callable, Mapping
@@ -32,20 +31,21 @@ from tuntun_core.services.budget.month import singapore_month_key
 from .lifecycle import (
     InstallationError,
     PathSecurityError,
     ReadinessChecker,
     ReleaseLayout,
     _open_verified_regular_file,
     _select_required_lan_listener,
     _write_json_atomic,
     owner_home,
 )
+from .service_application import OwnedServiceApplication
 
 SERVICE_PROTOCOL_VERSION = "tuntun.core.phase1.service.v1"
 _DATABASE_SERVICE = "tuntun.database"
 _AUDIT_SERVICE = "tuntun.audit"
 _PRIVACY_SHIELD_KEY = "privacy.shield.active"
 _SERVICE_STATUS_FILE = "service-runtime-status.json"
 _KNOWN_PROBES = frozenset({"privacy", "listener", "storage", "network", "device", "reachy"})
 _REQUIRED_PROBES = ("privacy", "listener", "storage", "network", "device")
 _UTC_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"
 
@@ -430,34 +430,50 @@ class ProductionServiceRuntime:
     ) -> None:
         self.layout = layout
         self.settings = settings
         self.lan_address = lan_address
         self.require_rfc1918_lan = require_rfc1918_lan
         self._database_key = database_key
         self._audit_key = audit_key
         self._socket_factory = socket_factory
         self._sleep = sleep
         self._listeners: list[_ASGIHTTPListener] = []
+        self._application: OwnedServiceApplication | None = None
+        self._lifecycle_lock = threading.RLock()
+        self._started = False
         self._stop_requested = False
 
     def run_forever(self) -> int:
         self.start()
-        previous_handlers = self._install_signal_handlers()
+        previous_handlers: dict[int, Any] = {}
+        errors: list[BaseException] = []
         try:
+            self._install_signal_handlers(previous_handlers)
             while not self._stop_requested:
+                self._require_application_healthy()
                 self._sleep(0.5)
+        except BaseException as error:
+            errors.append(error)
         finally:
-            self._restore_signal_handlers(previous_handlers)
-            self.stop()
+            _attempt_cleanup(lambda: self._restore_signal_handlers(previous_handlers), errors)
+            _attempt_cleanup(self.stop, errors)
+        _raise_cleanup_errors(errors)
         return 0
 
     def start(self) -> ServiceRuntimeStatus:
+        with self._lifecycle_lock:
+            if self._started:
+                raise RuntimeError("service runtime start is single-use")
+            self._started = True
+            return self._start()
+
+    def _start(self) -> ServiceRuntimeStatus:
         lan_address = self.lan_address or discover_private_lan_address()
         if self.require_rfc1918_lan:
             _require_rfc1918(lan_address)
         else:
             _require_loopback_or_rfc1918(lan_address)
         listeners = (
             _Listener(self.settings.network.admin_host, self.settings.network.admin_port),
             _Listener(lan_address, self.settings.network.edge_gateway_port),
         )
         try:
@@ -487,33 +503,57 @@ class ProductionServiceRuntime:
                 reachy_available=reachy_available,
                 admin_host=self.settings.network.admin_host,
                 admin_port=self.settings.network.admin_port,
                 edge_gateway_host=lan_address,
                 edge_gateway_port=self.settings.network.edge_gateway_port,
                 admin_lan_port=self.settings.network.admin_lan_port,
                 require_rfc1918_lan=self.require_rfc1918_lan,
             )
             app = InstalledPhase1Runtime(self.layout, self.settings, status).application()
             _register_service_protocol_routes(app, lambda: status)
+            self._application = OwnedServiceApplication(app)
+            self._application.start()
             for listener in listeners:
-                opened = _ASGIHTTPListener(listener, app, self._socket_factory)
-                opened.start()
+                self._require_application_healthy()
+                opened = _ASGIHTTPListener(listener, app, self._socket_factory, self._application)
                 self._listeners.append(opened)
+                opened.start()
+            self._require_application_healthy()
             write_service_runtime_status(self.layout, status)
             return status
-        except BaseException:
-            self.stop()
+        except BaseException as error:
+            errors = [error]
+            _attempt_cleanup(self.stop, errors)
+            for secondary in errors[1:]:
+                _add_secondary_diagnostics(error, secondary, "service cleanup failed")
             raise
 
     def stop(self) -> None:
-        while self._listeners:
-            self._listeners.pop().stop()
+        with self._lifecycle_lock:
+            errors: list[BaseException] = []
+            application = self._application
+            if application is not None:
+                _attempt_cleanup(application.close_admission, errors)
+            for listener in self._listeners:
+                _attempt_cleanup(listener.request_stop, errors)
+            if application is not None:
+                _attempt_cleanup(application.stop, errors)
+            for listener in self._listeners:
+                _attempt_cleanup(listener.stop, errors)
+            self._listeners = [listener for listener in self._listeners if not listener.closed]
+            if application is not None and application.closed:
+                self._application = None
+            _raise_cleanup_errors(errors)
+
+    def _require_application_healthy(self) -> None:
+        if self._application is None or not self._application.healthy:
+            raise InstallationError("service application unavailable")
 
     def _storage_ready(self) -> bool:
         try:
             ProductionRuntimeControl(
                 self.layout,
                 database_key=self._database_key,
                 audit_key=self._audit_key,
             ).verify_audit_compatibility()
         except InstallationError:
             return False
@@ -541,36 +581,38 @@ class ProductionServiceRuntime:
             reachy_available=None,
             admin_host=self.settings.network.admin_host,
             admin_port=self.settings.network.admin_port,
             edge_gateway_host=self.lan_address or "127.0.0.1",
             edge_gateway_port=self.settings.network.edge_gateway_port,
             admin_lan_port=self.settings.network.admin_lan_port,
             require_rfc1918_lan=self.require_rfc1918_lan,
         )
         return InstalledPhase1Runtime(self.layout, self.settings, status).reachy_available()
 
-    def _install_signal_handlers(self) -> dict[int, Any]:
-        previous: dict[int, Any] = {}
+    def _install_signal_handlers(self, previous: dict[int, Any]) -> None:
         for signum in (signal.SIGINT, signal.SIGTERM):
             try:
                 previous[signum] = signal.getsignal(signum)
                 signal.signal(signum, self._handle_signal)
             except ValueError:
                 continue
-        return previous
 
     def _restore_signal_handlers(self, previous: Mapping[int, Any]) -> None:
+        errors: list[BaseException] = []
         for signum, handler in previous.items():
             try:
                 signal.signal(signum, handler)
             except ValueError:
                 continue
+            except BaseException as error:
+                errors.append(error)
+        _raise_cleanup_errors(errors)
 
     def _handle_signal(self, signum: int, frame: FrameType | None) -> None:
         del signum, frame
         self._stop_requested = True
 
 
 @dataclass(frozen=True, slots=True)
 class _Listener:
     host: str
     port: int
@@ -588,61 +630,160 @@ class _ServiceReadinessDependency:
         if any(self._status.probes.get(name) is not True for name in _REQUIRED_PROBES):
             raise RuntimeError("service_runtime_unready")
 
 
 class _ASGIHTTPListener:
     def __init__(
         self,
         listener: _Listener,
         app: Any,
         socket_factory: Callable[[int, int], socket.socket],
+        application: OwnedServiceApplication,
     ) -> None:
         self._listener = listener
         self._app = app
-        self._socket = _bind_listener(listener, socket_factory)
-        self._socket.settimeout(0.2)
+        self._application = application
+        self._socket_factory = socket_factory
+        self._socket: socket.socket | None = None
+        self._connections: set[socket.socket] = set()
+        self._ownership_lock = threading.Lock()
+        self._failure: BaseException | None = None
+        self._started = False
         self._stop = threading.Event()
         self._thread = threading.Thread(
             target=self._serve,
             name=f"tuntun-asgi-{listener.host}-{listener.port}",
             daemon=True,
         )
 
     def start(self) -> None:
-        self._thread.start()
+        if self._started or self._stop.is_set():
+            raise RuntimeError("listener start is single-use")
+        self._started = True
+
+        def acquire(family: int, kind: int) -> socket.socket:
+            opened = self._socket_factory(family, kind)
+            self._socket = opened
+            return opened
+
+        try:
+            opened = _bind_listener(self._listener, acquire)
+            opened.settimeout(0.2)
+            self._thread.start()
+        except BaseException as error:
+            errors = [error]
+            # The supervisor must drain application calls before joining a thread
+            # that may have begun running before start() reported failure.
+            _attempt_cleanup(self.request_stop, errors)
+            for secondary in errors[1:]:
+                _add_secondary_diagnostics(error, secondary, "listener cleanup failed")
+            raise
+
+    @property
+    def closed(self) -> bool:
+        with self._ownership_lock:
+            return (
+                self._stop.is_set()
+                and self._socket is None
+                and not self._connections
+                and not self._thread.is_alive()
+            )
+
+    def request_stop(self) -> None:
+        with self._ownership_lock:
+            self._stop.set()
+            listening = self._socket
+            connections = tuple(self._connections)
+        errors: list[BaseException] = []
+        for connection in (listening, *connections):
+            if connection is None:
+                continue
+            try:
+                connection.shutdown(socket.SHUT_RDWR)
+            except OSError:
+                pass
+            except BaseException as error:
+                errors.append(error)
+            try:
+                connection.close()
+            except BaseException as error:
+                errors.append(error)
+            else:
+                with self._ownership_lock:
+                    if connection is self._socket:
+                        self._socket = None
+                    self._connections.discard(connection)
+        _raise_cleanup_errors(errors)
 
     def stop(self) -> None:
-        self._stop.set()
-        with suppress(OSError):
-            self._socket.shutdown(socket.SHUT_RDWR)
-        with suppress(OSError):
-            self._socket.close()
-        if self._thread is not threading.current_thread():
-            self._thread.join(timeout=2.0)
+        if self._thread is threading.current_thread():
+            raise RuntimeError("listener cannot join its own thread")
+        errors: list[BaseException] = []
+        _attempt_cleanup(self.request_stop, errors)
+        if self._thread.ident is not None:
+            _attempt_cleanup(self._thread.join, errors)
+        if self._failure is not None:
+            errors.append(self._failure)
+        _raise_cleanup_errors(errors)
 
     def _serve(self) -> None:
+        listening = self._socket
+        if listening is None:
+            return
         while not self._stop.is_set():
             try:
-                connection, address = self._socket.accept()
+                connection, address = listening.accept()
             except TimeoutError:
                 continue
             except OSError:
                 break
-            with connection:
-                self._handle(connection, address)
+            except BaseException as error:
+                self._failure = error
+                self._stop.set()
+                break
+            with self._ownership_lock:
+                admitted = not self._stop.is_set()
+                self._connections.add(connection)
+            try:
+                if admitted:
+                    self._handle(connection, address)
+            except BaseException as error:
+                self._record_failure(error)
+                self._stop.set()
+            finally:
+                try:
+                    connection.close()
+                except BaseException as error:
+                    self._record_failure(error)
+                    self._stop.set()
+                else:
+                    with self._ownership_lock:
+                        self._connections.discard(connection)
+
+    def _record_failure(self, error: BaseException) -> None:
+        if self._failure is None:
+            self._failure = error
+            return
+        _add_secondary_diagnostics(self._failure, error, "listener cleanup failed")
 
     def _handle(self, connection: socket.socket, address: tuple[str, int]) -> None:
         try:
             connection.settimeout(1.0)
             raw = _read_http_request(connection)
-            status, headers, body = asyncio.run(
-                _invoke_asgi(self._app, raw, address, self._listener)
+            status, headers, body = self._application.call(
+                lambda: _invoke_asgi(
+                    self._app,
+                    raw,
+                    address,
+                    self._listener,
+                    state=self._application.scope_state(),
+                )
             )
             connection.sendall(_http_response(status, headers, body))
         except BaseException:
             with suppress(OSError):
                 connection.sendall(
                     b"HTTP/1.1 500 Internal Server Error\r\n"
                     b"content-type: application/json\r\n"
                     b"content-length: 18\r\n"
                     b"connection: close\r\n\r\n"
                     b'{"status":"error"}'
@@ -700,22 +841,26 @@ def _probe_payload(status: ServiceRuntimeStatus, probe_name: str) -> dict[str, o
         }
     ready = status.probes.get(probe_name) is True
     return {"ok": ready, "probe": probe_name}
 
 
 async def _invoke_asgi(
     app: Any,
     raw: bytes,
     client: tuple[str, int],
     listener: _Listener,
+    *,
+    state: Mapping[str, Any] | None = None,
 ) -> tuple[int, list[tuple[bytes, bytes]], bytes]:
     scope, body = _scope_from_request(raw, client, listener)
+    if state is not None:
+        scope["state"] = dict(state)
     messages = iter(({"type": "http.request", "body": body, "more_body": False},))
     status = 500
     headers: list[tuple[bytes, bytes]] = []
     chunks: list[bytes] = []
 
     async def receive() -> dict[str, object]:
         return next(messages, {"type": "http.request", "body": b"", "more_body": False})
 
     async def send(message: Mapping[str, object]) -> None:
         nonlocal status, headers
@@ -910,26 +1055,59 @@ def _upsert_runtime_setting(
 
 def _format_utc(value: datetime) -> str:
     return value.astimezone(UTC).strftime(_UTC_FORMAT)
 
 
 def _bind_listener(
     listener: _Listener,
     socket_factory: Callable[[int, int], socket.socket],
 ) -> socket.socket:
     opened = socket_factory(socket.AF_INET, socket.SOCK_STREAM)
-    opened.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
-    opened.bind((listener.host, listener.port))
-    opened.listen(128)
+    try:
+        opened.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
+        opened.bind((listener.host, listener.port))
+        opened.listen(128)
+    except BaseException as error:
+        try:
+            opened.close()
+        except BaseException as secondary:
+            error.add_note(f"socket cleanup failed: {secondary!r}")
+        raise
     return opened
 
 
+def _attempt_cleanup(operation: Callable[[], object], errors: list[BaseException]) -> None:
+    try:
+        operation()
+    except BaseException as error:
+        errors.append(error)
+
+
+def _add_secondary_diagnostics(
+    primary: BaseException,
+    secondary: BaseException,
+    relationship: str,
+) -> None:
+    secondary_notes = tuple(getattr(secondary, "__notes__", ()))
+    primary.add_note(f"{relationship}: {secondary!r}")
+    for note in secondary_notes:
+        primary.add_note(f"{relationship} detail: {note}")
+
+
+def _raise_cleanup_errors(errors: list[BaseException]) -> None:
+    if errors:
+        primary = errors[0]
+        for secondary in errors[1:]:
+            _add_secondary_diagnostics(primary, secondary, "service cleanup failed")
+        raise primary
+
+
 def _readiness_report(status: ServiceRuntimeStatus, *, require_reachy: bool) -> Any:
     lan_address = _select_required_lan_listener(
         status.listeners,
         edge_gateway_port=status.edge_gateway_port,
         require_rfc1918_lan=status.require_rfc1918_lan,
     )
     if lan_address is None:
         raise InstallationError("service listener probe unavailable")
     return ReadinessChecker(
         allowed_private_lan_ip=lan_address,

## tests/integration/deploy/test_installed_service_loop.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/integration/deploy/test_installed_service_loop.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_installed_service_loop.py
index e69de29..8b1d68a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/integration/deploy/test_installed_service_loop.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_installed_service_loop.py
@@ -0,0 +1,901 @@
+from __future__ import annotations
+
+import asyncio
+import json
+import signal
+import socket
+import threading
+from collections.abc import Iterator
+from contextlib import asynccontextmanager
+from pathlib import Path
+from typing import Any, cast
+
+import pytest
+from fastapi import FastAPI, Request
+from tuntun_core.config.settings import Settings
+from tuntun_core.deploy import runtime_control as control
+from tuntun_core.deploy.lifecycle import InstallationError, ReleaseLayout
+
+
+class FakeSocket:
+    def __init__(self) -> None:
+        self.closed = False
+        self.stopping = threading.Event()
+
+    def setsockopt(self, *args: object) -> None:
+        pass
+
+    def bind(self, address: object) -> None:
+        pass
+
+    def listen(self, backlog: int) -> None:
+        pass
+
+    def settimeout(self, timeout: float) -> None:
+        pass
+
+    def accept(self) -> Any:
+        self.stopping.wait()
+        raise OSError("fake listener stopped")
+
+    def shutdown(self, how: int) -> None:
+        self.stopping.set()
+
+    def close(self) -> None:
+        self.closed = True
+        self.stopping.set()
+
+
+class FakeConnection(FakeSocket):
+    def __init__(self, path: str = "/request") -> None:
+        super().__init__()
+        self.raw = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
+        self.response = b""
+
+    def recv(self, size: int) -> bytes:
+        raw, self.raw = self.raw, b""
+        return raw
+
+    def sendall(self, raw: bytes) -> None:
+        self.response += raw
+
+
+@pytest.fixture(autouse=True)
+def blocked_external_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
+    def forbidden(*args: object, **kwargs: object) -> Any:
+        raise AssertionError("external boundary forbidden in installed loop tests")
+
+    monkeypatch.setattr(control.ProductionServiceRuntime, "_storage_ready", lambda self: True)
+    monkeypatch.setattr(control.ProductionServiceRuntime, "_reachy_available", lambda self: True)
+    monkeypatch.setattr(control, "MacOSKeychainSecretProvider", forbidden)
+    monkeypatch.setattr(control, "create_sqlcipher_engine", forbidden)
+    monkeypatch.setattr(control, "discover_private_lan_address", forbidden)
+    monkeypatch.setattr(control.InstalledPhase1Runtime, "reachy_available", forbidden)
+    defaults = control.ProductionServiceRuntime.__init__.__kwdefaults__
+    assert defaults is not None
+    monkeypatch.setitem(defaults, "socket_factory", forbidden)
+    monkeypatch.setattr(socket, "create_connection", forbidden)
+    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
+    monkeypatch.setattr(socket.socket, "bind", forbidden)
+    monkeypatch.setattr(socket.socket, "connect", forbidden)
+    monkeypatch.setattr(socket.socket, "listen", forbidden)
+
+
+@pytest.fixture
+def harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
+    sockets: list[FakeSocket] = []
+    runtimes: list[control.ProductionServiceRuntime] = []
+
+    def make(app: Any, *, socket_factory: Any = None, **kwargs: Any) -> Any:
+        monkeypatch.setattr(
+            control,
+            "_installed_phase1_application_factory",
+            lambda: lambda layout, settings, status: app,
+        )
+
+        def open_socket(family: int, kind: int) -> socket.socket:
+            opened = FakeSocket()
+            sockets.append(opened)
+            return cast(socket.socket, opened)
+
+        runtime = control.ProductionServiceRuntime(
+            ReleaseLayout.for_home(tmp_path),
+            Settings(),
+            lan_address="192.168.1.20",
+            socket_factory=socket_factory or open_socket,
+            **kwargs,
+        )
+        runtimes.append(runtime)
+        return runtime, sockets
+
+    yield make
+    for runtime in runtimes:
+        runtime.stop()
+
+
+def lifecycle_app(events: list[str], loops: list[asyncio.AbstractEventLoop]) -> FastAPI:
+    @asynccontextmanager
+    async def lifespan(app: FastAPI) -> Any:
+        events.append("startup")
+        loops.append(asyncio.get_running_loop())
+        yield
+        events.append("shutdown")
+        loops.append(asyncio.get_running_loop())
+
+    app = FastAPI(lifespan=lifespan)
+
+    @app.get("/request")
+    async def request() -> dict[str, bool]:
+        events.append("request")
+        loops.append(asyncio.get_running_loop())
+        return {"ok": True}
+
+    return app
+
+
+def test_supervisor_runs_once_only_lifespan(harness: Any) -> None:
+    events: list[str] = []
+    loops: list[asyncio.AbstractEventLoop] = []
+    runtime, sockets = harness(lifecycle_app(events, loops))
+    status = runtime.start()
+    try:
+        assert events == ["startup"]
+        for listener in runtime._listeners:
+            connection = FakeConnection()
+            listener._handle(connection, ("127.0.0.1", 12345))
+            assert connection.response.startswith(b"HTTP/1.1 200")
+    finally:
+        runtime.stop()
+    assert events == ["startup", "request", "request", "shutdown"]
+    assert len(set(loops)) == 1
+    assert all(opened.closed for opened in sockets)
+    assert status.protocol_version == "tuntun.core.phase1.service.v1"
+
+
+def test_both_listeners_share_one_request_loop(harness: Any) -> None:
+    loops: list[asyncio.AbstractEventLoop] = []
+    runtime, _ = harness(lifecycle_app([], loops))
+    runtime.start()
+    try:
+        for listener in runtime._listeners:
+            listener._handle(FakeConnection(), ("127.0.0.1", 12345))
+        assert len(set(loops)) == 1
+    finally:
+        runtime.stop()
+
+
+def test_failed_startup_acquires_no_sockets_or_status(harness: Any) -> None:
+    @asynccontextmanager
+    async def lifespan(app: FastAPI) -> Any:
+        raise RuntimeError("synthetic startup failure")
+        yield
+
+    runtime, sockets = harness(FastAPI(lifespan=lifespan))
+    with pytest.raises(RuntimeError, match="synthetic startup failure"):
+        runtime.start()
+    assert not sockets
+    assert not (runtime.layout.data / "service-runtime-status.json").exists()
+    assert not runtime._listeners
+
+
+@pytest.mark.parametrize("failure", ["bind", "listen", "settimeout", "thread", "status"])
+def test_partial_start_closes_every_acquired_socket(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+    failure: str,
+) -> None:
+    events: list[str] = []
+    opened: list[FakeSocket] = []
+
+    class FailingSocket(FakeSocket):
+        def bind(self, address: object) -> None:
+            if failure == "bind" and len(opened) == 2:
+                raise OSError("synthetic bind failure")
+
+        def listen(self, backlog: int) -> None:
+            if failure == "listen" and len(opened) == 2:
+                raise OSError("synthetic listen failure")
+
+        def settimeout(self, timeout: float) -> None:
+            if failure == "settimeout" and len(opened) == 2:
+                raise OSError("synthetic settimeout failure")
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = FailingSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    original_start = threading.Thread.start
+
+    def start(thread: threading.Thread) -> None:
+        if failure == "thread" and thread.name.startswith("tuntun-asgi") and len(opened) == 2:
+            raise RuntimeError("synthetic thread failure")
+        original_start(thread)
+
+    def write(*args: object) -> None:
+        raise OSError("synthetic status failure")
+
+    monkeypatch.setattr(threading.Thread, "start", start)
+    if failure == "status":
+        monkeypatch.setattr(control, "write_service_runtime_status", write)
+    runtime, _ = harness(lifecycle_app(events, []), socket_factory=factory)
+    with pytest.raises((RuntimeError, OSError), match=f"synthetic {failure} failure"):
+        runtime.start()
+    assert opened and all(item.closed for item in opened)
+    assert events == ["startup", "shutdown"]
+    assert not runtime._listeners
+    assert not (runtime.layout.data / "service-runtime-status.json").exists()
+
+
+def test_duplicate_start_preserves_running_service(harness: Any) -> None:
+    events: list[str] = []
+    runtime, sockets = harness(lifecycle_app(events, []))
+    runtime.start()
+    initial = tuple(runtime._listeners)
+    with pytest.raises(RuntimeError, match="start"):
+        runtime.start()
+    assert tuple(runtime._listeners) == initial
+    assert len(sockets) == 2
+    assert events == ["startup"]
+    connection = FakeConnection()
+    runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
+    assert connection.response.startswith(b"HTTP/1.1 200")
+
+
+def test_run_forever_cleans_up_when_signal_setup_fails(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    runtime, sockets = harness(lifecycle_app(events, []))
+
+    def install(*args: object) -> Any:
+        raise RuntimeError("synthetic signal failure")
+
+    monkeypatch.setattr(runtime, "_install_signal_handlers", install)
+    with pytest.raises(RuntimeError, match="synthetic signal failure"):
+        runtime.run_forever()
+    assert all(item.closed for item in sockets)
+    assert events == ["startup", "shutdown"]
+
+
+def test_startup_precedes_acquisition_and_status_publication(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    runtime, _ = harness(lifecycle_app(events, []))
+    original_factory = runtime._socket_factory
+    original_write = control.write_service_runtime_status
+
+    def factory(family: int, kind: int) -> socket.socket:
+        assert events[0] == "startup"
+        assert runtime._application is not None
+        assert runtime._application.healthy
+        assert len(runtime._listeners) >= 1
+        events.append("socket")
+        return cast(socket.socket, original_factory(family, kind))
+
+    def write(layout: ReleaseLayout, status: control.ServiceRuntimeStatus) -> Path:
+        assert events == ["startup", "socket", "socket"]
+        events.append("status")
+        return original_write(layout, status)
+
+    runtime._socket_factory = factory
+    monkeypatch.setattr(control, "write_service_runtime_status", write)
+    runtime.start()
+    assert events == ["startup", "socket", "socket", "status"]
+
+
+def test_lifespan_state_is_copied_for_each_http_scope(harness: Any) -> None:
+    shared: list[str] = []
+    seen: list[object] = []
+
+    @asynccontextmanager
+    async def lifespan(app: FastAPI) -> Any:
+        yield {"shared": shared, "value": "original"}
+
+    app = FastAPI(lifespan=lifespan)
+
+    @app.get("/request")
+    async def request(request: Request) -> dict[str, bool]:
+        seen.append(request.state.value)
+        assert request.state.shared is shared
+        request.state.value = "changed"
+        request.state.shared.append("request")
+        return {"ok": True}
+
+    runtime, _ = harness(app)
+    runtime.start()
+    for listener in runtime._listeners:
+        connection = FakeConnection()
+        listener._handle(connection, ("127.0.0.1", 12345))
+        assert connection.response.startswith(b"HTTP/1.1 200")
+    assert seen == ["original", "original"]
+    assert shared == ["request", "request"]
+
+
+def test_stop_waits_for_request_finalizer_before_lifespan_shutdown(harness: Any) -> None:
+    events: list[str] = []
+    entered = threading.Event()
+    finalizing = threading.Event()
+    release: list[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = []
+
+    @asynccontextmanager
+    async def lifespan(app: FastAPI) -> Any:
+        events.append("startup")
+        yield
+        events.append("shutdown")
+
+    app = FastAPI(lifespan=lifespan)
+
+    @app.get("/request")
+    async def request() -> None:
+        gate = asyncio.Event()
+        release.append((asyncio.get_running_loop(), gate))
+        entered.set()
+        try:
+            await asyncio.Future[None]()
+        finally:
+            events.append("finalizing")
+            finalizing.set()
+            await gate.wait()
+            events.append("finalized")
+
+    runtime, _ = harness(app)
+    runtime.start()
+    owner = runtime._application
+    listeners = tuple(runtime._listeners)
+    worker = threading.Thread(
+        target=listeners[0]._handle,
+        args=(FakeConnection(), ("127.0.0.1", 12345)),
+    )
+    errors: list[BaseException] = []
+
+    def stop() -> None:
+        try:
+            runtime.stop()
+        except BaseException as error:
+            errors.append(error)
+
+    stopper = threading.Thread(target=stop)
+    worker.start()
+    try:
+        assert entered.wait(5)
+        stopper.start()
+        assert finalizing.wait(5)
+        assert events == ["startup", "finalizing"]
+        assert stopper.is_alive()
+        assert all(listener._stop.is_set() for listener in listeners)
+    finally:
+        if release:
+            loop, gate = release[0]
+            loop.call_soon_threadsafe(gate.set)
+        worker.join(5)
+        if stopper.ident is not None:
+            stopper.join(5)
+    assert not worker.is_alive() and not stopper.is_alive()
+    assert not errors
+    assert events == ["startup", "finalizing", "finalized", "shutdown"]
+    assert owner.closed
+    assert all(listener.closed for listener in listeners)
+
+
+def test_cleanup_attempts_every_resource_and_preserves_primary_failure(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    runtime, sockets = harness(lifecycle_app(events, []))
+    original_factory = runtime._socket_factory
+
+    def shutdown(how: int) -> None:
+        raise RuntimeError("secondary shutdown failure")
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = original_factory(family, kind)
+        if len(sockets) == 1:
+            monkeypatch.setattr(result, "shutdown", shutdown)
+        return cast(socket.socket, result)
+
+    primary = OSError("primary status failure")
+
+    def write(*args: object) -> None:
+        raise primary
+
+    runtime._socket_factory = factory
+    monkeypatch.setattr(control, "write_service_runtime_status", write)
+    with pytest.raises(OSError, match="primary status failure") as caught:
+        runtime.start()
+    assert caught.value is primary
+    assert "secondary shutdown failure" in " ".join(primary.__notes__)
+    assert all(opened.closed for opened in sockets)
+    assert events == ["startup", "shutdown"]
+    assert not runtime._listeners
+    assert runtime._application is None
+
+
+def test_startup_failure_retains_all_nested_cleanup_diagnostics(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    runtime, sockets = harness(lifecycle_app([], []))
+    original_factory = runtime._socket_factory
+    cleanup_failures: list[BaseException] = [
+        OSError("first listener close failure"),
+        RuntimeError("second listener close failure"),
+    ]
+
+    def factory(family: int, kind: int) -> socket.socket:
+        opened = original_factory(family, kind)
+        failure = cleanup_failures[len(sockets) - 1]
+        original_close = opened.close
+        attempted = False
+
+        def close() -> None:
+            nonlocal attempted
+            if not attempted:
+                attempted = True
+                raise failure
+            original_close()
+
+        monkeypatch.setattr(opened, "close", close)
+        return cast(socket.socket, opened)
+
+    primary = OSError("primary status failure")
+
+    def write(*args: object) -> None:
+        raise primary
+
+    runtime._socket_factory = factory
+    monkeypatch.setattr(control, "write_service_runtime_status", write)
+    with pytest.raises(OSError, match="primary status failure") as caught:
+        runtime.start()
+    assert caught.value is primary
+    diagnostics = "\n".join(primary.__notes__)
+    assert "first listener close failure" in diagnostics
+    assert "second listener close failure" in diagnostics
+    assert all(opened.closed for opened in sockets)
+    assert not runtime._listeners
+    assert runtime._application is None
+
+
+def test_failed_close_retains_listener_until_retry(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    runtime, sockets = harness(lifecycle_app([], []))
+    runtime.start()
+    retained = runtime._listeners[0]
+    original_close = sockets[0].close
+
+    def fail_close() -> None:
+        raise OSError("synthetic close failure")
+
+    monkeypatch.setattr(sockets[0], "close", fail_close)
+    with pytest.raises(OSError, match="synthetic close failure"):
+        runtime.stop()
+    assert runtime._listeners == [retained]
+    assert not retained.closed
+    assert sockets[1].closed
+    assert runtime._application is None
+    monkeypatch.setattr(sockets[0], "close", original_close)
+    runtime.stop()
+    assert retained.closed
+    assert not runtime._listeners
+
+
+def test_accepted_socket_racing_stop_closes_without_dispatch(harness: Any) -> None:
+    accepted = threading.Event()
+    release = threading.Event()
+    connection = FakeConnection()
+    events: list[str] = []
+
+    class RacingSocket(FakeSocket):
+        def accept(self) -> Any:
+            accepted.set()
+            assert release.wait(5)
+            return connection, ("127.0.0.1", 12345)
+
+    opened: list[FakeSocket] = []
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = RacingSocket() if not opened else FakeSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    runtime, _ = harness(lifecycle_app(events, []), socket_factory=factory)
+    runtime.start()
+    listener = runtime._listeners[0]
+    try:
+        assert accepted.wait(5)
+        listener.request_stop()
+    finally:
+        release.set()
+        runtime.stop()
+    assert connection.closed
+    assert not connection.response
+    assert events == ["startup", "shutdown"]
+
+
+def test_stop_unblocks_owned_accepted_socket_read(harness: Any) -> None:
+    reading = threading.Event()
+
+    class BlockedConnection(FakeConnection):
+        def recv(self, size: int) -> bytes:
+            reading.set()
+            assert self.stopping.wait(5)
+            raise OSError("connection shut down")
+
+    connection = BlockedConnection()
+
+    class AcceptingSocket(FakeSocket):
+        def accept(self) -> Any:
+            return connection, ("127.0.0.1", 12345)
+
+    opened: list[FakeSocket] = []
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = AcceptingSocket() if not opened else FakeSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
+    runtime.start()
+    listeners = tuple(runtime._listeners)
+    assert reading.wait(5)
+    runtime.stop()
+    assert connection.closed
+    assert all(listener.closed for listener in listeners)
+
+
+class FailingLifespanApp:
+    def __init__(self) -> None:
+        self.loop: asyncio.AbstractEventLoop | None = None
+        self.fail: asyncio.Event | None = None
+        self.ended = threading.Event()
+        self.app = FastAPI()
+
+    def add_api_route(self, *args: Any, **kwargs: Any) -> None:
+        self.app.add_api_route(*args, **kwargs)
+
+    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
+        if scope["type"] != "lifespan":
+            await self.app(scope, receive, send)
+            return
+        self.loop = asyncio.get_running_loop()
+        self.fail = asyncio.Event()
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await self.fail.wait()
+        self.loop.call_soon(self.ended.set)
+        raise RuntimeError("synthetic lifespan death")
+
+    def trigger_failure(self) -> None:
+        assert self.loop is not None and self.fail is not None
+        self.loop.call_soon_threadsafe(self.fail.set)
+        assert self.ended.wait(5)
+
+
+def test_unhealthy_application_rejects_protocol_dispatch(harness: Any) -> None:
+    app = FailingLifespanApp()
+    runtime, sockets = harness(app)
+    runtime.start()
+    owner = runtime._application
+    app.trigger_failure()
+    try:
+        connection = FakeConnection("/health/protocol")
+        runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
+        assert connection.response.startswith(b"HTTP/1.1 500")
+        assert b"synthetic lifespan death" not in connection.response
+    finally:
+        with pytest.raises(RuntimeError):
+            runtime.stop()
+    assert all(item.closed for item in sockets)
+    assert owner.closed
+
+
+def test_run_forever_tears_down_after_lifespan_death(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    app = FailingLifespanApp()
+    runtime, sockets = harness(app, sleep=lambda seconds: app.trigger_failure())
+    restored: list[bool] = []
+    monkeypatch.setattr(runtime, "_install_signal_handlers", lambda previous: None)
+    monkeypatch.setattr(runtime, "_restore_signal_handlers", lambda previous: restored.append(True))
+    with pytest.raises(InstallationError, match="service application unavailable"):
+        runtime.run_forever()
+    assert restored == [True]
+    assert all(item.closed for item in sockets)
+    assert not runtime._listeners and runtime._application is None
+
+
+def test_partial_signal_install_restores_previous_handlers(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    runtime, sockets = harness(lifecycle_app([], []))
+    previous: dict[int, object] = {signal.SIGINT: object(), signal.SIGTERM: object()}
+    restored: list[int] = []
+
+    def install(signum: int, handler: Any) -> None:
+        if handler is previous[signum]:
+            restored.append(signum)
+        elif signum == signal.SIGTERM:
+            raise RuntimeError("synthetic second signal failure")
+
+    monkeypatch.setattr(signal, "getsignal", lambda signum: previous[signum])
+    monkeypatch.setattr(signal, "signal", install)
+    with pytest.raises(RuntimeError, match="synthetic second signal failure"):
+        runtime.run_forever()
+    assert restored == [signal.SIGINT, signal.SIGTERM]
+    assert all(item.closed for item in sockets)
+
+
+def test_default_health_and_protocol_payloads_remain_unchanged(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    from tuntun_core.bootstrap.container import production_installed_phase1_application
+
+    runtime, _ = harness(FastAPI())
+    monkeypatch.setattr(
+        control,
+        "_installed_phase1_application_factory",
+        lambda: production_installed_phase1_application,
+    )
+    status = runtime.start()
+
+    def request(path: str, code: int) -> Any:
+        connection = FakeConnection(path)
+        runtime._listeners[0]._handle(connection, ("127.0.0.1", 12345))
+        assert connection.response.startswith(f"HTTP/1.1 {code}".encode())
+        assert b"cache-control: no-store" in connection.response.lower()
+        return json.loads(connection.response.split(b"\r\n\r\n", 1)[1])
+
+    assert request("/health/ready", 200) == {"status": "ok"}
+    assert request("/health/protocol", 200) == {
+        "pid": status.pid,
+        "protocol_version": "tuntun.core.phase1.service.v1",
+        "listeners": list(status.listeners),
+        "admin": {"host": status.admin_host, "port": status.admin_port},
+        "edge_gateway": {"host": status.edge_gateway_host, "port": status.edge_gateway_port},
+        "probes": dict(status.probes),
+        "reachy_available": True,
+    }
+    assert request("/health/probes/listener", 200) == {
+        "ok": True,
+        "probe": "listener",
+        "failures": [],
+    }
+    assert request("/health/probes/reachy", 200) == {
+        "ok": True,
+        "probe": "reachy",
+        "available": True,
+    }
+    assert request("/health/probes/unknown", 404) == {"ok": False, "probe": "unknown"}
+    assert {route.name for route in runtime._listeners[0]._app.routes} == {
+        "health.ready",
+        "health.protocol",
+        "health.probe",
+    }
+
+
+def test_stopped_listener_target_can_begin_after_socket_release(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    scheduled = threading.Event()
+    release = threading.Event()
+    failures: list[BaseException] = []
+    original_run = threading.Thread.run
+
+    def run(thread: threading.Thread) -> None:
+        if thread.name.startswith("tuntun-asgi-127."):
+            scheduled.set()
+            assert release.wait(5)
+        try:
+            original_run(thread)
+        except BaseException as error:
+            failures.append(error)
+
+    monkeypatch.setattr(threading.Thread, "run", run)
+    runtime, _ = harness(lifecycle_app([], []))
+    runtime.start()
+    listener = runtime._listeners[0]
+    try:
+        assert scheduled.wait(5)
+        listener.request_stop()
+    finally:
+        release.set()
+        runtime.stop()
+    assert not failures
+    assert listener.closed
+
+
+def test_listener_construction_does_not_acquire_socket(harness: Any) -> None:
+    runtime, sockets = harness(lifecycle_app([], []))
+    runtime.start()
+    listener = control._ASGIHTTPListener(
+        control._Listener("127.0.0.1", 8787),
+        FastAPI(),
+        runtime._socket_factory,
+        runtime._application,
+    )
+    assert len(sockets) == 2
+    listener.stop()
+    assert listener.closed
+
+
+def test_listener_stop_joins_without_timeout(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    runtime, _ = harness(lifecycle_app([], []))
+    runtime.start()
+    listener = runtime._listeners[0]
+    observed: list[object] = []
+    original_join = listener._thread.join
+
+    def join(timeout: float | None = None) -> None:
+        observed.append(timeout)
+        original_join(timeout)
+
+    monkeypatch.setattr(listener._thread, "join", join)
+    listener.stop()
+    assert observed == [None]
+    assert listener.closed
+
+
+def test_transport_failure_does_not_escape_listener_thread(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    unhandled: list[object] = []
+    monkeypatch.setattr(threading, "excepthook", unhandled.append)
+
+    class FailingConnection(FakeConnection):
+        def sendall(self, raw: bytes) -> None:
+            raise RuntimeError("synthetic send failure")
+
+    connection = FailingConnection()
+
+    class AcceptingSocket(FakeSocket):
+        def accept(self) -> Any:
+            return connection, ("127.0.0.1", 12345)
+
+    opened: list[FakeSocket] = []
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = AcceptingSocket() if not opened else FakeSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
+    runtime.start()
+    listener = runtime._listeners[0]
+    listener._thread.join(5)
+    assert not listener._thread.is_alive()
+    assert not unhandled
+    with pytest.raises(RuntimeError, match="synthetic send failure"):
+        runtime.stop()
+    assert connection.closed
+    assert all(item.closed for item in opened)
+    assert not runtime._listeners
+
+
+def test_transport_failure_precedes_connection_close_failure(harness: Any) -> None:
+    transport_failure = RuntimeError("primary transport failure")
+    close_failure = OSError("secondary connection close failure")
+
+    class FailingConnection(FakeConnection):
+        def __init__(self) -> None:
+            super().__init__()
+            self.close_attempts = 0
+
+        def sendall(self, raw: bytes) -> None:
+            raise transport_failure
+
+        def close(self) -> None:
+            self.close_attempts += 1
+            if self.close_attempts == 1:
+                raise close_failure
+            super().close()
+
+    connection = FailingConnection()
+
+    class AcceptingSocket(FakeSocket):
+        def accept(self) -> Any:
+            return connection, ("127.0.0.1", 12345)
+
+    opened: list[FakeSocket] = []
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = AcceptingSocket() if not opened else FakeSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
+    runtime.start()
+    listener = runtime._listeners[0]
+    listener._thread.join(5)
+    assert not listener._thread.is_alive()
+    with pytest.raises(RuntimeError, match="primary transport failure") as caught:
+        runtime.stop()
+    assert caught.value is transport_failure
+    assert "secondary connection close failure" in "\n".join(transport_failure.__notes__)
+    assert connection.closed
+    assert all(item.closed for item in opened)
+    assert not runtime._listeners
+
+
+def test_application_failure_before_second_listener_prevents_status(harness: Any) -> None:
+    app = FailingLifespanApp()
+    runtime, sockets = harness(app)
+    original_factory = runtime._socket_factory
+
+    def factory(family: int, kind: int) -> socket.socket:
+        app.trigger_failure()
+        return cast(socket.socket, original_factory(family, kind))
+
+    runtime._socket_factory = factory
+    with pytest.raises(InstallationError, match="service application unavailable"):
+        runtime.start()
+    assert len(sockets) == 1 and sockets[0].closed
+    assert not (runtime.layout.data / "service-runtime-status.json").exists()
+    assert not runtime._listeners
+    assert runtime._application is None
+
+
+def test_signal_restoration_failure_does_not_skip_cleanup(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    runtime, sockets = harness(lifecycle_app([], []))
+    runtime._sleep = lambda seconds: runtime._handle_signal(signal.SIGTERM, None)
+    previous: dict[int, object] = {signal.SIGINT: object(), signal.SIGTERM: object()}
+    restored: list[int] = []
+
+    def install(signum: int, handler: Any) -> None:
+        if handler is previous[signum]:
+            restored.append(signum)
+            if signum == signal.SIGINT:
+                raise RuntimeError("synthetic restore failure")
+
+    monkeypatch.setattr(signal, "getsignal", lambda signum: previous[signum])
+    monkeypatch.setattr(signal, "signal", install)
+    with pytest.raises(RuntimeError, match="synthetic restore failure"):
+        runtime.run_forever()
+    assert restored == [signal.SIGINT, signal.SIGTERM]
+    assert all(item.closed for item in sockets)
+    assert not runtime._listeners
+
+
+def test_partial_thread_start_defers_join_until_application_stops(
+    harness: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    runtime, sockets = harness(lifecycle_app(events, []))
+    original_start = threading.Thread.start
+    original_stop = control._ASGIHTTPListener.stop
+    joined_while_healthy: list[bool] = []
+
+    def start(thread: threading.Thread) -> None:
+        original_start(thread)
+        if thread.name.startswith("tuntun-asgi"):
+            raise RuntimeError("synthetic interrupted thread start")
+
+    def stop(listener: control._ASGIHTTPListener) -> None:
+        joined_while_healthy.append(listener._application.healthy)
+        original_stop(listener)
+
+    monkeypatch.setattr(threading.Thread, "start", start)
+    monkeypatch.setattr(control._ASGIHTTPListener, "stop", stop)
+    with pytest.raises(RuntimeError, match="synthetic interrupted thread start"):
+        runtime.start()
+    assert joined_while_healthy == [False]
+    assert events == ["startup", "shutdown"]
+    assert all(item.closed for item in sockets)
+    assert not runtime._listeners
