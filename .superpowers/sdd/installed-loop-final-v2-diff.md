# Installed loop incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/deploy/service_application.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/service_application.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/service_application.py
index e69de29..58500fe 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/service_application.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/service_application.py
@@ -0,0 +1,369 @@
+"""Thread-owned, persistent ASGI application lifetime for the installed service."""
+
+from __future__ import annotations
+
+import asyncio
+import threading
+from collections.abc import Callable, Coroutine
+from concurrent.futures import Future
+from typing import Any, TypeVar
+
+T = TypeVar("T")
+_MAX_SECONDARY_FAILURE_DIAGNOSTICS = 8
+
+
+def _thread_was_started(thread: threading.Thread) -> bool:
+    """Include pending native bootstrap in the retained CPython 3.12 runtime.
+
+    Thread.start registers in limbo before native acquisition; enumerate snapshots
+    limbo and active threads under the registry lock. Bootstrap publishes ident
+    before leaving limbo, and ident persists after termination. Read ident AFTER
+    that snapshot so a thread exiting between observations cannot disappear from
+    both. An interrupted, ambiguous acquisition stays owned until its target exits.
+    """
+    registered = thread in threading.enumerate()
+    return registered or thread.ident is not None
+
+
+class OwnedServiceApplication:
+    """Own one loop, strict lifespan, and all synchronously submitted requests.
+
+    Shutdown waits for cooperative application cleanup without a timeout. Arbitrary
+    detached application tasks are not a supported substitute for lifespan ownership.
+    """
+
+    def __init__(self, app: Any) -> None:
+        self._app = app
+        self._lock = threading.Lock()
+        self._thread: threading.Thread | None = None
+        self._loop: asyncio.AbstractEventLoop | None = None
+        self._started = False
+        self._stopping = False
+        self._admitting = False
+        self._finalized = False
+        self._failure: BaseException | None = None
+        self._diagnostic_failures: list[BaseException] = []
+        self._startup: Future[None] = Future()
+        self._finished: Future[None] = Future()
+        self._waiters: set[Future[Any]] = set()
+        self._requests: dict[asyncio.Task[Any], Future[Any]] = {}
+        self._lifespan: asyncio.Task[None] | None = None
+        self._lifespan_cancelled = False
+        self._state: dict[str, Any] = {}
+        self._phase = "new"
+        self._messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
+        self._changed = asyncio.Event()
+        self._failed = asyncio.Event()
+        self._stop_requested = asyncio.Event()
+
+    def _reject_loop_reentry(self) -> None:
+        if threading.current_thread() is self._thread:
+            raise RuntimeError("blocking application API cannot run on its owned loop")
+
+    def start(self) -> None:
+        self._reject_loop_reentry()
+        start_error: BaseException | None = None
+        with self._lock:
+            if self._started or self._stopping:
+                raise RuntimeError("application start is single-use")
+            self._started = True
+            try:
+                self._loop = asyncio.new_event_loop()
+                self._thread = threading.Thread(target=self._run, name="tuntun-service-application")
+                self._thread.start()
+            except BaseException as primary:
+                if self._thread is not None and _thread_was_started(self._thread):
+                    # Native bootstrap may still be pending without an identity.
+                    # Only that thread may finalize its loop and completion future.
+                    self._failure = start_error = primary
+                else:
+                    try:
+                        if self._loop is not None:
+                            self._loop.close()
+                    except BaseException as cleanup:
+                        primary.add_note(f"application loop close failed: {type(cleanup).__name__}")
+                    finally:
+                        self._finalized = self._loop is None or self._loop.is_closed()
+                        self._finished.set_result(None)
+                    raise
+        try:
+            if start_error is not None:
+                raise start_error
+            self._startup.result()
+        except BaseException as primary:
+            try:
+                self.stop()
+            except BaseException as cleanup:
+                if cleanup is not primary:
+                    primary.add_note(f"application cleanup failed: {type(cleanup).__name__}")
+            raise
+
+    def call(self, factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
+        self._reject_loop_reentry()
+        waiter: Future[T] = Future()
+        with self._lock:
+            if not self._admitting or self._loop is None:
+                raise RuntimeError("application is not accepting requests")
+            self._waiters.add(waiter)
+            # Registration and admission closure are serialized by this same lock.
+            try:
+                self._loop.call_soon_threadsafe(self._submit, factory, waiter)
+            except BaseException:
+                self._waiters.remove(waiter)
+                raise
+        return waiter.result()
+
+    def close_admission(self) -> None:
+        with self._lock:
+            self._admitting = False
+
+    def stop(self) -> None:
+        self._reject_loop_reentry()
+        with self._lock:
+            self._admitting = False
+            if not self._stopping:
+                self._stopping = True
+                if not self._started:
+                    self._finalized = True
+                    self._finished.set_result(None)
+                elif not self._finished.done():
+                    assert self._loop is not None
+                    self._loop.call_soon_threadsafe(self._request_stop)
+            thread = self._thread
+        self._finished.result()
+        if thread is not None and thread.ident is not None:
+            thread.join()
+        if self._failure is not None:
+            raise self._failure
+
+    @property
+    def healthy(self) -> bool:
+        with self._lock:
+            return self._admitting and self._failure is None
+
+    @property
+    def closed(self) -> bool:
+        with self._lock:
+            return self._finalized and (self._thread is None or not self._thread.is_alive())
+
+    def scope_state(self) -> dict[str, Any]:
+        if threading.current_thread() is not self._thread:
+            raise RuntimeError("lifespan state is only available on the owned loop")
+        return self._state.copy()
+
+    def _fail(self, error: BaseException, *, stage: str) -> None:
+        with self._lock:
+            self._admitting = False
+            if self._failure is None:
+                self._failure = error
+            elif (
+                error is not self._failure
+                and len(self._diagnostic_failures) < _MAX_SECONDARY_FAILURE_DIAGNOSTICS
+                and not any(recorded is error for recorded in self._diagnostic_failures)
+            ):
+                self._diagnostic_failures.append(error)
+                self._failure.add_note(
+                    "secondary application failure "
+                    f"{len(self._diagnostic_failures)} during {stage}: {type(error).__name__}"
+                )
+        self._failed.set()
+        self._changed.set()
+
+    def _request_stop(self) -> None:
+        self._stop_requested.set()
+        if self._phase == "startup" and self._lifespan is not None:
+            if self._failure is None:
+                self._fail(RuntimeError("application stopped during startup"), stage="startup stop")
+            self._cancel_lifespan()
+
+    def _cancel_lifespan(self) -> None:
+        if not self._lifespan_cancelled and self._lifespan is not None:
+            self._lifespan_cancelled = True
+            self._lifespan.cancel()
+
+    def _submit(self, factory: Callable[[], Coroutine[Any, Any, Any]], waiter: Future[Any]) -> None:
+        coroutine = self._request(factory)
+        try:
+            task = asyncio.create_task(coroutine)
+        except BaseException as error:
+            coroutine.close()
+            with self._lock:
+                self._waiters.remove(waiter)
+            waiter.set_exception(error)
+            return
+        self._requests[task] = waiter
+        task.add_done_callback(self._request_done)
+
+    async def _request(self, factory: Callable[[], Coroutine[Any, Any, Any]]) -> tuple[Any, Any]:
+        try:
+            with self._lock:
+                admitted = self._admitting
+            if not admitted or self._lifespan is None or self._lifespan.done():
+                raise RuntimeError("application is not accepting requests")
+            return await factory(), None
+        except BaseException as error:
+            # SystemExit/KeyboardInterrupt must never escape an asyncio task step.
+            return None, error
+
+    def _request_done(self, task: asyncio.Task[Any]) -> None:
+        waiter = self._requests.pop(task)
+        try:
+            result, error = task.result()
+        except BaseException as cancelled_before_execution:
+            result, error = None, cancelled_before_execution
+        with self._lock:
+            self._waiters.remove(waiter)
+            if error is None and (
+                self._failure is not None or self._lifespan is None or self._lifespan.done()
+            ):
+                error = RuntimeError("application is not accepting requests")
+            # Successful completion and application failure share the admission
+            # boundary. These private futures have no blocking user callbacks.
+            if error is None:
+                waiter.set_result(result)
+            else:
+                waiter.set_exception(error)
+
+    async def _send(self, message: dict[str, Any]) -> None:
+        event = message.get("type")
+        if self._phase == "startup" and event == "lifespan.startup.complete":
+            self._phase = "running"
+            self._changed.set()
+        elif self._phase == "shutdown" and event == "lifespan.shutdown.complete":
+            self._phase = "complete"
+        elif self._phase in {"startup", "shutdown"} and event == f"lifespan.{self._phase}.failed":
+            # Frameworks send this valid failure message before re-raising the
+            # original exception. Let their cleanup finish and preserve that cause.
+            self._phase = f"{self._phase}_failed"
+            self._changed.set()
+        else:
+            error = RuntimeError("invalid ASGI lifespan transition")
+            self._fail(error, stage="lifespan protocol")
+            raise error
+
+    async def _invoke_lifespan(self) -> None:
+        try:
+            await self._app(
+                {
+                    "type": "lifespan",
+                    "asgi": {"version": "3.0", "spec_version": "2.0"},
+                    "state": self._state,
+                },
+                self._messages.get,
+                self._send,
+            )
+            if self._phase != "complete":
+                self._fail(
+                    RuntimeError("ASGI lifespan returned before shutdown completion"),
+                    stage="lifespan invocation",
+                )
+        except BaseException as error:
+            self._fail(error, stage="lifespan invocation")
+        finally:
+            self._changed.set()
+
+    async def _serve(self) -> None:
+        self._phase = "startup"
+        self._lifespan = asyncio.create_task(self._invoke_lifespan())
+        self._messages.put_nowait({"type": "lifespan.startup"})
+        try:
+            if self._stop_requested.is_set():
+                raise RuntimeError("application stopped during startup")
+            await self._changed.wait()
+            # Let an application returning just after startup-complete become terminal.
+            await asyncio.sleep(0)
+            if self._phase == "startup_failed":
+                await self._lifespan
+            if self._failure is not None:
+                raise self._failure
+            if self._phase != "running" or self._lifespan.done():
+                raise RuntimeError("ASGI lifespan is not alive after startup")
+            with self._lock:
+                if self._stopping:
+                    raise RuntimeError("application stopped during startup")
+                self._admitting = True
+            self._startup.set_result(None)
+            await self._stop_requested.wait()
+        except BaseException as error:
+            self._fail(error, stage="application service")
+        finally:
+            self.close_admission()
+            # Submissions queued before closure run before this next loop turn.
+            await asyncio.sleep(0)
+            requests = list(self._requests)
+            for request in requests:
+                request.cancel()
+            if requests:
+                await asyncio.gather(*requests, return_exceptions=True)
+            await self._finish_lifespan()
+            if not self._startup.done():
+                self._startup.set_exception(self._failure or RuntimeError("startup failed"))
+
+    async def _finish_lifespan(self) -> None:
+        assert self._lifespan is not None
+        if not self._lifespan.done():
+            if self._failure is not None:
+                self._cancel_lifespan()
+            else:
+                self._phase = "shutdown"
+                self._messages.put_nowait({"type": "lifespan.shutdown"})
+                failed = asyncio.create_task(self._failed.wait())
+                try:
+                    await asyncio.wait(
+                        (self._lifespan, failed), return_when=asyncio.FIRST_COMPLETED
+                    )
+                    if self._failure is not None and not self._lifespan.done():
+                        self._cancel_lifespan()
+                finally:
+                    failed.cancel()
+                    await asyncio.gather(failed, return_exceptions=True)
+            await self._lifespan
+
+    async def _finalize(self) -> None:
+        remaining = asyncio.all_tasks() - {asyncio.current_task()}
+        for task in remaining:
+            task.cancel()
+        if remaining:
+            await asyncio.gather(*remaining, return_exceptions=True)
+        assert self._loop is not None
+        cleanups = (
+            ("async-generator shutdown", self._loop.shutdown_asyncgens),
+            ("default-executor shutdown", self._loop.shutdown_default_executor),
+        )
+        for stage, cleanup in cleanups:
+            try:
+                await cleanup()
+            except BaseException as error:
+                self._fail(error, stage=stage)
+
+    def _run(self) -> None:
+        assert self._loop is not None
+        asyncio.set_event_loop(self._loop)
+        try:
+            self._loop.run_until_complete(self._serve())
+        except BaseException as error:
+            self._fail(error, stage="service loop")
+        finally:
+            try:
+                self._loop.run_until_complete(self._finalize())
+            except BaseException as error:
+                self._fail(error, stage="loop finalization")
+            finally:
+                try:
+                    self._loop.close()
+                except BaseException as error:
+                    self._fail(error, stage="loop close")
+                finally:
+                    asyncio.set_event_loop(None)
+                with self._lock:
+                    self._admitting = False
+                    self._finalized = self._loop.is_closed()
+                    waiters = tuple(self._waiters)
+                    self._waiters.clear()
+                failure = self._failure or RuntimeError("application loop closed")
+                for waiter in waiters:
+                    if not waiter.done():
+                        waiter.set_exception(failure)
+                if not self._startup.done():
+                    self._startup.set_exception(failure)
+                self._finished.set_result(None)

## apps/core/src/tuntun_core/deploy/runtime_control.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/runtime_control.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/runtime_control.py
index ee19928..8a2c92e 100644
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
+from .service_application import OwnedServiceApplication, _thread_was_started
 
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
@@ -588,63 +630,173 @@ class _ServiceReadinessDependency:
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
+        self._thread_entered = threading.Event()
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
+                and (not _thread_was_started(self._thread) or self._thread_entered.is_set())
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
+        if _thread_was_started(self._thread):
+            # A native thread can exist before Thread.start publishes its identity.
+            # Wait outside ownership locks until bootstrap makes joining legal.
+            self._thread_entered.wait()
+            _attempt_cleanup(self._thread.join, errors)
+        if self._failure is not None:
+            errors.append(self._failure)
+        _raise_cleanup_errors(errors)
 
     def _serve(self) -> None:
+        self._thread_entered.set()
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
-            connection.sendall(_http_response(status, headers, body))
+            response = _http_response(status, headers, body)
+            if not self._application.healthy:
+                raise RuntimeError("application is not accepting responses")
+            # The health check authorizes this emission. Socket I/O must stay
+            # outside application locks so shutdown can interrupt blocked sends.
+            connection.sendall(response)
         except BaseException:
             with suppress(OSError):
                 connection.sendall(
                     b"HTTP/1.1 500 Internal Server Error\r\n"
                     b"content-type: application/json\r\n"
                     b"content-length: 18\r\n"
                     b"connection: close\r\n\r\n"
                     b'{"status":"error"}'
                 )
 
@@ -700,22 +852,26 @@ def _probe_payload(status: ServiceRuntimeStatus, probe_name: str) -> dict[str, o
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
@@ -910,26 +1066,59 @@ def _upsert_runtime_setting(
 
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

## tests/unit/deploy/test_service_application.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/unit/deploy/test_service_application.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/deploy/test_service_application.py
index e69de29..f09cc67 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/unit/deploy/test_service_application.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/deploy/test_service_application.py
@@ -0,0 +1,975 @@
+from __future__ import annotations
+
+import asyncio
+import threading
+from concurrent.futures import ThreadPoolExecutor
+from contextlib import suppress
+from typing import Any, cast
+
+import pytest
+from tuntun_core.deploy.service_application import OwnedServiceApplication
+
+
+def test_lifespan_and_calls_share_one_persistent_loop() -> None:
+    events: list[str] = []
+    loops: list[asyncio.AbstractEventLoop] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        assert scope["type"] == "lifespan"
+        assert await receive() == {"type": "lifespan.startup"}
+        events.append("startup")
+        loops.append(asyncio.get_running_loop())
+        await send({"type": "lifespan.startup.complete"})
+        assert await receive() == {"type": "lifespan.shutdown"}
+        events.append("shutdown")
+        loops.append(asyncio.get_running_loop())
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def read_loop() -> asyncio.AbstractEventLoop:
+        events.append("request")
+        loops.append(asyncio.get_running_loop())
+        return asyncio.get_running_loop()
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        assert owner.healthy
+        assert owner.call(read_loop) is owner.call(read_loop)
+    finally:
+        owner.stop()
+    assert owner.closed and not owner.healthy
+    assert events == ["startup", "request", "request", "shutdown"]
+    assert all(loop is loops[0] for loop in loops)
+    assert loops[0].is_closed()
+
+
+async def normal_app(scope: Any, receive: Any, send: Any) -> None:
+    await receive()
+    scope["state"]["shared"] = []
+    await send({"type": "lifespan.startup.complete"})
+    await receive()
+    await send({"type": "lifespan.shutdown.complete"})
+
+
+@pytest.mark.parametrize(
+    "mode",
+    [
+        "failed",
+        "wrong",
+        "duplicate",
+        "return",
+        "later_return",
+        "exception",
+        "base_exception",
+        "cancelled",
+    ],
+)
+def test_startup_failure_is_terminal(mode: str) -> None:
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        if mode == "failed":
+            await send({"type": "lifespan.startup.failed", "message": "private"})
+        elif mode == "wrong":
+            await send({"type": "lifespan.shutdown.complete"})
+        elif mode == "exception":
+            raise ValueError("startup error")
+        elif mode == "base_exception":
+            raise SystemExit("startup exit")
+        elif mode == "cancelled":
+            raise asyncio.CancelledError()
+        elif mode != "return":
+            await send({"type": "lifespan.startup.complete"})
+            if mode == "duplicate":
+                await send({"type": "lifespan.startup.complete"})
+            elif mode == "later_return":
+                await asyncio.sleep(0)
+
+    owner = OwnedServiceApplication(app)
+    try:
+        expected = {
+            "exception": ValueError,
+            "base_exception": SystemExit,
+            "cancelled": asyncio.CancelledError,
+        }.get(mode, RuntimeError)
+        with pytest.raises(expected):
+            owner.start()
+        assert owner.closed and not owner.healthy
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+@pytest.mark.parametrize(
+    "mode", ["failed", "return", "wrong", "duplicate", "exception", "base_exception", "cancelled"]
+)
+def test_shutdown_failure_still_closes_loop(mode: str) -> None:
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        if mode == "failed":
+            await send({"type": "lifespan.shutdown.failed"})
+        elif mode == "wrong":
+            await send({"type": "lifespan.startup.complete"})
+        elif mode == "exception":
+            raise ValueError("shutdown error")
+        elif mode == "base_exception":
+            raise KeyboardInterrupt("shutdown interrupt")
+        elif mode == "cancelled":
+            raise asyncio.CancelledError()
+        elif mode == "duplicate":
+            await send({"type": "lifespan.shutdown.complete"})
+            await send({"type": "lifespan.shutdown.complete"})
+
+    owner = OwnedServiceApplication(app)
+    owner.start()
+    try:
+        expected = {
+            "exception": ValueError,
+            "base_exception": KeyboardInterrupt,
+            "cancelled": asyncio.CancelledError,
+        }.get(mode, RuntimeError)
+        with pytest.raises(expected):
+            owner.stop()
+        assert owner.closed and not owner.healthy
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+@pytest.mark.parametrize(
+    "error_type", [ValueError, SystemExit, KeyboardInterrupt, asyncio.CancelledError]
+)
+@pytest.mark.parametrize("in_factory", [True, False])
+def test_request_failures_settle_caller_without_killing_loop(
+    error_type: type[BaseException], in_factory: bool
+) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    error = error_type("request failed")
+
+    async def request() -> None:
+        raise error
+
+    def factory() -> Any:
+        assert threading.current_thread() is not threading.main_thread()
+        if in_factory:
+            raise error
+        return request()
+
+    try:
+        owner.start()
+        with pytest.raises(error_type) as caught:
+            owner.call(factory)
+        assert caught.value is error
+        assert owner.healthy
+    finally:
+        owner.stop()
+
+
+def test_state_is_loop_only_and_each_scope_gets_shallow_copy() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    async def request() -> None:
+        first = owner.scope_state()
+        second = owner.scope_state()
+        assert first is not second
+        assert first["shared"] is second["shared"]
+        first["local"] = True
+        assert "local" not in owner.scope_state()
+
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError):
+            owner.scope_state()
+        owner.call(request)
+    finally:
+        owner.stop()
+
+
+def test_blocking_reentry_and_duplicate_start_are_rejected() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    async def request() -> None:
+        for method in (owner.start, owner.stop, lambda: owner.call(request)):
+            with pytest.raises(RuntimeError):
+                method()
+
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError):
+            owner.start()
+        owner.call(request)
+        assert owner.healthy
+    finally:
+        owner.stop()
+    owner.stop()
+    with pytest.raises(RuntimeError):
+        owner.start()
+
+
+def test_stop_before_start_is_terminal() -> None:
+    owner = OwnedServiceApplication(normal_app)
+    owner.stop()
+    owner.stop()
+    assert owner.closed
+    with pytest.raises(RuntimeError):
+        owner.start()
+
+
+def test_closed_admission_never_invokes_factory() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def factory() -> Any:
+        pytest.fail("rejected factory was invoked")
+
+    try:
+        with pytest.raises(RuntimeError):
+            owner.call(factory)
+        owner.start()
+        owner.close_admission()
+        assert not owner.healthy
+        with pytest.raises(RuntimeError):
+            owner.call(factory)
+    finally:
+        owner.stop()
+
+
+def test_unexpected_lifespan_exit_closes_admission() -> None:
+    exit_lifespan: asyncio.Event
+    exited = threading.Event()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        nonlocal exit_lifespan
+        exit_lifespan = asyncio.Event()
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await exit_lifespan.wait()
+        exited.set()
+
+    async def trigger_exit() -> None:
+        exit_lifespan.set()
+        await asyncio.sleep(0)
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError, match="application is not accepting requests"):
+            owner.call(trigger_exit)
+        assert exited.wait(2)
+        assert not owner.healthy
+        with pytest.raises(RuntimeError):
+            owner.call(trigger_exit)
+        with pytest.raises(RuntimeError):
+            owner.stop()
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_queued_request_rechecks_admission_before_invoking_factory() -> None:
+    owner = OwnedServiceApplication(normal_app)
+    blocked = threading.Event()
+    unblock = threading.Event()
+    submitted = threading.Event()
+    factory_called = threading.Event()
+    pool = ThreadPoolExecutor(max_workers=3)
+
+    async def block_loop() -> None:
+        blocked.set()
+        unblock.wait()
+
+    async def rejected_request() -> None:
+        factory_called.set()
+
+    def enqueue() -> None:
+        # Observe actual queue submission without relying on a scheduling sleep.
+        assert owner._loop is not None
+        original = owner._loop.call_soon_threadsafe
+
+        def tracked(callback: Any, *args: Any, **kwargs: Any) -> Any:
+            result = original(callback, *args, **kwargs)
+            submitted.set()
+            return result
+
+        with pytest.MonkeyPatch.context() as patch:
+            patch.setattr(owner._loop, "call_soon_threadsafe", tracked)
+            owner.call(rejected_request)
+
+    try:
+        owner.start()
+        blocking_result = pool.submit(owner.call, block_loop)
+        assert blocked.wait(2)
+        queued = pool.submit(enqueue)
+        assert submitted.wait(2)
+        owner.close_admission()
+        stopped = pool.submit(owner.stop)
+        unblock.set()
+        blocking_result.result(timeout=2)
+        with pytest.raises((RuntimeError, asyncio.CancelledError)):
+            queued.result(timeout=2)
+        stopped.result(timeout=2)
+        assert not factory_called.is_set()
+        assert owner.closed
+    finally:
+        unblock.set()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_lifespan_owned_worker_survives_calls_and_finalizes() -> None:
+    worker_started = threading.Event()
+    worker_closed = threading.Event()
+    worker: asyncio.Task[None]
+
+    async def background() -> None:
+        worker_started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            worker_closed.set()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        nonlocal worker
+        await receive()
+        worker = asyncio.create_task(background())
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        worker.cancel()
+        await asyncio.gather(worker, return_exceptions=True)
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def check_worker() -> None:
+        assert worker_started.is_set()
+        assert not worker.done()
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        owner.call(check_worker)
+        owner.call(check_worker)
+    finally:
+        owner.stop()
+    assert worker_closed.is_set()
+
+
+def test_loop_acquisition_failure_remains_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def fail() -> Any:
+        raise OSError("loop acquisition")
+
+    monkeypatch.setattr(asyncio, "new_event_loop", fail)
+    with pytest.raises(OSError, match="loop acquisition"):
+        owner.start()
+    assert owner.closed
+    owner.stop()
+
+
+def test_thread_start_failure_closes_acquired_loop(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def fail(thread: threading.Thread) -> None:
+        raise OSError("thread start")
+
+    monkeypatch.setattr(threading.Thread, "start", fail)
+    with pytest.raises(OSError, match="thread start"):
+        owner.start()
+    assert owner.closed
+    assert owner._loop is not None and owner._loop.is_closed()
+    owner.stop()
+
+
+def test_interrupted_thread_start_before_identity_retains_native_thread(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = KeyboardInterrupt("interrupted bootstrap wait")
+    bootstrap_entered = threading.Event()
+    release_bootstrap = threading.Event()
+    cleanup_entered = threading.Event()
+    returned = threading.Event()
+    native_returned = threading.Event()
+    thread_errors: list[threading.ExceptHookArgs] = []
+    errors: list[BaseException] = []
+    owner = OwnedServiceApplication(normal_app)
+    original_start = threading.Thread.start
+    original_set_ident = cast(Any, threading.Thread)._set_ident
+    original_stop = owner.stop
+    original_run = owner._run
+
+    def run() -> None:
+        try:
+            original_run()
+        finally:
+            native_returned.set()
+
+    def set_ident(thread: threading.Thread) -> None:
+        if thread.name == "tuntun-service-application":
+            bootstrap_entered.set()
+            release_bootstrap.wait()
+        original_set_ident(thread)
+
+    def start(thread: threading.Thread) -> None:
+        if thread.name == "tuntun-service-application":
+
+            def interrupt_wait(timeout: float | None = None) -> bool:
+                assert bootstrap_entered.wait(2)
+                raise primary
+
+            monkeypatch.setattr(cast(Any, thread)._started, "wait", interrupt_wait)
+        original_start(thread)
+
+    def stop() -> None:
+        cleanup_entered.set()
+        original_stop()
+
+    def run_start() -> None:
+        try:
+            owner.start()
+        except BaseException as error:
+            errors.append(error)
+        finally:
+            returned.set()
+            cleanup_entered.set()
+
+    monkeypatch.setattr(threading.Thread, "_set_ident", set_ident)
+    monkeypatch.setattr(threading.Thread, "start", start)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    monkeypatch.setattr(owner, "stop", stop)
+    monkeypatch.setattr(owner, "_run", run)
+    caller = threading.Thread(target=run_start)
+    caller.start()
+    try:
+        assert cleanup_entered.wait(2)
+        assert owner._thread is not None and owner._thread.ident is None
+        assert not owner.closed
+        assert owner._loop is not None and not owner._loop.is_closed()
+        assert not returned.is_set()
+    finally:
+        release_bootstrap.set()
+        caller.join(2)
+        with suppress(BaseException):
+            original_stop()
+        if owner._thread is not None:
+            assert native_returned.wait(2)
+            owner._thread.join(2)
+    assert not caller.is_alive()
+    assert errors == [primary]
+    assert thread_errors == []
+    assert owner.closed and not owner.healthy
+    assert owner._thread is not None and not owner._thread.is_alive()
+
+
+def test_native_thread_acquisition_failure_closes_unowned_loop(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    primary = RuntimeError("native thread acquisition failed")
+
+    def fail(*args: Any, **kwargs: Any) -> Any:
+        raise primary
+
+    monkeypatch.setattr(threading, "_start_new_thread", fail)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            owner.start()
+        assert caught.value is primary
+        assert owner.closed
+        assert owner._thread not in threading.enumerate()
+        assert owner._loop is not None and owner._loop.is_closed()
+    finally:
+        owner.stop()
+
+
+def test_admitted_request_cannot_complete_successfully_after_lifespan_failure() -> None:
+    crash = asyncio.Event()
+    failed = asyncio.Event()
+    primary = ValueError("lifespan failure")
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await crash.wait()
+        raise primary
+
+    owner = OwnedServiceApplication(app)
+
+    async def request() -> str:
+        assert owner._lifespan is not None
+        owner._lifespan.add_done_callback(lambda task: failed.set())
+        crash.set()
+        await failed.wait()
+        assert not owner.healthy
+        return "stale success"
+
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError, match="application is not accepting requests"):
+            owner.call(request)
+    finally:
+        with pytest.raises(ValueError) as caught:
+            owner.stop()
+        assert caught.value is primary
+
+
+@pytest.mark.parametrize("cleanup_fails", [False, True])
+def test_thread_start_failure_after_lifespan_entry_drains_owned_thread(
+    monkeypatch: pytest.MonkeyPatch, cleanup_fails: bool
+) -> None:
+    primary = RuntimeError("injected failure after actual thread start")
+    startup_entered = threading.Event()
+    cleanup_complete = threading.Event()
+    thread_errors: list[threading.ExceptHookArgs] = []
+    original_start = threading.Thread.start
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        try:
+            await send({"type": "lifespan.startup.complete"})
+            startup_entered.set()
+            await receive()
+            await send({"type": "lifespan.shutdown.complete"})
+        finally:
+            cleanup_complete.set()
+            if cleanup_fails:
+                raise OSError("private cleanup detail")
+
+    def start_then_fail(thread: threading.Thread) -> None:
+        original_start(thread)
+        assert startup_entered.wait(2)
+        raise primary
+
+    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    owner = OwnedServiceApplication(app)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            owner.start()
+        assert caught.value is primary
+        closed_at_return = owner.closed
+        cleanup_at_return = cleanup_complete.is_set()
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+    assert thread_errors == []
+    assert closed_at_return and cleanup_at_return
+    assert owner.closed and not owner.healthy
+    assert owner._thread is not None and not owner._thread.is_alive()
+    assert owner._loop is not None and owner._loop.is_closed()
+    if cleanup_fails:
+        notes = getattr(primary, "__notes__", [])
+        assert any("lifespan invocation: OSError" in note for note in notes)
+        assert all("private cleanup detail" not in note for note in notes)
+
+
+def test_thread_start_failure_before_target_initialization_retains_ownership(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = RuntimeError("injected failure before target initialization")
+    target_entered = threading.Event()
+    allow_loop = threading.Event()
+    finalized = threading.Event()
+    thread_errors: list[threading.ExceptHookArgs] = []
+    owner = OwnedServiceApplication(normal_app)
+    loop = asyncio.new_event_loop()
+    original_run = owner._run
+    original_start = threading.Thread.start
+    original_submit = loop.call_soon_threadsafe
+    original_shutdown = loop.shutdown_default_executor
+
+    def delayed_run() -> None:
+        target_entered.set()
+        allow_loop.wait()
+        original_run()
+
+    def start_then_fail(thread: threading.Thread) -> None:
+        original_start(thread)
+        assert target_entered.wait(2)
+        assert not loop.is_running()
+        raise primary
+
+    def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
+        handle = original_submit(callback, *args, **kwargs)
+        allow_loop.set()
+        return handle
+
+    async def finish_executor() -> None:
+        await original_shutdown()
+        finalized.set()
+
+    monkeypatch.setattr(owner, "_run", delayed_run)
+    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
+    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    monkeypatch.setattr(loop, "call_soon_threadsafe", submit)
+    monkeypatch.setattr(loop, "shutdown_default_executor", finish_executor)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            owner.start()
+        assert caught.value is primary
+        closed_at_return = owner.closed
+        finalized_at_return = finalized.is_set()
+    finally:
+        allow_loop.set()
+        with suppress(BaseException):
+            owner.stop()
+    assert thread_errors == []
+    assert closed_at_return and finalized_at_return
+    assert owner.closed and not owner.healthy
+    assert owner._thread is not None and not owner._thread.is_alive()
+    assert loop.is_closed()
+
+
+def test_stop_queued_before_loop_initialization_is_owned(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    thread_entered = threading.Event()
+    allow_loop = threading.Event()
+    stop_queued = threading.Event()
+    callback_errors: list[dict[str, Any]] = []
+    original_run = owner._run
+
+    def delayed_run() -> None:
+        thread_entered.set()
+        allow_loop.wait()
+        original_run()
+
+    monkeypatch.setattr(owner, "_run", delayed_run)
+    pool = ThreadPoolExecutor(max_workers=2)
+    try:
+        started = pool.submit(owner.start)
+        assert thread_entered.wait(2)
+        assert owner._loop is not None
+        owner._loop.set_exception_handler(lambda loop, context: callback_errors.append(context))
+        original_submit = owner._loop.call_soon_threadsafe
+
+        def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
+            handle = original_submit(callback, *args, **kwargs)
+            stop_queued.set()
+            return handle
+
+        monkeypatch.setattr(owner._loop, "call_soon_threadsafe", submit)
+        stopped = pool.submit(owner.stop)
+        assert stop_queued.wait(2)
+        allow_loop.set()
+        with pytest.raises(RuntimeError):
+            started.result(timeout=2)
+        with pytest.raises(RuntimeError):
+            stopped.result(timeout=2)
+        assert owner.closed
+        assert callback_errors == []
+    finally:
+        allow_loop.set()
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_request_task_creation_failure_settles_waiter(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    failed = threading.Event()
+    original_create_task = asyncio.create_task
+
+    def create_task(coro: Any, **kwargs: Any) -> Any:
+        if coro.cr_code.co_name == "_request":
+            failed.set()
+            raise ValueError("task construction failed")
+        return original_create_task(coro, **kwargs)
+
+    async def request() -> None:
+        pytest.fail("factory should not run")
+
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        monkeypatch.setattr(asyncio, "create_task", create_task)
+        result = pool.submit(owner.call, request)
+        assert failed.wait(2)
+        with pytest.raises(ValueError, match="task construction failed"):
+            result.result(timeout=1)
+    finally:
+        monkeypatch.undo()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_loop_close_failure_does_not_strand_waiters(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        assert owner._loop is not None
+        close = owner._loop.close
+
+        def fail_after_close() -> None:
+            close()
+            raise OSError("loop close failed")
+
+        monkeypatch.setattr(owner._loop, "close", fail_after_close)
+        stopped = pool.submit(owner.stop)
+        with pytest.raises(OSError, match="loop close failed"):
+            stopped.result(timeout=1)
+        assert owner.closed
+    finally:
+        monkeypatch.undo()
+        # A broken implementation strands stop; unblock it only for test cleanup.
+        if not owner._finished.done():
+            owner._finished.set_result(None)
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_stop_during_startup_does_not_cancel_lifespan_finalizer_twice() -> None:
+    startup_entered = threading.Event()
+    cleanup_entered = threading.Event()
+    release = threading.Event()
+    interrupted = threading.Event()
+    owner: OwnedServiceApplication
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        startup_entered.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            cleanup_entered.set()
+            try:
+                await asyncio.to_thread(release.wait)
+            except asyncio.CancelledError:
+                interrupted.set()
+                raise
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=2)
+    try:
+        started = pool.submit(owner.start)
+        assert startup_entered.wait(2)
+        stopped = pool.submit(owner.stop)
+        assert cleanup_entered.wait(2)
+        # Queue a loop barrier after the cleanup driver, then release from that
+        # callback; this deterministically gives any second cancellation a turn.
+        assert owner._loop is not None
+        loop = owner._loop
+        loop.call_soon_threadsafe(lambda: loop.call_soon(release.set))
+        with pytest.raises(RuntimeError):
+            stopped.result(timeout=2)
+        with pytest.raises(RuntimeError):
+            started.result(timeout=2)
+        assert not interrupted.is_set()
+        assert owner.closed
+    finally:
+        release.set()
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_finalization_closes_async_generator_and_default_executor() -> None:
+    generator_closed = threading.Event()
+    executor_thread: threading.Thread
+    generator: Any
+
+    async def values() -> Any:
+        try:
+            yield "value"
+        finally:
+            generator_closed.set()
+
+    async def request() -> None:
+        nonlocal generator, executor_thread
+        generator = values()
+        assert await anext(generator) == "value"
+        executor_thread = await asyncio.to_thread(threading.current_thread)
+
+    owner = OwnedServiceApplication(normal_app)
+    try:
+        owner.start()
+        owner.call(request)
+        assert not generator_closed.is_set()
+        assert executor_thread.is_alive()
+    finally:
+        owner.stop()
+    assert generator_closed.is_set()
+    assert not executor_thread.is_alive()
+
+
+@pytest.mark.parametrize("phase", ["startup", "shutdown"])
+@pytest.mark.parametrize("error_type", [ValueError, SystemExit])
+def test_failed_message_preserves_application_exception_and_cleanup(
+    phase: str, error_type: type[BaseException]
+) -> None:
+    error = error_type("original application failure")
+    cleanup: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        if phase == "shutdown":
+            await send({"type": "lifespan.startup.complete"})
+            await receive()
+        try:
+            raise error
+        except BaseException:
+            await send({"type": f"lifespan.{phase}.failed", "message": "private details"})
+            await asyncio.sleep(0)
+            cleanup.append("application cleanup finished")
+            raise
+
+    owner = OwnedServiceApplication(app)
+    try:
+        if phase == "shutdown":
+            owner.start()
+        with pytest.raises(error_type) as caught:
+            if phase == "startup":
+                owner.start()
+            else:
+                owner.stop()
+        assert caught.value is error
+        assert cleanup == ["application cleanup finished"]
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_async_generator_shutdown_failure_still_attempts_executor_cleanup(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    executor_shutdown = threading.Event()
+
+    async def fail_generators() -> None:
+        raise ValueError("generator finalization failed")
+
+    async def finish_executor() -> None:
+        executor_shutdown.set()
+
+    try:
+        owner.start()
+        assert owner._loop is not None
+        monkeypatch.setattr(owner._loop, "shutdown_asyncgens", fail_generators)
+        monkeypatch.setattr(owner._loop, "shutdown_default_executor", finish_executor)
+        with pytest.raises(ValueError, match="generator finalization failed"):
+            owner.stop()
+        assert executor_shutdown.is_set()
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_startup_primary_retains_distinct_cleanup_failure_diagnostics(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = ValueError("private startup detail")
+    cleanup_stages: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        raise primary
+
+    loop = asyncio.new_event_loop()
+
+    async def fail_generators() -> None:
+        cleanup_stages.append("async generators")
+        raise OSError("private generator detail")
+
+    async def fail_executor() -> None:
+        cleanup_stages.append("default executor")
+        raise RuntimeError("private executor detail")
+
+    monkeypatch.setattr(loop, "shutdown_asyncgens", fail_generators)
+    monkeypatch.setattr(loop, "shutdown_default_executor", fail_executor)
+    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
+    owner = OwnedServiceApplication(app)
+
+    try:
+        with pytest.raises(ValueError) as caught:
+            owner.start()
+        assert caught.value is primary
+        assert cleanup_stages == ["async generators", "default executor"]
+        assert getattr(primary, "__notes__", []) == [
+            "secondary application failure 1 during async-generator shutdown: OSError",
+            "secondary application failure 2 during default-executor shutdown: RuntimeError",
+        ]
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_concurrent_stop_waits_for_actual_request_finalizer_once() -> None:
+    request_started = threading.Event()
+    cleanup_started = threading.Event()
+    release_cleanup = threading.Event()
+    shutdown = threading.Event()
+    events: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        events.append("shutdown")
+        shutdown.set()
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def request() -> None:
+        request_started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            events.append("cleanup-start")
+            cleanup_started.set()
+            await asyncio.to_thread(release_cleanup.wait)
+            events.append("cleanup-end")
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=3)
+    try:
+        owner.start()
+        request_result = pool.submit(owner.call, request)
+        assert request_started.wait(2)
+        stop_one = pool.submit(owner.stop)
+        assert cleanup_started.wait(2)
+        stop_two = pool.submit(owner.stop)
+        assert not owner.closed
+        assert not shutdown.is_set()
+        assert not request_result.done()
+        release_cleanup.set()
+        stop_one.result(timeout=2)
+        stop_two.result(timeout=2)
+        with pytest.raises(asyncio.CancelledError):
+            request_result.result(timeout=2)
+        assert events == ["cleanup-start", "cleanup-end", "shutdown"]
+        assert owner.closed
+    finally:
+        release_cleanup.set()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_shutdown_complete_waits_for_application_return() -> None:
+    complete = threading.Event()
+    release = threading.Event()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        await send({"type": "lifespan.shutdown.complete"})
+        complete.set()
+        await asyncio.to_thread(release.wait)
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        stopped = pool.submit(owner.stop)
+        assert complete.wait(2)
+        assert not stopped.done() and not owner.closed
+        release.set()
+        stopped.result(timeout=2)
+        assert owner.closed
+    finally:
+        release.set()
+        owner.stop()
+        pool.shutdown(wait=True)

## tests/integration/deploy/test_installed_service_loop.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/integration/deploy/test_installed_service_loop.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_installed_service_loop.py
index e69de29..26c8280 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/integration/deploy/test_installed_service_loop.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_installed_service_loop.py
@@ -0,0 +1,1101 @@
+from __future__ import annotations
+
+import asyncio
+import json
+import signal
+import socket
+import threading
+from collections.abc import Iterator
+from contextlib import asynccontextmanager, suppress
+from pathlib import Path
+from typing import Any, cast
+
+import pytest
+from fastapi import FastAPI, Request
+from tuntun_core.config.settings import Settings
+from tuntun_core.deploy import runtime_control as control
+from tuntun_core.deploy.lifecycle import InstallationError, ReleaseLayout
+from tuntun_core.deploy.service_application import OwnedServiceApplication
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
+@pytest.mark.parametrize("failure_stage", ["request", "response_serialization"])
+def test_lifespan_failure_prevents_admitted_http_success(
+    monkeypatch: pytest.MonkeyPatch,
+    failure_stage: str,
+) -> None:
+    crash = asyncio.Event()
+    failed = threading.Event()
+    failed_on_loop = asyncio.Event()
+    primary = ValueError("private lifespan failure")
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        if scope["type"] == "lifespan":
+            await receive()
+            await send({"type": "lifespan.startup.complete"})
+            await crash.wait()
+            raise primary
+        if failure_stage == "request":
+            crash.set()
+            await failed_on_loop.wait()
+            assert not owner.healthy
+        await send({"type": "http.response.start", "status": 200, "headers": []})
+        await send({"type": "http.response.body", "body": b'{"ok":true}'})
+
+    owner = OwnedServiceApplication(app)
+    original_response = control._http_response
+
+    def response(status: int, headers: list[tuple[bytes, bytes]], body: bytes) -> bytes:
+        payload = original_response(status, headers, body)
+        assert owner._loop is not None
+        owner._loop.call_soon_threadsafe(crash.set)
+        assert failed.wait(2)
+        assert not owner.healthy
+        return payload
+
+    async def observe_failure() -> None:
+        assert owner._lifespan is not None
+
+        def done(task: asyncio.Task[None]) -> None:
+            failed.set()
+            failed_on_loop.set()
+
+        owner._lifespan.add_done_callback(done)
+
+    if failure_stage == "response_serialization":
+        monkeypatch.setattr(control, "_http_response", response)
+    try:
+        owner.start()
+        owner.call(observe_failure)
+        listener = control._ASGIHTTPListener(
+            control._Listener("127.0.0.1", 12345),
+            app,
+            lambda family, kind: cast(socket.socket, FakeSocket()),
+            owner,
+        )
+        connection = FakeConnection()
+        listener._handle(cast(socket.socket, connection), ("127.0.0.1", 12346))
+        assert failed.is_set()
+        assert connection.response.startswith(b"HTTP/1.1 500")
+        assert b"private lifespan failure" not in connection.response
+    finally:
+        if owner._loop is not None and not owner._loop.is_closed():
+            owner._loop.call_soon_threadsafe(crash.set)
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_listener_interrupted_start_before_identity_retains_native_thread(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = KeyboardInterrupt("listener bootstrap interrupted")
+    bootstrap_entered = threading.Event()
+    release_bootstrap = threading.Event()
+    cleanup_entered = threading.Event()
+    returned = threading.Event()
+    native_returned = threading.Event()
+    errors: list[BaseException] = []
+    thread_errors: list[threading.ExceptHookArgs] = []
+    original_start = threading.Thread.start
+    original_set_ident = cast(Any, threading.Thread)._set_ident
+    original_serve = control._ASGIHTTPListener._serve
+
+    def set_ident(thread: threading.Thread) -> None:
+        if thread.name.startswith("tuntun-asgi"):
+            bootstrap_entered.set()
+            release_bootstrap.wait()
+        original_set_ident(thread)
+
+    def start(thread: threading.Thread) -> None:
+        if thread.name.startswith("tuntun-asgi"):
+
+            def interrupt_wait(timeout: float | None = None) -> bool:
+                assert bootstrap_entered.wait(2)
+                raise primary
+
+            monkeypatch.setattr(cast(Any, thread)._started, "wait", interrupt_wait)
+        original_start(thread)
+
+    def serve(listener: control._ASGIHTTPListener) -> None:
+        try:
+            original_serve(listener)
+        finally:
+            native_returned.set()
+
+    monkeypatch.setattr(threading.Thread, "_set_ident", set_ident)
+    monkeypatch.setattr(threading.Thread, "start", start)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    monkeypatch.setattr(control._ASGIHTTPListener, "_serve", serve)
+    owner = OwnedServiceApplication(lifecycle_app([], []))
+    owner.start()
+    listener = control._ASGIHTTPListener(
+        control._Listener("127.0.0.1", 12345),
+        lifecycle_app([], []),
+        lambda family, kind: cast(socket.socket, FakeSocket()),
+        owner,
+    )
+
+    def run_start() -> None:
+        try:
+            listener.start()
+        except BaseException as error:
+            errors.append(error)
+        finally:
+            cleanup_entered.set()
+            listener.stop()
+            returned.set()
+
+    caller = threading.Thread(target=run_start)
+    caller.start()
+    try:
+        assert cleanup_entered.wait(2)
+        assert listener._thread.ident is None
+        assert not listener.closed
+        assert not returned.is_set()
+    finally:
+        release_bootstrap.set()
+        caller.join(2)
+        assert native_returned.wait(2)
+        listener._thread.join(2)
+        listener.stop()
+        owner.stop()
+    assert not caller.is_alive()
+    assert errors == [primary]
+    assert thread_errors == []
+    assert listener.closed
+
+
+def test_blocked_response_send_does_not_prevent_runtime_teardown(harness: Any) -> None:
+    sending = threading.Event()
+    stopped = threading.Event()
+    errors: list[BaseException] = []
+
+    class BlockingConnection(FakeConnection):
+        def sendall(self, raw: bytes) -> None:
+            sending.set()
+            self.stopping.wait()
+            raise OSError("connection stopped during send")
+
+    connection = BlockingConnection()
+
+    class AcceptOnce(FakeSocket):
+        def accept(self) -> Any:
+            if not sending.is_set():
+                return connection, ("127.0.0.1", 12346)
+            return super().accept()
+
+    opened: list[FakeSocket] = []
+
+    def factory(family: int, kind: int) -> socket.socket:
+        result = AcceptOnce() if not opened else FakeSocket()
+        opened.append(result)
+        return cast(socket.socket, result)
+
+    runtime, _ = harness(lifecycle_app([], []), socket_factory=factory)
+    runtime.start()
+
+    def stop() -> None:
+        try:
+            runtime.stop()
+        except BaseException as error:
+            errors.append(error)
+        finally:
+            stopped.set()
+
+    stopper = threading.Thread(target=stop)
+    try:
+        assert sending.wait(2)
+        stopper.start()
+        assert stopped.wait(2)
+        assert not errors
+        assert not runtime._listeners
+        assert connection.closed
+    finally:
+        connection.stopping.set()
+        if stopper.ident is not None:
+            stopper.join(2)
+        runtime.stop()
+    assert not stopper.is_alive()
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
