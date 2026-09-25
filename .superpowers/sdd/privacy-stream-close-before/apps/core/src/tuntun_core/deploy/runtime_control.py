from __future__ import annotations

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
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from types import FrameType
from typing import Any, cast

from fastapi import Response
from sqlalchemy.engine import Connection

from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.config.loader import load_settings
from tuntun_core.config.settings import Settings
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.budget.month import singapore_month_key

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
from .service_application import OwnedServiceApplication, _thread_was_started

SERVICE_PROTOCOL_VERSION = "tuntun.core.phase1.service.v1"
_DATABASE_SERVICE = "tuntun.database"
_AUDIT_SERVICE = "tuntun.audit"
_PRIVACY_SHIELD_KEY = "privacy.shield.active"
_SERVICE_STATUS_FILE = "service-runtime-status.json"
_KNOWN_PROBES = frozenset({"privacy", "listener", "storage", "network", "device", "reachy"})
_REQUIRED_PROBES = ("privacy", "listener", "storage", "network", "device")
_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


@dataclass(frozen=True, slots=True)
class ServiceRuntimeStatus:
    pid: int
    protocol_version: str
    listeners: tuple[str, ...]
    probes: Mapping[str, bool]
    reachy_available: bool | None
    admin_host: str = "127.0.0.1"
    admin_port: int = 8787
    edge_gateway_host: str = ""
    edge_gateway_port: int = 7443
    admin_lan_port: int = 8443
    require_rfc1918_lan: bool = True

    def __post_init__(self) -> None:
        if type(self.pid) is not int or self.pid <= 0:
            raise ValueError("service pid is invalid")
        if self.protocol_version != SERVICE_PROTOCOL_VERSION:
            raise ValueError("service protocol version is invalid")
        if type(self.admin_host) is not str or not self.admin_host:
            raise ValueError("service admin listener is invalid")
        for port in (self.admin_port, self.edge_gateway_port, self.admin_lan_port):
            if type(port) is not int or not 1 <= port <= 65_535:
                raise ValueError("service listener port is invalid")
        if type(self.require_rfc1918_lan) is not bool:
            raise ValueError("service LAN listener policy is invalid")
        if not self.edge_gateway_host:
            selected_lan = _select_required_lan_listener(
                self.listeners,
                edge_gateway_port=self.edge_gateway_port,
                require_rfc1918_lan=self.require_rfc1918_lan,
            )
            if selected_lan is None:
                raise ValueError("service edge listener is invalid")
            object.__setattr__(self, "edge_gateway_host", selected_lan)
        if type(self.edge_gateway_host) is not str or not self.edge_gateway_host:
            raise ValueError("service edge listener is invalid")
        for line in self.listeners:
            if type(line) is not str or not line:
                raise ValueError("service listener inventory is invalid")
        if set(self.probes) < set(_REQUIRED_PROBES):
            raise ValueError("service probe inventory is incomplete")
        for probe, ready in self.probes.items():
            if probe not in _REQUIRED_PROBES or type(ready) is not bool:
                raise ValueError("service probe inventory is invalid")
        if self.reachy_available is not None and type(self.reachy_available) is not bool:
            raise ValueError("reachy availability is invalid")

    def to_json(self) -> dict[str, object]:
        return {
            "pid": self.pid,
            "protocol_version": self.protocol_version,
            "listeners": list(self.listeners),
            "probes": dict(self.probes),
            "reachy_available": self.reachy_available,
            "admin_host": self.admin_host,
            "admin_port": self.admin_port,
            "edge_gateway_host": self.edge_gateway_host,
            "edge_gateway_port": self.edge_gateway_port,
            "admin_lan_port": self.admin_lan_port,
            "require_rfc1918_lan": self.require_rfc1918_lan,
        }

    @classmethod
    def from_json(cls, payload: object) -> ServiceRuntimeStatus:
        if type(payload) is not dict:
            raise ValueError("service runtime status is invalid")
        listeners = payload.get("listeners")
        probes = payload.get("probes")
        pid = payload.get("pid")
        protocol_version = payload.get("protocol_version")
        reachy_available = payload.get("reachy_available")
        admin_host = payload.get("admin_host", "127.0.0.1")
        admin_port = payload.get("admin_port", 8787)
        edge_gateway_host = payload.get("edge_gateway_host", "")
        edge_gateway_port = payload.get("edge_gateway_port", 7443)
        admin_lan_port = payload.get("admin_lan_port", 8443)
        require_rfc1918_lan = payload.get("require_rfc1918_lan", True)
        if (
            type(listeners) is not list
            or type(probes) is not dict
            or type(pid) is not int
            or type(protocol_version) is not str
            or type(admin_host) is not str
            or type(admin_port) is not int
            or type(edge_gateway_host) is not str
            or type(edge_gateway_port) is not int
            or type(admin_lan_port) is not int
            or type(require_rfc1918_lan) is not bool
        ):
            raise ValueError("service runtime status is invalid")
        if reachy_available is not None and type(reachy_available) is not bool:
            raise ValueError("service runtime status is invalid")
        decoded_listeners: list[str] = []
        for line in listeners:
            if type(line) is not str or not line:
                raise ValueError("service runtime status is invalid")
            decoded_listeners.append(line)
        decoded_probes: dict[str, bool] = {}
        for name, ready in probes.items():
            if type(name) is not str or type(ready) is not bool:
                raise ValueError("service runtime status is invalid")
            decoded_probes[name] = ready
        return cls(
            pid=pid,
            protocol_version=protocol_version,
            listeners=tuple(decoded_listeners),
            probes=decoded_probes,
            reachy_available=reachy_available,
            admin_host=admin_host,
            admin_port=admin_port,
            edge_gateway_host=edge_gateway_host,
            edge_gateway_port=edge_gateway_port,
            admin_lan_port=admin_lan_port,
            require_rfc1918_lan=require_rfc1918_lan,
        )


class ProductionRuntimeControl:
    """Installed lifecycle controls backed by the production database and runtime status."""

    def __init__(
        self,
        layout: ReleaseLayout,
        *,
        database_key: bytes | None = None,
        audit_key: bytes | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.layout = layout
        self._database_key = database_key
        self._audit_key = audit_key
        self._clock = clock or (lambda: datetime.now(UTC))

    def activate_privacy_shield(self, reason: str) -> dict[str, object]:
        if type(reason) is not str or not reason:
            raise InstallationError("privacy activation unavailable")
        now = self._now()
        month_key = singapore_month_key(now)
        payload = {
            "active": True,
            "reason": reason,
            "activated_at": _format_utc(now),
            "month_key": month_key,
        }
        budget_payload = {
            "reason_code": "privacy_shield",
            "month_key": month_key,
            "overage_known": False,
            "effective_micros_sgd": None,
            "hard_limit_micros_sgd": None,
            "reservation_id": None,
        }

        def operation(connection: Connection) -> None:
            _upsert_runtime_setting(
                connection,
                _PRIVACY_SHIELD_KEY,
                payload,
                now,
            )
            _upsert_runtime_setting(
                connection,
                f"budget.cloud_egress_freeze.{month_key}",
                budget_payload,
                now,
            )

        self._with_transaction(
            operation,
            unavailable="privacy activation unavailable",
        )
        return {"ok": True, "reason": reason, "month_key": month_key}

    def disable_new_provider_attempts(self) -> dict[str, object]:
        now = self._now()
        month_key = singapore_month_key(now)
        budget_payload = {
            "reason_code": "deployment_lifecycle",
            "month_key": month_key,
            "overage_known": False,
            "effective_micros_sgd": None,
            "hard_limit_micros_sgd": None,
            "reservation_id": None,
        }

        def operation(connection: Connection) -> None:
            _upsert_runtime_setting(
                connection,
                f"budget.cloud_egress_freeze.{month_key}",
                budget_payload,
                now,
            )

        self._with_transaction(operation, unavailable="provider lifecycle gate unavailable")
        return {"ok": True, "month_key": month_key}

    def drain_provider_calls(self, timeout_seconds: int) -> dict[str, object]:
        if type(timeout_seconds) is not int or timeout_seconds < 1:
            raise InstallationError("provider lifecycle gate unavailable")
        deadline = time.monotonic() + timeout_seconds
        while True:
            in_flight = self._count_in_flight_provider_calls()
            if in_flight == 0:
                return {"ok": True, "in_flight": 0}
            if time.monotonic() >= deadline:
                raise InstallationError("provider drain incomplete")
            time.sleep(min(0.1, max(0.0, deadline - time.monotonic())))

    def verify_audit_compatibility(self) -> dict[str, object]:
        key = self._read_audit_key()
        engine = create_sqlcipher_engine(self.layout.database, self._read_database_key())
        try:
            with engine.connect() as connection:
                result = AuditVerifier({"audit-v1": key}).verify(connection)
        except Exception as error:
            raise InstallationError("audit verification unavailable") from error
        finally:
            engine.dispose()
        if not result.valid:
            raise InstallationError("audit verification failed")
        return {
            "ok": True,
            "count": result.count,
            "terminal_public_hash_hex": result.terminal_public_hash_hex,
            "reason": result.reason,
        }

    def probe_service(self, probe_name: str) -> dict[str, object]:
        if probe_name not in _KNOWN_PROBES:
            raise InstallationError("service probe unavailable")
        status = read_service_runtime_status(self.layout)
        _require_process_alive(status.pid)
        code, payload = _read_live_service_payload(
            status,
            f"/health/probes/{probe_name}",
            allow_http_error=True,
        )
        if probe_name == "reachy":
            if code != 200 or payload.get("available") is not True:
                raise InstallationError("reachy hardware unavailable")
            return {"ok": True, "probe": probe_name, "available": True}
        if code != 200 or payload.get("ok") is not True:
            raise InstallationError(f"service {probe_name} probe unavailable")
        return {"ok": True, "probe": probe_name}

    def verify_protocol(self) -> dict[str, object]:
        status = read_service_runtime_status(self.layout)
        _require_process_alive(status.pid)
        code, payload = _read_live_service_payload(status, "/health/protocol")
        live_listeners = payload.get("listeners")
        if (
            code != 200
            or payload.get("pid") != status.pid
            or payload.get("protocol_version") != SERVICE_PROTOCOL_VERSION
            or type(live_listeners) is not list
            or any(type(item) is not str for item in live_listeners)
            or tuple(live_listeners) != status.listeners
        ):
            raise InstallationError("service protocol verification unavailable")
        return {"ok": True, "protocol_version": status.protocol_version}

    def _count_in_flight_provider_calls(self) -> int:
        count = self._with_connection(
            lambda connection: connection.exec_driver_sql(
                "SELECT count(*) FROM provider_calls "
                "WHERE outcome='started' "
                "AND finished_at IS NULL"
            ).scalar_one(),
            unavailable="provider lifecycle gate unavailable",
        )
        if type(count) is not int:
            raise InstallationError("provider lifecycle gate unavailable")
        return count

    def _with_transaction(
        self,
        operation: Callable[[Connection], object],
        *,
        unavailable: str,
    ) -> object:
        engine = create_sqlcipher_engine(self.layout.database, self._read_database_key())
        try:
            with engine.begin() as connection:
                return operation(connection)
        except InstallationError:
            raise
        except Exception as error:
            raise InstallationError(unavailable) from error
        finally:
            engine.dispose()

    def _with_connection(
        self,
        operation: Callable[[Connection], object],
        *,
        unavailable: str,
    ) -> object:
        engine = create_sqlcipher_engine(self.layout.database, self._read_database_key())
        try:
            with engine.connect() as connection:
                return operation(connection)
        except InstallationError:
            raise
        except Exception as error:
            raise InstallationError(unavailable) from error
        finally:
            engine.dispose()

    def _read_database_key(self) -> bytes:
        if self._database_key is not None:
            return self._database_key
        try:
            self._database_key = MacOSKeychainSecretProvider().get(_DATABASE_SERVICE, "root-v1")
        except RuntimeError as error:
            raise InstallationError(f"storage key unavailable: {error}") from error
        return self._database_key

    def _read_audit_key(self) -> bytes:
        if self._audit_key is not None:
            return self._audit_key
        try:
            self._audit_key = MacOSKeychainSecretProvider().get(_AUDIT_SERVICE, "root-v1")
        except RuntimeError as error:
            raise InstallationError(f"audit key unavailable: {error}") from error
        return self._audit_key

    def _now(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None:
            raise InstallationError("runtime clock unavailable")
        return now.astimezone(UTC)


class InstalledPhase1Runtime:
    """Adapter to the repository-owned installed Phase 1 application composition."""

    def __init__(
        self,
        layout: ReleaseLayout,
        settings: Settings,
        status: ServiceRuntimeStatus,
    ) -> None:
        self.layout = layout
        self.settings = settings
        self.status = status

    def application(self) -> Any:
        factory = _installed_phase1_application_factory()
        return factory(self.layout, self.settings, self.status)

    def reachy_available(self) -> bool | None:
        try:
            module = import_module("tuntun_core.services.reachy.operator")
            reader_type = cast(Any, module).ReachyOperatorReader
            reader_type.from_fixed_owner_file().commissioned_numeric_ssh_target()
        except PermissionError:
            return None
        except (AttributeError, RuntimeError, TypeError, ValueError, OSError):
            return None
        return True


class ProductionServiceRuntime:
    """Minimal production service supervisor that owns the Phase 1 listener inventory."""

    def __init__(
        self,
        layout: ReleaseLayout,
        settings: Settings,
        *,
        lan_address: str | None = None,
        require_rfc1918_lan: bool = True,
        database_key: bytes | None = None,
        audit_key: bytes | None = None,
        socket_factory: Callable[[int, int], socket.socket] = socket.socket,
        sleep: Callable[[float], None] = time.sleep,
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
        self._application: OwnedServiceApplication | None = None
        self._lifecycle_lock = threading.RLock()
        self._started = False
        self._stop_requested = False

    def run_forever(self) -> int:
        self.start()
        previous_handlers: dict[int, Any] = {}
        errors: list[BaseException] = []
        try:
            self._install_signal_handlers(previous_handlers)
            while not self._stop_requested:
                self._require_application_healthy()
                self._sleep(0.5)
        except BaseException as error:
            errors.append(error)
        finally:
            _attempt_cleanup(lambda: self._restore_signal_handlers(previous_handlers), errors)
            _attempt_cleanup(self.stop, errors)
        _raise_cleanup_errors(errors)
        return 0

    def start(self) -> ServiceRuntimeStatus:
        with self._lifecycle_lock:
            if self._started:
                raise RuntimeError("service runtime start is single-use")
            self._started = True
            return self._start()

    def _start(self) -> ServiceRuntimeStatus:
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
            storage_ready = self._storage_ready()
            reachy_available = self._reachy_available()
            listener_lines = tuple(listener.inventory_line for listener in listeners)
            status = ServiceRuntimeStatus(
                pid=os.getpid(),
                protocol_version=SERVICE_PROTOCOL_VERSION,
                listeners=listener_lines,
                probes={
                    "privacy": storage_ready,
                    "listener": ReadinessChecker(
                        allowed_private_lan_ip=lan_address,
                        require_reachy=False,
                        admin_port=self.settings.network.admin_port,
                        edge_gateway_port=self.settings.network.edge_gateway_port,
                        admin_lan_port=self.settings.network.admin_lan_port,
                        require_rfc1918_lan=self.require_rfc1918_lan,
                    )
                    .evaluate(listeners=listener_lines, reachy_available=None)
                    .ok,
                    "storage": storage_ready,
                    "network": True,
                    "device": reachy_available is True,
                },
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
            self._application = OwnedServiceApplication(app)
            self._application.start()
            for listener in listeners:
                self._require_application_healthy()
                opened = _ASGIHTTPListener(listener, app, self._socket_factory, self._application)
                self._listeners.append(opened)
                opened.start()
            self._require_application_healthy()
            write_service_runtime_status(self.layout, status)
            return status
        except BaseException as error:
            errors = [error]
            _attempt_cleanup(self.stop, errors)
            for secondary in errors[1:]:
                _add_secondary_diagnostics(error, secondary, "service cleanup failed")
            raise

    def stop(self) -> None:
        with self._lifecycle_lock:
            errors: list[BaseException] = []
            application = self._application
            if application is not None:
                _attempt_cleanup(application.close_admission, errors)
            for listener in self._listeners:
                _attempt_cleanup(listener.request_stop, errors)
            if application is not None:
                _attempt_cleanup(application.stop, errors)
            for listener in self._listeners:
                _attempt_cleanup(listener.stop, errors)
            self._listeners = [listener for listener in self._listeners if not listener.closed]
            if application is not None and application.closed:
                self._application = None
            _raise_cleanup_errors(errors)

    def _require_application_healthy(self) -> None:
        if self._application is None or not self._application.healthy:
            raise InstallationError("service application unavailable")

    def _storage_ready(self) -> bool:
        try:
            ProductionRuntimeControl(
                self.layout,
                database_key=self._database_key,
                audit_key=self._audit_key,
            ).verify_audit_compatibility()
        except InstallationError:
            return False
        return True

    def _reachy_available(self) -> bool | None:
        listener_lines = (
            _Listener(self.settings.network.admin_host, self.settings.network.admin_port),
            _Listener(
                self.lan_address or "127.0.0.1",
                self.settings.network.edge_gateway_port,
            ),
        )
        status = ServiceRuntimeStatus(
            pid=os.getpid(),
            protocol_version=SERVICE_PROTOCOL_VERSION,
            listeners=tuple(listener.inventory_line for listener in listener_lines),
            probes={
                "privacy": False,
                "listener": False,
                "storage": False,
                "network": False,
                "device": False,
            },
            reachy_available=None,
            admin_host=self.settings.network.admin_host,
            admin_port=self.settings.network.admin_port,
            edge_gateway_host=self.lan_address or "127.0.0.1",
            edge_gateway_port=self.settings.network.edge_gateway_port,
            admin_lan_port=self.settings.network.admin_lan_port,
            require_rfc1918_lan=self.require_rfc1918_lan,
        )
        return InstalledPhase1Runtime(self.layout, self.settings, status).reachy_available()

    def _install_signal_handlers(self, previous: dict[int, Any]) -> None:
        for signum in (signal.SIGINT, signal.SIGTERM):
            try:
                previous[signum] = signal.getsignal(signum)
                signal.signal(signum, self._handle_signal)
            except ValueError:
                continue

    def _restore_signal_handlers(self, previous: Mapping[int, Any]) -> None:
        errors: list[BaseException] = []
        for signum, handler in previous.items():
            try:
                signal.signal(signum, handler)
            except ValueError:
                continue
            except BaseException as error:
                errors.append(error)
        _raise_cleanup_errors(errors)

    def _handle_signal(self, signum: int, frame: FrameType | None) -> None:
        del signum, frame
        self._stop_requested = True


@dataclass(frozen=True, slots=True)
class _Listener:
    host: str
    port: int

    @property
    def inventory_line(self) -> str:
        return f"Python TCP {self.host}:{self.port} (LISTEN)"


class _ServiceReadinessDependency:
    def __init__(self, status: ServiceRuntimeStatus) -> None:
        self._status = status

    def require_ready(self) -> None:
        if any(self._status.probes.get(name) is not True for name in _REQUIRED_PROBES):
            raise RuntimeError("service_runtime_unready")


class _ASGIHTTPListener:
    def __init__(
        self,
        listener: _Listener,
        app: Any,
        socket_factory: Callable[[int, int], socket.socket],
        application: OwnedServiceApplication,
    ) -> None:
        self._listener = listener
        self._app = app
        self._application = application
        self._socket_factory = socket_factory
        self._socket: socket.socket | None = None
        self._connections: set[socket.socket] = set()
        self._ownership_lock = threading.Lock()
        self._failure: BaseException | None = None
        self._started = False
        self._stop = threading.Event()
        self._thread_entered = threading.Event()
        self._thread = threading.Thread(
            target=self._serve,
            name=f"tuntun-asgi-{listener.host}-{listener.port}",
            daemon=True,
        )

    def start(self) -> None:
        if self._started or self._stop.is_set():
            raise RuntimeError("listener start is single-use")
        self._started = True

        def acquire(family: int, kind: int) -> socket.socket:
            opened = self._socket_factory(family, kind)
            self._socket = opened
            return opened

        try:
            opened = _bind_listener(self._listener, acquire)
            opened.settimeout(0.2)
            self._thread.start()
        except BaseException as error:
            errors = [error]
            # The supervisor must drain application calls before joining a thread
            # that may have begun running before start() reported failure.
            _attempt_cleanup(self.request_stop, errors)
            for secondary in errors[1:]:
                _add_secondary_diagnostics(error, secondary, "listener cleanup failed")
            raise

    @property
    def closed(self) -> bool:
        with self._ownership_lock:
            return (
                self._stop.is_set()
                and self._socket is None
                and not self._connections
                and (not _thread_was_started(self._thread) or self._thread_entered.is_set())
                and not self._thread.is_alive()
            )

    def request_stop(self) -> None:
        with self._ownership_lock:
            self._stop.set()
            listening = self._socket
            connections = tuple(self._connections)
        errors: list[BaseException] = []
        for connection in (listening, *connections):
            if connection is None:
                continue
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            except BaseException as error:
                errors.append(error)
            try:
                connection.close()
            except BaseException as error:
                errors.append(error)
            else:
                with self._ownership_lock:
                    if connection is self._socket:
                        self._socket = None
                    self._connections.discard(connection)
        _raise_cleanup_errors(errors)

    def stop(self) -> None:
        if self._thread is threading.current_thread():
            raise RuntimeError("listener cannot join its own thread")
        errors: list[BaseException] = []
        _attempt_cleanup(self.request_stop, errors)
        if _thread_was_started(self._thread):
            # A native thread can exist before Thread.start publishes its identity.
            # Wait outside ownership locks until bootstrap makes joining legal.
            self._thread_entered.wait()
            _attempt_cleanup(self._thread.join, errors)
        if self._failure is not None:
            errors.append(self._failure)
        _raise_cleanup_errors(errors)

    def _serve(self) -> None:
        self._thread_entered.set()
        listening = self._socket
        if listening is None:
            return
        while not self._stop.is_set():
            try:
                connection, address = listening.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            except BaseException as error:
                self._failure = error
                self._stop.set()
                break
            with self._ownership_lock:
                admitted = not self._stop.is_set()
                self._connections.add(connection)
            try:
                if admitted:
                    self._handle(connection, address)
            except BaseException as error:
                self._record_failure(error)
                self._stop.set()
            finally:
                try:
                    connection.close()
                except BaseException as error:
                    self._record_failure(error)
                    self._stop.set()
                else:
                    with self._ownership_lock:
                        self._connections.discard(connection)

    def _record_failure(self, error: BaseException) -> None:
        if self._failure is None:
            self._failure = error
            return
        _add_secondary_diagnostics(self._failure, error, "listener cleanup failed")

    def _handle(self, connection: socket.socket, address: tuple[str, int]) -> None:
        try:
            connection.settimeout(1.0)
            raw = _read_http_request(connection)
            status, headers, body = self._application.call(
                lambda: _invoke_asgi(
                    self._app,
                    raw,
                    address,
                    self._listener,
                    state=self._application.scope_state(),
                )
            )
            response = _http_response(status, headers, body)
            if not self._application.healthy:
                raise RuntimeError("application is not accepting responses")
            # The health check authorizes this emission. Socket I/O must stay
            # outside application locks so shutdown can interrupt blocked sends.
            connection.sendall(response)
        except BaseException:
            with suppress(OSError):
                connection.sendall(
                    b"HTTP/1.1 500 Internal Server Error\r\n"
                    b"content-type: application/json\r\n"
                    b"content-length: 18\r\n"
                    b"connection: close\r\n\r\n"
                    b'{"status":"error"}'
                )


def _register_service_protocol_routes(
    app: Any,
    status_provider: Callable[[], ServiceRuntimeStatus],
) -> None:
    async def protocol(response: Response) -> dict[str, object]:
        response.headers["Cache-Control"] = "no-store"
        return _protocol_payload(status_provider())

    async def probe(probe_name: str, response: Response) -> dict[str, object]:
        response.headers["Cache-Control"] = "no-store"
        if probe_name not in _KNOWN_PROBES:
            response.status_code = 404
            return {"ok": False, "probe": probe_name}
        payload = _probe_payload(status_provider(), probe_name)
        if payload.get("ok") is not True:
            response.status_code = 503
        return payload

    app.add_api_route("/health/protocol", protocol, methods=["GET"], name="health.protocol")
    app.add_api_route("/health/probes/{probe_name}", probe, methods=["GET"], name="health.probe")


def _protocol_payload(status: ServiceRuntimeStatus) -> dict[str, object]:
    return {
        "pid": status.pid,
        "protocol_version": status.protocol_version,
        "listeners": list(status.listeners),
        "admin": {"host": status.admin_host, "port": status.admin_port},
        "edge_gateway": {"host": status.edge_gateway_host, "port": status.edge_gateway_port},
        "probes": dict(status.probes),
        "reachy_available": status.reachy_available,
    }


def _probe_payload(status: ServiceRuntimeStatus, probe_name: str) -> dict[str, object]:
    if probe_name == "reachy":
        available = status.reachy_available
        return {
            "ok": available is True,
            "probe": probe_name,
            "available": available,
        }
    if probe_name == "listener":
        report = _readiness_report(status, require_reachy=False)
        return {
            "ok": report.ok,
            "probe": probe_name,
            "failures": list(report.failures),
        }
    ready = status.probes.get(probe_name) is True
    return {"ok": ready, "probe": probe_name}


async def _invoke_asgi(
    app: Any,
    raw: bytes,
    client: tuple[str, int],
    listener: _Listener,
    *,
    state: Mapping[str, Any] | None = None,
) -> tuple[int, list[tuple[bytes, bytes]], bytes]:
    scope, body = _scope_from_request(raw, client, listener)
    if state is not None:
        scope["state"] = dict(state)
    messages = iter(({"type": "http.request", "body": body, "more_body": False},))
    status = 500
    headers: list[tuple[bytes, bytes]] = []
    chunks: list[bytes] = []

    async def receive() -> dict[str, object]:
        return next(messages, {"type": "http.request", "body": b"", "more_body": False})

    async def send(message: Mapping[str, object]) -> None:
        nonlocal status, headers
        if message.get("type") == "http.response.start":
            observed_status = message.get("status")
            observed_headers = message.get("headers", [])
            if type(observed_status) is int:
                status = observed_status
            if isinstance(observed_headers, list):
                headers = [
                    (name, value)
                    for name, value in observed_headers
                    if type(name) is bytes and type(value) is bytes
                ]
        elif message.get("type") == "http.response.body":
            chunk = message.get("body", b"")
            if type(chunk) is bytes:
                chunks.append(chunk)

    await app(scope, receive, send)
    return status, headers, b"".join(chunks)


def _scope_from_request(
    raw: bytes,
    client: tuple[str, int],
    listener: _Listener,
) -> tuple[dict[str, object], bytes]:
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    if not lines:
        raise ValueError("invalid HTTP request")
    parts = lines[0].split(b" ", 2)
    if len(parts) != 3:
        raise ValueError("invalid HTTP request")
    method = parts[0].decode("ascii", errors="strict").upper()
    target = parts[1]
    raw_path, _, query = target.partition(b"?")
    path = raw_path.decode("ascii", errors="strict")
    headers: list[tuple[bytes, bytes]] = []
    for line in lines[1:]:
        if not line:
            continue
        name, separator, value = line.partition(b":")
        if not separator:
            raise ValueError("invalid HTTP request")
        headers.append((name.lower(), value.strip()))
    return (
        {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": raw_path,
            "query_string": query,
            "headers": headers,
            "client": client,
            "server": (listener.host, listener.port),
            "root_path": "",
        },
        body,
    )


def _read_http_request(connection: socket.socket) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while total <= 65_536:
        chunk = connection.recv(4096)
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if b"\r\n\r\n" in chunk:
            break
    if total > 65_536:
        raise ValueError("HTTP request too large")
    return b"".join(chunks)


def _http_response(status: int, headers: list[tuple[bytes, bytes]], body: bytes) -> bytes:
    retained = [
        (name, value)
        for name, value in headers
        if name.lower()
        not in {
            b"connection",
            b"keep-alive",
            b"proxy-authenticate",
            b"proxy-authorization",
            b"te",
            b"trailer",
            b"transfer-encoding",
            b"upgrade",
        }
    ]
    header_names = {name.lower() for name, _ in retained}
    if b"content-length" not in header_names:
        retained.append((b"content-length", str(len(body)).encode("ascii")))
    retained.append((b"connection", b"close"))
    lines = [f"HTTP/1.1 {status} {_reason_phrase(status)}".encode("ascii")]
    lines.extend(name + b": " + value for name, value in retained)
    return b"\r\n".join(lines) + b"\r\n\r\n" + body


def _reason_phrase(status: int) -> str:
    return {
        200: "OK",
        400: "Bad Request",
        403: "Forbidden",
        404: "Not Found",
        413: "Payload Too Large",
        422: "Unprocessable Entity",
        500: "Internal Server Error",
        503: "Service Unavailable",
    }.get(status, "OK")


def run_production_service_runtime(config_path: Path) -> int:
    try:
        settings = load_settings(config_path, {})
        layout = ReleaseLayout.for_home(owner_home())
        return ProductionServiceRuntime(layout, settings).run_forever()
    except (InstallationError, PathSecurityError, OSError, PermissionError, ValueError) as error:
        raise InstallationError("production service runtime unavailable") from error


def write_service_runtime_status(layout: ReleaseLayout, status: ServiceRuntimeStatus) -> Path:
    path = _status_path(layout)
    _write_json_atomic(path, status.to_json())
    return path


def read_service_runtime_status(layout: ReleaseLayout) -> ServiceRuntimeStatus:
    path = _status_path(layout)
    try:
        fd = _open_verified_regular_file(path, executable=False, owner_only=True)
        with os.fdopen(fd, "r", encoding="utf-8") as handle:
            return ServiceRuntimeStatus.from_json(json.load(handle))
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise InstallationError("service status unavailable") from error


def discover_private_lan_address() -> str:
    candidates: list[str] = []
    with suppress(OSError):
        hostname = socket.gethostname()
        for family, _, _, _, sockaddr in socket.getaddrinfo(hostname, None, socket.AF_INET):
            if family == socket.AF_INET:
                candidates.append(str(sockaddr[0]))
    with suppress(OSError):
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.168.255.255", 1))
            candidates.append(str(probe.getsockname()[0]))
        finally:
            probe.close()
    for candidate in candidates:
        try:
            _require_rfc1918(candidate)
        except InstallationError:
            continue
        return candidate
    raise InstallationError("private LAN listener unavailable")


def _status_path(layout: ReleaseLayout) -> Path:
    return layout.data / _SERVICE_STATUS_FILE


def _upsert_runtime_setting(
    connection: Connection,
    key: str,
    value: Mapping[str, object],
    now: datetime,
) -> None:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"))
    result = connection.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
        "VALUES(?,?,1,?) "
        "ON CONFLICT(key) DO UPDATE SET "
        "value_json=excluded.value_json,"
        "version=runtime_settings.version + 1,"
        "updated_at=excluded.updated_at",
        (key, payload, _format_utc(now)),
    )
    if result.rowcount not in {1, -1}:
        raise InstallationError("runtime setting update unavailable")


def _format_utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime(_UTC_FORMAT)


def _bind_listener(
    listener: _Listener,
    socket_factory: Callable[[int, int], socket.socket],
) -> socket.socket:
    opened = socket_factory(socket.AF_INET, socket.SOCK_STREAM)
    try:
        opened.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        opened.bind((listener.host, listener.port))
        opened.listen(128)
    except BaseException as error:
        try:
            opened.close()
        except BaseException as secondary:
            error.add_note(f"socket cleanup failed: {secondary!r}")
        raise
    return opened


def _attempt_cleanup(operation: Callable[[], object], errors: list[BaseException]) -> None:
    try:
        operation()
    except BaseException as error:
        errors.append(error)


def _add_secondary_diagnostics(
    primary: BaseException,
    secondary: BaseException,
    relationship: str,
) -> None:
    secondary_notes = tuple(getattr(secondary, "__notes__", ()))
    primary.add_note(f"{relationship}: {secondary!r}")
    for note in secondary_notes:
        primary.add_note(f"{relationship} detail: {note}")


def _raise_cleanup_errors(errors: list[BaseException]) -> None:
    if errors:
        primary = errors[0]
        for secondary in errors[1:]:
            _add_secondary_diagnostics(primary, secondary, "service cleanup failed")
        raise primary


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
        require_reachy=require_reachy,
        admin_port=status.admin_port,
        edge_gateway_port=status.edge_gateway_port,
        admin_lan_port=status.admin_lan_port,
        require_rfc1918_lan=status.require_rfc1918_lan,
    ).evaluate(
        listeners=status.listeners,
        reachy_available=status.reachy_available,
    )


def _require_process_alive(pid: int) -> None:
    try:
        os.kill(pid, 0)
    except OSError as error:
        raise InstallationError("service status unavailable") from error


def _require_rfc1918(value: str) -> None:
    try:
        address = ipaddress.ip_address(value)
    except ValueError as error:
        raise InstallationError("private LAN listener unavailable") from error
    if not isinstance(address, ipaddress.IPv4Address):
        raise InstallationError("private LAN listener unavailable")
    if not any(
        address in network
        for network in (
            ipaddress.ip_network("10.0.0.0/8"),
            ipaddress.ip_network("172.16.0.0/12"),
            ipaddress.ip_network("192.168.0.0/16"),
        )
    ):
        raise InstallationError("private LAN listener unavailable")


def _require_loopback_or_rfc1918(value: str) -> None:
    try:
        address = ipaddress.ip_address(value)
    except ValueError as error:
        raise InstallationError("private LAN listener unavailable") from error
    if not isinstance(address, ipaddress.IPv4Address):
        raise InstallationError("private LAN listener unavailable")
    if address.is_loopback:
        return
    _require_rfc1918(value)


def _installed_phase1_application_factory() -> Callable[
    [ReleaseLayout, Settings, ServiceRuntimeStatus], Any
]:
    try:
        module = import_module("tuntun_core.bootstrap.container")
        factory = getattr(module, "production_installed_phase1_application", None)
        production_container = getattr(module, "ProductionContainer", None)
    except ModuleNotFoundError as error:
        raise InstallationError("installed Phase 1 application composition unavailable") from error
    if not callable(factory) or production_container is None:
        raise InstallationError("installed Phase 1 application composition unavailable")
    return cast(Callable[[ReleaseLayout, Settings, ServiceRuntimeStatus], Any], factory)


def _read_live_service_payload(
    status: ServiceRuntimeStatus,
    path: str,
    *,
    allow_http_error: bool = False,
) -> tuple[int, dict[str, object]]:
    if not path.startswith("/"):
        raise InstallationError("service protocol verification unavailable")
    url = f"http://{status.admin_host}:{status.admin_port}{path}"
    try:
        request = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(request, timeout=2) as response:
            return int(response.status), _decode_live_payload(response.read())
    except urllib.error.HTTPError as error:
        if not allow_http_error:
            raise InstallationError("service protocol verification unavailable") from error
        return int(error.code), _decode_live_payload(error.read())
    except (
        OSError,
        TimeoutError,
        urllib.error.URLError,
        ValueError,
    ) as error:
        raise InstallationError("service protocol verification unavailable") from error


def _decode_live_payload(raw: bytes) -> dict[str, object]:
    payload = json.loads(raw.decode("utf-8"))
    if type(payload) is not dict:
        raise ValueError("service protocol payload invalid")
    return {str(key): value for key, value in payload.items()}
