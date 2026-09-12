"""Fail-closed production composition for the robot-local Reachy PTT entrypoint."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import inspect
import os
import pwd
import stat
import time
from collections.abc import Callable, Coroutine, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Final, Literal, Protocol, Self, cast
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, Field, field_validator, model_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.poc.framing import MAX_FEED_BYTES, PttInputMode, PttSessionOutcome
from tuntun_contracts.python_runtime import CanonicalPythonVersion, parse_canonical_python_version

from tuntun_edge.adapters.reachy.local_sdk import (
    ReachyLocalCleanupReceipt,
    build_production_reachy_local_ptt_binding,
    build_production_reachy_local_sdk_adapter,
)
from tuntun_edge.config import load_edge_config
from tuntun_edge.poc.ports import (
    CleanupTaskSpawner,
    EdgeCaptureInputPort,
    EdgeStopInputPort,
    EdgeTransportPort,
    MutableAudioBuffer,
    ReachyLocalMediaPort,
)
from tuntun_edge.poc.reachy_ptt import ReachyPttSession
from tuntun_edge.poc.reachy_wake_playback import ReachyWakePlaybackSession

Sha256 = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]


def _sanitized_version_token(value: str) -> str:
    if "xn--" in value.casefold():
        raise ValueError("version token contains a private A-label marker")
    return value


VersionToken = Annotated[
    str,
    Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._+!-]{0,63}$"),
    AfterValidator(_sanitized_version_token),
]


def _non_root_posix_principal(value: str) -> str:
    if value == "root":
        raise ValueError("Reachy PTT principal must be non-root")
    return value


PosixPrincipal = Annotated[
    str,
    Field(min_length=1, max_length=32, pattern=r"^[a-z_][a-z0-9_-]{0,31}$"),
    AfterValidator(_non_root_posix_principal),
]
CommandPosixPath = Annotated[
    str,
    Field(min_length=2, max_length=512, pattern=r"^/(?:[A-Za-z0-9._+-]+/)*[A-Za-z0-9._+-]+$"),
]

REMOTE_STATE_SCHEMA_VERSION: Final = "tuntun.reachy-a05-remote-state.v1"
REMOTE_STATE_NAME: Final = "remote-state.json"
REMOTE_ROOT_SUFFIX: Final = (".local", "share", "tuntun", "reachy-a05")
DISPATCHER_BASENAME: Final = "reachy_a05_forced_dispatcher.py"
BUNDLE_MANIFEST_SCHEMA_VERSION: Final = "tuntun.reachy-a05-bundle-manifest.v1"
GENERATIONS_DIRNAME: Final = "generations"
MAX_REMOTE_STATE_BYTES: Final = 65_536
MAX_ARTIFACT_BYTES: Final = 32 * 1024 * 1024
MAX_ARTIFACT_PATH_DEPTH: Final = 16
GENERIC_PTT_ERROR: Final = "reachy-ptt-rejected"
ENTRYPOINT_CLEANUP_TIMEOUT_SECONDS: Final = 2.0

_READ_CHUNK_BYTES: Final = 8192
_PORTABLE_ARTIFACT_CHARS: Final = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._+-"
)


class ReachyProductionPttError(PermissionError):
    """Content-free production PTT rejection."""

    def __init__(self) -> None:
        super().__init__(GENERIC_PTT_ERROR)

    def __repr__(self) -> str:
        return "ReachyProductionPttError()"


@dataclass(frozen=True, slots=True)
class ReachyPttInvocation:
    turn_id: UUID
    input_mode: PttInputMode
    state_generation: int
    active_bundle_sha256: str
    executable_path: str
    executable_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.turn_id) is not UUID
            or type(self.input_mode) is not PttInputMode
            or type(self.state_generation) is not int
            or not 1 <= self.state_generation <= JCS_MAX_SAFE_INTEGER
        ):
            raise ReachyProductionPttError
        _require_sha256(self.active_bundle_sha256)
        _require_sha256(self.executable_sha256)
        try:
            _require_canonical_absolute_posix_path(self.executable_path)
        except ValueError:
            raise ReachyProductionPttError from None


@dataclass(frozen=True, slots=True)
class ReachyWakeInvocation:
    state_generation: int
    active_bundle_sha256: str
    executable_path: str
    executable_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.state_generation) is not int
            or not 1 <= self.state_generation <= JCS_MAX_SAFE_INTEGER
        ):
            raise ReachyProductionPttError
        _require_sha256(self.active_bundle_sha256)
        _require_sha256(self.executable_sha256)
        try:
            _require_canonical_absolute_posix_path(self.executable_path)
        except ValueError:
            raise ReachyProductionPttError from None


@dataclass(frozen=True, slots=True)
class ReachyWakePlaybackInvocation:
    turn_id: UUID
    state_generation: int
    active_bundle_sha256: str
    executable_path: str
    executable_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.turn_id) is not UUID
            or type(self.state_generation) is not int
            or not 1 <= self.state_generation <= JCS_MAX_SAFE_INTEGER
        ):
            raise ReachyProductionPttError
        _require_sha256(self.active_bundle_sha256)
        _require_sha256(self.executable_sha256)
        try:
            _require_canonical_absolute_posix_path(self.executable_path)
        except ValueError:
            raise ReachyProductionPttError from None


@dataclass(frozen=True, slots=True)
class ActiveReachyPttDeployment:
    state_generation: int
    active_bundle_sha256: str
    input_mode: PttInputMode
    runtime: object
    expires_at: datetime
    remote_root: str
    executable_path: str
    executable_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.state_generation) is not int
            or not 1 <= self.state_generation <= JCS_MAX_SAFE_INTEGER
            or type(self.input_mode) is not PttInputMode
            or not _has_runtime_projection(self.runtime)
        ):
            raise ReachyProductionPttError
        _require_sha256(self.active_bundle_sha256)
        _require_sha256(self.executable_sha256)
        try:
            _require_canonical_absolute_posix_path(self.remote_root)
            _require_canonical_absolute_posix_path(self.executable_path)
        except ValueError:
            raise ReachyProductionPttError from None
        _coerce_aware_utc(self.expires_at)


@dataclass(frozen=True, slots=True)
class ReachyInputPorts:
    capture_input: EdgeCaptureInputPort
    stop_input: EdgeStopInputPort

    def __post_init__(self) -> None:
        if not _has_async_methods(self.capture_input, ("wait_for_start", "wait_for_submit")):
            raise ReachyProductionPttError
        if not _has_async_methods(self.stop_input, ("wait_for_stop",)):
            raise ReachyProductionPttError


@dataclass(frozen=True, slots=True)
class _FileIdentity:
    device: int
    inode: int
    mode: int
    uid: int
    links: int
    size: int
    modified_ns: int
    changed_ns: int

    @classmethod
    def from_stat(cls, value: os.stat_result) -> Self:
        return cls(
            device=value.st_dev,
            inode=value.st_ino,
            mode=stat.S_IMODE(value.st_mode),
            uid=value.st_uid,
            links=value.st_nlink,
            size=value.st_size,
            modified_ns=value.st_mtime_ns,
            changed_ns=value.st_ctime_ns,
        )


class _RuntimeProjection(Protocol):
    python_executable: object
    python_version: object
    python_abi: object
    selected_wheel_tag: object
    target_tag_set_sha256: object
    sdk_version: object
    sdk_artifact_sha256: object
    daemon_version: object
    daemon_artifact_sha256: object
    runtime_inventory_sha256: object


class _CleanupSdkPort(Protocol):
    async def cleanup_once(self) -> ReachyLocalCleanupReceipt: ...


class _SdkAdapterPort(_CleanupSdkPort, Protocol):
    @property
    def media(self) -> ReachyLocalMediaPort: ...

    async def qualify_for_ptt(self, *, input_mode: PttInputMode) -> None: ...


class _WakePlaybackSdkAdapterPort(_CleanupSdkPort, Protocol):
    @property
    def media(self) -> ReachyLocalMediaPort: ...

    async def qualify_for_wake_unsupervised(self) -> None: ...


class _PttSessionPort(Protocol):
    async def run(self) -> PttSessionOutcome: ...


class _ProductionPttBinding(Protocol):
    @property
    def sdk_adapter(self) -> object: ...

    @property
    def capture_input(self) -> EdgeCaptureInputPort: ...

    @property
    def stop_input(self) -> EdgeStopInputPort: ...


class _InjectedProductionPttBinding:
    @property
    def sdk_adapter(self) -> object:
        raise ReachyProductionPttError

    @property
    def capture_input(self) -> EdgeCaptureInputPort:
        raise ReachyProductionPttError

    @property
    def stop_input(self) -> EdgeStopInputPort:
        raise ReachyProductionPttError


@dataclass(frozen=True, slots=True)
class _CleanupOutcome:
    ok: bool
    cancellation: asyncio.CancelledError | None = None


class ReachyPttRuntimeBinding(ContractModel):
    python_executable: CommandPosixPath
    python_version: CanonicalPythonVersion
    python_abi: Literal["cp311", "cp312"]
    selected_wheel_tag: Literal["py3-none-any"]
    target_tag_set_sha256: Sha256
    sdk_version: VersionToken
    sdk_artifact_sha256: Sha256
    daemon_version: VersionToken
    daemon_artifact_sha256: Sha256
    runtime_inventory_sha256: Sha256

    @field_validator("python_executable")
    @classmethod
    def canonical_absolute_posix_command(cls, value: str) -> str:
        _require_canonical_absolute_posix_path(value)
        return value

    @model_validator(mode="after")
    def supported_interpreter_pair(self) -> ReachyPttRuntimeBinding:
        major, minor, _patch = parse_canonical_python_version(self.python_version)
        if (major, minor, self.python_abi) not in {(3, 11, "cp311"), (3, 12, "cp312")}:
            raise ValueError("unsupported Reachy PTT Python ABI")
        return self

    def __eq__(self, other: object) -> bool:
        return _runtime_values_match(self, other)


class _ReachyPttDeploymentBinding(ContractModel):
    commissioning_id: UUID
    state_generation: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    status: Literal["active"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    boot_identity_sha256: Sha256
    capability_report_sha256: Sha256
    ptt_input_mode: PttInputMode
    runtime: ReachyPttRuntimeBinding
    ssh_principal: PosixPrincipal
    remote_home: CommandPosixPath
    remote_root: CommandPosixPath
    dispatcher_path: CommandPosixPath
    dispatcher_protocol_version: Literal["tuntun.reachy-a05-dispatcher.v1"]
    dispatcher_sha256: Sha256
    authorized_key_line_sha256: Sha256
    staged_bundle_sha256: None
    active_bundle_sha256: Sha256

    @field_validator("remote_home", "remote_root", "dispatcher_path")
    @classmethod
    def canonical_absolute_posix_paths(cls, value: str) -> str:
        _require_canonical_absolute_posix_path(value)
        return value

    @model_validator(mode="after")
    def fixed_remote_layout(self) -> _ReachyPttDeploymentBinding:
        expected_root = f"{self.remote_home}/.local/share/tuntun/reachy-a05"
        expected_dispatcher = f"{expected_root}/bootstrap/{DISPATCHER_BASENAME}"
        if self.remote_root != expected_root or self.dispatcher_path != expected_dispatcher:
            raise ValueError("Reachy PTT remote layout is not fixed")
        return self

    @model_validator(mode="after")
    def bounded_freshness(self) -> _ReachyPttDeploymentBinding:
        freshness = self.expires_at - self.issued_at
        if not timedelta(0) < freshness <= timedelta(hours=24):
            raise ValueError("Reachy PTT state freshness invalid")
        return self


class _ReachyPttRemoteStateV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-remote-state.v1"]
    deployment: _ReachyPttDeploymentBinding


class _ReachyPttManifestArtifact(ContractModel):
    path: Annotated[str, Field(min_length=1, max_length=512)]
    size: Annotated[int, Field(ge=0, le=MAX_ARTIFACT_BYTES)]
    sha256: Sha256
    executable: bool

    @field_validator("path")
    @classmethod
    def canonical_relative_path(cls, value: str) -> str:
        _validate_relative_artifact_path(value)
        return value


class _ReachyPttRuntimePackage(ContractModel):
    name: Literal["python", "reachy-mini", "websockets"]
    version: VersionToken


class _ReachyPttBundleManifest(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-bundle-manifest.v1"]
    runtime_python_executable: CommandPosixPath
    entrypoint: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.ptt"]]
    wake_entrypoint: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake"]]
    runtime_inventory_sha256: Sha256
    runtime_packages: Annotated[
        tuple[_ReachyPttRuntimePackage, ...],
        Field(min_length=3, max_length=3),
    ]
    artifacts: Annotated[tuple[_ReachyPttManifestArtifact, ...], Field(min_length=1)]

    @field_validator("runtime_python_executable")
    @classmethod
    def canonical_runtime_python_executable(cls, value: str) -> str:
        _require_canonical_absolute_posix_path(value)
        return value

    @field_validator("entrypoint")
    @classmethod
    def canonical_entrypoint(
        cls,
        value: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.ptt"]],
    ) -> tuple[str, Literal["-m"], Literal["tuntun_edge.cli.ptt"]]:
        _validate_relative_artifact_path(value[0])
        return value

    @field_validator("wake_entrypoint")
    @classmethod
    def canonical_wake_entrypoint(
        cls,
        value: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake"]],
    ) -> tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake"]]:
        _validate_relative_artifact_path(value[0])
        return value

    @model_validator(mode="after")
    def exact_executable_record(self) -> _ReachyPttBundleManifest:
        executable_path = self.entrypoint[0]
        if self.wake_entrypoint[0] != executable_path:
            raise ValueError("Reachy PTT wake executable artifact binding invalid")
        records = [
            artifact
            for artifact in self.artifacts
            if artifact.path == executable_path and artifact.executable is True
        ]
        if len(records) != 1:
            raise ValueError("Reachy PTT executable artifact binding invalid")
        return self

    @model_validator(mode="after")
    def runtime_inventory_matches_packages(self) -> _ReachyPttBundleManifest:
        if tuple(package.name for package in self.runtime_packages) != (
            "python",
            "reachy-mini",
            "websockets",
        ):
            raise ValueError("Reachy PTT runtime package binding invalid")
        packages = tuple(
            package.model_dump(mode="python", warnings="error") for package in self.runtime_packages
        )
        computed = hashlib.sha256(
            canonical_mapping_bytes({"runtime_packages": packages})
        ).hexdigest()
        if not hmac.compare_digest(computed, self.runtime_inventory_sha256):
            raise ValueError("Reachy PTT runtime inventory binding invalid")
        return self

    def executable_record(self) -> _ReachyPttManifestArtifact:
        executable_path = self.entrypoint[0]
        for artifact in self.artifacts:
            if artifact.path == executable_path and artifact.executable is True:
                return artifact
        raise ReachyProductionPttError


class _ReachyPttBundleManifestWithPlayback(_ReachyPttBundleManifest):
    wake_playback_entrypoint: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake_playback"]]

    @field_validator("wake_playback_entrypoint")
    @classmethod
    def canonical_wake_playback_entrypoint(
        cls,
        value: tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake_playback"]],
    ) -> tuple[str, Literal["-m"], Literal["tuntun_edge.cli.wake_playback"]]:
        _validate_relative_artifact_path(value[0])
        return value

    @model_validator(mode="after")
    def exact_wake_playback_executable_record(self) -> _ReachyPttBundleManifestWithPlayback:
        if self.wake_playback_entrypoint[0] != self.entrypoint[0]:
            raise ValueError("Reachy PTT wake playback executable artifact binding invalid")
        return self


class ActiveReachyPttStateReader:
    def __init__(
        self,
        *,
        root: Path | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._root = _fixed_remote_root() if root is None else _absolute_lexical_path(root)
        self._now = _utc_now if now is None else now

    def read(self) -> ActiveReachyPttDeployment:
        try:
            raw = _read_owner_remote_state(self._root)
            state = parse_contract_json(
                _ReachyPttRemoteStateV1,
                raw,
                max_bytes=MAX_REMOTE_STATE_BYTES,
                require_canonical=True,
            )
            deployment = state.deployment
            if deployment.remote_root != self._root.as_posix():
                raise ReachyProductionPttError
            now = _coerce_aware_utc(self._now())
            if not deployment.issued_at <= now < deployment.expires_at:
                raise ReachyProductionPttError
            executable_path, executable_sha256 = _read_active_executable_binding(
                self._root,
                deployment.active_bundle_sha256,
                deployment.runtime.python_executable,
                deployment.runtime.runtime_inventory_sha256,
            )
            return ActiveReachyPttDeployment(
                state_generation=deployment.state_generation,
                active_bundle_sha256=deployment.active_bundle_sha256,
                input_mode=deployment.ptt_input_mode,
                runtime=deployment.runtime,
                expires_at=deployment.expires_at,
                remote_root=deployment.remote_root,
                executable_path=executable_path,
                executable_sha256=executable_sha256,
            )
        except ReachyProductionPttError:
            raise
        except (ContractParseError, OSError, ValueError, TypeError, RecursionError):
            raise ReachyProductionPttError from None


class ProductionStdioPttTransport:
    def __init__(self, *, stdin_fd: int = 0, stdout_fd: int = 1) -> None:
        if type(stdin_fd) is not int or type(stdout_fd) is not int or stdin_fd < 0 or stdout_fd < 0:
            raise ReachyProductionPttError
        self._stdin_fd = stdin_fd
        self._stdout_fd = stdout_fd
        self._closed = False
        self._read_waiter: asyncio.Future[None] | None = None
        self._write_waiter: asyncio.Future[None] | None = None
        _make_nonblocking(stdin_fd)
        _make_nonblocking(stdout_fd)

    async def receive(self, max_bytes: int) -> bytes:
        if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
            raise ReachyProductionPttError
        while True:
            if self._closed:
                return b""
            try:
                return os.read(self._stdin_fd, max_bytes)
            except BlockingIOError:
                await self._wait_for_fd(self._stdin_fd, writer=False)
            except InterruptedError:
                continue
            except OSError:
                raise ReachyProductionPttError from None

    async def send(self, frame: bytes) -> None:
        if type(frame) is not bytes or not frame:
            raise ReachyProductionPttError
        offset = 0
        while offset < len(frame):
            if self._closed:
                raise ReachyProductionPttError
            try:
                written = os.write(self._stdout_fd, frame[offset:])
            except BlockingIOError:
                await self._wait_for_fd(self._stdout_fd, writer=True)
                continue
            except InterruptedError:
                continue
            except OSError:
                raise ReachyProductionPttError from None
            if written <= 0:
                raise ReachyProductionPttError
            offset += written

    async def close(self) -> None:
        self._closed = True
        _wake_waiter(self._read_waiter)
        _wake_waiter(self._write_waiter)

    async def _wait_for_fd(self, fd: int, *, writer: bool) -> None:
        loop = asyncio.get_running_loop()
        waiter = loop.create_future()
        current = self._write_waiter if writer else self._read_waiter
        if current is not None:
            raise ReachyProductionPttError
        if writer:
            self._write_waiter = waiter
        else:
            self._read_waiter = waiter

        def wake() -> None:
            _wake_waiter(waiter)

        try:
            if writer:
                loop.add_writer(fd, wake)
            else:
                loop.add_reader(fd, wake)
        except (NotImplementedError, OSError, RuntimeError):
            if writer:
                self._write_waiter = None
            else:
                self._read_waiter = None
            raise ReachyProductionPttError from None
        try:
            await waiter
        finally:
            if writer:
                with suppress(OSError, RuntimeError):
                    loop.remove_writer(fd)
                if self._write_waiter is waiter:
                    self._write_waiter = None
            else:
                with suppress(OSError, RuntimeError):
                    loop.remove_reader(fd)
                if self._read_waiter is waiter:
                    self._read_waiter = None


class ProductionMonotonicClock:
    def now(self) -> float:
        return time.monotonic()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class OwnedAudioBuffer:
    def __init__(self) -> None:
        self._data = bytearray()

    def append(self, data: bytes) -> None:
        if type(data) is not bytes:
            raise ReachyProductionPttError
        self._data.extend(data)

    def take(self, max_bytes: int) -> bytes:
        if type(max_bytes) is not int or max_bytes < 0:
            raise ReachyProductionPttError
        result = bytes(self._data[:max_bytes])
        del self._data[:max_bytes]
        return result

    def clear(self) -> bool:
        self._data.clear()
        return True

    def is_empty(self) -> bool:
        return not self._data


class AsyncioCleanupTaskSpawner(CleanupTaskSpawner):
    def start(
        self,
        operation: Coroutine[Any, Any, bool],
        *,
        name: str,
    ) -> asyncio.Task[bool]:
        return asyncio.create_task(operation, name=name)


class ProductionReachyPttEntrypoint:
    def __init__(
        self,
        *,
        environ: Mapping[str, str] | None = None,
        state_reader: Callable[[], ActiveReachyPttDeployment] | None = None,
        sdk_factory: Callable[[ActiveReachyPttDeployment], _SdkAdapterPort] | None = None,
        input_factory: Callable[[ActiveReachyPttDeployment], ReachyInputPorts] | None = None,
        transport_factory: Callable[[], EdgeTransportPort] | None = None,
        session_factory: Callable[..., _PttSessionPort] | None = None,
        clock_factory: Callable[[], ProductionMonotonicClock] | None = None,
        buffer_factory: Callable[[], MutableAudioBuffer] | None = None,
        task_spawner_factory: Callable[[], CleanupTaskSpawner] | None = None,
    ) -> None:
        self._environ = os.environ if environ is None else dict(environ)
        self._state_reader = state_reader
        self._sdk_factory = sdk_factory
        self._input_factory = input_factory
        self._transport_factory = (
            ProductionStdioPttTransport if transport_factory is None else transport_factory
        )
        self._session_factory = ReachyPttSession if session_factory is None else session_factory
        self._clock_factory = ProductionMonotonicClock if clock_factory is None else clock_factory
        self._buffer_factory = OwnedAudioBuffer if buffer_factory is None else buffer_factory
        self._task_spawner_factory = (
            AsyncioCleanupTaskSpawner if task_spawner_factory is None else task_spawner_factory
        )

    async def run(
        self,
        invocation: ReachyPttInvocation,
        *,
        ready_callback: Callable[[], None] | None = None,
    ) -> PttSessionOutcome:
        sdk: _SdkAdapterPort | None = None
        transport: EdgeTransportPort | None = None
        session_started = False
        primary: BaseException | None = None
        outcome: PttSessionOutcome | None = None
        cleanup_ok = True
        try:
            _require_invocation(invocation)
            if load_edge_config(self._environ).reachy.allow_hardware is not True:
                raise ReachyProductionPttError
            state_reader = (
                ActiveReachyPttStateReader().read
                if self._state_reader is None
                else self._state_reader
            )
            _read_bound_deployment(state_reader, invocation)
            deployment = _read_bound_deployment(state_reader, invocation)
            production_binding = self._production_input_binding_for(deployment)
            sdk_source = self._sdk_adapter_for(
                deployment,
                production_binding=production_binding,
            )
            sdk = _require_sdk_adapter(sdk_source)
            await sdk.qualify_for_ptt(input_mode=deployment.input_mode)
            media = sdk.media
            if not isinstance(media, ReachyLocalMediaPort):
                raise ReachyProductionPttError
            capture_input, stop_input = self._input_ports_for(
                deployment,
                production_binding=production_binding,
            )
            transport = _require_transport(self._transport_factory())
            session = _require_session(
                self._session_factory(
                    turn_id=invocation.turn_id,
                    input_mode=deployment.input_mode,
                    media=media,
                    transport=transport,
                    capture_input=capture_input,
                    stop_input=stop_input,
                    capture_buffer=self._buffer_factory(),
                    playback_buffer=self._buffer_factory(),
                    clock=self._clock_factory(),
                    task_spawner=self._task_spawner_factory(),
                )
            )
            _invoke_ready_callback(ready_callback)
            session_started = True
            outcome = await _run_session_until_expiry(session, deployment.expires_at)
            if type(outcome) is not PttSessionOutcome:
                raise ReachyProductionPttError
        except BaseException as error:
            primary = error
        if transport is not None and not session_started:
            closed = await _close_transport_once(transport)
            cleanup_ok = closed.ok and cleanup_ok
            if primary is None and closed.cancellation is not None:
                primary = closed.cancellation
        if sdk is not None:
            cleaned = await _cleanup_adapter_once(sdk)
            cleanup_ok = cleaned.ok and cleanup_ok
            if primary is None and cleaned.cancellation is not None:
                primary = cleaned.cancellation
        if isinstance(primary, asyncio.CancelledError):
            raise primary
        if primary is not None or not cleanup_ok or outcome is None:
            raise ReachyProductionPttError from None
        return outcome

    def _input_ports_for(
        self,
        deployment: ActiveReachyPttDeployment,
        *,
        production_binding: _ProductionPttBinding | None = None,
    ) -> tuple[EdgeCaptureInputPort | None, EdgeStopInputPort | None]:
        if deployment.input_mode is PttInputMode.CORE_TERMINAL_TOGGLE:
            return None, None
        if deployment.input_mode is PttInputMode.REACHY_LOCAL:
            if self._input_factory is None:
                if production_binding is None:
                    raise ReachyProductionPttError
                ports = ReachyInputPorts(
                    capture_input=production_binding.capture_input,
                    stop_input=production_binding.stop_input,
                )
            else:
                ports = self._input_factory(deployment)
            return ports.capture_input, ports.stop_input
        raise ReachyProductionPttError

    def _production_input_binding_for(
        self,
        deployment: ActiveReachyPttDeployment,
    ) -> _ProductionPttBinding | None:
        if (
            deployment.input_mode is not PttInputMode.REACHY_LOCAL
            or self._input_factory is not None
        ):
            return None
        binding = build_production_reachy_local_ptt_binding(
            expected_runtime=cast(Any, deployment.runtime)
        )
        return _require_production_binding(binding)

    def _sdk_adapter_for(
        self,
        deployment: ActiveReachyPttDeployment,
        *,
        production_binding: _ProductionPttBinding | None,
    ) -> object:
        if self._sdk_factory is not None:
            return self._sdk_factory(deployment)
        if production_binding is not None:
            return production_binding.sdk_adapter
        return build_production_reachy_local_sdk_adapter(
            expected_runtime=cast(Any, deployment.runtime)
        )


class ProductionReachyWakePlaybackRuntime:
    def __init__(
        self,
        *,
        sdk: _WakePlaybackSdkAdapterPort,
        session: _PttSessionPort,
        expires_at: datetime,
    ) -> None:
        self._sdk = _require_wake_playback_sdk_adapter(sdk)
        self._session = _require_session(session)
        self._expires_at = _coerce_aware_utc(expires_at)
        self._lifecycle_lock = asyncio.Lock()
        self._run_claimed = False

    async def run_until_idle(self) -> None:
        async with self._lifecycle_lock:
            if self._run_claimed:
                raise ReachyProductionPttError
            self._run_claimed = True

        primary: BaseException | None = None
        outcome: PttSessionOutcome | None = None
        cleanup_ok = True
        try:
            outcome = await _run_session_until_expiry(self._session, self._expires_at)
            if type(outcome) is not PttSessionOutcome:
                raise ReachyProductionPttError
        except BaseException as error:
            primary = error

        cleaned = await _cleanup_adapter_once(self._sdk)
        cleanup_ok = cleaned.ok and cleanup_ok
        if primary is None and cleaned.cancellation is not None:
            primary = cleaned.cancellation
        if isinstance(primary, asyncio.CancelledError):
            raise primary
        if primary is not None or not cleanup_ok or outcome is not PttSessionOutcome.COMPLETED:
            raise ReachyProductionPttError from None


def parse_private_invocation(args: Sequence[str]) -> ReachyPttInvocation:
    try:
        if type(args) is not list:
            args = list(args)
        if len(args) != 12 or args[0::2] != [
            "--turn-id",
            "--input-mode",
            "--state-generation",
            "--active-bundle-sha256",
            "--executable-path",
            "--executable-sha256",
        ]:
            raise ReachyProductionPttError
        state_generation = _parse_private_generation(args[5])
        return ReachyPttInvocation(
            turn_id=UUID(args[1]),
            input_mode=PttInputMode(args[3]),
            state_generation=state_generation,
            active_bundle_sha256=args[7],
            executable_path=args[9],
            executable_sha256=args[11],
        )
    except (ValueError, IndexError, TypeError):
        raise ReachyProductionPttError from None


def parse_private_wake_invocation(args: Sequence[str]) -> ReachyWakeInvocation:
    try:
        if type(args) is not list:
            args = list(args)
        if len(args) != 8 or args[0::2] != [
            "--state-generation",
            "--active-bundle-sha256",
            "--executable-path",
            "--executable-sha256",
        ]:
            raise ReachyProductionPttError
        return ReachyWakeInvocation(
            state_generation=_parse_private_generation(args[1]),
            active_bundle_sha256=args[3],
            executable_path=args[5],
            executable_sha256=args[7],
        )
    except (ValueError, IndexError, TypeError):
        raise ReachyProductionPttError from None


def parse_private_wake_playback_invocation(args: Sequence[str]) -> ReachyWakePlaybackInvocation:
    try:
        if type(args) is not list:
            args = list(args)
        if len(args) != 10 or args[0::2] != [
            "--turn-id",
            "--state-generation",
            "--active-bundle-sha256",
            "--executable-path",
            "--executable-sha256",
        ]:
            raise ReachyProductionPttError
        return ReachyWakePlaybackInvocation(
            turn_id=_parse_private_uuid(args[1]),
            state_generation=_parse_private_generation(args[3]),
            active_bundle_sha256=args[5],
            executable_path=args[7],
            executable_sha256=args[9],
        )
    except (ValueError, IndexError, TypeError):
        raise ReachyProductionPttError from None


def _require_invocation(invocation: ReachyPttInvocation) -> None:
    if type(invocation) is not ReachyPttInvocation:
        raise ReachyProductionPttError


def require_bound_wake_deployment(
    deployment: ActiveReachyPttDeployment,
    invocation: ReachyWakeInvocation,
) -> None:
    if type(invocation) is not ReachyWakeInvocation:
        raise ReachyProductionPttError
    _require_active_deployment(deployment)
    _require_deployment_executable_member(deployment)
    if (
        deployment.state_generation != invocation.state_generation
        or deployment.input_mode is not PttInputMode.REACHY_LOCAL
        or not hmac.compare_digest(deployment.active_bundle_sha256, invocation.active_bundle_sha256)
        or deployment.executable_path != invocation.executable_path
        or not hmac.compare_digest(deployment.executable_sha256, invocation.executable_sha256)
    ):
        raise ReachyProductionPttError
    _seconds_until_expiry(deployment.expires_at)


def require_bound_wake_playback_deployment(
    deployment: ActiveReachyPttDeployment,
    invocation: ReachyWakePlaybackInvocation,
) -> None:
    if type(invocation) is not ReachyWakePlaybackInvocation:
        raise ReachyProductionPttError
    _require_active_deployment(deployment)
    _require_deployment_executable_member(deployment)
    if (
        deployment.state_generation != invocation.state_generation
        or deployment.input_mode is not PttInputMode.REACHY_LOCAL
        or not hmac.compare_digest(deployment.active_bundle_sha256, invocation.active_bundle_sha256)
        or deployment.executable_path != invocation.executable_path
        or not hmac.compare_digest(deployment.executable_sha256, invocation.executable_sha256)
    ):
        raise ReachyProductionPttError
    _seconds_until_expiry(deployment.expires_at)


def build_production_wake_playback_runtime(
    *,
    deployment: ActiveReachyPttDeployment,
    invocation: ReachyWakePlaybackInvocation,
) -> ProductionReachyWakePlaybackRuntime:
    sdk: _WakePlaybackSdkAdapterPort | None = None
    transport: EdgeTransportPort | None = None
    try:
        if load_edge_config(os.environ).reachy.allow_hardware is not True:
            raise ReachyProductionPttError
        require_bound_wake_playback_deployment(deployment, invocation)
        sdk = _require_wake_playback_sdk_adapter(
            build_production_reachy_local_sdk_adapter(
                expected_runtime=cast(Any, deployment.runtime)
            )
        )
        _qualify_wake_playback_sdk_blocking(sdk)
        media = sdk.media
        if not isinstance(media, ReachyLocalMediaPort):
            raise ReachyProductionPttError
        transport = _require_transport(ProductionStdioPttTransport())
        session = _require_session(
            ReachyWakePlaybackSession(
                turn_id=invocation.turn_id,
                media=media,
                transport=transport,
                playback_buffer=OwnedAudioBuffer(),
                clock=ProductionMonotonicClock(),
                task_spawner=AsyncioCleanupTaskSpawner(),
            )
        )
        return ProductionReachyWakePlaybackRuntime(
            sdk=sdk,
            session=session,
            expires_at=deployment.expires_at,
        )
    except asyncio.CancelledError:
        _cleanup_build_failure_resources(sdk=sdk, transport=transport)
        raise
    except ReachyProductionPttError:
        _cleanup_build_failure_resources(sdk=sdk, transport=transport)
        raise
    except BaseException:
        _cleanup_build_failure_resources(sdk=sdk, transport=transport)
        raise ReachyProductionPttError from None


def _require_active_deployment(deployment: ActiveReachyPttDeployment) -> None:
    if type(deployment) is not ActiveReachyPttDeployment:
        raise ReachyProductionPttError


def _read_bound_deployment(
    state_reader: Callable[[], ActiveReachyPttDeployment],
    invocation: ReachyPttInvocation,
) -> ActiveReachyPttDeployment:
    deployment = state_reader()
    _require_bound_deployment(deployment, invocation)
    return deployment


def _require_bound_deployment(
    deployment: ActiveReachyPttDeployment,
    invocation: ReachyPttInvocation,
) -> None:
    _require_active_deployment(deployment)
    _require_deployment_executable_member(deployment)
    if (
        deployment.state_generation != invocation.state_generation
        or deployment.input_mode is not invocation.input_mode
        or not hmac.compare_digest(deployment.active_bundle_sha256, invocation.active_bundle_sha256)
        or deployment.executable_path != invocation.executable_path
        or not hmac.compare_digest(deployment.executable_sha256, invocation.executable_sha256)
    ):
        raise ReachyProductionPttError
    _seconds_until_expiry(deployment.expires_at)


def _require_deployment_executable_member(deployment: ActiveReachyPttDeployment) -> None:
    prefix = f"{deployment.remote_root}/{GENERATIONS_DIRNAME}/{deployment.active_bundle_sha256}/"
    if not deployment.executable_path.startswith(prefix):
        raise ReachyProductionPttError
    try:
        _validate_relative_artifact_path(deployment.executable_path.removeprefix(prefix))
    except ValueError:
        raise ReachyProductionPttError from None


async def _run_session_until_expiry(
    session: _PttSessionPort,
    expires_at: datetime,
) -> PttSessionOutcome:
    try:
        return await asyncio.wait_for(session.run(), timeout=_seconds_until_expiry(expires_at))
    except TimeoutError:
        raise ReachyProductionPttError from None


def _seconds_until_expiry(expires_at: datetime) -> float:
    remaining = (_coerce_aware_utc(expires_at) - _utc_now()).total_seconds()
    if remaining <= 0.0:
        raise ReachyProductionPttError
    return remaining


def _parse_private_generation(value: str) -> int:
    if type(value) is not str or not value or (value != "0" and value.startswith("0")):
        raise ReachyProductionPttError
    generation = int(value)
    if str(generation) != value or not 1 <= generation <= JCS_MAX_SAFE_INTEGER:
        raise ReachyProductionPttError
    return generation


def _parse_private_uuid(value: str) -> UUID:
    if type(value) is not str:
        raise ReachyProductionPttError
    parsed = UUID(value)
    if str(parsed) != value:
        raise ReachyProductionPttError
    return parsed


def _parse_bundle_manifest(
    raw: bytes,
) -> _ReachyPttBundleManifest | _ReachyPttBundleManifestWithPlayback:
    for model in (_ReachyPttBundleManifestWithPlayback, _ReachyPttBundleManifest):
        try:
            return parse_contract_json(
                model,
                raw,
                max_bytes=MAX_REMOTE_STATE_BYTES,
                require_canonical=True,
            )
        except ContractParseError:
            continue
    raise ReachyProductionPttError


def _require_sha256(value: object) -> str:
    if (
        type(value) is not str
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ReachyProductionPttError
    return value


def _require_sdk_adapter(adapter: object) -> _SdkAdapterPort:
    if not _has_async_methods(adapter, ("qualify_for_ptt", "cleanup_once")):
        raise ReachyProductionPttError
    if not hasattr(adapter, "media"):
        raise ReachyProductionPttError
    return cast(_SdkAdapterPort, adapter)


def _require_wake_playback_sdk_adapter(adapter: object) -> _WakePlaybackSdkAdapterPort:
    if not _has_async_methods(adapter, ("qualify_for_wake_unsupervised", "cleanup_once")):
        raise ReachyProductionPttError
    if not hasattr(adapter, "media"):
        raise ReachyProductionPttError
    return cast(_WakePlaybackSdkAdapterPort, adapter)


def _require_production_binding(binding: object) -> _ProductionPttBinding:
    if not hasattr(binding, "sdk_adapter"):
        raise ReachyProductionPttError
    if not _has_async_methods(
        getattr(binding, "capture_input", None),
        ("wait_for_start", "wait_for_submit"),
    ):
        raise ReachyProductionPttError
    if not _has_async_methods(getattr(binding, "stop_input", None), ("wait_for_stop",)):
        raise ReachyProductionPttError
    return cast(_ProductionPttBinding, binding)


def _require_transport(transport: object) -> EdgeTransportPort:
    if not _has_async_methods(transport, ("receive", "send", "close")):
        raise ReachyProductionPttError
    return cast(EdgeTransportPort, transport)


def _require_session(session: object) -> _PttSessionPort:
    if not _has_async_methods(session, ("run",)):
        raise ReachyProductionPttError
    return cast(_PttSessionPort, session)


def _invoke_ready_callback(callback: Callable[[], None] | None) -> None:
    if callback is None:
        return
    if not callable(callback):
        raise ReachyProductionPttError
    callback()


async def _qualify_wake_playback_sdk_async(sdk: _WakePlaybackSdkAdapterPort) -> None:
    try:
        await sdk.qualify_for_wake_unsupervised()
    except ReachyProductionPttError:
        raise
    except asyncio.CancelledError:
        raise
    except BaseException:
        raise ReachyProductionPttError from None


def _qualify_wake_playback_sdk_blocking(sdk: _WakePlaybackSdkAdapterPort) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        raise ReachyProductionPttError
    try:
        asyncio.run(_qualify_wake_playback_sdk_async(sdk))
    except ReachyProductionPttError:
        raise
    except asyncio.CancelledError:
        raise
    except BaseException:
        raise ReachyProductionPttError from None


def _cleanup_build_failure_resources(
    *,
    sdk: _CleanupSdkPort | None,
    transport: EdgeTransportPort | None,
) -> None:
    if transport is not None:
        _close_transport_blocking_once(transport)
    if sdk is not None:
        _cleanup_adapter_blocking_once(sdk)


def _cleanup_adapter_blocking_once(sdk: _CleanupSdkPort) -> _CleanupOutcome:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        return _CleanupOutcome(ok=False)
    try:
        return asyncio.run(_cleanup_adapter_once(sdk))
    except asyncio.CancelledError as error:
        return _CleanupOutcome(ok=False, cancellation=error)
    except BaseException:
        return _CleanupOutcome(ok=False)


def _close_transport_blocking_once(transport: EdgeTransportPort) -> _CleanupOutcome:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        return _CleanupOutcome(ok=False)
    try:
        return asyncio.run(_close_transport_once(transport))
    except asyncio.CancelledError as error:
        return _CleanupOutcome(ok=False, cancellation=error)
    except BaseException:
        return _CleanupOutcome(ok=False)


async def _cleanup_adapter_once(sdk: _CleanupSdkPort) -> _CleanupOutcome:
    try:
        task = asyncio.create_task(sdk.cleanup_once(), name="reachy-ptt-sdk-cleanup")
    except BaseException:
        return _CleanupOutcome(ok=False)
    task.add_done_callback(_consume_cleanup_task_result)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _cleanup_timeout_seconds()
    cancellation: asyncio.CancelledError | None = None
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            task.cancel()
            return _CleanupOutcome(ok=False, cancellation=cancellation)
        try:
            receipt = await asyncio.wait_for(asyncio.shield(task), timeout=remaining)
        except TimeoutError:
            task.cancel()
            return _CleanupOutcome(ok=False, cancellation=cancellation)
        except asyncio.CancelledError as error:
            if task.done():
                return _CleanupOutcome(ok=False, cancellation=cancellation)
            if cancellation is None:
                cancellation = error
            continue
        except BaseException:
            return _CleanupOutcome(ok=False, cancellation=cancellation)
        return _CleanupOutcome(
            ok=type(receipt) is ReachyLocalCleanupReceipt and receipt.complete is True,
            cancellation=cancellation,
        )


async def _close_transport_once(transport: EdgeTransportPort) -> _CleanupOutcome:
    try:
        await transport.close()
    except asyncio.CancelledError as error:
        return _CleanupOutcome(ok=False, cancellation=error)
    except BaseException:
        return _CleanupOutcome(ok=False)
    return _CleanupOutcome(ok=True)


def _consume_cleanup_task_result(task: asyncio.Task[ReachyLocalCleanupReceipt]) -> None:
    try:
        task.result()
    except BaseException:
        return None


def _cleanup_timeout_seconds() -> float:
    value = ENTRYPOINT_CLEANUP_TIMEOUT_SECONDS
    if type(value) not in {int, float} or not 0 < float(value) <= 30.0:
        raise ReachyProductionPttError
    return float(value)


def _runtime_values_match(left: object, right: object) -> bool:
    return _has_runtime_projection(right) and all(
        getattr(left, field) == getattr(right, field) for field in _RUNTIME_FIELDS
    )


_RUNTIME_FIELDS: Final = (
    "python_executable",
    "python_version",
    "python_abi",
    "selected_wheel_tag",
    "target_tag_set_sha256",
    "sdk_version",
    "sdk_artifact_sha256",
    "daemon_version",
    "daemon_artifact_sha256",
    "runtime_inventory_sha256",
)


def _has_runtime_projection(value: object) -> bool:
    return all(hasattr(value, field) for field in _RUNTIME_FIELDS)


def _has_async_methods(value: object, names: Sequence[str]) -> bool:
    return all(inspect.iscoroutinefunction(getattr(value, name, None)) for name in names)


def _fixed_remote_root() -> Path:
    try:
        account = pwd.getpwuid(os.geteuid())
    except (KeyError, OSError):
        raise ReachyProductionPttError from None
    if type(account.pw_dir) is not str or not account.pw_dir:
        raise ReachyProductionPttError
    return _absolute_lexical_path(Path(account.pw_dir).joinpath(*REMOTE_ROOT_SUFFIX))


def _absolute_lexical_path(path: Path) -> Path:
    try:
        raw = os.fspath(path)
    except TypeError:
        raise ReachyProductionPttError from None
    if (
        type(raw) is not str
        or not raw
        or "\x00" in raw
        or raw.startswith(os.sep * 2)
        or any(component in {"", ".", ".."} for component in raw.split(os.sep)[1:])
    ):
        raise ReachyProductionPttError
    absolute = Path(os.path.abspath(raw))
    if absolute == Path("/") or absolute.as_posix() != raw:
        raise ReachyProductionPttError
    return absolute


def _require_canonical_absolute_posix_path(value: str) -> None:
    parsed = PurePosixPath(value)
    if (
        not parsed.is_absolute()
        or parsed == PurePosixPath("/")
        or str(parsed) != value
        or any(part in {".", ".."} for part in parsed.parts)
        or "//" in value
        or "\x00" in value
        or "\n" in value
        or "\r" in value
    ):
        raise ValueError("Reachy PTT path is not canonical absolute POSIX")


def _validate_relative_artifact_path(value: str) -> None:
    _relative_path_parts(value)


def _relative_path_parts(value: str) -> tuple[str, ...]:
    if (
        type(value) is not str
        or not value
        or not value.isascii()
        or len(value) > 512
        or value.startswith("/")
        or value.endswith("/")
        or "\\" in value
        or "\x00" in value
        or "//" in value
    ):
        raise ValueError("Reachy PTT path is not canonical relative POSIX")
    parts = tuple(value.split("/"))
    if len(parts) > MAX_ARTIFACT_PATH_DEPTH or any(
        part in {"", ".", ".."}
        or len(part) > 255
        or any(character not in _PORTABLE_ARTIFACT_CHARS for character in part)
        for part in parts
    ):
        raise ValueError("Reachy PTT path is not canonical relative POSIX")
    return parts


def _read_owner_remote_state(root: Path) -> bytes:
    directory_fd: int | None = None
    descriptor: int | None = None
    try:
        directory_named = os.stat(root, follow_symlinks=False)
        directory_fd = os.open(root, _DIRECTORY_FLAGS)
        directory_opened = os.fstat(directory_fd)
        _require_owner_directory(directory_opened, directory_named)
        named = os.stat(REMOTE_STATE_NAME, dir_fd=directory_fd, follow_symlinks=False)
        _require_owner_state_file(named, directory_device=directory_opened.st_dev)
        descriptor = os.open(REMOTE_STATE_NAME, _READ_FLAGS, dir_fd=directory_fd)
        opened = os.fstat(descriptor)
        _require_owner_state_file(opened, directory_device=directory_opened.st_dev)
        identity = _FileIdentity.from_stat(opened)
        if _FileIdentity.from_stat(named) != identity:
            raise ReachyProductionPttError
        raw = _read_exact_file(descriptor, opened.st_size)
        final = os.fstat(descriptor)
        named_final = os.stat(REMOTE_STATE_NAME, dir_fd=directory_fd, follow_symlinks=False)
        if (
            _FileIdentity.from_stat(final) != identity
            or _FileIdentity.from_stat(named_final) != identity
        ):
            raise ReachyProductionPttError
        return raw
    except ReachyProductionPttError:
        raise
    except OSError:
        raise ReachyProductionPttError from None
    finally:
        if descriptor is not None:
            with suppress(OSError):
                os.close(descriptor)
        if directory_fd is not None:
            with suppress(OSError):
                os.close(directory_fd)


def _read_active_executable_binding(
    root: Path,
    active_bundle_sha256: str,
    runtime_python_executable: str,
    runtime_inventory_sha256: str,
) -> tuple[str, str]:
    bundle_name = _require_sha256(active_bundle_sha256)
    _require_canonical_absolute_posix_path(runtime_python_executable)
    expected_runtime_python = runtime_python_executable
    expected_runtime_inventory_sha256 = _require_sha256(runtime_inventory_sha256)
    root_fd: int | None = None
    generations_fd: int | None = None
    generation_fd: int | None = None
    try:
        root_named = os.stat(root, follow_symlinks=False)
        root_fd = os.open(root, _DIRECTORY_FLAGS)
        root_opened = os.fstat(root_fd)
        _require_owner_directory(root_opened, root_named)
        generations_named = os.stat(
            GENERATIONS_DIRNAME,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        generations_fd = os.open(GENERATIONS_DIRNAME, _DIRECTORY_FLAGS, dir_fd=root_fd)
        generations_opened = os.fstat(generations_fd)
        _require_owner_directory(generations_opened, generations_named)
        if generations_opened.st_dev != root_opened.st_dev:
            raise ReachyProductionPttError
        generation_named = os.stat(bundle_name, dir_fd=generations_fd, follow_symlinks=False)
        generation_fd = os.open(bundle_name, _DIRECTORY_FLAGS, dir_fd=generations_fd)
        generation_opened = os.fstat(generation_fd)
        _require_owner_directory(generation_opened, generation_named)
        if generation_opened.st_dev != root_opened.st_dev:
            raise ReachyProductionPttError
        manifest_raw = _read_owner_generation_member(
            generation_fd,
            "manifest.json",
            expected_mode=0o600,
            max_bytes=MAX_REMOTE_STATE_BYTES,
            allow_empty=False,
        )
        manifest = _parse_bundle_manifest(manifest_raw)
        if manifest.runtime_python_executable != expected_runtime_python:
            raise ReachyProductionPttError
        if not hmac.compare_digest(
            manifest.runtime_inventory_sha256,
            expected_runtime_inventory_sha256,
        ):
            raise ReachyProductionPttError
        executable_record = manifest.executable_record()
        executable_raw = _read_owner_generation_member(
            generation_fd,
            manifest.entrypoint[0],
            expected_mode=0o700,
            max_bytes=MAX_ARTIFACT_BYTES,
            allow_empty=True,
        )
        executable_sha256 = hashlib.sha256(executable_raw).hexdigest()
        if len(executable_raw) != executable_record.size or not hmac.compare_digest(
            executable_sha256,
            executable_record.sha256,
        ):
            raise ReachyProductionPttError
        _require_launcher_bound_to_runtime(executable_raw, expected_runtime_python)
        executable_path = root.joinpath(
            GENERATIONS_DIRNAME,
            bundle_name,
            *_relative_path_parts(manifest.entrypoint[0]),
        )
        return executable_path.as_posix(), executable_sha256
    except ReachyProductionPttError:
        raise
    except (ContractParseError, OSError, ValueError, TypeError, RecursionError):
        raise ReachyProductionPttError from None
    finally:
        if generation_fd is not None:
            with suppress(OSError):
                os.close(generation_fd)
        if generations_fd is not None:
            with suppress(OSError):
                os.close(generations_fd)
        if root_fd is not None:
            with suppress(OSError):
                os.close(root_fd)


def _require_launcher_bound_to_runtime(raw: bytes, runtime_python_executable: str) -> None:
    if type(raw) is not bytes:
        raise ReachyProductionPttError
    try:
        shebang = f"#!{runtime_python_executable}\n".encode("ascii")
    except UnicodeEncodeError:
        raise ReachyProductionPttError from None
    if not raw.startswith(shebang):
        raise ReachyProductionPttError
    first_line = raw.split(b"\n", 1)[0]
    if b"/usr/bin/env" in first_line or b"env python" in first_line:
        raise ReachyProductionPttError


def _read_owner_generation_member(
    generation_fd: int,
    relative: str,
    *,
    expected_mode: int,
    max_bytes: int,
    allow_empty: bool,
) -> bytes:
    parts = _relative_path_parts(relative)
    parent_fd: int | None = None
    descriptor: int | None = None
    try:
        parent_fd = os.dup(generation_fd)
        directory_device = os.fstat(generation_fd).st_dev
        for part in parts[:-1]:
            directory_named = os.stat(part, dir_fd=parent_fd, follow_symlinks=False)
            next_fd = os.open(part, _DIRECTORY_FLAGS, dir_fd=parent_fd)
            try:
                directory_opened = os.fstat(next_fd)
                _require_owner_directory(directory_opened, directory_named)
                if directory_opened.st_dev != directory_device:
                    raise ReachyProductionPttError
            except BaseException:
                with suppress(OSError):
                    os.close(next_fd)
                raise
            os.close(parent_fd)
            parent_fd = next_fd
        named = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
        _require_owner_generation_file(
            named,
            directory_device=directory_device,
            expected_mode=expected_mode,
            max_bytes=max_bytes,
            allow_empty=allow_empty,
        )
        descriptor = os.open(parts[-1], _READ_FLAGS, dir_fd=parent_fd)
        opened = os.fstat(descriptor)
        _require_owner_generation_file(
            opened,
            directory_device=directory_device,
            expected_mode=expected_mode,
            max_bytes=max_bytes,
            allow_empty=allow_empty,
        )
        identity = _FileIdentity.from_stat(opened)
        if _FileIdentity.from_stat(named) != identity:
            raise ReachyProductionPttError
        raw = _read_exact_file(descriptor, opened.st_size)
        final = os.fstat(descriptor)
        named_final = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
        if (
            _FileIdentity.from_stat(final) != identity
            or _FileIdentity.from_stat(named_final) != identity
        ):
            raise ReachyProductionPttError
        return raw
    except ReachyProductionPttError:
        raise
    except (OSError, ValueError, TypeError):
        raise ReachyProductionPttError from None
    finally:
        if descriptor is not None:
            with suppress(OSError):
                os.close(descriptor)
        if parent_fd is not None:
            with suppress(OSError):
                os.close(parent_fd)


def _require_owner_directory(opened: os.stat_result, named: os.stat_result) -> None:
    if (
        not stat.S_ISDIR(opened.st_mode)
        or not stat.S_ISDIR(named.st_mode)
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        or opened.st_uid != os.geteuid()
        or named.st_uid != os.geteuid()
        or stat.S_IMODE(opened.st_mode) != 0o700
        or stat.S_IMODE(named.st_mode) != 0o700
    ):
        raise ReachyProductionPttError


def _require_owner_state_file(value: os.stat_result, *, directory_device: int) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != 0o600
        or value.st_nlink != 1
        or value.st_dev != directory_device
        or not 1 <= value.st_size <= MAX_REMOTE_STATE_BYTES
    ):
        raise ReachyProductionPttError


def _require_owner_generation_file(
    value: os.stat_result,
    *,
    directory_device: int,
    expected_mode: int,
    max_bytes: int,
    allow_empty: bool,
) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != expected_mode
        or value.st_nlink != 1
        or value.st_dev != directory_device
        or value.st_size > max_bytes
        or (value.st_size == 0 and not allow_empty)
    ):
        raise ReachyProductionPttError


def _read_exact_file(descriptor: int, size: int) -> bytes:
    remaining = size
    chunks: list[bytes] = []
    while remaining:
        try:
            chunk = os.read(descriptor, min(_READ_CHUNK_BYTES, remaining))
        except OSError:
            raise ReachyProductionPttError from None
        if not chunk:
            raise ReachyProductionPttError
        chunks.append(chunk)
        remaining -= len(chunk)
    try:
        if os.read(descriptor, 1):
            raise ReachyProductionPttError
    except OSError:
        raise ReachyProductionPttError from None
    return b"".join(chunks)


def _make_nonblocking(fd: int) -> None:
    try:
        os.set_blocking(fd, False)
    except (OSError, ValueError):
        raise ReachyProductionPttError from None


def _wake_waiter(waiter: asyncio.Future[None] | None) -> None:
    if waiter is not None and not waiter.done():
        waiter.set_result(None)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _coerce_aware_utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ReachyProductionPttError
    return value.astimezone(UTC)


def _required_os_flag(name: str) -> int:
    value = getattr(os, name, 0)
    if type(value) is not int or value == 0:
        raise ReachyProductionPttError
    return value


_READ_FLAGS: Final = os.O_RDONLY | _required_os_flag("O_CLOEXEC") | _required_os_flag("O_NOFOLLOW")
_DIRECTORY_FLAGS: Final = (
    os.O_RDONLY
    | _required_os_flag("O_CLOEXEC")
    | _required_os_flag("O_DIRECTORY")
    | _required_os_flag("O_NOFOLLOW")
)


__all__ = [
    "ActiveReachyPttDeployment",
    "ActiveReachyPttStateReader",
    "AsyncioCleanupTaskSpawner",
    "GENERIC_PTT_ERROR",
    "OwnedAudioBuffer",
    "ProductionReachyPttEntrypoint",
    "ProductionMonotonicClock",
    "ProductionStdioPttTransport",
    "ReachyInputPorts",
    "ReachyProductionPttError",
    "ReachyPttInvocation",
    "ReachyPttRuntimeBinding",
    "ReachyWakeInvocation",
    "ReachyWakePlaybackInvocation",
    "build_production_wake_playback_runtime",
    "parse_private_invocation",
    "parse_private_wake_invocation",
    "parse_private_wake_playback_invocation",
    "require_bound_wake_deployment",
    "require_bound_wake_playback_deployment",
]
