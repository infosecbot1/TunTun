from __future__ import annotations

import asyncio
import builtins
import contextlib
import hashlib
import io
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_edge.cli import ptt as ptt_module
from tuntun_edge.poc.ports import ReachyLocalMediaPort

from tests.fixtures.reachy_a05_commissioning import (
    deployment_for_status,
    valid_remote_state,
    valid_runtime,
)

TURN_ID = UUID("63000000-0000-4000-8000-000000000001")
NOW = datetime(2026, 8, 31, 8, 1, tzinfo=UTC)
ACTIVE_BUNDLE_SHA256 = "b" * 64
EXPECTED_RUNTIME_PYTHON = "/venvs/apps_venv/bin/python3"
RUNTIME_PACKAGES = (
    {"name": "python", "version": "3.12.8"},
    {"name": "reachy-mini", "version": "1.2.3"},
    {"name": "websockets", "version": "15.0.1"},
)
RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
    canonical_mapping_bytes({"runtime_packages": RUNTIME_PACKAGES})
).hexdigest()
EXECUTABLE_RAW = f"#!{EXPECTED_RUNTIME_PYTHON}\n".encode()
REPO_ROOT = Path(__file__).resolve().parents[3]
EXECUTABLE_SHA256 = hashlib.sha256(EXECUTABLE_RAW).hexdigest()
REMOTE_ROOT = "/home/owner/.local/share/tuntun/reachy-a05"
EXECUTABLE_PATH = f"{REMOTE_ROOT}/generations/{ACTIVE_BUNDLE_SHA256}/bin/python"
FUTURE_EXPIRY = datetime(2099, 1, 1, tzinfo=UTC)
NUMPY_WHEEL_PATH = "wheels/numpy-2.4.0-cp312-cp312-manylinux_2_28_aarch64.whl"
NUMPY_WHEEL_SHA256 = "d" * 64
ONNXRUNTIME_WHEEL_PATH = "wheels/onnxruntime-1.23.2-cp312-cp312-manylinux_2_28_aarch64.whl"
ONNXRUNTIME_WHEEL_SHA256 = "e" * 64


@dataclass(frozen=True, slots=True)
class _ControllerObservation:
    state: str = "owned"


class _SdkBackendDouble:
    def __init__(self, events: list[str], *, cleanup_complete: bool = True) -> None:
        self.events = events
        self.cleanup_complete = cleanup_complete
        self.connection_mode = "localhost_only"
        self.runtime = valid_runtime()

    async def observe_controller(self) -> _ControllerObservation:
        self.events.append("observe_controller")
        return _ControllerObservation()

    async def has_local_capture_input(self) -> bool:
        self.events.append("has_local_capture_input")
        return True

    async def has_independent_stop_input(self) -> bool:
        self.events.append("has_independent_stop_input")
        return True

    async def reject_new_capture(self) -> bool:
        self.events.append("reject_new_capture")
        return self.cleanup_complete

    async def disable_audio_reactive(self) -> bool:
        self.events.append("disable_audio_reactive")
        return True

    async def stop_recording(self) -> bool:
        self.events.append("stop_recording")
        return True

    async def stop_playback(self) -> bool:
        self.events.append("stop_playback")
        return True

    async def enumerate_movements(self) -> tuple[object, ...]:
        self.events.append("enumerate_movements")
        return ()

    async def stop_movement(self, movement_uuid: str) -> bool:
        self.events.append(f"stop_movement:{movement_uuid}")
        return True

    async def reinventory_movements(self) -> tuple[object, ...]:
        self.events.append("reinventory_movements")
        return ()

    async def clear_owned_buffers(self) -> bool:
        self.events.append("clear_owned_buffers")
        return True


class _MediaDouble:
    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        del output_format, max_frame_bytes

    async def read_capture(self) -> bytes | None:
        return None

    async def close_capture(self) -> bool:
        return True

    async def open_playback(self, *, input_format: object) -> None:
        del input_format

    async def write_playback(self, pcm: bytes) -> None:
        del pcm

    async def close_playback(self) -> bool:
        return True

    async def stop_recording(self) -> bool:
        return True

    async def stop_playback(self) -> bool:
        return True

    async def stop_motion(self) -> bool:
        return True

    async def disable_audio_reactive(self) -> bool:
        return True


class _InputDouble:
    async def wait_for_start(self) -> None:
        return None

    async def wait_for_submit(self) -> None:
        return None

    async def wait_for_stop(self) -> None:
        await asyncio.Event().wait()


class _TransportDouble:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def receive(self, max_bytes: int) -> bytes:
        del max_bytes
        return b""

    async def send(self, frame: bytes) -> None:
        del frame

    async def close(self) -> None:
        self.events.append("transport.close")


class _SyncTransportDouble:
    def receive(self, max_bytes: int) -> bytes:
        del max_bytes
        return b""

    def send(self, frame: bytes) -> None:
        del frame

    def close(self) -> None:
        return None


class _SessionDouble:
    def __init__(
        self,
        events: list[str],
        *,
        outcome: PttSessionOutcome | None = PttSessionOutcome.COMPLETED,
    ) -> None:
        self.events = events
        self.outcome = outcome

    async def run(self) -> PttSessionOutcome:
        self.events.append("session.run")
        if self.outcome is None:
            raise asyncio.CancelledError
        return self.outcome


class _NeverCompletingSessionDouble:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def run(self) -> PttSessionOutcome:
        self.events.append("session.run")
        await asyncio.Event().wait()
        raise AssertionError("session should be bounded by deployment expiry")


class _BlockingCleanupSdkDouble:
    def __init__(self, events: list[str], release_cleanup: asyncio.Event | None = None) -> None:
        self.events = events
        self.media = _MediaDouble()
        self.release_cleanup = release_cleanup
        self.cleanup_started = asyncio.Event()

    async def qualify_for_ptt(self, *, input_mode: PttInputMode) -> None:
        del input_mode
        self.events.append("qualify")

    async def cleanup_once(self) -> object:
        from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalCleanupReceipt

        self.events.append("cleanup-start")
        self.cleanup_started.set()
        if self.release_cleanup is None:
            await asyncio.Event().wait()
        else:
            await self.release_cleanup.wait()
        self.events.append("cleanup-finish")
        return ReachyLocalCleanupReceipt(
            new_capture_rejected=True,
            recording_stopped=True,
            playback_stopped=True,
            motion_stopped=True,
            audio_reactive_disabled=True,
            owned_buffers_cleared=True,
        )


def _write_remote_state(
    root: Path,
    *,
    status: object,
    input_mode: PttInputMode = PttInputMode.CORE_TERMINAL_TOGGLE,
    state_generation: int = 3,
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    issued_at: datetime = datetime(2026, 8, 31, 8, 0, tzinfo=UTC),
    expires_at: datetime | None = None,
) -> None:
    root.mkdir(parents=True)
    os.chmod(root, 0o700)
    remote_home = root.parents[3]
    deployment = deployment_for_status(
        generation=state_generation,
        status=status,
        issued_at=issued_at,
        ptt_input_mode=input_mode,
    )
    deployment = deployment.model_copy(
        update={
            "remote_home": remote_home.as_posix(),
            "remote_root": root.as_posix(),
            "dispatcher_path": (f"{root.as_posix()}/bootstrap/reachy_a05_forced_dispatcher.py"),
            "runtime": valid_runtime(runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256),
            "active_bundle_sha256": active_bundle_sha256,
            **({} if expires_at is None else {"expires_at": expires_at}),
        }
    )
    state = valid_remote_state(deployment=deployment)
    path = root / "remote-state.json"
    path.write_bytes(canonical_bytes(state))
    os.chmod(path, 0o600)


def _write_active_generation(
    root: Path,
    *,
    bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    executable_raw: bytes = EXECUTABLE_RAW,
    runtime_python_executable: str = EXPECTED_RUNTIME_PYTHON,
    include_runtime_inventory: bool = True,
    runtime_inventory_sha256: str = RUNTIME_INVENTORY_SHA256,
    runtime_packages: tuple[dict[str, str], ...] = RUNTIME_PACKAGES,
) -> str:
    executable_sha256 = hashlib.sha256(executable_raw).hexdigest()
    manifest = {
        "schema_version": "tuntun.reachy-a05-bundle-manifest.v1",
        "runtime_python_executable": runtime_python_executable,
        "entrypoint": ["bin/python", "-m", "tuntun_edge.cli.ptt"],
        "wake_entrypoint": ["bin/python", "-m", "tuntun_edge.cli.wake"],
        "artifacts": [
            {
                "path": "bin/python",
                "size": len(executable_raw),
                "sha256": executable_sha256,
                "executable": True,
            },
            {
                "path": "tuntun_edge/cli/ptt.py",
                "size": 18,
                "sha256": "a" * 64,
                "executable": False,
            },
            {
                "path": "tuntun_edge/cli/wake.py",
                "size": 18,
                "sha256": "c" * 64,
                "executable": False,
            },
            {
                "path": NUMPY_WHEEL_PATH,
                "size": 123,
                "sha256": NUMPY_WHEEL_SHA256,
                "executable": False,
            },
            {
                "path": ONNXRUNTIME_WHEEL_PATH,
                "size": 456,
                "sha256": ONNXRUNTIME_WHEEL_SHA256,
                "executable": False,
            },
        ],
        "native_runtime_packages": [
            {
                "name": "numpy",
                "version": "2.4.0",
                "wheel_path": NUMPY_WHEEL_PATH,
                "wheel_sha256": NUMPY_WHEEL_SHA256,
            },
            {
                "name": "onnxruntime",
                "version": "1.23.2",
                "wheel_path": ONNXRUNTIME_WHEEL_PATH,
                "wheel_sha256": ONNXRUNTIME_WHEEL_SHA256,
            },
        ],
    }
    if include_runtime_inventory:
        manifest["runtime_inventory_sha256"] = runtime_inventory_sha256
        manifest["runtime_packages"] = [dict(package) for package in runtime_packages]
    generation = root / "generations" / bundle_sha256
    (generation / "bin").mkdir(parents=True)
    (generation / "tuntun_edge" / "cli").mkdir(parents=True)
    os.chmod(root / "generations", 0o700)
    os.chmod(generation, 0o700)
    os.chmod(generation / "bin", 0o700)
    os.chmod(generation / "tuntun_edge", 0o700)
    os.chmod(generation / "tuntun_edge" / "cli", 0o700)
    executable = generation / "bin" / "python"
    executable.write_bytes(executable_raw)
    os.chmod(executable, 0o700)
    module = generation / "tuntun_edge" / "cli" / "ptt.py"
    module.write_bytes(b"def main(): pass\n")
    os.chmod(module, 0o600)
    wake_module = generation / "tuntun_edge" / "cli" / "wake.py"
    wake_module.write_bytes(b"def main(): pass\n")
    os.chmod(wake_module, 0o600)
    manifest_path = generation / "manifest.json"
    manifest_path.write_bytes(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    os.chmod(manifest_path, 0o600)
    return (generation / "bin" / "python").as_posix()


def _bound_private_args(
    *,
    turn_id: UUID = TURN_ID,
    input_mode: PttInputMode = PttInputMode.CORE_TERMINAL_TOGGLE,
    state_generation: int = 3,
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    executable_path: str = EXECUTABLE_PATH,
    executable_sha256: str = EXECUTABLE_SHA256,
) -> list[str]:
    return [
        "--turn-id",
        str(turn_id),
        "--input-mode",
        input_mode.value,
        "--state-generation",
        str(state_generation),
        "--active-bundle-sha256",
        active_bundle_sha256,
        "--executable-path",
        executable_path,
        "--executable-sha256",
        executable_sha256,
    ]


def _active_deployment(
    *,
    state_generation: int = 3,
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    input_mode: PttInputMode = PttInputMode.CORE_TERMINAL_TOGGLE,
    expires_at: datetime = FUTURE_EXPIRY,
    remote_root: str = REMOTE_ROOT,
    executable_path: str | None = None,
    executable_sha256: str = EXECUTABLE_SHA256,
) -> Any:
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttDeployment

    return ActiveReachyPttDeployment(
        state_generation=state_generation,
        active_bundle_sha256=active_bundle_sha256,
        input_mode=input_mode,
        runtime=valid_runtime(),
        expires_at=expires_at,
        remote_root=remote_root,
        executable_path=(
            f"{remote_root}/generations/{active_bundle_sha256}/bin/python"
            if executable_path is None
            else executable_path
        ),
        executable_sha256=executable_sha256,
    )


def _bound_invocation(
    *,
    turn_id: UUID = TURN_ID,
    input_mode: PttInputMode = PttInputMode.CORE_TERMINAL_TOGGLE,
    state_generation: int = 3,
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    executable_path: str = EXECUTABLE_PATH,
    executable_sha256: str = EXECUTABLE_SHA256,
) -> Any:
    from tuntun_edge.bootstrap.ptt import parse_private_invocation

    return parse_private_invocation(
        _bound_private_args(
            turn_id=turn_id,
            input_mode=input_mode,
            state_generation=state_generation,
            active_bundle_sha256=active_bundle_sha256,
            executable_path=executable_path,
            executable_sha256=executable_sha256,
        )
    )


def test_state_reader_accepts_only_active_owner_canonical_remote_state(tmp_path: Path) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttStateReader

    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    _write_remote_state(root, status=ReachyA05StateStatus.ACTIVE)
    executable_path = _write_active_generation(root)

    deployment = ActiveReachyPttStateReader(root=root, now=lambda: NOW).read()

    assert deployment.state_generation == 3
    assert deployment.active_bundle_sha256 == ACTIVE_BUNDLE_SHA256
    assert deployment.input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert deployment.runtime == valid_runtime(runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256)
    assert deployment.executable_path == executable_path
    assert deployment.executable_sha256 == EXECUTABLE_SHA256


def test_state_reader_rejects_generation_runtime_inventory_mismatch(tmp_path: Path) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttStateReader, ReachyProductionPttError

    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    _write_remote_state(root, status=ReachyA05StateStatus.ACTIVE)
    _write_active_generation(root, runtime_inventory_sha256="0" * 64)

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        ActiveReachyPttStateReader(root=root, now=lambda: NOW).read()


@pytest.mark.parametrize(
    ("field_path", "value"),
    (
        (("deployment", "ssh_principal"), "Owner"),
        (("deployment", "runtime", "sdk_version"), "xn--private"),
        (("deployment", "runtime", "python_executable"), "/venvs/apps venv/bin/python3"),
    ),
)
def test_state_reader_rejects_state_outside_owner_schema(
    tmp_path: Path,
    field_path: tuple[str, ...],
    value: str,
) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttStateReader, ReachyProductionPttError

    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    _write_remote_state(root, status=ReachyA05StateStatus.ACTIVE)
    state_path = root / "remote-state.json"
    payload = json.loads(state_path.read_text(encoding="utf-8"))
    cursor = payload
    for field in field_path[:-1]:
        cursor = cursor[field]
    cursor[field_path[-1]] = value
    state_path.write_bytes(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        ActiveReachyPttStateReader(root=root, now=lambda: NOW).read()


def test_state_reader_rejects_generation_launcher_bound_to_wrong_runtime(
    tmp_path: Path,
) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttStateReader, ReachyProductionPttError

    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    _write_remote_state(root, status=ReachyA05StateStatus.ACTIVE)
    _write_active_generation(
        root,
        executable_raw=b"#!/usr/bin/python3\n",
        runtime_python_executable="/usr/bin/python3",
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        ActiveReachyPttStateReader(root=root, now=lambda: NOW).read()


@pytest.mark.asyncio
async def test_entrypoint_requires_hardware_opt_in_before_state_or_capture() -> None:
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []
    entrypoint = ProductionReachyPttEntrypoint(
        environ={},
        state_reader=lambda: events.append("state"),
        sdk_factory=lambda _deployment: events.append("sdk"),
        transport_factory=lambda: events.append("transport"),
        session_factory=lambda **_kwargs: events.append("session"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation())

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_does_not_probe_default_state_root_before_hardware_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []

    def reject_root_probe() -> Path:
        events.append("root_probe")
        raise AssertionError("state root was probed before hardware opt-in")

    monkeypatch.setattr(ptt_bootstrap, "_fixed_remote_root", reject_root_probe)
    entrypoint = ProductionReachyPttEntrypoint(environ={})

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation())

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_no_injection_path_uses_production_sdk_and_input_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalCleanupReceipt
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
    )

    events: list[str] = []
    deployment = _active_deployment(input_mode=PttInputMode.REACHY_LOCAL)
    input_port = _InputDouble()

    class ProductionSdk:
        media = _MediaDouble()

        async def qualify_for_ptt(self, *, input_mode: PttInputMode) -> None:
            events.append(f"qualify:{input_mode.value}")

        async def cleanup_once(self) -> ReachyLocalCleanupReceipt:
            events.append("cleanup")
            return ReachyLocalCleanupReceipt(
                new_capture_rejected=True,
                recording_stopped=True,
                playback_stopped=True,
                motion_stopped=True,
                audio_reactive_disabled=True,
                owned_buffers_cleared=True,
            )

    class ProductionBinding:
        sdk_adapter = ProductionSdk()
        capture_input = input_port
        stop_input = input_port

    def production_binding_factory(*, expected_runtime: object) -> ProductionBinding:
        assert expected_runtime == deployment.runtime
        events.append("production_binding")
        return ProductionBinding()

    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_ptt_binding",
        production_binding_factory,
    )

    def session_factory(**kwargs: Any) -> _SessionDouble:
        events.append(
            "session_factory:"
            f"{kwargs['capture_input'] is input_port}:"
            f"{kwargs['stop_input'] is input_port}"
        )
        return _SessionDouble(events)

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=session_factory,
    )

    outcome = await entrypoint.run(_bound_invocation(input_mode=PttInputMode.REACHY_LOCAL))

    assert outcome is PttSessionOutcome.COMPLETED
    assert events == [
        "production_binding",
        "qualify:reachy_local",
        "session_factory:True:True",
        "session.run",
        "cleanup",
    ]


@pytest.mark.asyncio
async def test_entrypoint_terminal_toggle_no_injection_path_uses_production_sdk_without_local_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalCleanupReceipt
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import ProductionReachyPttEntrypoint

    events: list[str] = []
    deployment = _active_deployment(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE)

    class ProductionSdk:
        media = _MediaDouble()

        async def qualify_for_ptt(self, *, input_mode: PttInputMode) -> None:
            events.append(f"qualify:{input_mode.value}")

        async def cleanup_once(self) -> ReachyLocalCleanupReceipt:
            events.append("cleanup")
            return ReachyLocalCleanupReceipt(
                new_capture_rejected=True,
                recording_stopped=True,
                playback_stopped=True,
                motion_stopped=True,
                audio_reactive_disabled=True,
                owned_buffers_cleared=True,
            )

    def production_sdk_factory(*, expected_runtime: object) -> ProductionSdk:
        assert expected_runtime == deployment.runtime
        events.append("production_sdk")
        return ProductionSdk()

    def forbidden_reachy_local_binding(*, expected_runtime: object) -> object:
        del expected_runtime
        events.append("reachy_local_input_binding")
        raise AssertionError("terminal toggle must not construct Reachy antenna input")

    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        production_sdk_factory,
        raising=False,
    )
    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_ptt_binding",
        forbidden_reachy_local_binding,
    )

    def session_factory(**kwargs: Any) -> _SessionDouble:
        events.append(
            f"session_factory:{kwargs['capture_input'] is None}:{kwargs['stop_input'] is None}"
        )
        return _SessionDouble(events)

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=session_factory,
    )

    outcome = await entrypoint.run(_bound_invocation(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE))

    assert outcome is PttSessionOutcome.COMPLETED
    assert events == [
        "production_sdk",
        "qualify:core_terminal_toggle",
        "session_factory:True:True",
        "session.run",
        "cleanup",
    ]


@pytest.mark.asyncio
async def test_entrypoint_rejected_bound_state_does_not_build_production_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []

    def forbidden_binding(*, expected_runtime: object) -> object:
        del expected_runtime
        events.append("production_binding")
        raise AssertionError("production SDK/input binding must not be built")

    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_ptt_binding",
        forbidden_binding,
    )
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: _active_deployment(state_generation=4),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation(state_generation=3))

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_qualifies_sdk_media_transport_and_cleans_once_on_success() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
    from tuntun_edge.bootstrap.ptt import (
        ActiveReachyPttDeployment,
        ProductionReachyPttEntrypoint,
        ReachyInputPorts,
    )

    events: list[str] = []
    media = _MediaDouble()
    backend = _SdkBackendDouble(events)
    deployment = _active_deployment(input_mode=PttInputMode.REACHY_LOCAL)

    def sdk_factory(_deployment: ActiveReachyPttDeployment) -> ReachyLocalSdkAdapter:
        events.append("sdk_factory")
        return ReachyLocalSdkAdapter(backend, expected_runtime=deployment.runtime, media=media)

    def input_factory(
        _deployment: ActiveReachyPttDeployment,
    ) -> ReachyInputPorts:
        events.append("input_factory")
        input_port = _InputDouble()
        return ReachyInputPorts(capture_input=input_port, stop_input=input_port)

    def session_factory(**kwargs: Any) -> _SessionDouble:
        events.append(
            "session_factory:"
            f"{kwargs['input_mode'].value}:"
            f"{isinstance(kwargs['media'], ReachyLocalMediaPort)}:"
            f"{kwargs['capture_input'] is not None}:"
            f"{kwargs['stop_input'] is not None}"
        )
        return _SessionDouble(events)

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=sdk_factory,
        input_factory=input_factory,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=session_factory,
    )

    outcome = await entrypoint.run(_bound_invocation(input_mode=PttInputMode.REACHY_LOCAL))

    assert outcome is PttSessionOutcome.COMPLETED
    assert events == [
        "sdk_factory",
        "observe_controller",
        "has_local_capture_input",
        "has_independent_stop_input",
        "input_factory",
        "session_factory:reachy_local:True:True:True",
        "session.run",
        "reject_new_capture",
        "disable_audio_reactive",
        "stop_recording",
        "stop_playback",
        "enumerate_movements",
        "reinventory_movements",
        "clear_owned_buffers",
    ]


@pytest.mark.asyncio
async def test_entrypoint_rejects_incomplete_sdk_cleanup_receipt() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []
    deployment = _active_deployment()
    adapter = ReachyLocalSdkAdapter(
        _SdkBackendDouble(events, cleanup_complete=False),
        expected_runtime=deployment.runtime,
        media=_MediaDouble(),
    )
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: adapter,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=lambda **_kwargs: _SessionDouble(events),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation())

    receipt = await adapter.cleanup_once()
    assert receipt.complete is False
    assert events.count("reject_new_capture") == 1


@pytest.mark.asyncio
async def test_entrypoint_cleans_once_when_session_is_cancelled() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
    )

    events: list[str] = []
    media = _MediaDouble()
    backend = _SdkBackendDouble(events)
    deployment = _active_deployment()

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: ReachyLocalSdkAdapter(
            backend,
            expected_runtime=deployment.runtime,
            media=media,
        ),
        transport_factory=lambda: _TransportDouble(events),
        session_factory=lambda **_kwargs: _SessionDouble(events, outcome=None),
    )

    with pytest.raises(asyncio.CancelledError):
        await entrypoint.run(_bound_invocation())

    assert events.count("session.run") == 1
    assert events.count("reject_new_capture") == 1
    assert events.count("clear_owned_buffers") == 1


@pytest.mark.asyncio
async def test_entrypoint_preserves_caller_cancellation_after_in_flight_cleanup_finishes() -> None:
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
    )

    events: list[str] = []
    cleanup_release = asyncio.Event()
    sdk = _BlockingCleanupSdkDouble(events, release_cleanup=cleanup_release)
    deployment = _active_deployment()
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: sdk,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=lambda **_kwargs: _SessionDouble(events),
    )

    task = asyncio.create_task(entrypoint.run(_bound_invocation()))
    await asyncio.wait_for(sdk.cleanup_started.wait(), timeout=0.2)
    task.cancel()
    cleanup_release.set()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=0.5)

    assert events == ["qualify", "session.run", "cleanup-start", "cleanup-finish"]


@pytest.mark.asyncio
async def test_entrypoint_bounds_hanging_cleanup_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []
    sdk = _BlockingCleanupSdkDouble(events, release_cleanup=None)
    deployment = _active_deployment()
    monkeypatch.setattr(ptt_bootstrap, "ENTRYPOINT_CLEANUP_TIMEOUT_SECONDS", 0.01, raising=False)
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: sdk,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=lambda **_kwargs: _SessionDouble(events),
    )

    task = asyncio.create_task(entrypoint.run(_bound_invocation()))
    try:
        await asyncio.wait_for(sdk.cleanup_started.wait(), timeout=0.2)
        await asyncio.sleep(0.05)
        assert task.done()
        with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
            await task
    finally:
        task.cancel()

    assert events == ["qualify", "session.run", "cleanup-start"]


@pytest.mark.asyncio
async def test_entrypoint_closes_transport_if_session_construction_fails() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []
    media = _MediaDouble()
    backend = _SdkBackendDouble(events)
    deployment = _active_deployment()

    def session_factory(**_kwargs: Any) -> _SessionDouble:
        events.append("session_factory")
        raise RuntimeError("session-construction-failed")

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: ReachyLocalSdkAdapter(
            backend,
            expected_runtime=deployment.runtime,
            media=media,
        ),
        transport_factory=lambda: _TransportDouble(events),
        session_factory=session_factory,
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation())

    assert events.count("session_factory") == 1
    assert events.count("transport.close") == 1
    assert events.count("reject_new_capture") == 1
    assert events.count("clear_owned_buffers") == 1


@pytest.mark.asyncio
async def test_entrypoint_rejects_non_async_transport_before_session_construction() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
    )

    events: list[str] = []
    media = _MediaDouble()
    backend = _SdkBackendDouble(events)
    deployment = _active_deployment()

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: ReachyLocalSdkAdapter(
            backend,
            expected_runtime=deployment.runtime,
            media=media,
        ),
        transport_factory=_SyncTransportDouble,
        session_factory=lambda **_kwargs: events.append("session_factory"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(_bound_invocation())

    assert events.count("session_factory") == 0
    assert events.count("reject_new_capture") == 1
    assert events.count("clear_owned_buffers") == 1


def test_private_dispatcher_invocation_rejects_missing_context_with_generic_stderr() -> None:
    stderr = io.StringIO()

    code = ptt_module.main(
        argv=[],
        stderr=stderr,
        entrypoint_factory=lambda: pytest.fail("entrypoint must not be built"),
    )

    assert code == 70
    assert stderr.getvalue() == "reachy-ptt-rejected\n"


def test_private_dispatcher_launch_ack_waits_until_entrypoint_is_ready_to_run_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    os.set_blocking(read_fd, False)
    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(write_fd))
        events: list[object] = []

        from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkAdapter
        from tuntun_edge.bootstrap.ptt import ProductionReachyPttEntrypoint

        deployment = _active_deployment(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE)

        class SessionDouble:
            async def run(self) -> PttSessionOutcome:
                try:
                    ack = os.read(read_fd, len(ptt_module.PTT_LAUNCH_ACK_BYTE))
                except BlockingIOError:
                    ack = b""
                events.append(("session_ack", ack))
                return PttSessionOutcome.COMPLETED

        def entrypoint_factory() -> ProductionReachyPttEntrypoint:
            try:
                ack = os.read(read_fd, len(ptt_module.PTT_LAUNCH_ACK_BYTE))
            except BlockingIOError:
                ack = b""
            events.append(("factory_ack", ack))
            return ProductionReachyPttEntrypoint(
                environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
                state_reader=lambda: deployment,
                sdk_factory=lambda _deployment: ReachyLocalSdkAdapter(
                    _SdkBackendDouble(events),
                    expected_runtime=deployment.runtime,
                    media=_MediaDouble(),
                ),
                transport_factory=lambda: _TransportDouble(events),
                session_factory=lambda **_kwargs: SessionDouble(),
            )

        code = ptt_module.main(
            argv=_bound_private_args(),
            stderr=io.StringIO(),
            entrypoint_factory=entrypoint_factory,
        )

        assert code == 0
        assert events == [
            ("factory_ack", b""),
            "observe_controller",
            ("session_ack", ptt_module.PTT_LAUNCH_ACK_BYTE),
            "reject_new_capture",
            "disable_audio_reactive",
            "stop_recording",
            "stop_playback",
            "enumerate_movements",
            "reinventory_movements",
            "clear_owned_buffers",
        ]
        with pytest.raises(OSError):
            os.fstat(write_fd)
        write_fd = -1
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_is_not_emitted_when_entrypoint_construction_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    stderr = io.StringIO()
    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(write_fd))

        code = ptt_module.main(
            argv=_bound_private_args(),
            stderr=stderr,
            entrypoint_factory=lambda: (_ for _ in ()).throw(RuntimeError("constructor failed")),
        )

        with contextlib.suppress(OSError):
            os.close(write_fd)
        write_fd = -1

        assert code == 70
        assert stderr.getvalue() == "reachy-ptt-rejected\n"
        assert os.read(read_fd, 1) == b""
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_is_not_emitted_when_lazy_runtime_binding_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    stderr = io.StringIO()
    try:
        from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalSdkError
        from tuntun_edge.bootstrap import ptt as bootstrap_ptt
        from tuntun_edge.bootstrap.ptt import ProductionReachyPttEntrypoint

        deployment = _active_deployment(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE)

        def fail_runtime_binding(*, expected_runtime: object) -> object:
            del expected_runtime
            raise ReachyLocalSdkError

        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(write_fd))
        monkeypatch.setattr(
            bootstrap_ptt,
            "build_production_reachy_local_sdk_adapter",
            fail_runtime_binding,
        )

        code = ptt_module.main(
            argv=_bound_private_args(),
            stderr=stderr,
            entrypoint_factory=lambda: ProductionReachyPttEntrypoint(
                environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
                state_reader=lambda: deployment,
                transport_factory=_SyncTransportDouble,
                session_factory=lambda **_kwargs: pytest.fail("session must not be built"),
            ),
        )

        with contextlib.suppress(OSError):
            os.close(write_fd)
        write_fd = -1

        assert code == 70
        assert stderr.getvalue() == "reachy-ptt-rejected\n"
        assert os.read(read_fd, 1) == b""
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_is_not_emitted_when_private_imports_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    real_import = builtins.__import__
    stderr = io.StringIO()

    def import_with_failed_private_bootstrap(
        name: str,
        globals: object = None,
        locals: object = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> object:
        if name == "tuntun_edge.bootstrap.ptt":
            raise RuntimeError("private bootstrap unavailable")
        return real_import(name, globals, locals, fromlist, level)

    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(write_fd))
        monkeypatch.setattr(builtins, "__import__", import_with_failed_private_bootstrap)

        code = ptt_module.main(
            argv=_bound_private_args(),
            stderr=stderr,
            entrypoint_factory=lambda: pytest.fail("entrypoint must not be built"),
        )

        with contextlib.suppress(OSError):
            os.close(write_fd)
        write_fd = -1

        assert code == 70
        assert stderr.getvalue() == "reachy-ptt-rejected\n"
        assert os.read(read_fd, 1) == b""
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_fd_writes_once_and_closes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(write_fd))

        ptt_module._acknowledge_private_dispatcher_launch()

        assert os.read(read_fd, len(ptt_module.PTT_LAUNCH_ACK_BYTE)) == (
            ptt_module.PTT_LAUNCH_ACK_BYTE
        )
        assert os.read(read_fd, 1) == b""
        with pytest.raises(OSError):
            os.fstat(write_fd)
        write_fd = -1
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_fd_rejects_non_ascii_decimal_without_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    raw_fd = "".join(chr(0xFF10 + int(digit)) for digit in str(write_fd))
    exit_code: object = None
    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, raw_fd)

        try:
            ptt_module._acknowledge_private_dispatcher_launch()
        except SystemExit as error:
            exit_code = error.code

        with contextlib.suppress(OSError):
            os.close(write_fd)
        write_fd = -1

        assert (exit_code, os.read(read_fd, 1)) == (70, b"")
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_launch_ack_env_is_one_shot_before_fd_reuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_read_fd, first_write_fd = os.pipe()
    reused_fd = first_write_fd
    victim_read_fd = -1
    victim_write_fd = -1
    duplicated_victim_write_fd = -1
    original_write = os.write
    env_values_during_write: list[str | None] = []
    second_exit_code: object = None

    def observing_write(descriptor: int, data: bytes) -> int:
        if descriptor == reused_fd:
            env_values_during_write.append(os.environ.get(ptt_module.PTT_LAUNCH_ACK_FD_ENV))
        return original_write(descriptor, data)

    monkeypatch.setattr(os, "write", observing_write)
    try:
        monkeypatch.setenv(ptt_module.PTT_LAUNCH_ACK_FD_ENV, str(first_write_fd))

        ptt_module._acknowledge_private_dispatcher_launch()

        assert os.read(first_read_fd, len(ptt_module.PTT_LAUNCH_ACK_BYTE)) == (
            ptt_module.PTT_LAUNCH_ACK_BYTE
        )
        assert os.read(first_read_fd, 1) == b""
        os.close(first_read_fd)
        first_read_fd = -1
        first_write_fd = -1
        victim_read_fd, victim_write_fd = os.pipe()
        os.dup2(victim_write_fd, reused_fd)
        duplicated_victim_write_fd = reused_fd
        if victim_write_fd != reused_fd:
            os.close(victim_write_fd)
            victim_write_fd = -1

        try:
            ptt_module._acknowledge_private_dispatcher_launch()
        except SystemExit as error:
            second_exit_code = error.code

        with contextlib.suppress(OSError):
            os.close(duplicated_victim_write_fd)
        duplicated_victim_write_fd = -1

        assert env_values_during_write == [None]
        assert second_exit_code is None
        assert os.read(victim_read_fd, 1) == b""
    finally:
        for descriptor in (
            first_read_fd,
            first_write_fd,
            victim_read_fd,
            victim_write_fd,
            duplicated_victim_write_fd,
        ):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)


def test_private_dispatcher_invocation_rejects_legacy_unbound_args() -> None:
    from tuntun_edge.bootstrap.ptt import ReachyProductionPttError, parse_private_invocation

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        parse_private_invocation(
            [
                "--turn-id",
                str(TURN_ID),
                "--input-mode",
                PttInputMode.CORE_TERMINAL_TOGGLE.value,
            ]
        )


def test_private_dispatcher_invocation_parses_exact_bound_context() -> None:
    from tuntun_edge.bootstrap.ptt import parse_private_invocation

    invocation = parse_private_invocation(_bound_private_args())

    assert invocation.turn_id == TURN_ID
    assert invocation.input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert invocation.state_generation == 3
    assert invocation.active_bundle_sha256 == ACTIVE_BUNDLE_SHA256
    assert invocation.executable_path == EXECUTABLE_PATH
    assert invocation.executable_sha256 == EXECUTABLE_SHA256


@pytest.mark.asyncio
async def test_entrypoint_rejects_state_generation_substitution_before_sdk() -> None:
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
        parse_private_invocation,
    )

    events: list[str] = []
    deployment = _active_deployment(state_generation=4)
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: events.append("sdk_factory"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(parse_private_invocation(_bound_private_args(state_generation=3)))

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_revalidates_bound_state_before_physical_activation() -> None:
    from tuntun_edge.bootstrap.ptt import (
        ActiveReachyPttDeployment,
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
        parse_private_invocation,
    )

    events: list[str] = []
    deployments = [
        _active_deployment(),
        _active_deployment(
            state_generation=4,
            active_bundle_sha256="c" * 64,
        ),
    ]

    def state_reader() -> ActiveReachyPttDeployment:
        events.append("state_reader")
        return deployments.pop(0)

    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=state_reader,
        sdk_factory=lambda _deployment: events.append("sdk_factory"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(parse_private_invocation(_bound_private_args()))

    assert events == ["state_reader", "state_reader"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "private_args",
    (
        _bound_private_args(active_bundle_sha256="c" * 64),
        _bound_private_args(
            executable_path=(
                f"{REMOTE_ROOT}/generations/{ACTIVE_BUNDLE_SHA256}/bin/alternate-python"
            ),
        ),
    ),
)
async def test_entrypoint_rejects_bound_identity_substitution_before_sdk(
    private_args: list[str],
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
        parse_private_invocation,
    )

    events: list[str] = []
    deployment = _active_deployment()
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=lambda: deployment,
        sdk_factory=lambda _deployment: events.append("sdk_factory"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(parse_private_invocation(private_args))

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_rejects_executable_digest_substitution_before_sdk(
    tmp_path: Path,
) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap.ptt import (
        ActiveReachyPttStateReader,
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
        parse_private_invocation,
    )

    events: list[str] = []
    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    _write_remote_state(root, status=ReachyA05StateStatus.ACTIVE)
    executable_path = _write_active_generation(root)
    reader = ActiveReachyPttStateReader(root=root, now=lambda: NOW)
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=reader.read,
        sdk_factory=lambda _deployment: events.append("sdk_factory"),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await entrypoint.run(
            parse_private_invocation(
                _bound_private_args(
                    executable_path=executable_path,
                    executable_sha256="f" * 64,
                )
            )
        )

    assert events == []


@pytest.mark.asyncio
async def test_entrypoint_hard_expires_running_session_and_cleans(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ActiveReachyPttStateReader,
        ProductionReachyPttEntrypoint,
        ReachyProductionPttError,
        parse_private_invocation,
    )

    events: list[str] = []
    root = tmp_path / "home" / ".local" / "share" / "tuntun" / "reachy-a05"
    issued_at = NOW
    expires_at = issued_at + timedelta(seconds=0.05)
    _write_remote_state(
        root,
        status=ReachyA05StateStatus.ACTIVE,
        issued_at=issued_at,
        expires_at=expires_at,
    )
    executable_path = _write_active_generation(root)
    monkeypatch.setattr(ptt_bootstrap, "_utc_now", lambda: issued_at)
    sdk = _BlockingCleanupSdkDouble(events, release_cleanup=asyncio.Event())
    sdk.release_cleanup.set()
    reader = ActiveReachyPttStateReader(root=root)
    entrypoint = ProductionReachyPttEntrypoint(
        environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
        state_reader=reader.read,
        sdk_factory=lambda _deployment: sdk,
        transport_factory=lambda: _TransportDouble(events),
        session_factory=lambda **_kwargs: _NeverCompletingSessionDouble(events),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        await asyncio.wait_for(
            entrypoint.run(
                parse_private_invocation(
                    _bound_private_args(
                        executable_path=executable_path,
                    )
                )
            ),
            timeout=0.5,
        )

    assert events == ["qualify", "session.run", "cleanup-start", "cleanup-finish"]


def test_private_dispatcher_invocation_does_not_expand_public_typer_surface() -> None:
    from tuntun_edge.cli.main import app
    from typer.main import get_command

    command = get_command(app)

    assert command.commands["ptt"].params == []  # type: ignore[attr-defined]


def test_stdio_transport_rejects_closed_fds_immediately() -> None:
    from tuntun_edge.bootstrap.ptt import ProductionStdioPttTransport, ReachyProductionPttError

    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    try:
        with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
            ProductionStdioPttTransport(stdin_fd=read_fd, stdout_fd=write_fd)
    finally:
        os.close(write_fd)


def test_production_ptt_modules_do_not_import_simulator_or_fake_voice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir("/")
    checked = (
        REPO_ROOT / "apps/edge/src/tuntun_edge/bootstrap/ptt.py",
        REPO_ROOT / "apps/edge/src/tuntun_edge/cli/ptt.py",
    )

    for path in checked:
        assert "simulator" not in path.read_text(encoding="utf-8")
        assert "fake" not in path.read_text(encoding="utf-8")
