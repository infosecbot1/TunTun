from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import pwd
import signal
import stat
import subprocess
import sys
import threading
import time
import zipfile
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from struct import Struct
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.ssh_forced as ssh_forced_module
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import (  # type: ignore[import-untyped]
    ReachyA05DeploymentBinding,
    ReachyA05RemoteStateV1,
    ReachyA05RuntimeBinding,
    ReachyA05StateStatus,
)

import scripts.reachy_a05_forced_dispatcher as dispatcher
from scripts.build_reachy_a05_bundle import LAUNCHER_BYTES, build_reachy_a05_bundle
from scripts.build_workspace_pure_wheel import build_workspace_pure_wheel

PREFIX = Struct(">I")
REPO_ROOT = Path(__file__).resolve().parents[3]
COMMISSIONING_ID = UUID("60000000-0000-4000-8000-000000000001")
OPERATION_ID = UUID("61000000-0000-4000-8000-000000000001")
TURN_ID = UUID("62000000-0000-4000-8000-000000000001")
EXPECTED_RUNTIME_PYTHON = "/venvs/apps_venv/bin/python3"
RUNTIME_PACKAGES = (
    {"name": "python", "version": "3.12.8"},
    {"name": "reachy-mini", "version": "1.2.3"},
    {"name": "websockets", "version": "15.0.1"},
)
RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
    canonical_mapping_bytes({"runtime_packages": RUNTIME_PACKAGES})
).hexdigest()
EDGE_PTT_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def ptt():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)
EDGE_WAKE_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def wake():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)
EDGE_WAKE_PLAYBACK_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def wake_playback():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)


def _digest(raw: bytes | str) -> str:
    payload = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()


def _frame(value: Mapping[str, object]) -> bytes:
    body = _canonical(value)
    return PREFIX.pack(len(body)) + body


def _decode_frame(raw: bytes) -> dict[str, object]:
    assert len(raw) >= PREFIX.size
    declared_length = PREFIX.unpack(raw[: PREFIX.size])[0]
    body = raw[PREFIX.size :]
    assert declared_length == len(body)
    assert 1 <= declared_length <= 4096
    decoded = json.loads(body)
    assert isinstance(decoded, dict)
    assert _canonical(decoded) == body
    return decoded


def _read_fd_to_eof(descriptor: int) -> bytes:
    chunks: list[bytes] = []
    while True:
        chunk = os.read(descriptor, 4096)
        if not chunk:
            break
        chunks.append(chunk)
    return b"".join(chunks)


def _assert_parent_descriptors_closed(descriptors: list[int]) -> None:
    for descriptor in descriptors:
        with pytest.raises(OSError):
            os.fstat(descriptor)


def _assert_child_already_reaped(child_pid: int) -> None:
    assert child_pid > 0
    with pytest.raises(ChildProcessError):
        os.waitpid(child_pid, os.WNOHANG)


def _runtime() -> ReachyA05RuntimeBinding:
    return ReachyA05RuntimeBinding.model_validate(
        {
            "python_executable": "/venvs/apps_venv/bin/python3",
            "python_version": "3.12.8",
            "python_abi": "cp312",
            "selected_wheel_tag": "py3-none-any",
            "target_tag_set_sha256": "1" * 64,
            "sdk_version": "1.2.3",
            "sdk_artifact_sha256": "2" * 64,
            "daemon_version": "4.5.6",
            "daemon_artifact_sha256": "3" * 64,
            "runtime_inventory_sha256": RUNTIME_INVENTORY_SHA256,
        }
    )


def _deployment(
    root: Path,
    *,
    state_generation: int = 1,
    status: ReachyA05StateStatus = ReachyA05StateStatus.COMMISSIONED,
    staged_bundle_sha256: str | None = None,
    active_bundle_sha256: str | None = None,
) -> ReachyA05DeploymentBinding:
    issued_at = datetime.now(UTC).replace(microsecond=0)
    remote_home = root.parents[3]
    return ReachyA05DeploymentBinding.model_validate(
        {
            "commissioning_id": COMMISSIONING_ID,
            "state_generation": state_generation,
            "status": status,
            "issued_at": issued_at,
            "expires_at": issued_at + timedelta(hours=24),
            "boot_identity_sha256": "5" * 64,
            "capability_report_sha256": "6" * 64,
            "ptt_input_mode": PttInputMode.REACHY_LOCAL,
            "runtime": _runtime(),
            "ssh_principal": "owner",
            "remote_home": str(remote_home),
            "remote_root": str(root),
            "dispatcher_path": str(root / "bootstrap" / "reachy_a05_forced_dispatcher.py"),
            "dispatcher_protocol_version": "tuntun.reachy-a05-dispatcher.v1",
            "dispatcher_sha256": dispatcher.current_dispatcher_sha256(),
            "authorized_key_line_sha256": "8" * 64,
            "staged_bundle_sha256": staged_bundle_sha256,
            "active_bundle_sha256": active_bundle_sha256,
        }
    )


def _remote_state(
    root: Path,
    *,
    state_generation: int = 1,
    status: ReachyA05StateStatus = ReachyA05StateStatus.COMMISSIONED,
    staged_bundle_sha256: str | None = None,
    active_bundle_sha256: str | None = None,
) -> ReachyA05RemoteStateV1:
    return ReachyA05RemoteStateV1(
        schema_version="tuntun.reachy-a05-remote-state.v1",
        deployment=_deployment(
            root,
            state_generation=state_generation,
            status=status,
            staged_bundle_sha256=staged_bundle_sha256,
            active_bundle_sha256=active_bundle_sha256,
        ),
    )


def _owner_write(path: Path, raw: bytes, *, mode: int = 0o600) -> None:
    path.write_bytes(raw)
    path.chmod(mode)


def _prepared_handoff_for_launch_test(tmp_path: Path) -> dispatcher._PreparedExecutableHandoff:
    runtime_interpreter_path = tmp_path / "runtime-python"
    runtime_site_path = tmp_path / "runtime-site-packages"
    import_snapshot_path = tmp_path / "sealed-imports.zip"
    _owner_write(runtime_interpreter_path, b"runtime-python", mode=0o700)
    runtime_site_path.mkdir(mode=0o755)
    runtime_site_path.chmod(0o755)
    _owner_write(import_snapshot_path, b"sealed-imports")
    runtime_fd = os.open(runtime_interpreter_path, os.O_RDONLY)
    runtime_site_fd = os.open(runtime_site_path, os.O_RDONLY)
    import_snapshot_fd = os.open(import_snapshot_path, os.O_RDONLY)
    runtime_identity = dispatcher._FileIdentity.from_stat(os.fstat(runtime_fd))
    runtime_raw = os.read(runtime_fd, 4096)
    assert os.lseek(runtime_fd, 0, os.SEEK_SET) == 0
    return dispatcher._PreparedExecutableHandoff(
        runtime_interpreter=dispatcher._RuntimeInterpreterBinding(
            path=EXPECTED_RUNTIME_PYTHON,
            fd=runtime_fd,
            identity=runtime_identity,
            sha256=hashlib.sha256(runtime_raw).hexdigest(),
        ),
        runtime_site_packages=dispatcher._RuntimeSitePackagesBinding(
            path=runtime_site_path,
            fd=runtime_site_fd,
            identity=dispatcher._FileIdentity.from_stat(os.fstat(runtime_site_fd)),
        ),
        import_snapshot_fd=import_snapshot_fd,
        execution_argv=(EXPECTED_RUNTIME_PYTHON, "-S", "-m", "tuntun_edge.cli.ptt"),
        execution_environment=dispatcher._closed_exec_environment(
            import_snapshot_fd=import_snapshot_fd,
            runtime_site_packages_fd=runtime_site_fd,
            hardware_authority=True,
        ),
    )


def _acknowledge_launch_from_prepared(
    prepared: dispatcher._PreparedExecutableHandoff,
) -> None:
    raw_ack_fd = prepared.execution_environment[dispatcher.PTT_LAUNCH_ACK_FD_ENV]
    assert raw_ack_fd.isdecimal()
    ack_fd = int(raw_ack_fd)
    assert os.write(ack_fd, dispatcher.PTT_LAUNCH_ACK_BYTE) == len(dispatcher.PTT_LAUNCH_ACK_BYTE)
    os.close(ack_fd)


def test_child_launch_ack_budget_matches_session_ready_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    observed_select_timeouts: list[float | None] = []

    def monotonic_boundary() -> float:
        return 100.0

    def ack_at_boundary(
        readers: list[int],
        writers: list[int],
        errors: list[int],
        timeout: float | None,
    ) -> tuple[list[int], list[int], list[int]]:
        assert readers == [read_fd]
        assert writers == []
        assert errors == []
        observed_select_timeouts.append(timeout)
        assert os.write(write_fd, dispatcher.PTT_LAUNCH_ACK_BYTE) == len(
            dispatcher.PTT_LAUNCH_ACK_BYTE
        )
        os.close(write_fd)
        return readers, [], []

    monkeypatch.setattr(dispatcher.time, "monotonic", monotonic_boundary)
    monkeypatch.setattr(dispatcher.select, "select", ack_at_boundary)

    try:
        assert dispatcher.REACHY_PTT_SESSION_READY_SECONDS == 5.0
        assert dispatcher.CHILD_LAUNCH_ACK_SECONDS == dispatcher.REACHY_PTT_SESSION_READY_SECONDS
        assert dispatcher._read_child_launch_pipe(read_fd) == dispatcher.PTT_LAUNCH_ACK_BYTE
        assert observed_select_timeouts == [dispatcher.REACHY_PTT_SESSION_READY_SECONDS]
    finally:
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                os.close(descriptor)


def test_session_ready_budget_stays_aligned_between_dispatcher_and_core() -> None:
    assert dispatcher.REACHY_PTT_SESSION_READY_SECONDS == 5.0
    assert ssh_forced_module.REACHY_PTT_SESSION_READY_SECONDS == (
        dispatcher.REACHY_PTT_SESSION_READY_SECONDS
    )
    assert dispatcher.CHILD_LAUNCH_ACK_SECONDS == dispatcher.REACHY_PTT_SESSION_READY_SECONDS
    assert ssh_forced_module.SSH_RUN_PTT_READY_HEADER_TIMEOUT_SECONDS == (
        ssh_forced_module.REACHY_PTT_SESSION_READY_SECONDS
        + ssh_forced_module.SSH_IO_TIMEOUT_SECONDS
    )


def _fresh_root(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    root = home / ".local" / "share" / "tuntun" / "reachy-a05"
    root.mkdir(parents=True)
    root.chmod(0o700)
    _owner_write(root / "remote-state.json", canonical_bytes(_remote_state(root)))
    _owner_write(root / ".remote-state.lock", b"")
    return root


def _request(
    verb: str,
    *,
    expected_generation: int,
    payload: Mapping[str, object] | None = None,
    commissioning_id: UUID = COMMISSIONING_ID,
    operation_id: UUID = OPERATION_ID,
) -> dict[str, object]:
    return {
        "version": 1,
        "operation_id": str(operation_id),
        "verb": verb,
        "commissioning_id": str(commissioning_id),
        "expected_state_generation": expected_generation,
        "payload": {} if payload is None else dict(payload),
    }


def _artifact(
    path: str,
    raw: bytes,
    *,
    executable: bool = False,
) -> tuple[dict[str, object], bytes]:
    return (
        {
            "path": path,
            "size": len(raw),
            "sha256": _digest(raw),
            "executable": executable,
        },
        raw,
    )


def _launcher_bytes(runtime_python_executable: str = EXPECTED_RUNTIME_PYTHON) -> bytes:
    return (
        f"#!{runtime_python_executable}\n"
        "from __future__ import annotations\n"
        "\n"
        "import runpy\n"
        "import sys\n"
        "\n"
        "\n"
        "def main() -> None:\n"
        '    if len(sys.argv) < 3 or sys.argv[1] != "-m":\n'
        "        raise SystemExit(64)\n"
        "    module = sys.argv[2]\n"
        "    sys.argv = [module, *sys.argv[3:]]\n"
        '    runpy.run_module(module, run_name="__main__", alter_sys=True)\n'
        "\n"
        "\n"
        'if __name__ == "__main__":\n'
        "    main()\n"
    ).encode()


def _builder_wheel_bytes(
    distribution: str,
    *,
    include_wake_module: bool = True,
    wake_module_raw: bytes = EDGE_WAKE_MODULE,
    include_wake_playback_module: bool = True,
    wake_playback_module_raw: bytes = EDGE_WAKE_PLAYBACK_MODULE,
    root_is_purelib: bool = True,
    tag: str = "py3-none-any",
    dist_info: str | None = None,
    wheel_metadata: bytes | None = None,
    extra_members: Mapping[str, bytes] | None = None,
) -> bytes:
    output = io.BytesIO()
    dist_info = f"{distribution}-0.1.0.dev0.dist-info" if dist_info is None else dist_info
    if wheel_metadata is None:
        wheel_metadata = (
            "Wheel-Version: 1.0\n"
            "Generator: tuntun-test\n"
            f"Root-Is-Purelib: {str(root_is_purelib).lower()}\n"
            f"Tag: {tag}\n"
        ).encode()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{dist_info}/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
        if distribution == "tuntun_edge":
            archive.writestr("tuntun_edge/cli/__init__.py", b"")
            archive.writestr("tuntun_edge/cli/ptt.py", EDGE_PTT_MODULE)
            if include_wake_module:
                archive.writestr("tuntun_edge/cli/wake.py", wake_module_raw)
            if include_wake_playback_module:
                archive.writestr(
                    "tuntun_edge/cli/wake_playback.py",
                    wake_playback_module_raw,
                )
        for name, body in (extra_members or {}).items():
            archive.writestr(name, body)
    return output.getvalue()


def _builder_prefixed_project_wheel_bytes(
    distribution: str,
    *,
    package_prefix: str | None,
    dist_info_prefix: str | None,
) -> bytes:
    output = io.BytesIO()
    dist_info = f"{distribution}-0.1.0.dev0.dist-info"
    wheel_metadata = (
        b"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    )

    def prefixed(prefix: str | None, name: str) -> str:
        return name if prefix is None else f"{prefix.rstrip('/')}/{name}"

    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(prefixed(dist_info_prefix, f"{dist_info}/WHEEL"), wheel_metadata)
        archive.writestr(prefixed(package_prefix, f"{distribution}/__init__.py"), b"")
        if distribution == "tuntun_edge":
            archive.writestr(prefixed(package_prefix, "tuntun_edge/cli/__init__.py"), b"")
            archive.writestr(prefixed(package_prefix, "tuntun_edge/cli/ptt.py"), EDGE_PTT_MODULE)
            archive.writestr(prefixed(package_prefix, "tuntun_edge/cli/wake.py"), EDGE_WAKE_MODULE)
            archive.writestr(
                prefixed(package_prefix, "tuntun_edge/cli/wake_playback.py"),
                EDGE_WAKE_PLAYBACK_MODULE,
            )
    return output.getvalue()


def _builder_native_wheel_bytes(distribution: str, tag: str, native_member: str) -> bytes:
    output = io.BytesIO()
    wheel_metadata = (
        f"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: false\nTag: {tag}\n"
    ).encode()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
        archive.writestr(native_member, b"native")
    return output.getvalue()


def _write_builder_wheels(tmp_path: Path) -> tuple[Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    contracts.write_bytes(_builder_wheel_bytes("tuntun_contracts"))
    edge.write_bytes(_builder_wheel_bytes("tuntun_edge"))
    return contracts, edge


def _bundle_payload(
    *,
    entrypoint: tuple[str, ...] = ("bin/python", "-m", "tuntun_edge.cli.ptt"),
    wake_entrypoint: tuple[str, ...] = ("bin/python", "-m", "tuntun_edge.cli.wake"),
    wake_playback_entrypoint: tuple[str, ...] | None = (
        "bin/python",
        "-m",
        "tuntun_edge.cli.wake_playback",
    ),
    runtime_python_executable: str = EXPECTED_RUNTIME_PYTHON,
    include_runtime_inventory: bool = True,
    include_wake_module: bool = True,
    wake_module_raw: bytes = EDGE_WAKE_MODULE,
    include_wake_playback_module: bool = True,
    wake_playback_module_raw: bytes = EDGE_WAKE_PLAYBACK_MODULE,
    runtime_inventory_sha256: str = RUNTIME_INVENTORY_SHA256,
    runtime_packages: tuple[dict[str, str], ...] = RUNTIME_PACKAGES,
    edge_wheel_raw: bytes | None = None,
    extra_artifacts: list[tuple[dict[str, object], bytes]] | None = None,
) -> tuple[dict[str, object], str, bytes]:
    launcher = _launcher_bytes(runtime_python_executable)
    contracts_wheel = _builder_wheel_bytes("tuntun_contracts")
    edge_wheel = (
        _builder_wheel_bytes(
            "tuntun_edge",
            include_wake_module=include_wake_module,
            wake_module_raw=wake_module_raw,
            include_wake_playback_module=include_wake_playback_module,
            wake_playback_module_raw=wake_playback_module_raw,
        )
        if edge_wheel_raw is None
        else edge_wheel_raw
    )
    runtime_artifacts = [
        _artifact("bin/python", launcher, executable=True),
        _artifact(
            "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
            contracts_wheel,
        ),
        _artifact(
            "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
            edge_wheel,
        ),
    ]
    if extra_artifacts is not None:
        runtime_artifacts.extend(extra_artifacts)
    runtime_records = [record for record, _raw in runtime_artifacts]
    manifest = {
        "schema_version": "tuntun.reachy-a05-bundle-manifest.v1",
        "runtime_python_executable": runtime_python_executable,
        "entrypoint": list(entrypoint),
        "wake_entrypoint": list(wake_entrypoint),
        "artifacts": runtime_records,
    }
    if wake_playback_entrypoint is not None:
        manifest["wake_playback_entrypoint"] = list(wake_playback_entrypoint)
    if include_runtime_inventory:
        manifest["runtime_inventory_sha256"] = runtime_inventory_sha256
        manifest["runtime_packages"] = [dict(package) for package in runtime_packages]
    manifest_raw = _canonical(manifest)
    manifest_artifact = _artifact("manifest.json", manifest_raw)
    artifacts = [manifest_artifact, *runtime_artifacts]
    records = [record for record, _raw in artifacts]
    bundle_descriptor = {
        "schema_version": "tuntun.reachy-a05-bundle.v1",
        "manifest_sha256": _digest(manifest_raw),
        "artifacts": records,
    }
    bundle_sha256 = _digest(_canonical(bundle_descriptor))
    return (
        {"bundle_sha256": bundle_sha256, "artifacts": records},
        bundle_sha256,
        b"".join(raw for _record, raw in artifacts),
    )


def _materialize_bundle_payload(
    root: Path,
    stage_payload: Mapping[str, object],
    artifact_bytes: bytes,
) -> None:
    bundle_sha256 = stage_payload["bundle_sha256"]
    artifacts = stage_payload["artifacts"]
    assert isinstance(bundle_sha256, str)
    assert isinstance(artifacts, list)
    generation = root / "generations" / bundle_sha256
    generation.mkdir(parents=True, mode=0o700)
    artifact_offset = 0
    for record in artifacts:
        assert isinstance(record, dict)
        path = record["path"]
        size = record["size"]
        executable = record["executable"]
        assert isinstance(path, str)
        assert isinstance(size, int)
        assert isinstance(executable, bool)
        raw = artifact_bytes[artifact_offset : artifact_offset + size]
        artifact_offset += size
        target = generation / path
        target.parent.mkdir(parents=True, exist_ok=True)
        _owner_write(target, raw, mode=0o700 if executable else 0o600)
    assert artifact_offset == len(artifact_bytes)


def _send(
    root: Path,
    request: Mapping[str, object],
    *,
    artifact_bytes: bytes = b"",
    environ: Mapping[str, str] | None = None,
    exec_handoff: dispatcher.ExecHandoff | None = None,
) -> dict[str, object]:
    raw = dispatcher.dispatch_frame(
        _frame(request) + artifact_bytes,
        remote_root=root,
        environ={} if environ is None else environ,
        exec_handoff=exec_handoff,
    )
    return _decode_frame(raw)


def _read_state(root: Path) -> dict[str, Any]:
    raw = (root / "remote-state.json").read_bytes()
    decoded = json.loads(raw)
    assert isinstance(decoded, dict)
    assert canonical_bytes(ReachyA05RemoteStateV1.model_validate_json(raw)) == raw
    return decoded


def _patch_valid_runtime_interpreter_handoff(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> list[int]:
    runtime_interpreter_path = tmp_path / "runtime-python"
    runtime_site_path = tmp_path / "runtime-site-packages"
    _owner_write(runtime_interpreter_path, b"runtime-python", mode=0o700)
    runtime_site_path.mkdir(mode=0o755, exist_ok=True)
    runtime_site_path.chmod(0o755)
    runtime_interpreter_fds: list[int] = []

    def fake_open_runtime_interpreter(path: str) -> dispatcher._RuntimeInterpreterBinding:
        assert path == EXPECTED_RUNTIME_PYTHON
        runtime_fd = os.open(runtime_interpreter_path, os.O_RDONLY)
        runtime_interpreter_fds.append(runtime_fd)
        runtime_identity = dispatcher._FileIdentity.from_stat(os.fstat(runtime_fd))
        runtime_raw = os.read(runtime_fd, 4096)
        assert os.lseek(runtime_fd, 0, os.SEEK_SET) == 0
        return dispatcher._RuntimeInterpreterBinding(
            path=path,
            fd=runtime_fd,
            identity=runtime_identity,
            sha256=hashlib.sha256(runtime_raw).hexdigest(),
        )

    def fake_revalidate_runtime_interpreter(
        binding: dispatcher._RuntimeInterpreterBinding,
    ) -> None:
        assert binding.fd in runtime_interpreter_fds
        assert binding.path == EXPECTED_RUNTIME_PYTHON

    def fake_open_runtime_site(path: Path) -> dispatcher._RuntimeSitePackagesBinding:
        assert path == Path("/venvs/apps_venv/lib/python3.12/site-packages")
        runtime_site_fd = os.open(runtime_site_path, os.O_RDONLY)
        return dispatcher._RuntimeSitePackagesBinding(
            path=runtime_site_path,
            fd=runtime_site_fd,
            identity=dispatcher._FileIdentity.from_stat(os.fstat(runtime_site_fd)),
        )

    def fake_revalidate_runtime_site(
        binding: dispatcher._RuntimeSitePackagesBinding,
    ) -> None:
        assert binding.path == runtime_site_path
        assert binding.identity == dispatcher._FileIdentity.from_stat(os.fstat(binding.fd))

    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_interpreter_path",
        fake_open_runtime_interpreter,
    )
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_interpreter_path",
        fake_revalidate_runtime_interpreter,
    )
    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_site_packages_path",
        fake_open_runtime_site,
    )
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_site_packages_path",
        fake_revalidate_runtime_site,
    )
    return runtime_interpreter_fds


def test_builder_stage_payload_is_directly_dispatchable_by_real_dispatcher(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    contracts, edge = _write_builder_wheels(tmp_path)
    bundle = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable=EXPECTED_RUNTIME_PYTHON,
        source_commit="a" * 40,
        capability_report_sha256="6" * 64,
        commissioning_state_sha256="7" * 64,
        runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256,
        runtime_packages=RUNTIME_PACKAGES,
        dispatcher_sha256=dispatcher.current_dispatcher_sha256(),
    )

    staged = _send(
        root,
        _request("stage", expected_generation=1, payload=bundle.stage_payload),
        artifact_bytes=bundle.artifact_bytes,
    )
    assert staged["state_generation"] == 2
    assert staged["status"] == "staged"
    assert staged["payload"] == {
        "active_bundle_sha256": None,
        "staged_bundle_sha256": bundle.bundle_sha256,
    }

    activated = _send(
        root,
        _request(
            "activate",
            expected_generation=2,
            payload={"bundle_sha256": bundle.bundle_sha256},
        ),
    )
    assert activated["state_generation"] == 3
    assert activated["status"] == "active"
    assert activated["payload"] == {
        "active_bundle_sha256": bundle.bundle_sha256,
        "staged_bundle_sha256": None,
    }

    handoffs: list[tuple[str, ...]] = []
    ready = _send(
        root,
        _request(
            "run_ptt",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
        ),
        exec_handoff=lambda argv, _fd: handoffs.append(argv),
    )
    assert ready["state_generation"] == 3
    assert ready["status"] == "active"
    assert ready["payload"] == {"input_mode": "reachy_local", "ready": True}
    assert handoffs == [
        (
            str(root / "generations" / bundle.bundle_sha256 / "bin" / "python"),
            "-m",
            "tuntun_edge.cli.ptt",
            "--turn-id",
            str(TURN_ID),
            "--input-mode",
            "reachy_local",
            "--state-generation",
            "3",
            "--active-bundle-sha256",
            bundle.bundle_sha256,
            "--executable-path",
            str(root / "generations" / bundle.bundle_sha256 / "bin" / "python"),
            "--executable-sha256",
            hashlib.sha256(LAUNCHER_BYTES).hexdigest(),
        )
    ]

    resumed_stage = _send(
        root,
        _request("stage", expected_generation=1, payload=bundle.stage_payload),
        artifact_bytes=bundle.artifact_bytes,
    )
    assert resumed_stage["state_generation"] == 3
    assert resumed_stage["status"] == "active"
    assert _read_state(root)["deployment"]["active_bundle_sha256"] == bundle.bundle_sha256


def test_status_ignores_stale_generation_but_authenticates_and_returns_commitments(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)

    response = _send(root, _request("status", expected_generation=999))

    assert response == {
        "version": 1,
        "operation_id": str(OPERATION_ID),
        "ok": True,
        "state_generation": 1,
        "status": "commissioned",
        "payload": {
            "active_bundle_sha256": None,
            "authorized_key_line_sha256": "8" * 64,
            "boot_identity_sha256": "5" * 64,
            "capability_report_sha256": "6" * 64,
            "dispatcher_protocol_version": "tuntun.reachy-a05-dispatcher.v1",
            "dispatcher_sha256": dispatcher.current_dispatcher_sha256(),
            "runtime_inventory_sha256": RUNTIME_INVENTORY_SHA256,
            "staged_bundle_sha256": None,
        },
    }

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "status",
                expected_generation=1,
                commissioning_id=UUID("60000000-0000-4000-8000-000000000002"),
            ),
        )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1, payload={"extra": True}))


def test_dispatch_protocol_rejects_shell_and_noncanonical_or_ambiguous_frames(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    status = _request("status", expected_generation=1)

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher.dispatch_frame(
            _frame(status),
            remote_root=root,
            environ={"SSH_ORIGINAL_COMMAND": "id"},
        )

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher.dispatch_frame(_frame(status) + b"x", remote_root=root, environ={})

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher.dispatch_frame(PREFIX.pack(65_537), remote_root=root, environ={})

    noncanonical = (
        b'{"version":1,"operation_id":"61000000-0000-4000-8000-000000000001",'
        b'"verb":"status","commissioning_id":"60000000-0000-4000-8000-000000000001",'
        b'"expected_state_generation":1,"payload":{}}'
    )
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher.dispatch_frame(PREFIX.pack(len(noncanonical)) + noncanonical, remote_root=root)

    duplicate = (
        b'{"commissioning_id":"60000000-0000-4000-8000-000000000001",'
        b'"expected_state_generation":1,'
        b'"operation_id":"61000000-0000-4000-8000-000000000001",'
        b'"payload":{},"verb":"status","verb":"stage","version":1}'
    )
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher.dispatch_frame(PREFIX.pack(len(duplicate)) + duplicate, remote_root=root)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, {**status, "unexpected": True})

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("shell", expected_generation=1))


def test_stage_activate_and_remove_are_content_addressed_atomic_and_cas_idempotent(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()

    staged = _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )

    assert staged["ok"] is True
    assert staged["state_generation"] == 2
    assert staged["status"] == "staged"
    assert staged["payload"] == {
        "active_bundle_sha256": None,
        "staged_bundle_sha256": bundle_sha256,
    }
    generation = root / "generations" / bundle_sha256
    assert generation.is_dir()
    assert (generation / "manifest.json").read_bytes()
    assert stat.S_IMODE((generation / "bin" / "python").stat().st_mode) == 0o700
    assert not (root / ".staging").exists()
    assert _read_state(root)["deployment"]["staged_bundle_sha256"] == bundle_sha256

    restaged = _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    assert restaged["state_generation"] == 2
    assert _read_state(root)["deployment"]["state_generation"] == 2

    activated = _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    assert activated["state_generation"] == 3
    assert activated["status"] == "active"
    assert activated["payload"] == {
        "active_bundle_sha256": bundle_sha256,
        "staged_bundle_sha256": None,
    }

    removed = _send(
        root,
        _request("remove", expected_generation=3, payload={"bundle_sha256": bundle_sha256}),
    )
    assert removed["state_generation"] == 4
    assert removed["status"] == "removed"
    assert removed["payload"] == {
        "active_bundle_sha256": None,
        "staged_bundle_sha256": None,
        "verified_absent": bundle_sha256,
    }
    assert not generation.exists()

    reremoved = _send(
        root,
        _request("remove", expected_generation=3, payload={"bundle_sha256": bundle_sha256}),
    )
    assert reremoved["state_generation"] == 4
    assert _read_state(root)["deployment"]["state_generation"] == 4


def test_stage_rejects_bundle_manifest_without_runtime_inventory_binding(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    payload, bundle_sha256, artifact_bytes = _bundle_payload(include_runtime_inventory=False)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not (root / "generations" / bundle_sha256).exists()


def test_stage_rejects_bundle_manifest_runtime_inventory_mismatch(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    payload, bundle_sha256, artifact_bytes = _bundle_payload(runtime_inventory_sha256="0" * 64)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not (root / "generations" / bundle_sha256).exists()


def test_stage_rejects_non_ascii_runtime_package_version_even_when_digest_matches(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    runtime_packages = (
        {"name": "python", "version": "３.12.8"},
        {"name": "reachy-mini", "version": "1.2.3"},
        {"name": "websockets", "version": "15.0.1"},
    )
    runtime_inventory_sha256 = hashlib.sha256(
        canonical_mapping_bytes({"runtime_packages": runtime_packages})
    ).hexdigest()
    payload, bundle_sha256, artifact_bytes = _bundle_payload(
        runtime_inventory_sha256=runtime_inventory_sha256,
        runtime_packages=runtime_packages,
    )
    state = json.loads((root / "remote-state.json").read_bytes())
    state["deployment"]["runtime"]["runtime_inventory_sha256"] = runtime_inventory_sha256
    _owner_write(root / "remote-state.json", _canonical(state))

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not (root / "generations" / bundle_sha256).exists()


def test_activate_rejects_staged_bundle_bound_to_different_runtime_inventory(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _materialize_bundle_payload(root, stage_payload, artifact_bytes)
    state = json.loads(
        canonical_bytes(
            _remote_state(
                root,
                state_generation=2,
                status=ReachyA05StateStatus.STAGED,
                staged_bundle_sha256=bundle_sha256,
            )
        )
    )
    state["deployment"]["runtime"]["runtime_inventory_sha256"] = "0" * 64
    _owner_write(root / "remote-state.json", _canonical(state))

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
        )

    assert _read_state(root)["deployment"]["status"] == "staged"


def test_run_ptt_rejects_active_bundle_bound_to_different_runtime_inventory(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _materialize_bundle_payload(root, stage_payload, artifact_bytes)
    state = json.loads(
        canonical_bytes(
            _remote_state(
                root,
                state_generation=3,
                status=ReachyA05StateStatus.ACTIVE,
                active_bundle_sha256=bundle_sha256,
            )
        )
    )
    state["deployment"]["runtime"]["runtime_inventory_sha256"] = "0" * 64
    _owner_write(root / "remote-state.json", _canonical(state))
    handoffs: list[tuple[str, ...]] = []

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=lambda argv, _fd: handoffs.append(argv),
        )

    assert handoffs == []


def test_stage_rejects_hostile_paths_symlink_staging_package_index_and_huge_sizes(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    hostile_payload, _hostile_bundle, hostile_bytes = _bundle_payload(
        extra_artifacts=[_artifact("../escape", b"not yours")]
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=hostile_payload),
            artifact_bytes=hostile_bytes,
        )
    assert not (tmp_path / "escape").exists()

    symlink_target = tmp_path / "outside-staging"
    symlink_target.mkdir()
    (root / ".staging").symlink_to(symlink_target, target_is_directory=True)
    safe_payload, _safe_bundle, safe_bytes = _bundle_payload()
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=safe_payload),
            artifact_bytes=safe_bytes,
        )
    assert not any(symlink_target.iterdir())
    os.unlink(root / ".staging")

    pip_payload, _pip_bundle, pip_bytes = _bundle_payload(entrypoint=("bin/python", "-m", "pip"))
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=pip_payload),
            artifact_bytes=pip_bytes,
        )

    huge_artifact = {
        "path": "huge.bin",
        "size": 2**63,
        "sha256": _digest(b""),
        "executable": False,
    }
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "stage",
                expected_generation=1,
                payload={"bundle_sha256": "a" * 64, "artifacts": [huge_artifact]},
            ),
        )
    assert not (root / "generations" / ("a" * 64)).exists()


def test_state_validation_rejects_permissive_or_symlinked_owned_files(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    root.chmod(0o755)
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))

    root.chmod(0o700)
    (root / "remote-state.json").chmod(0o640)
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))

    _owner_write(root / "remote-state.json", canonical_bytes(_remote_state(root)))
    outside = tmp_path / "replacement-state.json"
    _owner_write(
        outside,
        canonical_bytes(
            _remote_state(
                root,
                state_generation=99,
                status=ReachyA05StateStatus.REMOVED,
            )
        ),
    )
    (root / "remote-state.json").unlink()
    (root / "remote-state.json").symlink_to(outside)
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))


@pytest.mark.parametrize(
    ("field_path", "invalid_value"),
    [
        (("deployment", "ssh_principal"), "Owner"),
        (("deployment", "runtime", "python_executable"), "/venvs/with space/python"),
        (("deployment", "runtime", "sdk_version"), "xn--private-label"),
        (("deployment", "runtime", "python_abi"), "cp311"),
    ],
)
def test_state_validation_exactly_mirrors_canonical_commissioning_constraints(
    tmp_path: Path,
    field_path: tuple[str, ...],
    invalid_value: str,
) -> None:
    root = _fresh_root(tmp_path)
    state = json.loads(canonical_bytes(_remote_state(root)))
    target = state
    for component in field_path[:-1]:
        target = target[component]
    target[field_path[-1]] = invalid_value
    _owner_write(root / "remote-state.json", _canonical(state))

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))


def test_state_validation_rejects_future_issued_authority(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    state = json.loads(canonical_bytes(_remote_state(root)))
    issued_at = datetime.now(UTC) + timedelta(hours=1)
    state["deployment"]["issued_at"] = issued_at.isoformat().replace("+00:00", "Z")
    state["deployment"]["expires_at"] = (
        (issued_at + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    )
    _owner_write(root / "remote-state.json", _canonical(state))

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))


@pytest.mark.parametrize("mutation", ["noncanonical-time", "revoked-remote-status"])
def test_state_validation_rejects_noncanonical_remote_authority(
    tmp_path: Path,
    mutation: str,
) -> None:
    root = _fresh_root(tmp_path)
    state = json.loads(canonical_bytes(_remote_state(root)))
    if mutation == "noncanonical-time":
        state["deployment"]["issued_at"] = state["deployment"]["issued_at"].replace(
            ".000000Z", "+00:00"
        )
    else:
        state["deployment"]["status"] = "revoked"
    _owner_write(root / "remote-state.json", _canonical(state))

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(root, _request("status", expected_generation=1))


def test_real_dispatcher_binds_nonroot_effective_account_to_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    deployment = json.loads(canonical_bytes(_remote_state(root)))["deployment"]
    home = str(root.parents[3])

    monkeypatch.setattr(os, "geteuid", lambda: 0)
    monkeypatch.setattr(
        pwd,
        "getpwuid",
        lambda _uid: SimpleNamespace(pw_name="owner", pw_dir=home),
    )
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._require_process_identity(deployment, root)

    monkeypatch.setattr(os, "geteuid", lambda: 501)
    monkeypatch.setattr(
        pwd,
        "getpwuid",
        lambda _uid: SimpleNamespace(pw_name="different", pw_dir=home),
    )
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._require_process_identity(deployment, root)

    monkeypatch.setattr(
        pwd,
        "getpwuid",
        lambda _uid: SimpleNamespace(pw_name="owner", pw_dir=home),
    )
    dispatcher._require_process_identity(deployment, root)


@pytest.mark.parametrize(
    "hostile_path",
    [
        "nested/name\nwith-break",
        "nested/naïve.py",
        "nested/\u202ename.py",
        "/absolute.py",
        "a/../../escape.py",
        "/".join(["deep"] * 17 + ["payload.py"]),
    ],
)
def test_stage_rejects_nonportable_or_deep_artifact_paths(
    tmp_path: Path,
    hostile_path: str,
) -> None:
    root = _fresh_root(tmp_path)
    payload, _bundle, artifact_bytes = _bundle_payload(
        extra_artifacts=[_artifact(hostile_path, b"hostile")]
    )

    with contextlib.suppress(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )


def test_stage_recovers_same_operation_partial_staging_residue(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    payload, bundle_sha256, artifact_bytes = _bundle_payload()
    staging = root / ".staging"
    staging.mkdir(mode=0o700)
    partial = staging / f"{OPERATION_ID}.{bundle_sha256}"
    partial.mkdir(mode=0o700)
    _owner_write(partial / "partial", b"interrupted")

    response = _send(
        root,
        _request("stage", expected_generation=1, payload=payload),
        artifact_bytes=artifact_bytes,
    )

    assert response["state_generation"] == 2
    assert response["status"] == "staged"
    assert not partial.exists()
    assert (root / "generations" / bundle_sha256).is_dir()


def test_stage_ancestor_replacement_cannot_write_outside_generation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    outside = tmp_path / "outside-stage"
    outside.mkdir(mode=0o700)
    payload, _bundle, artifact_bytes = _bundle_payload(
        extra_artifacts=[_artifact("escape-parent/payload", b"must-stay-contained")]
    )
    original = dispatcher._ensure_owner_directory_path
    swapped = False

    def replace_after_check(path: Path) -> None:
        nonlocal swapped
        original(path)
        if path.name == "escape-parent" and not swapped:
            path.rmdir()
            path.symlink_to(outside, target_is_directory=True)
            swapped = True

    monkeypatch.setattr(dispatcher, "_ensure_owner_directory_path", replace_after_check)
    with contextlib.suppress(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not (outside / "payload").exists()


def test_stage_staging_parent_replacement_cannot_create_outside_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    outside = tmp_path / "outside-staging-parent"
    outside.mkdir(mode=0o700)
    moved = root / ".staging-moved"
    payload, _bundle, artifact_bytes = _bundle_payload()
    original = dispatcher._ensure_owner_directory_path
    swapped = False

    def replace_staging_after_check(path: Path) -> None:
        nonlocal swapped
        original(path)
        if path.name == ".staging" and not swapped:
            path.rename(moved)
            path.symlink_to(outside, target_is_directory=True)
            swapped = True

    monkeypatch.setattr(dispatcher, "_ensure_owner_directory_path", replace_staging_after_check)
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not any(outside.iterdir())


def test_stage_generation_parent_replacement_cannot_promote_outside_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    outside = tmp_path / "outside-generations-parent"
    outside.mkdir(mode=0o700)
    moved = root / "generations-moved"
    generations = root / "generations"
    payload, _bundle, artifact_bytes = _bundle_payload()
    original_rename = os.rename
    swapped = False

    def replace_generations_before_rename(
        source: Any,
        destination: Any,
        *,
        src_dir_fd: int | None = None,
        dst_dir_fd: int | None = None,
    ) -> None:
        nonlocal swapped
        if Path(destination).parent == generations and not swapped:
            original_rename(generations, moved)
            generations.symlink_to(outside, target_is_directory=True)
            swapped = True
        original_rename(
            source,
            destination,
            src_dir_fd=src_dir_fd,
            dst_dir_fd=dst_dir_fd,
        )

    monkeypatch.setattr(os, "rename", replace_generations_before_rename)
    with contextlib.suppress(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=payload),
            artifact_bytes=artifact_bytes,
        )

    assert not any(outside.iterdir())


def test_remove_directory_replacement_cannot_delete_outside_tree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    victim = tmp_path / "victim"
    victim.mkdir(mode=0o700)
    _owner_write(victim / "owned", b"inside")
    moved = tmp_path / "moved-victim"
    outside = tmp_path / "outside-remove"
    outside.mkdir(mode=0o700)
    sentinel = outside / "must-survive"
    _owner_write(sentinel, b"outside")
    original = Path.iterdir
    swapped = False

    def replace_before_walk(path: Path):  # type: ignore[no-untyped-def]
        nonlocal swapped
        if path == victim and not swapped:
            path.rename(moved)
            path.symlink_to(outside, target_is_directory=True)
            swapped = True
        return original(path)

    monkeypatch.setattr(Path, "iterdir", replace_before_walk)
    with contextlib.suppress(dispatcher.DispatcherRejected, OSError):
        dispatcher._safe_remove_tree(victim)

    assert sentinel.read_bytes() == b"outside"


def test_active_bundle_rejects_unmanifested_empty_directories(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    extra = root / "generations" / bundle_sha256 / "unmanifested-empty"
    extra.mkdir(mode=0o700)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=lambda _argv, _fd: None,
        )


def test_generation_inventory_walk_is_descriptor_anchored(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    generation = tmp_path / "generation"
    nested = generation / "package"
    nested.mkdir(parents=True, mode=0o700)
    generation.chmod(0o700)
    _owner_write(generation / "manifest.json", b"manifest")
    _owner_write(nested / "module.py", b"module")

    def reject_path_walk(_path: Path):  # type: ignore[no-untyped-def]
        raise AssertionError("path-based generation walk is forbidden")

    monkeypatch.setattr(Path, "iterdir", reject_path_walk)
    monkeypatch.setattr(Path, "rglob", reject_path_walk)

    dispatcher._reject_unmanifested_generation_entries(
        generation,
        {"manifest.json", "package/module.py"},
    )


def test_manifest_artifact_count_is_bounded_before_filesystem_walk() -> None:
    records: dispatcher.JsonValue = [
        {
            "path": f"artifact-{index:02d}",
            "size": 0,
            "sha256": _digest(b""),
            "executable": False,
        }
        for index in range(dispatcher.MAX_ARTIFACTS)
    ]

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._require_artifact_records(records)


def test_main_converts_unexpected_runtime_failures_to_content_free_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_read(_stdin: object) -> object:
        raise OSError("sensitive-path-sentinel")

    monkeypatch.setattr(dispatcher, "_read_request_from_stdin", fail_read)
    stdout = io.BytesIO()
    stderr = io.StringIO()

    assert (
        dispatcher.main(argv=["dispatcher"], stdin=io.BytesIO(), stdout=stdout, stderr=stderr) == 1
    )
    assert stdout.getvalue() == b""
    assert stderr.getvalue() == "reachy-a05-dispatcher-rejected\n"


def test_main_rejects_delayed_trailing_bytes_on_one_shot_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    read_fd, write_fd = os.pipe()
    reader = os.fdopen(read_fd, "rb", buffering=0)

    def write_delayed_tail() -> None:
        with os.fdopen(write_fd, "wb", buffering=0) as writer:
            writer.write(_frame(_request("status", expected_generation=1)))
            time.sleep(0.1)
            writer.write(b"trailing-byte")

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _root: root)
    monkeypatch.setattr(
        dispatcher,
        "_require_process_identity",
        lambda _deployment, _root: None,
    )
    writer_thread = threading.Thread(target=write_delayed_tail)
    writer_thread.start()
    stdout = io.BytesIO()
    stderr = io.StringIO()
    try:
        result = dispatcher.main(
            argv=["dispatcher"],
            stdin=reader,
            stdout=stdout,
            stderr=stderr,
        )
    finally:
        writer_thread.join(timeout=2)
        reader.close()

    assert not writer_thread.is_alive()
    assert result == 1
    assert stdout.getvalue() == b""
    assert stderr.getvalue() == "reachy-a05-dispatcher-rejected\n"


def test_state_publish_rejects_and_preserves_unexpected_current_state(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    with dispatcher._LockedRoot(root) as locked:
        expected = dispatcher._read_state_locked(locked.root_fd, root)
        candidate = json.loads(_canonical(expected))
        candidate["deployment"]["state_generation"] = 2
        competitor = json.loads(_canonical(expected))
        competitor["deployment"]["state_generation"] = 3
        _owner_write(root / "remote-state.json", _canonical(competitor))

        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._publish_state(
                locked.root_fd,
                root,
                candidate,
                expected_current=expected,
            )

    assert (root / "remote-state.json").read_bytes() == _canonical(competitor)


def test_state_publish_atomically_rejects_a_change_after_precheck(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    expected = _read_state(root)
    candidate = json.loads(_canonical(expected))
    candidate["deployment"]["state_generation"] = 2
    competitor = json.loads(_canonical(expected))
    competitor["deployment"]["state_generation"] = 3
    original_read = dispatcher._read_state_locked
    read_count = 0

    def replace_after_observation(root_fd: int, observed_root: Path) -> dict[str, Any]:
        nonlocal read_count
        observed = original_read(root_fd, observed_root)
        read_count += 1
        if read_count == 1:
            _owner_write(root / "remote-state.json", _canonical(competitor))
        return observed

    monkeypatch.setattr(dispatcher, "_read_state_locked", replace_after_observation)

    with dispatcher._LockedRoot(root) as locked, pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._publish_state(
            locked.root_fd,
            root,
            candidate,
            expected_current=expected,
        )

    assert (root / "remote-state.json").read_bytes() == _canonical(competitor)


def test_remove_does_not_delete_a_generation_before_state_cas(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    expected = _read_state(root)
    competitor = json.loads(_canonical(expected))
    competitor["deployment"]["state_generation"] = 4
    original_read = dispatcher._read_state_locked
    read_count = 0

    def replace_after_publish_precheck(root_fd: int, observed_root: Path) -> dict[str, Any]:
        nonlocal read_count
        observed = original_read(root_fd, observed_root)
        read_count += 1
        if read_count == 2:
            _owner_write(root / "remote-state.json", _canonical(competitor))
        return observed

    monkeypatch.setattr(dispatcher, "_read_state_locked", replace_after_publish_precheck)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "remove",
                expected_generation=3,
                payload={"bundle_sha256": bundle_sha256},
            ),
        )

    assert (root / "generations" / bundle_sha256).is_dir()
    assert (root / "remote-state.json").read_bytes() == _canonical(competitor)


def test_verify_absent_rejects_a_generation_still_referenced_by_state(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    dispatcher._safe_remove_generation(root, bundle_sha256)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "verify_absent",
                expected_generation=3,
                payload={"bundle_sha256": bundle_sha256},
            ),
        )


def test_verify_absent_scans_staging_through_an_anchored_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    staging = root / ".staging"
    staging.mkdir(mode=0o700)
    original_scandir = os.scandir

    def require_descriptor(path: Any) -> Any:
        assert type(path) is int
        return original_scandir(path)

    monkeypatch.setattr(os, "scandir", require_descriptor)

    response = _send(
        root,
        _request(
            "verify_absent",
            expected_generation=1,
            payload={"bundle_sha256": "a" * 64},
        ),
    )
    assert response["payload"] == {
        "active_bundle_sha256": None,
        "staged_bundle_sha256": None,
        "verified_absent": "a" * 64,
    }

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "verify_absent",
                expected_generation=2,
                payload={"bundle_sha256": "a" * 64},
            ),
        )


def test_verify_absent_rejects_generation_directory_replacement(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    generations = root / "generations"
    generations.mkdir(mode=0o700)
    moved = root / "generations-moved"
    bundle_sha256 = "a" * 64
    original_entry_exists = dispatcher._entry_exists_at
    checked = False

    def replace_after_first_check(parent_fd: int, name: str) -> bool:
        nonlocal checked
        result = original_entry_exists(parent_fd, name)
        if name == bundle_sha256 and not checked:
            generations.rename(moved)
            generations.mkdir(mode=0o700)
            (generations / bundle_sha256).mkdir(mode=0o700)
            checked = True
        return result

    monkeypatch.setattr(dispatcher, "_entry_exists_at", replace_after_first_check)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "verify_absent",
                expected_generation=1,
                payload={"bundle_sha256": bundle_sha256},
            ),
        )


def test_run_ptt_returns_ready_frame_then_execs_only_validated_active_generation(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    handoffs: list[tuple[str, ...]] = []

    def record_handoff(argv: tuple[str, ...], _executable_fd: int) -> None:
        handoffs.append(argv)

    ready = _send(
        root,
        _request(
            "run_ptt",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
        ),
        exec_handoff=record_handoff,
    )

    assert ready["state_generation"] == 3
    assert ready["status"] == "active"
    assert ready["payload"] == {"input_mode": "reachy_local", "ready": True}
    assert handoffs == [
        (
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "-m",
            "tuntun_edge.cli.ptt",
            "--turn-id",
            str(TURN_ID),
            "--input-mode",
            "reachy_local",
            "--state-generation",
            "3",
            "--active-bundle-sha256",
            bundle_sha256,
            "--executable-path",
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "--executable-sha256",
            _digest(_launcher_bytes()),
        )
    ]

    (root / "generations" / bundle_sha256 / "manifest.json").write_bytes(b"tampered")
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=record_handoff,
        )


def test_run_wake_returns_ready_frame_then_execs_parameter_free_validated_wake_entrypoint(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    handoffs: list[tuple[str, ...]] = []

    ready = _send(
        root,
        _request("run_wake", expected_generation=3, payload={}),
        exec_handoff=lambda argv, _executable_fd: handoffs.append(argv),
    )

    assert ready["state_generation"] == 3
    assert ready["status"] == "active"
    assert ready["payload"] == {"input_mode": "reachy_local", "ready": True}
    assert handoffs == [
        (
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "-m",
            "tuntun_edge.cli.wake",
            "--state-generation",
            "3",
            "--active-bundle-sha256",
            bundle_sha256,
            "--executable-path",
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "--executable-sha256",
            hashlib.sha256(_launcher_bytes()).hexdigest(),
        )
    ]


def test_run_wake_playback_returns_ready_frame_then_execs_bound_duplex_entrypoint(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    handoffs: list[tuple[str, ...]] = []

    ready = _send(
        root,
        _request(
            "run_wake_playback",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID)},
        ),
        exec_handoff=lambda argv, _executable_fd: handoffs.append(argv),
    )

    assert ready["state_generation"] == 3
    assert ready["status"] == "active"
    assert ready["payload"] == {
        "input_mode": "reachy_local",
        "ready": True,
        "turn_id": str(TURN_ID),
    }
    assert handoffs == [
        (
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "-m",
            "tuntun_edge.cli.wake_playback",
            "--turn-id",
            str(TURN_ID),
            "--state-generation",
            "3",
            "--active-bundle-sha256",
            bundle_sha256,
            "--executable-path",
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "--executable-sha256",
            hashlib.sha256(_launcher_bytes()).hexdigest(),
        )
    ]


@pytest.mark.parametrize(
    "payload",
    (
        {},
        {"turn_id": str(TURN_ID), "extra": True},
        {"turn_id": "62000000-0000-4000-8000-abcdef000001".upper()},
        {"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
    ),
)
def test_run_wake_playback_rejects_invalid_payload_before_handoff(
    tmp_path: Path,
    payload: dict[str, object],
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("run_wake_playback", expected_generation=3, payload=payload),
            exec_handoff=lambda _argv, _fd: pytest.fail("handoff must not run"),
        )


def test_run_wake_playback_rejects_terminal_toggle_deployment_before_handoff(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    state = _read_state(root)
    state["deployment"]["ptt_input_mode"] = PttInputMode.CORE_TERMINAL_TOGGLE.value
    _owner_write(root / "remote-state.json", _canonical(state))
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_wake_playback",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID)},
            ),
            exec_handoff=lambda _argv, _fd: pytest.fail("handoff must not run"),
        )


def test_run_wake_playback_rejects_inactive_deployment_before_handoff(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, _bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_wake_playback",
                expected_generation=2,
                payload={"turn_id": str(TURN_ID)},
            ),
            exec_handoff=lambda _argv, _fd: pytest.fail("handoff must not run"),
        )


def test_run_wake_playback_rejects_stale_generation_before_handoff(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_wake_playback",
                expected_generation=2,
                payload={"turn_id": str(TURN_ID)},
            ),
            exec_handoff=lambda _argv, _fd: pytest.fail("handoff must not run"),
        )


def test_legacy_manifest_existing_verbs_pass_but_wake_playback_fails_closed(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(
        wake_playback_entrypoint=None,
        include_wake_playback_module=False,
    )
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    ptt_handoffs: list[tuple[str, ...]] = []
    wake_handoffs: list[tuple[str, ...]] = []
    _send(
        root,
        _request(
            "run_ptt",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
        ),
        exec_handoff=lambda argv, _fd: ptt_handoffs.append(argv),
    )
    _send(
        root,
        _request("run_wake", expected_generation=3, payload={}),
        exec_handoff=lambda argv, _fd: wake_handoffs.append(argv),
    )

    assert ptt_handoffs
    assert wake_handoffs
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_wake_playback",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID)},
            ),
            exec_handoff=lambda _argv, _fd: pytest.fail("handoff must not run"),
        )


def test_prepare_wake_handoff_seals_project_imports_and_binds_runtime_site(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    request = dispatcher._parse_request_body(
        _canonical(_request("run_wake", expected_generation=3, payload={}))
    )
    outcome = dispatcher._dispatch_request(
        request,
        remote_root=root,
        environ={},
        artifact_stream=io.BytesIO(),
        closed_artifact_stream=True,
        enforce_process_identity=False,
    )
    assert outcome.handoff is not None
    snapshot_fds: list[int] = []
    original_seal = dispatcher._seal_import_snapshot

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        paths = {path for path, _raw in entries}
        assert "tuntun_edge/cli/wake.py" in paths
        assert "numpy/__init__.py" not in paths
        assert "onnxruntime/__init__.py" not in paths
        binding = original_seal(entries, snapshot_parent)
        snapshot_fds.append(binding.fd)
        return binding

    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)

    prepared = dispatcher._prepare_exec_handoff(outcome.handoff)
    try:
        assert snapshot_fds == [prepared.import_snapshot_fd]
        assert prepared.execution_argv == (
            EXPECTED_RUNTIME_PYTHON,
            "-S",
            "-m",
            "tuntun_edge.cli.wake",
            "--state-generation",
            "3",
            "--active-bundle-sha256",
            bundle_sha256,
            "--executable-path",
            str(root / "generations" / bundle_sha256 / "bin" / "python"),
            "--executable-sha256",
            _digest(_launcher_bytes()),
        )
        assert prepared.execution_environment["PYTHONPATH"] == (
            f"/proc/self/fd/{prepared.import_snapshot_fd}:"
            f"/proc/self/fd/{prepared.runtime_site_packages.fd}"
        )
    finally:
        dispatcher._close_prepared_handoff(prepared)


def test_stage_rejects_undeclared_native_runtime_wheel(
    tmp_path: Path,
) -> None:
    tag = "cp312-cp312-manylinux_2_28_aarch64"
    native_wheel = _builder_native_wheel_bytes("numpy", tag, "numpy/_core/native.so")
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(
        extra_artifacts=[_artifact(f"wheels/numpy-2.4.0-{tag}.whl", native_wheel)]
    )
    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )
    assert not (root / "generations" / bundle_sha256).exists()


@pytest.mark.parametrize(
    "edge_wheel",
    (
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                extra_members={"tuntun_edge/.libs/libonnxruntime.so.1.23.2": b"native"},
            ),
            id="versioned-so",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                extra_members={"tuntun_edge/.libs/libaccelerate.dylib.1": b"native"},
            ),
            id="versioned-dylib",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                extra_members={
                    "tuntun_edge-0.1.0.dev0.dist-info/libonnxruntime.so.1.23.2": b"native"
                },
            ),
            id="dist-info-versioned-so",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                extra_members={"tuntun_edge/vendor/site-packages/numpy/__init__.py": b""},
            ),
            id="hidden-numpy",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                extra_members={
                    "tuntun_edge-0.1.0.dev0.dist-info/site-packages/numpy/__init__.py": b""
                },
            ),
            id="dist-info-hidden-numpy",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                root_is_purelib=False,
                tag="cp312-cp312-manylinux_2_28_aarch64",
            ),
            id="native-wheel-metadata",
        ),
        pytest.param(
            _builder_wheel_bytes("tuntun_edge", dist_info="tuntun_edge-9.9.9.dist-info"),
            id="dist-info-version-mismatch",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                wheel_metadata=(
                    b"Wheel-Version: 1.0\n"
                    b"Generator: tuntun-test\n"
                    b"Root-Is-Purelib: true\n"
                    b" false\n"
                    b"Tag: py3-none-any\n"
                ),
            ),
            id="folded-root-is-purelib",
        ),
        pytest.param(
            _builder_wheel_bytes(
                "tuntun_edge",
                wheel_metadata=(
                    b"Wheel-Version: 1.0\n"
                    b"Generator: tuntun-test\n"
                    b"Root-Is-Purelib: true\n"
                    b"Malformed-Wheel-Line\n"
                    b"Tag: py3-none-any\n"
                ),
            ),
            id="malformed-wheel-field",
        ),
        pytest.param(
            _builder_prefixed_project_wheel_bytes(
                "tuntun_edge",
                package_prefix="site-packages",
                dist_info_prefix="site-packages",
            ),
            id="raw-site-packages-package-and-dist-info",
        ),
        pytest.param(
            _builder_prefixed_project_wheel_bytes(
                "tuntun_edge",
                package_prefix="vendor/site-packages",
                dist_info_prefix="vendor/site-packages",
            ),
            id="raw-vendor-site-packages-package-and-dist-info",
        ),
        pytest.param(
            _builder_prefixed_project_wheel_bytes(
                "tuntun_edge",
                package_prefix="site-packages",
                dist_info_prefix=None,
            ),
            id="raw-site-packages-package-only",
        ),
        pytest.param(
            _builder_prefixed_project_wheel_bytes(
                "tuntun_edge",
                package_prefix=None,
                dist_info_prefix="site-packages",
            ),
            id="raw-site-packages-dist-info-only",
        ),
    ),
)
def test_stage_rejects_impure_project_wheels(
    tmp_path: Path,
    edge_wheel: bytes,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(
        edge_wheel_raw=edge_wheel,
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )
    assert not (root / "generations" / bundle_sha256).exists()


def test_stage_accepts_project_only_bundle_without_native_runtime_packages(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()

    response = _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )

    assert response["status"] == "staged"
    assert (root / "generations" / bundle_sha256).is_dir()


def test_stage_rejects_bundle_missing_declared_wake_entrypoint_module_before_activation(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(include_wake_module=False)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )
    assert _read_state(root)["deployment"]["state_generation"] == 1
    assert not (root / "generations" / bundle_sha256).exists()


def test_stage_rejects_bundle_with_wake_module_missing_callable_entrypoint_before_activation(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(wake_module_raw=b"VALUE = 1\n")

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )
    assert _read_state(root)["deployment"]["state_generation"] == 1
    assert not (root / "generations" / bundle_sha256).exists()


@pytest.mark.parametrize(
    "payload",
    (
        {"input_mode": "reachy_local"},
        {"turn_id": str(TURN_ID)},
        {"argv": ["--threshold", "0"]},
    ),
)
def test_run_wake_rejects_any_payload_injection_before_handoff(
    tmp_path: Path,
    payload: dict[str, object],
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("run_wake", expected_generation=3, payload=payload),
            exec_handoff=lambda _argv, _executable_fd: pytest.fail("wake handoff must not run"),
        )


def test_run_wake_rejects_terminal_toggle_deployment_before_handoff(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    state = _read_state(root)
    state["deployment"]["ptt_input_mode"] = "core_terminal_toggle"
    _owner_write(root / "remote-state.json", _canonical(state))
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("run_wake", expected_generation=3, payload={}),
            exec_handoff=lambda _argv, _executable_fd: pytest.fail("wake fallback must not run"),
        )


def test_ptt_and_wake_dispatch_reject_cross_bound_entrypoint_modules(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, _bundle_sha256, artifact_bytes = _bundle_payload(
        entrypoint=("bin/python", "-m", "tuntun_edge.cli.wake"),
        wake_entrypoint=("bin/python", "-m", "tuntun_edge.cli.ptt"),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )


def test_ptt_and_wake_dispatch_reject_distinct_entrypoint_executables(tmp_path: Path) -> None:
    root = _fresh_root(tmp_path)
    second_launcher = _launcher_bytes()
    stage_payload, _bundle_sha256, artifact_bytes = _bundle_payload(
        wake_entrypoint=("bin/wake-python", "-m", "tuntun_edge.cli.wake"),
        extra_artifacts=(_artifact("bin/wake-python", second_launcher, executable=True),),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=artifact_bytes,
        )


def test_main_run_ptt_handoff_validation_failure_does_not_emit_ready_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )

    def reject_runtime_interpreter(_path: str) -> dispatcher._RuntimeInterpreterBinding:
        raise dispatcher.DispatcherRejected("runtime-interpreter-open")

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
    monkeypatch.setattr(dispatcher, "_require_process_identity", lambda _deployment, _root: None)
    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_interpreter_path",
        reject_runtime_interpreter,
    )
    stdin = io.BytesIO(
        _frame(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    stdout = io.BytesIO()
    stderr = io.StringIO()

    code = dispatcher.main(
        argv=["reachy_a05_forced_dispatcher.py"],
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
    )

    assert code == 1
    assert stdout.getvalue() == b""
    assert stderr.getvalue() == "reachy-a05-dispatcher-rejected\n"


def test_main_run_ptt_execve_failure_does_not_emit_ready_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    original_seal = dispatcher._seal_import_snapshot
    snapshot_paths: list[Path] = []

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        assert "tuntun_edge/cli/ptt.py" in {path for path, _raw in entries}
        binding = original_seal(entries, snapshot_parent)
        snapshot_paths.append(binding.path)
        return binding

    def reject_execve(_path: object, _argv: object, _environ: object) -> None:
        raise OSError("simulated-execve-failure")

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
    monkeypatch.setattr(dispatcher, "_require_process_identity", lambda _deployment, _root: None)
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
    monkeypatch.setattr(os, "execve", reject_execve)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    stdin = io.BytesIO(
        _frame(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    stdout = io.BytesIO()
    stderr = io.StringIO()

    code = dispatcher.main(
        argv=["reachy_a05_forced_dispatcher.py"],
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
    )

    assert code == 1
    assert stdout.getvalue() == b""
    assert stderr.getvalue() == "reachy-a05-dispatcher-rejected\n"
    assert len(snapshot_paths) == 1
    assert not snapshot_paths[0].exists()


def test_main_run_ptt_ready_frame_precedes_child_stdout_after_launch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    child_stdout = b"child-ptt-frame-before-ready"
    original_seal = dispatcher._seal_import_snapshot
    original_fork_exec = dispatcher._fork_exec_prepared_handoff
    snapshot_paths: list[Path] = []
    prepared_parent_fds: list[int] = []

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        binding = original_seal(entries, snapshot_parent)
        snapshot_paths.append(binding.path)
        return binding

    def record_prepared_fds_then_fork_exec(
        prepared: dispatcher._PreparedExecutableHandoff,
    ) -> dispatcher._LaunchedExecutableHandoff:
        prepared_parent_fds.extend(
            [
                prepared.import_snapshot_fd,
                prepared.runtime_site_packages.fd,
                prepared.runtime_interpreter.fd,
            ]
        )
        return original_fork_exec(prepared)

    def child_emits_before_parent_ready(prepared: dispatcher._PreparedExecutableHandoff) -> None:
        _acknowledge_launch_from_prepared(prepared)
        os.write(1, child_stdout)
        os._exit(0)

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
    monkeypatch.setattr(dispatcher, "_require_process_identity", lambda _deployment, _root: None)
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
    monkeypatch.setattr(
        dispatcher, "_fork_exec_prepared_handoff", record_prepared_fds_then_fork_exec
    )
    monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_emits_before_parent_ready)
    monkeypatch.setattr(
        dispatcher,
        "_require_child_exec_observable",
        lambda _pid, _prepared: None,
        raising=False,
    )
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    stdin = io.BytesIO(
        _frame(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    stderr = io.StringIO()
    read_fd, write_fd = os.pipe()
    saved_stdout = os.dup(1)
    output_stream: io.BufferedWriter | None = None
    try:
        os.dup2(write_fd, 1)
        os.close(write_fd)
        write_fd = -1
        output_stream = os.fdopen(os.dup(1), "wb", buffering=0)
        code = dispatcher.main(
            argv=["reachy_a05_forced_dispatcher.py"],
            stdin=stdin,
            stdout=output_stream,
            stderr=stderr,
        )
        output_stream.close()
        output_stream = None
        os.dup2(saved_stdout, 1)
        os.close(saved_stdout)
        saved_stdout = -1
        raw_stdout = _read_fd_to_eof(read_fd)
    finally:
        if output_stream is not None:
            output_stream.close()
        if saved_stdout >= 0:
            os.dup2(saved_stdout, 1)
            os.close(saved_stdout)
        for descriptor in (write_fd, read_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)

    assert code == 0
    assert stderr.getvalue() == ""
    assert len(raw_stdout) >= PREFIX.size
    declared_length = PREFIX.unpack(raw_stdout[: PREFIX.size])[0]
    assert PREFIX.size + declared_length <= len(raw_stdout)
    ready = _decode_frame(raw_stdout[: PREFIX.size + declared_length])
    assert ready["payload"] == {"input_mode": "reachy_local", "ready": True}
    assert raw_stdout[PREFIX.size + declared_length :] == child_stdout
    assert len(snapshot_paths) == 1
    assert not snapshot_paths[0].exists()
    assert len(prepared_parent_fds) == 3
    _assert_parent_descriptors_closed(prepared_parent_fds)


def test_main_run_ptt_pipe_stdin_preserves_queued_child_input_after_ready(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    request_frame = _frame(
        _request(
            "run_ptt",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
        )
    )
    sentinel = b"sentinel-child-stdin-after-ready"
    original_os_read = os.read
    original_seal = dispatcher._seal_import_snapshot
    interrupted = False
    requested_stdin_read_sizes: list[int] = []

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        return original_seal(entries, snapshot_parent)

    def child_reads_queued_stdin(prepared: dispatcher._PreparedExecutableHandoff) -> None:
        _acknowledge_launch_from_prepared(prepared)
        observed = b""
        while len(observed) < len(sentinel):
            chunk = original_os_read(0, len(sentinel) - len(observed))
            if chunk == b"":
                break
            observed += chunk
        os.write(1, b"child-stdin:" + observed)
        os._exit(0)

    read_fd, write_fd = os.pipe()
    saved_stdin_fd = os.dup(0)
    text_stdin: io.TextIOWrapper | None = None
    try:
        os.write(write_fd, request_frame + sentinel)
        os.close(write_fd)
        write_fd = -1
        os.dup2(read_fd, 0)
        os.close(read_fd)
        read_fd = -1
        text_stdin = io.TextIOWrapper(
            io.BufferedReader(os.fdopen(os.dup(0), "rb", buffering=0), buffer_size=8192),
            encoding="utf-8",
        )
        stdin_buffer_fd = text_stdin.buffer.fileno()

        def short_eintr_os_read(descriptor: int, length: int) -> bytes:
            nonlocal interrupted
            if descriptor == stdin_buffer_fd:
                if not interrupted:
                    interrupted = True
                    raise InterruptedError
                requested_stdin_read_sizes.append(length)
                return original_os_read(descriptor, min(length, 3))
            return original_os_read(descriptor, length)

        monkeypatch.setattr(sys, "stdin", text_stdin)
        monkeypatch.setattr(os, "read", short_eintr_os_read)
        monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
        monkeypatch.setattr(
            dispatcher,
            "_require_process_identity",
            lambda _deployment, _root: None,
        )
        monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
        monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
        monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_reads_queued_stdin)
        monkeypatch.setattr(
            dispatcher,
            "_require_child_exec_observable",
            lambda _pid, _prepared: None,
            raising=False,
        )
        _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
        stdout = io.BytesIO()
        stderr = io.StringIO()

        code = dispatcher.main(
            argv=["reachy_a05_forced_dispatcher.py"],
            stdin=None,
            stdout=stdout,
            stderr=stderr,
        )
        raw_stdout = stdout.getvalue()
    finally:
        if text_stdin is not None:
            text_stdin.close()
        os.dup2(saved_stdin_fd, 0)
        os.close(saved_stdin_fd)
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)

    assert code == 0
    assert stderr.getvalue() == ""
    assert interrupted is True
    assert requested_stdin_read_sizes
    declared_length = PREFIX.unpack(raw_stdout[: PREFIX.size])[0]
    ready = _decode_frame(raw_stdout[: PREFIX.size + declared_length])
    assert ready["payload"] == {"input_mode": "reachy_local", "ready": True}
    assert raw_stdout[PREFIX.size + declared_length :] == b"child-stdin:" + sentinel


def test_main_run_wake_playback_pipe_stdin_preserves_queued_child_input_after_ready(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    request_frame = _frame(
        _request(
            "run_wake_playback",
            expected_generation=3,
            payload={"turn_id": str(TURN_ID)},
        )
    )
    sentinel = b"wake-playback-binary-protocol"
    original_os_read = os.read
    original_seal = dispatcher._seal_import_snapshot
    interrupted = False
    requested_stdin_read_sizes: list[int] = []

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        return original_seal(entries, snapshot_parent)

    def child_reads_queued_stdin(prepared: dispatcher._PreparedExecutableHandoff) -> None:
        _acknowledge_launch_from_prepared(prepared)
        observed = b""
        while len(observed) < len(sentinel):
            chunk = original_os_read(0, len(sentinel) - len(observed))
            if chunk == b"":
                break
            observed += chunk
        os.write(1, b"child-stdin:" + observed)
        os._exit(0)

    read_fd, write_fd = os.pipe()
    saved_stdin_fd = os.dup(0)
    text_stdin: io.TextIOWrapper | None = None
    try:
        os.write(write_fd, request_frame + sentinel)
        os.close(write_fd)
        write_fd = -1
        os.dup2(read_fd, 0)
        os.close(read_fd)
        read_fd = -1
        text_stdin = io.TextIOWrapper(
            io.BufferedReader(os.fdopen(os.dup(0), "rb", buffering=0), buffer_size=8192),
            encoding="utf-8",
        )
        stdin_buffer_fd = text_stdin.buffer.fileno()

        def short_eintr_os_read(descriptor: int, length: int) -> bytes:
            nonlocal interrupted
            if descriptor == stdin_buffer_fd:
                if not interrupted:
                    interrupted = True
                    raise InterruptedError
                requested_stdin_read_sizes.append(length)
                return original_os_read(descriptor, min(length, 3))
            return original_os_read(descriptor, length)

        monkeypatch.setattr(sys, "stdin", text_stdin)
        monkeypatch.setattr(os, "read", short_eintr_os_read)
        monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
        monkeypatch.setattr(
            dispatcher,
            "_require_process_identity",
            lambda _deployment, _root: None,
        )
        monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
        monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
        monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_reads_queued_stdin)
        monkeypatch.setattr(
            dispatcher,
            "_require_child_exec_observable",
            lambda _pid, _prepared: None,
            raising=False,
        )
        _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
        stdout = io.BytesIO()
        stderr = io.StringIO()

        code = dispatcher.main(
            argv=["reachy_a05_forced_dispatcher.py"],
            stdin=None,
            stdout=stdout,
            stderr=stderr,
        )
        raw_stdout = stdout.getvalue()
    finally:
        if text_stdin is not None:
            text_stdin.close()
        os.dup2(saved_stdin_fd, 0)
        os.close(saved_stdin_fd)
        for descriptor in (read_fd, write_fd):
            with contextlib.suppress(OSError):
                if descriptor >= 0:
                    os.close(descriptor)

    assert code == 0
    assert stderr.getvalue() == ""
    assert interrupted is True
    assert requested_stdin_read_sizes
    declared_length = PREFIX.unpack(raw_stdout[: PREFIX.size])[0]
    ready = _decode_frame(raw_stdout[: PREFIX.size + declared_length])
    assert ready["payload"] == {
        "input_mode": "reachy_local",
        "ready": True,
        "turn_id": str(TURN_ID),
    }
    assert raw_stdout[PREFIX.size + declared_length :] == b"child-stdin:" + sentinel


def test_main_run_ptt_child_pre_exec_death_does_not_emit_ready_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    original_seal = dispatcher._seal_import_snapshot

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        return original_seal(entries, snapshot_parent)

    def child_dies_before_exec(_prepared: object) -> None:
        os.kill(os.getpid(), signal.SIGKILL)
        os._exit(127)

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
    monkeypatch.setattr(dispatcher, "_require_process_identity", lambda _deployment, _root: None)
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
    monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_dies_before_exec)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    stdin = io.BytesIO(
        _frame(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    stdout = io.BytesIO()
    stderr = io.StringIO()

    code = dispatcher.main(
        argv=["reachy_a05_forced_dispatcher.py"],
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
    )

    assert code == 1
    assert stdout.getvalue() == b""
    assert stderr.getvalue() == "reachy-a05-dispatcher-rejected\n"


def test_fork_exec_prepared_handoff_rejects_launch_eof_when_waitpid_races(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared = _prepared_handoff_for_launch_test(tmp_path)
    child_pid = -1
    launched: dispatcher._LaunchedExecutableHandoff | None = None
    original_fork = os.fork
    original_waitpid = os.waitpid
    racing_waitpid_calls = 0

    def recording_fork() -> int:
        nonlocal child_pid
        pid = original_fork()
        if pid > 0:
            child_pid = pid
        return pid

    def child_dies_before_exec(_prepared: object) -> None:
        os.kill(os.getpid(), signal.SIGKILL)
        os._exit(127)

    def racing_waitpid(pid: int, options: int) -> tuple[int, int]:
        nonlocal racing_waitpid_calls
        if pid == child_pid and options == os.WNOHANG:
            racing_waitpid_calls += 1
            if racing_waitpid_calls == 1:
                return (0, 0)
        return original_waitpid(pid, options)

    monkeypatch.setattr(os, "fork", recording_fork)
    monkeypatch.setattr(os, "waitpid", racing_waitpid)
    monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_dies_before_exec)

    rejected = False
    try:
        try:
            launched = dispatcher._fork_exec_prepared_handoff(prepared)
        except dispatcher.DispatcherRejected:
            rejected = True
        if rejected:
            _assert_child_already_reaped(child_pid)
        assert rejected is True
    finally:
        if launched is not None:
            dispatcher._close_launched_stdout(launched)
            dispatcher._terminate_handoff_child(launched.child_pid)
        elif child_pid > 0:
            with contextlib.suppress(ProcessLookupError):
                os.kill(child_pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(child_pid, 0)
        dispatcher._close_prepared_handoff(prepared)


def test_main_run_ptt_wait_failure_terminates_and_reaps_launched_child(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    child_pid = -1

    def fake_prepare(
        _handoff: dispatcher._ExecutableHandoff,
    ) -> dispatcher._PreparedExecutableHandoff:
        return _prepared_handoff_for_launch_test(tmp_path)

    def fake_fork_exec_prepared(
        _prepared: dispatcher._PreparedExecutableHandoff,
    ) -> dispatcher._LaunchedExecutableHandoff:
        nonlocal child_pid
        stdout_read_fd, stdout_write_fd = os.pipe()
        pid = os.fork()
        if pid == 0:
            with contextlib.suppress(OSError):
                os.close(stdout_read_fd)
            with contextlib.suppress(OSError):
                os.close(stdout_write_fd)
            time.sleep(30)
            os._exit(0)
        child_pid = pid
        os.close(stdout_write_fd)
        return dispatcher._LaunchedExecutableHandoff(child_pid=pid, stdout_fd=stdout_read_fd)

    def fail_wait(_child_pid: int) -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(dispatcher, "_resolve_remote_root", lambda _value: root)
    monkeypatch.setattr(dispatcher, "_require_process_identity", lambda _deployment, _root: None)
    monkeypatch.setattr(dispatcher, "_prepare_exec_handoff", fake_prepare)
    monkeypatch.setattr(dispatcher, "_fork_exec_prepared_handoff", fake_fork_exec_prepared)
    monkeypatch.setattr(dispatcher, "_wait_for_handoff_child", fail_wait)
    stdin = io.BytesIO(
        _frame(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    stdout = io.BytesIO()
    stderr = io.StringIO()

    try:
        code = dispatcher.main(
            argv=["reachy_a05_forced_dispatcher.py"],
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
        )
        assert code == 1
        _assert_child_already_reaped(child_pid)
    finally:
        if child_pid > 0:
            with contextlib.suppress(ProcessLookupError):
                os.kill(child_pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(child_pid, 0)


def test_fork_exec_prepared_handoff_allows_delayed_ack_before_scaled_readiness_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared = _prepared_handoff_for_launch_test(tmp_path)
    child_pid = -1
    launched: dispatcher._LaunchedExecutableHandoff | None = None
    original_fork = os.fork
    scaled_readiness_timeout = 0.2
    delayed_ack_seconds = 0.05

    def recording_fork() -> int:
        nonlocal child_pid
        pid = original_fork()
        if pid > 0:
            child_pid = pid
        return pid

    def child_delays_until_near_readiness_boundary(
        delayed_prepared: dispatcher._PreparedExecutableHandoff,
    ) -> None:
        time.sleep(delayed_ack_seconds)
        _acknowledge_launch_from_prepared(delayed_prepared)
        time.sleep(30)
        os._exit(0)

    assert 0 < delayed_ack_seconds < scaled_readiness_timeout
    assert scaled_readiness_timeout < dispatcher.REACHY_PTT_SESSION_READY_SECONDS
    monkeypatch.setattr(dispatcher, "CHILD_LAUNCH_ACK_SECONDS", scaled_readiness_timeout)
    monkeypatch.setattr(os, "fork", recording_fork)
    monkeypatch.setattr(
        dispatcher,
        "_exec_prepared_handoff",
        child_delays_until_near_readiness_boundary,
    )

    try:
        launched = dispatcher._fork_exec_prepared_handoff(prepared)
        assert launched.child_pid == child_pid
        os.kill(child_pid, 0)
    finally:
        if launched is not None:
            dispatcher._close_launched_stdout(launched)
            dispatcher._terminate_handoff_child(launched.child_pid)
        elif child_pid > 0:
            with contextlib.suppress(ProcessLookupError):
                os.kill(child_pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(child_pid, 0)
        dispatcher._close_prepared_handoff(prepared)


def test_fork_exec_prepared_handoff_launch_timeout_closes_fds_and_reaps_child(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared = _prepared_handoff_for_launch_test(tmp_path)
    opened_parent_fds: list[int] = []
    child_pid = -1
    original_pipe_cloexec = dispatcher._pipe_cloexec
    original_fork = os.fork

    def recording_pipe_cloexec() -> tuple[int, int]:
        fds = original_pipe_cloexec()
        opened_parent_fds.extend(fds)
        return fds

    def recording_fork() -> int:
        nonlocal child_pid
        pid = original_fork()
        if pid > 0:
            child_pid = pid
        return pid

    def child_holds_launch_pipe_open(_prepared: object) -> None:
        time.sleep(30)
        os._exit(0)

    stalled_readiness_timeout = 0.01
    assert stalled_readiness_timeout < dispatcher.REACHY_PTT_SESSION_READY_SECONDS
    monkeypatch.setattr(dispatcher, "CHILD_LAUNCH_ACK_SECONDS", stalled_readiness_timeout)
    monkeypatch.setattr(dispatcher, "_pipe_cloexec", recording_pipe_cloexec)
    monkeypatch.setattr(os, "fork", recording_fork)
    monkeypatch.setattr(dispatcher, "_exec_prepared_handoff", child_holds_launch_pipe_open)

    try:
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._fork_exec_prepared_handoff(prepared)
        _assert_child_already_reaped(child_pid)
        _assert_parent_descriptors_closed(opened_parent_fds)
    finally:
        if child_pid > 0:
            with contextlib.suppress(ProcessLookupError):
                os.kill(child_pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(child_pid, 0)
        for descriptor in opened_parent_fds:
            with contextlib.suppress(OSError):
                os.close(descriptor)
        dispatcher._close_prepared_handoff(prepared)


def test_fork_exec_prepared_handoff_second_pipe_failure_closes_launch_pipe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared = _prepared_handoff_for_launch_test(tmp_path)
    opened_parent_fds: list[int] = []
    original_pipe_cloexec = dispatcher._pipe_cloexec
    pipe_calls = 0

    def first_pipe_then_reject() -> tuple[int, int]:
        nonlocal pipe_calls
        pipe_calls += 1
        if pipe_calls == 1:
            fds = original_pipe_cloexec()
            opened_parent_fds.extend(fds)
            return fds
        raise dispatcher.DispatcherRejected("exec-pipe")

    monkeypatch.setattr(dispatcher, "_pipe_cloexec", first_pipe_then_reject)

    try:
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._fork_exec_prepared_handoff(prepared)
        assert pipe_calls == 2
        _assert_parent_descriptors_closed(opened_parent_fds)
    finally:
        for descriptor in opened_parent_fds:
            with contextlib.suppress(OSError):
                os.close(descriptor)
        dispatcher._close_prepared_handoff(prepared)


def test_pipe_cloexec_fallback_first_set_inheritable_failure_closes_pipe_fds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened_parent_fds: list[int] = []
    original_pipe = os.pipe

    def recording_pipe() -> tuple[int, int]:
        fds = original_pipe()
        opened_parent_fds.extend(fds)
        return fds

    def fail_first_set_inheritable(_descriptor: int, _inheritable: bool) -> None:
        raise OSError("simulated-first-set-inheritable-failure")

    monkeypatch.setattr(os, "pipe2", None, raising=False)
    monkeypatch.setattr(os, "pipe", recording_pipe)
    monkeypatch.setattr(os, "set_inheritable", fail_first_set_inheritable)

    try:
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._pipe_cloexec()
        _assert_parent_descriptors_closed(opened_parent_fds)
    finally:
        for descriptor in opened_parent_fds:
            with contextlib.suppress(OSError):
                os.close(descriptor)


def test_pipe_cloexec_fallback_second_set_inheritable_failure_closes_pipe_fds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened_parent_fds: list[int] = []
    original_pipe = os.pipe
    original_set_inheritable = os.set_inheritable
    set_inheritable_calls = 0

    def recording_pipe() -> tuple[int, int]:
        fds = original_pipe()
        opened_parent_fds.extend(fds)
        return fds

    def fail_second_set_inheritable(descriptor: int, inheritable: bool) -> None:
        nonlocal set_inheritable_calls
        set_inheritable_calls += 1
        if set_inheritable_calls == 2:
            raise OSError("simulated-second-set-inheritable-failure")
        original_set_inheritable(descriptor, inheritable)

    monkeypatch.setattr(os, "pipe2", None, raising=False)
    monkeypatch.setattr(os, "pipe", recording_pipe)
    monkeypatch.setattr(os, "set_inheritable", fail_second_set_inheritable)

    try:
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._pipe_cloexec()
        assert set_inheritable_calls == 2
        _assert_parent_descriptors_closed(opened_parent_fds)
    finally:
        for descriptor in opened_parent_fds:
            with contextlib.suppress(OSError):
                os.close(descriptor)


def test_poc_reachy_ptt_entrypoint_cannot_stage_or_ready(
    tmp_path: Path,
) -> None:
    poc_artifacts = [
        _artifact("tuntun_edge/poc/__init__.py", b""),
        _artifact("tuntun_edge/poc/reachy_ptt.py", b"def main():\n    return None\n"),
    ]
    stage_payload, _stage_bundle_sha256, stage_artifact_bytes = _bundle_payload(
        entrypoint=("bin/python", "-m", "tuntun_edge.poc.reachy_ptt"),
        extra_artifacts=poc_artifacts,
    )
    stage_root = _fresh_root(tmp_path / "stage")

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            stage_root,
            _request("stage", expected_generation=1, payload=stage_payload),
            artifact_bytes=stage_artifact_bytes,
        )

    ready_payload, ready_bundle_sha256, ready_artifact_bytes = _bundle_payload(
        entrypoint=("bin/python", "-m", "tuntun_edge.poc.reachy_ptt"),
        extra_artifacts=poc_artifacts,
    )
    ready_root = _fresh_root(tmp_path / "ready")
    generation = ready_root / "generations" / ready_bundle_sha256
    generation.mkdir(parents=True, mode=0o700)
    artifact_offset = 0
    for record in ready_payload["artifacts"]:
        assert isinstance(record, dict)
        path = record["path"]
        size = record["size"]
        executable = record["executable"]
        assert isinstance(path, str)
        assert isinstance(size, int)
        assert isinstance(executable, bool)
        raw = ready_artifact_bytes[artifact_offset : artifact_offset + size]
        artifact_offset += size
        target = generation / path
        target.parent.mkdir(parents=True, exist_ok=True)
        _owner_write(target, raw, mode=0o700 if executable else 0o600)
    assert artifact_offset == len(ready_artifact_bytes)
    _owner_write(
        ready_root / "remote-state.json",
        canonical_bytes(
            _remote_state(
                ready_root,
                state_generation=3,
                status=ReachyA05StateStatus.ACTIVE,
                active_bundle_sha256=ready_bundle_sha256,
            )
        ),
    )
    handoffs: list[tuple[str, ...]] = []

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            ready_root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=lambda argv, _fd: handoffs.append(argv),
        )

    assert handoffs == []


def test_run_ptt_rejects_manifest_runtime_substitution_against_accepted_state(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(
        runtime_python_executable="/usr/bin/python3"
    )
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    handoffs: list[tuple[str, ...]] = []

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=lambda argv, _fd: handoffs.append(argv),
        )

    assert handoffs == []


def test_run_ptt_rejected_paths_do_not_mint_hardware_authority_from_environment(
    tmp_path: Path,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    handoffs: list[tuple[str, ...]] = []

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=2,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
            exec_handoff=lambda argv, _fd: handoffs.append(argv),
        )

    assert handoffs == []


def test_run_ptt_rejects_executable_replaced_after_bundle_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    generation = root / "generations" / bundle_sha256
    executable = generation / "bin" / "python"
    original_validate = dispatcher._validate_bundle_directory

    def replace_after_validation(
        path: Path,
        *,
        expected_bundle: str | None = None,
        expected_runtime_inventory_sha256: str | None = None,
    ) -> object:
        manifest = original_validate(
            path,
            expected_bundle=expected_bundle,
            expected_runtime_inventory_sha256=expected_runtime_inventory_sha256,
        )
        if path == generation:
            executable.unlink()
            _owner_write(executable, b"#!/bin/sh\nexec false\n", mode=0o700)
        return manifest

    monkeypatch.setattr(dispatcher, "_validate_bundle_directory", replace_after_validation)

    with pytest.raises(dispatcher.DispatcherRejected):
        _send(
            root,
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            ),
            exec_handoff=lambda _argv, _fd: None,
        )


def test_exec_handoff_rejects_path_replacement_after_descriptor_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "python"
    executable_raw = _launcher_bytes()
    tmp_path.chmod(0o700)
    _owner_write(executable, executable_raw, mode=0o700)
    generation_fd = os.open(tmp_path, os.O_RDONLY)
    executable_fd = os.open(executable, os.O_RDONLY)
    argv = (str(executable), "-m", "tuntun_edge.cli.ptt")
    handoff = dispatcher._ExecutableHandoff(
        argv=argv,
        entrypoint_module="tuntun_edge.cli.ptt",
        runtime_python_executable=EXPECTED_RUNTIME_PYTHON,
        runtime_python_version="3.12.8",
        runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256,
        hardware_authority=True,
        manifest_bytes=b"{}",
        generation_path=tmp_path,
        generation_fd=generation_fd,
        generation_identity=dispatcher._FileIdentity.from_stat(os.fstat(generation_fd)),
        executable_fd=executable_fd,
        executable_identity=dispatcher._FileIdentity.from_stat(os.fstat(executable_fd)),
        executable_sha256=_digest(executable_raw),
    )
    executable.unlink()
    _owner_write(executable, b"#!/bin/sh\nexec false\n", mode=0o700)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_handoff(handoff)


def test_exec_handoff_executes_validated_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    request = dispatcher._parse_request_body(
        _canonical(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    outcome = dispatcher._dispatch_request(
        request,
        remote_root=root,
        environ={},
        artifact_stream=io.BytesIO(),
        closed_artifact_stream=True,
        enforce_process_identity=False,
    )
    assert outcome.handoff is not None
    handoff = outcome.handoff
    argv = handoff.argv
    observed: list[object] = []
    observed_environment: dict[str, str] = {}
    observed_cwd: list[Path] = []
    snapshot_fds: list[int] = []
    snapshot_paths: list[Path] = []
    runtime_interpreter_fds: list[int] = []
    runtime_site_fds: list[int] = []

    class ExecObserved(RuntimeError):
        pass

    def observe_execve(path: object, exec_argv: object, environ: object) -> None:
        observed.extend((path, exec_argv))
        assert isinstance(environ, dict)
        assert snapshot_fds
        assert runtime_site_fds
        assert os.get_inheritable(snapshot_fds[0]) is True
        assert os.get_inheritable(runtime_site_fds[0]) is True
        observed_environment.update(environ)
        observed_cwd.append(Path.cwd())
        raise ExecObserved

    monkeypatch.setenv("PYTHONPATH", "/private/tmp/attacker-imports")
    monkeypatch.setenv("PYTHONHOME", "/private/tmp/attacker-home")
    monkeypatch.setenv("PIP_INDEX_URL", "https://attacker.invalid/simple")
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "attacker-controlled")
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    runtime_interpreter_path = tmp_path / "runtime-python"
    _owner_write(runtime_interpreter_path, b"runtime-python", mode=0o700)
    runtime_site_path = tmp_path / "runtime-site-packages"
    runtime_site_path.mkdir(mode=0o755)
    runtime_site_path.chmod(0o755)
    original_seal = dispatcher._seal_import_snapshot

    def fake_seal(
        entries: tuple[tuple[str, bytes], ...],
        snapshot_parent: Path,
    ) -> dispatcher._ImportSnapshotBinding:
        assert "tuntun_edge/cli/ptt.py" in {path for path, _raw in entries}
        binding = original_seal(entries, snapshot_parent)
        snapshot_fds.append(binding.fd)
        snapshot_paths.append(binding.path)
        return binding

    def fake_open_runtime_interpreter(path: str) -> dispatcher._RuntimeInterpreterBinding:
        assert path == EXPECTED_RUNTIME_PYTHON
        runtime_fd = os.open(runtime_interpreter_path, os.O_RDONLY)
        runtime_interpreter_fds.append(runtime_fd)
        runtime_identity = dispatcher._FileIdentity.from_stat(os.fstat(runtime_fd))
        runtime_raw = os.read(runtime_fd, 4096)
        assert os.lseek(runtime_fd, 0, os.SEEK_SET) == 0
        return dispatcher._RuntimeInterpreterBinding(
            path=path,
            fd=runtime_fd,
            identity=runtime_identity,
            sha256=hashlib.sha256(runtime_raw).hexdigest(),
        )

    def fake_revalidate_runtime_interpreter(
        binding: dispatcher._RuntimeInterpreterBinding,
    ) -> None:
        assert runtime_interpreter_fds == [binding.fd]
        assert binding.path == EXPECTED_RUNTIME_PYTHON

    def fake_open_runtime_site(path: Path) -> dispatcher._RuntimeSitePackagesBinding:
        assert path == Path("/venvs/apps_venv/lib/python3.12/site-packages")
        site_fd = os.open(runtime_site_path, os.O_RDONLY)
        runtime_site_fds.append(site_fd)
        return dispatcher._RuntimeSitePackagesBinding(
            path=path,
            fd=site_fd,
            identity=dispatcher._FileIdentity.from_stat(os.fstat(site_fd)),
        )

    def fake_revalidate_runtime_site(
        binding: dispatcher._RuntimeSitePackagesBinding,
    ) -> None:
        assert runtime_site_fds == [binding.fd]
        assert binding.path == Path("/venvs/apps_venv/lib/python3.12/site-packages")

    monkeypatch.setattr(dispatcher, "_seal_import_snapshot", fake_seal)
    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_interpreter_path",
        fake_open_runtime_interpreter,
    )
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_interpreter_path",
        fake_revalidate_runtime_interpreter,
    )
    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_site_packages_path",
        fake_open_runtime_site,
    )
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_site_packages_path",
        fake_revalidate_runtime_site,
    )
    monkeypatch.setattr(os, "execve", observe_execve)

    original_cwd = Path.cwd()
    try:
        with pytest.raises(ExecObserved):
            dispatcher._exec_handoff(handoff)
    finally:
        os.chdir(original_cwd)

    assert len(snapshot_fds) == 1
    assert len(runtime_interpreter_fds) == 1
    assert len(runtime_site_fds) == 1
    assert observed == [
        runtime_interpreter_fds[0],
        (
            EXPECTED_RUNTIME_PYTHON,
            "-S",
            "-m",
            handoff.entrypoint_module,
            *argv[3:],
        ),
    ]
    assert observed_cwd == [Path("/")]
    assert observed_environment == dispatcher._closed_exec_environment(
        import_snapshot_fd=snapshot_fds[0],
        runtime_site_packages_fd=runtime_site_fds[0],
        import_snapshot_path=snapshot_paths[0],
        hardware_authority=True,
    )
    assert observed_environment["PYTHONPATH"] == (
        f"/proc/self/fd/{snapshot_fds[0]}:/proc/self/fd/{runtime_site_fds[0]}"
    )
    assert not snapshot_paths[0].exists()
    assert observed_environment["TUNTUN_ALLOW_REACHY_HARDWARE"] == "1"
    assert "PYTHONHOME" not in observed_environment
    assert "PIP_INDEX_URL" not in observed_environment


def test_exec_handoff_rejects_runtime_interpreter_replaced_after_dispatch_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    request = dispatcher._parse_request_body(
        _canonical(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    outcome = dispatcher._dispatch_request(
        request,
        remote_root=root,
        environ={},
        artifact_stream=io.BytesIO(),
        closed_artifact_stream=True,
        enforce_process_identity=False,
    )
    assert outcome.handoff is not None
    runtime_interpreter_path = tmp_path / "runtime-python"
    _owner_write(runtime_interpreter_path, b"runtime-python", mode=0o700)

    def fake_open_runtime_interpreter(path: str) -> dispatcher._RuntimeInterpreterBinding:
        assert path == EXPECTED_RUNTIME_PYTHON
        runtime_fd = os.open(runtime_interpreter_path, os.O_RDONLY)
        runtime_identity = dispatcher._FileIdentity.from_stat(os.fstat(runtime_fd))
        runtime_raw = os.read(runtime_fd, 4096)
        assert os.lseek(runtime_fd, 0, os.SEEK_SET) == 0
        return dispatcher._RuntimeInterpreterBinding(
            path=path,
            fd=runtime_fd,
            identity=runtime_identity,
            sha256=hashlib.sha256(runtime_raw).hexdigest(),
        )

    def reject_replaced_interpreter(_binding: dispatcher._RuntimeInterpreterBinding) -> None:
        raise dispatcher.DispatcherRejected("runtime-interpreter-race")

    def forbidden_execve(_path: object, _exec_argv: object, _environ: object) -> None:
        raise AssertionError("replaced runtime interpreter must not be executed")

    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    monkeypatch.setattr(
        dispatcher,
        "_open_validated_runtime_interpreter_path",
        fake_open_runtime_interpreter,
    )
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_interpreter_path",
        reject_replaced_interpreter,
    )
    monkeypatch.setattr(os, "execve", forbidden_execve)

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_handoff(outcome.handoff)


def test_exec_handoff_rejects_runtime_inventory_mismatch_before_import_snapshot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    mismatched_runtime_packages = (
        {"name": "python", "version": "3.12.8"},
        {"name": "reachy-mini", "version": "1.2.3"},
        {"name": "websockets", "version": "15.0.2"},
    )
    mismatched_runtime_sha256 = hashlib.sha256(
        canonical_mapping_bytes({"runtime_packages": mismatched_runtime_packages})
    ).hexdigest()
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload(
        runtime_inventory_sha256=mismatched_runtime_sha256,
        runtime_packages=mismatched_runtime_packages,
    )
    _materialize_bundle_payload(root, stage_payload, artifact_bytes)
    generation = root / "generations" / bundle_sha256
    executable = generation / "bin" / "python"
    generation_fd = os.open(generation, os.O_RDONLY)
    executable_fd = os.open(executable, os.O_RDONLY)
    executable_raw = executable.read_bytes()
    handoff = dispatcher._ExecutableHandoff(
        argv=(str(executable), "-m", "tuntun_edge.cli.ptt"),
        entrypoint_module="tuntun_edge.cli.ptt",
        runtime_python_executable=EXPECTED_RUNTIME_PYTHON,
        runtime_python_version="3.12.8",
        runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256,
        hardware_authority=True,
        manifest_bytes=(generation / "manifest.json").read_bytes(),
        generation_path=generation,
        generation_fd=generation_fd,
        generation_identity=dispatcher._FileIdentity.from_stat(os.fstat(generation_fd)),
        executable_fd=executable_fd,
        executable_identity=dispatcher._FileIdentity.from_stat(os.fstat(executable_fd)),
        executable_sha256=_digest(executable_raw),
    )
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    monkeypatch.setattr(
        dispatcher,
        "_seal_import_snapshot",
        lambda _entries, _snapshot_parent: pytest.fail("mismatched runtime reached import sealing"),
    )
    monkeypatch.setattr(
        os,
        "execve",
        lambda *_args: pytest.fail("mismatched runtime reached exec"),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_handoff(handoff)


@pytest.mark.parametrize("hardware_authority", (False, None, 1, "1"))
def test_closed_exec_environment_requires_exact_accepted_hardware_authority(
    hardware_authority: object,
) -> None:
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._closed_exec_environment(
            import_snapshot_fd=0,
            hardware_authority=hardware_authority,  # type: ignore[arg-type]
        )


def test_runtime_site_packages_path_is_derived_from_commissioned_interpreter_and_version() -> None:
    assert dispatcher._runtime_site_packages_path(
        EXPECTED_RUNTIME_PYTHON,
        "3.12.8",
    ) == Path("/venvs/apps_venv/lib/python3.12/site-packages")


@pytest.mark.parametrize(
    ("runtime_python", "runtime_version"),
    (
        ("/venvs/apps_venv/bin/python", "3.12.8"),
        (EXPECTED_RUNTIME_PYTHON, "3.13.0"),
        (EXPECTED_RUNTIME_PYTHON, "3.12"),
        (EXPECTED_RUNTIME_PYTHON, "03.12.8"),
    ),
)
def test_runtime_site_packages_path_rejects_uncommissioned_layout_or_version(
    runtime_python: str,
    runtime_version: str,
) -> None:
    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._runtime_site_packages_path(runtime_python, runtime_version)


def test_open_validated_runtime_site_packages_path_binds_secure_directory(
    tmp_path: Path,
) -> None:
    runtime_site = tmp_path / "site-packages"
    runtime_site.mkdir(mode=0o755)
    runtime_site.chmod(0o755)

    binding = dispatcher._open_validated_runtime_site_packages_path(runtime_site)
    try:
        assert binding.path == runtime_site
        assert binding.identity == dispatcher._FileIdentity.from_stat(os.fstat(binding.fd))
        assert os.get_inheritable(binding.fd) is False
    finally:
        os.close(binding.fd)


@pytest.mark.parametrize("mutation", ("symlink", "world-writable"))
def test_open_validated_runtime_site_packages_path_rejects_unsafe_directory(
    tmp_path: Path,
    mutation: str,
) -> None:
    runtime_site = tmp_path / "site-packages"
    if mutation == "symlink":
        target = tmp_path / "actual-site-packages"
        target.mkdir(mode=0o755)
        runtime_site.symlink_to(target, target_is_directory=True)
    else:
        runtime_site.mkdir(mode=0o755)
        runtime_site.chmod(0o777)

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._open_validated_runtime_site_packages_path(runtime_site)


def test_revalidate_runtime_site_packages_path_rejects_named_replacement(
    tmp_path: Path,
) -> None:
    runtime_site = tmp_path / "site-packages"
    runtime_site.mkdir(mode=0o755)
    runtime_site.chmod(0o755)
    binding = dispatcher._open_validated_runtime_site_packages_path(runtime_site)
    displaced = tmp_path / "displaced-site-packages"
    runtime_site.rename(displaced)
    runtime_site.mkdir(mode=0o755)
    runtime_site.chmod(0o755)
    try:
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._revalidate_runtime_site_packages_path(binding)
    finally:
        os.close(binding.fd)


def test_closed_exec_environment_binds_only_snapshot_and_runtime_site_descriptors() -> None:
    environment = dispatcher._closed_exec_environment(
        import_snapshot_fd=11,
        runtime_site_packages_fd=12,
        hardware_authority=True,
    )

    assert environment["PYTHONPATH"] == "/proc/self/fd/11:/proc/self/fd/12"
    assert environment["PYTHONNOUSERSITE"] == "1"
    assert environment["PYTHONSAFEPATH"] == "1"
    assert "PYTHONHOME" not in environment
    assert "VIRTUAL_ENV" not in environment


def _project_snapshot_from_real_wheels(
    tmp_path: Path,
) -> dispatcher._ImportSnapshotBinding:
    wheel_dir = tmp_path / "wheels"
    project_wheels = (
        build_workspace_pure_wheel(REPO_ROOT / "packages" / "contracts", wheel_dir).path,
        build_workspace_pure_wheel(REPO_ROOT / "apps" / "edge", wheel_dir).path,
    )
    entries = tuple(
        sorted(
            entry
            for wheel in project_wheels
            for entry in dispatcher._capture_wheel_entries(wheel.read_bytes())
        )
    )
    return dispatcher._seal_import_snapshot(entries, tmp_path / "snapshots")


def _current_runtime_site_packages_path() -> Path:
    return (
        Path(sys.prefix)
        / "lib"
        / f"python{sys.version_info.major}.{sys.version_info.minor}"
        / "site-packages"
    )


def _python_s_import_probe(*, snapshot: Path, runtime_site: Path, hostile: Path) -> str:
    return f"""
import importlib
import pathlib
import sys

snapshot = pathlib.Path({str(snapshot)!r}).resolve()
runtime_site = pathlib.Path({str(runtime_site)!r}).resolve()
hostile = pathlib.Path({str(hostile)!r}).resolve()
if sys.flags.no_site != 1:
    raise SystemExit("site initialization was not disabled")
if any(pathlib.Path(item or ".").resolve() == hostile for item in sys.path):
    raise SystemExit("hostile current directory entered sys.path")

project_modules = (
    importlib.import_module("tuntun_contracts.poc.framing"),
    importlib.import_module("tuntun_edge.cli.ptt"),
    importlib.import_module("tuntun_edge.bootstrap.ptt"),
    importlib.import_module("tuntun_edge.cli.wake"),
    importlib.import_module("tuntun_edge.bootstrap.wake"),
)
support_modules = (
    importlib.import_module("pydantic"),
    importlib.import_module("cryptography"),
    importlib.import_module("rfc8785"),
)
for module in project_modules:
    origin = pathlib.Path(module.__file__).resolve()
    if not origin.is_relative_to(snapshot):
        raise SystemExit(f"{{module.__name__}} escaped project snapshot: {{origin}}")
for module in support_modules:
    origin = pathlib.Path(module.__file__).resolve()
    if not origin.is_relative_to(runtime_site):
        raise SystemExit(f"{{module.__name__}} escaped runtime site: {{origin}}")
try:
    importlib.import_module("ambient_only")
except ModuleNotFoundError:
    pass
else:
    raise SystemExit("ambient-only module was imported")
"""


def _hostile_import_root(tmp_path: Path) -> Path:
    hostile = tmp_path / "hostile"
    (hostile / "tuntun_edge").mkdir(parents=True)
    (hostile / "tuntun_edge" / "__init__.py").write_text(
        "raise RuntimeError('hostile tuntun_edge imported')\n",
        encoding="utf-8",
    )
    (hostile / "ambient_only.py").write_text("VALUE = 'hostile'\n", encoding="utf-8")
    return hostile


def test_python_s_named_path_smoke_imports_real_entrypoints_without_ambient_fallback(
    tmp_path: Path,
) -> None:
    snapshot = _project_snapshot_from_real_wheels(tmp_path)
    runtime_site = dispatcher._open_validated_runtime_site_packages_path(
        _current_runtime_site_packages_path()
    )
    hostile = _hostile_import_root(tmp_path)
    try:
        environment = dispatcher._closed_exec_environment(
            import_snapshot_fd=snapshot.fd,
            runtime_site_packages_fd=runtime_site.fd,
            import_snapshot_path=snapshot.path,
            hardware_authority=True,
        )
        environment["PYTHONPATH"] = f"{snapshot.path}{os.pathsep}{runtime_site.path}"
        assert "/proc/self/fd/" not in environment["PYTHONPATH"]
        completed = subprocess.run(
            [
                sys.executable,
                "-S",
                "-c",
                _python_s_import_probe(
                    snapshot=snapshot.path,
                    runtime_site=runtime_site.path,
                    hostile=hostile,
                ),
            ],
            cwd=hostile,
            env=environment,
            text=True,
            capture_output=True,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
    finally:
        dispatcher._remove_import_snapshot(snapshot)
        os.close(snapshot.fd)
        os.close(runtime_site.fd)


@pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="production descriptor-bound PYTHONPATH proof requires Linux /proc/self/fd",
)
def test_linux_python_s_descriptor_bound_imports_real_entrypoints_without_ambient_fallback(
    tmp_path: Path,
) -> None:
    snapshot = _project_snapshot_from_real_wheels(tmp_path)
    runtime_site = dispatcher._open_validated_runtime_site_packages_path(
        _current_runtime_site_packages_path()
    )
    hostile = _hostile_import_root(tmp_path)
    try:
        environment = dispatcher._closed_exec_environment(
            import_snapshot_fd=snapshot.fd,
            runtime_site_packages_fd=runtime_site.fd,
            import_snapshot_path=snapshot.path,
            hardware_authority=True,
        )
        expected_pythonpath = f"/proc/self/fd/{snapshot.fd}:/proc/self/fd/{runtime_site.fd}"
        assert environment["PYTHONPATH"] == expected_pythonpath
        probe = (
            "import sys\n"
            f"if sys.path[:2] != {expected_pythonpath.split(os.pathsep)!r}:\n"
            "    raise SystemExit(f'unexpected descriptor sys.path: {sys.path[:2]!r}')\n"
            + _python_s_import_probe(
                snapshot=snapshot.path,
                runtime_site=runtime_site.path,
                hostile=hostile,
            )
        )
        completed = subprocess.run(
            [sys.executable, "-S", "-c", probe],
            cwd=hostile,
            env=environment,
            pass_fds=(snapshot.fd, runtime_site.fd),
            text=True,
            capture_output=True,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
    finally:
        dispatcher._remove_import_snapshot(snapshot)
        os.close(snapshot.fd)
        os.close(runtime_site.fd)


def _synthetic_commissioned_runtime_site(
    tmp_path: Path,
    *,
    numpy_version: str = "2.4.0",
    onnxruntime_version: str = "1.23.2",
    reachy_mini_version: str = "1.2.3",
) -> Path:
    current_site = _current_runtime_site_packages_path()
    runtime_site = tmp_path / "synthetic-runtime-site-packages"
    runtime_site.mkdir(mode=0o755)
    shadowed_prefixes = ("numpy", "onnxruntime", "reachy_mini", "reachy_mini-")
    for child in current_site.iterdir():
        if child.name.startswith(shadowed_prefixes):
            continue
        target = runtime_site / child.name
        target.symlink_to(child, target_is_directory=child.is_dir())
    (runtime_site / "reachy_mini.py").write_text(
        (
            f"__version__ = {reachy_mini_version!r}\n"
            "class _Status:\n"
            "    version = '4.5.6'\n"
            "class _Client:\n"
            "    def get_status(self):\n"
            "        return _Status()\n"
            "class _Media:\n"
            "    def start_recording(self):\n"
            "        return None\n"
            "    def get_audio_sample(self):\n"
            "        return None\n"
            "    def stop_recording(self):\n"
            "        return None\n"
            "    def start_playing(self):\n"
            "        return None\n"
            "    def push_audio_sample(self, frame):\n"
            "        del frame\n"
            "    def stop_playing(self):\n"
            "        return None\n"
            "class ReachyMini:\n"
            "    def __init__(self, *, connection_mode, media_backend):\n"
            "        self.connection_mode = connection_mode\n"
            "        self.media_backend = media_backend\n"
            "        self.client = _Client()\n"
            "        self.media = _Media()\n"
            "    def get_present_antenna_joint_positions(self):\n"
            "        return (0.0, 0.0)\n"
        ),
        encoding="utf-8",
    )
    reachy_dist_info = runtime_site / f"reachy_mini-{reachy_mini_version}.dist-info"
    reachy_dist_info.mkdir()
    (reachy_dist_info / "METADATA").write_text(
        f"Metadata-Version: 2.5\nName: reachy-mini\nVersion: {reachy_mini_version}\n",
        encoding="utf-8",
    )
    (runtime_site / "numpy.py").write_text(
        f"__version__ = {numpy_version!r}\nint16 = object()\nfloat32 = object()\n",
        encoding="utf-8",
    )
    (runtime_site / "onnxruntime.py").write_text(
        f"__version__ = {onnxruntime_version!r}\n"
        "class SessionOptions:\n"
        "    pass\n"
        "class InferenceSession:\n"
        "    def __init__(self, model_bytes, *, sess_options=None, providers=None):\n"
        "        if model_bytes != b'model-bytes':\n"
        "            raise RuntimeError('unexpected model bytes')\n"
        "        if providers != ['CPUExecutionProvider']:\n"
        "            raise RuntimeError('unexpected providers')\n"
        "    def run(self, output_names, inputs):\n"
        "        return [[0.5]]\n",
        encoding="utf-8",
    )
    return runtime_site


def test_python_s_exercises_synthetic_commissioned_lazy_runtime_imports(
    tmp_path: Path,
) -> None:
    snapshot = _project_snapshot_from_real_wheels(tmp_path)
    runtime_site_path = _synthetic_commissioned_runtime_site(tmp_path)
    runtime_site = dispatcher._open_validated_runtime_site_packages_path(runtime_site_path)
    try:
        environment = dispatcher._closed_exec_environment(
            import_snapshot_fd=snapshot.fd,
            runtime_site_packages_fd=runtime_site.fd,
            import_snapshot_path=snapshot.path,
            hardware_authority=True,
        )
        if not sys.platform.startswith("linux"):
            environment["PYTHONPATH"] = f"{snapshot.path}{os.pathsep}{runtime_site.path}"
        probe = """
import asyncio
import hashlib
import importlib.metadata
import sys
from types import SimpleNamespace

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_edge.adapters.reachy import local_sdk
from tuntun_edge.audio import model_adapters

class Motion:
    async def preflight(self):
        return None
    async def running_ids(self):
        return ()
    async def stop(self, movement_id):
        del movement_id
    async def stop_playback(self):
        return None

python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
python_abi = {"cpython-311": "cp311", "cpython-312": "cp312"}[sys.implementation.cache_tag]
sdk_version = "1.2.3"
websockets_version = importlib.metadata.version("websockets")
runtime_packages = (
    {"name": "python", "version": python_version},
    {"name": "reachy-mini", "version": sdk_version},
    {"name": "websockets", "version": websockets_version},
)
expected_runtime = SimpleNamespace(
    python_executable=sys.executable,
    python_version=python_version,
    python_abi=python_abi,
    selected_wheel_tag="py3-none-any",
    target_tag_set_sha256="1" * 64,
    sdk_version=sdk_version,
    sdk_artifact_sha256="2" * 64,
    daemon_version="4.5.6",
    daemon_artifact_sha256="3" * 64,
    runtime_inventory_sha256=hashlib.sha256(
        canonical_mapping_bytes({"runtime_packages": runtime_packages})
    ).hexdigest(),
)
sdk_adapter = local_sdk.build_production_reachy_local_sdk_adapter(
    expected_runtime=expected_runtime,
    motion_factory=lambda _mini: Motion(),
)
asyncio.run(sdk_adapter.qualify_for_ptt(input_mode=PttInputMode.REACHY_LOCAL))

numpy = model_adapters._load_pinned_numpy_module()
if getattr(numpy, "__version__", None) != "2.4.0":
    raise SystemExit("numpy version mismatch")
model_adapters._new_pinned_onnx_session(b"model-bytes")
"""
        completed = subprocess.run(
            [sys.executable, "-S", "-c", probe],
            env=environment,
            pass_fds=(snapshot.fd, runtime_site.fd),
            text=True,
            capture_output=True,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
    finally:
        dispatcher._remove_import_snapshot(snapshot)
        os.close(snapshot.fd)
        os.close(runtime_site.fd)


@pytest.mark.parametrize(
    ("reachy_mini_version", "numpy_version", "onnxruntime_version", "expected_error"),
    (
        ("1.2.4", "2.4.0", "1.23.2", "ReachyLocalSdkError"),
        ("1.2.3", "2.4.1", "1.23.2", "LocalInferenceBindingError"),
        ("1.2.3", "2.4.0", "1.23.3", "LocalInferenceBindingError"),
    ),
)
def test_python_s_rejects_wrong_synthetic_commissioned_native_runtime_versions(
    tmp_path: Path,
    reachy_mini_version: str,
    numpy_version: str,
    onnxruntime_version: str,
    expected_error: str,
) -> None:
    snapshot = _project_snapshot_from_real_wheels(tmp_path)
    runtime_site_path = _synthetic_commissioned_runtime_site(
        tmp_path,
        reachy_mini_version=reachy_mini_version,
        numpy_version=numpy_version,
        onnxruntime_version=onnxruntime_version,
    )
    runtime_site = dispatcher._open_validated_runtime_site_packages_path(runtime_site_path)
    try:
        environment = dispatcher._closed_exec_environment(
            import_snapshot_fd=snapshot.fd,
            runtime_site_packages_fd=runtime_site.fd,
            import_snapshot_path=snapshot.path,
            hardware_authority=True,
        )
        if not sys.platform.startswith("linux"):
            environment["PYTHONPATH"] = f"{snapshot.path}{os.pathsep}{runtime_site.path}"
        probe = """
import asyncio
import hashlib
import importlib.metadata
import sys
from types import SimpleNamespace

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_edge.adapters.reachy import local_sdk
from tuntun_edge.audio import model_adapters

class Motion:
    async def preflight(self):
        return None
    async def running_ids(self):
        return ()
    async def stop(self, movement_id):
        del movement_id
    async def stop_playback(self):
        return None

python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
python_abi = {"cpython-311": "cp311", "cpython-312": "cp312"}[sys.implementation.cache_tag]
sdk_version = "1.2.3"
websockets_version = importlib.metadata.version("websockets")
runtime_packages = (
    {"name": "python", "version": python_version},
    {"name": "reachy-mini", "version": sdk_version},
    {"name": "websockets", "version": websockets_version},
)
expected_runtime = SimpleNamespace(
    python_executable=sys.executable,
    python_version=python_version,
    python_abi=python_abi,
    selected_wheel_tag="py3-none-any",
    target_tag_set_sha256="1" * 64,
    sdk_version=sdk_version,
    sdk_artifact_sha256="2" * 64,
    daemon_version="4.5.6",
    daemon_artifact_sha256="3" * 64,
    runtime_inventory_sha256=hashlib.sha256(
        canonical_mapping_bytes({"runtime_packages": runtime_packages})
    ).hexdigest(),
)
sdk_adapter = local_sdk.build_production_reachy_local_sdk_adapter(
    expected_runtime=expected_runtime,
    motion_factory=lambda _mini: Motion(),
)
asyncio.run(sdk_adapter.qualify_for_ptt(input_mode=PttInputMode.REACHY_LOCAL))

model_adapters._load_pinned_numpy_module()
model_adapters._new_pinned_onnx_session(b"model-bytes")
"""
        completed = subprocess.run(
            [sys.executable, "-S", "-c", probe],
            env=environment,
            pass_fds=(snapshot.fd, runtime_site.fd),
            text=True,
            capture_output=True,
            check=False,
        )
        assert completed.returncode != 0
        assert expected_error in completed.stderr
    finally:
        dispatcher._remove_import_snapshot(snapshot)
        os.close(snapshot.fd)
        os.close(runtime_site.fd)


def test_exec_handoff_rejects_module_replaced_after_dispatch_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    generation = root / "generations" / bundle_sha256
    edge_wheel = generation / "wheels" / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    original_validate = dispatcher._validate_bundle_directory
    replaced = False

    def replace_module_after_validation(
        path: Path,
        *,
        expected_bundle: str | None = None,
        expected_runtime_inventory_sha256: str | None = None,
    ) -> dispatcher.JsonObject:
        nonlocal replaced
        manifest = original_validate(
            path,
            expected_bundle=expected_bundle,
            expected_runtime_inventory_sha256=expected_runtime_inventory_sha256,
        )
        if path == generation and not replaced:
            edge_wheel.unlink()
            _owner_write(edge_wheel, b"replacement")
            replaced = True
        return manifest

    monkeypatch.setattr(
        dispatcher,
        "_validate_bundle_directory",
        replace_module_after_validation,
    )
    request = dispatcher._parse_request_body(
        _canonical(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    outcome = dispatcher._dispatch_request(
        request,
        remote_root=root,
        environ={},
        artifact_stream=io.BytesIO(),
        closed_artifact_stream=True,
        enforce_process_identity=False,
    )
    assert outcome.handoff is not None
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    monkeypatch.setattr(
        os,
        "execve",
        lambda *_args: pytest.fail("tampered module reached exec"),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_handoff(outcome.handoff)


def test_exec_handoff_rejects_module_replaced_after_final_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _fresh_root(tmp_path)
    stage_payload, bundle_sha256, artifact_bytes = _bundle_payload()
    _send(
        root,
        _request("stage", expected_generation=1, payload=stage_payload),
        artifact_bytes=artifact_bytes,
    )
    _send(
        root,
        _request("activate", expected_generation=2, payload={"bundle_sha256": bundle_sha256}),
    )
    generation = root / "generations" / bundle_sha256
    edge_wheel = generation / "wheels" / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    original_validate = dispatcher._validate_bundle_directory
    validation_count = 0

    def replace_module_after_final_validation(
        path: Path,
        *,
        expected_bundle: str | None = None,
        expected_runtime_inventory_sha256: str | None = None,
    ) -> dispatcher.JsonObject:
        nonlocal validation_count
        manifest = original_validate(
            path,
            expected_bundle=expected_bundle,
            expected_runtime_inventory_sha256=expected_runtime_inventory_sha256,
        )
        if path == generation:
            validation_count += 1
            if validation_count == 2:
                edge_wheel.unlink()
                _owner_write(edge_wheel, b"tight replacement")
        return manifest

    monkeypatch.setattr(
        dispatcher,
        "_validate_bundle_directory",
        replace_module_after_final_validation,
    )
    request = dispatcher._parse_request_body(
        _canonical(
            _request(
                "run_ptt",
                expected_generation=3,
                payload={"turn_id": str(TURN_ID), "input_mode": "reachy_local"},
            )
        )
    )
    outcome = dispatcher._dispatch_request(
        request,
        remote_root=root,
        environ={},
        artifact_stream=io.BytesIO(),
        closed_artifact_stream=True,
        enforce_process_identity=False,
    )
    assert outcome.handoff is not None
    monkeypatch.setattr(dispatcher, "_execve_supports_fd", lambda: True)
    _patch_valid_runtime_interpreter_handoff(monkeypatch, tmp_path)
    monkeypatch.setattr(
        os,
        "execve",
        lambda *_args: pytest.fail("post-final-validation replacement reached exec"),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_handoff(outcome.handoff)


def test_import_snapshot_is_owner_read_only_and_removed_after_close(tmp_path: Path) -> None:
    binding = dispatcher._seal_import_snapshot(
        (
            ("tuntun_edge/__init__.py", b""),
            ("tuntun_edge/cli/__init__.py", b""),
            ("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),
        ),
        tmp_path / "snapshots",
    )
    try:
        dispatcher._revalidate_import_snapshot(binding)
        assert stat.S_IMODE(binding.path.stat().st_mode) == 0o500
        for path in binding.path.rglob("*"):
            expected_mode = 0o500 if path.is_dir() else 0o400
            assert path.stat().st_uid == os.geteuid()
            assert stat.S_IMODE(path.stat().st_mode) == expected_mode
    finally:
        dispatcher._remove_import_snapshot(binding)
        os.close(binding.fd)

    assert not binding.path.exists()


def test_import_snapshot_revalidation_rejects_content_or_mode_tampering(
    tmp_path: Path,
) -> None:
    binding = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        tmp_path / "snapshots",
    )
    module = binding.path / "tuntun_edge" / "cli" / "ptt.py"
    try:
        module.chmod(0o600)
        module.write_bytes(b"VALUE = 2\n")
        module.chmod(0o400)
        with pytest.raises(dispatcher.DispatcherRejected):
            dispatcher._revalidate_import_snapshot(binding)
    finally:
        dispatcher._remove_import_snapshot(binding)
        os.close(binding.fd)


def test_import_snapshot_cleanup_does_not_follow_replaced_root_symlink(
    tmp_path: Path,
) -> None:
    binding = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        tmp_path / "snapshots",
    )
    moved = binding.path.with_name(f"{binding.path.name}.moved")
    victim = tmp_path / "victim"
    victim.mkdir(mode=0o700)
    marker = victim / "keep.txt"
    marker.write_text("keep", encoding="utf-8")
    binding.path.rename(moved)
    binding.path.symlink_to(victim, target_is_directory=True)
    try:
        dispatcher._remove_import_snapshot(binding)
        assert marker.read_text(encoding="utf-8") == "keep"
        assert moved.is_dir()
    finally:
        binding.path.unlink()
        moved.rename(binding.path)
        dispatcher._remove_import_snapshot(binding)
        os.close(binding.fd)


def test_import_snapshot_scavenges_unlocked_crash_orphan(tmp_path: Path) -> None:
    parent = tmp_path / "snapshots"
    orphan = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        parent,
    )
    orphan_path = orphan.path
    os.close(orphan.fd)

    replacement = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 2\n"),),
        parent,
    )
    try:
        assert not orphan_path.exists()
        assert replacement.path.exists()
        dispatcher._revalidate_import_snapshot(replacement)
    finally:
        dispatcher._remove_import_snapshot(replacement)
        os.close(replacement.fd)


def test_import_snapshot_scavenger_preserves_active_leases(tmp_path: Path) -> None:
    parent = tmp_path / "snapshots"
    first = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        parent,
    )
    second = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 2\n"),),
        parent,
    )
    try:
        assert first.path.exists()
        assert second.path.exists()
        dispatcher._revalidate_import_snapshot(first)
        dispatcher._revalidate_import_snapshot(second)
    finally:
        for binding in (first, second):
            dispatcher._remove_import_snapshot(binding)
            os.close(binding.fd)


def test_isolated_snapshot_runtime_cannot_fall_back_to_ambient_site_packages(
    tmp_path: Path,
) -> None:
    ambient_package = "ambient_only"
    ambient_root = tmp_path / "ambient"
    ambient_root.mkdir()
    (ambient_root / f"{ambient_package}.py").write_text(
        "VALUE = 'hostile'\n",
        encoding="utf-8",
    )
    binding = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        tmp_path / "snapshots",
    )
    runtime_site = tmp_path / "runtime-site-packages"
    runtime_site.mkdir(mode=0o755)
    runtime_site.chmod(0o755)
    runtime_site_fd = os.open(runtime_site, os.O_RDONLY)
    try:
        environment = dispatcher._closed_exec_environment(
            import_snapshot_fd=binding.fd,
            runtime_site_packages_fd=runtime_site_fd,
            import_snapshot_path=binding.path,
            hardware_authority=True,
        )
        environment["PYTHONPATH"] = f"{binding.path}{os.pathsep}{runtime_site}"
        completed = subprocess.run(
            [sys.executable, "-S", "-c", f"import {ambient_package}"],
            cwd=ambient_root,
            env=environment,
            pass_fds=(binding.fd, runtime_site_fd),
            text=True,
            capture_output=True,
            check=False,
        )
        assert completed.returncode != 0
        assert "ModuleNotFoundError" in completed.stderr
    finally:
        dispatcher._remove_import_snapshot(binding)
        os.close(binding.fd)
        os.close(runtime_site_fd)


@pytest.mark.parametrize("mutation", ("content", "mode", "extra", "missing"))
def test_exec_prepared_handoff_rejects_snapshot_tamper_before_exec(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    base = _prepared_handoff_for_launch_test(tmp_path)
    os.close(base.import_snapshot_fd)
    binding = dispatcher._seal_import_snapshot(
        (("tuntun_edge/cli/ptt.py", b"VALUE = 1\n"),),
        tmp_path / "snapshots",
    )
    prepared = dispatcher._PreparedExecutableHandoff(
        runtime_interpreter=base.runtime_interpreter,
        runtime_site_packages=base.runtime_site_packages,
        import_snapshot_fd=binding.fd,
        execution_argv=base.execution_argv,
        execution_environment=dispatcher._closed_exec_environment(
            import_snapshot_fd=binding.fd,
            runtime_site_packages_fd=base.runtime_site_packages.fd,
            import_snapshot_path=binding.path,
            hardware_authority=True,
        ),
        import_snapshot_path=binding.path,
        import_snapshot_identity=binding.identity,
        import_snapshot_entries=binding.entries,
    )
    module_parent = binding.path / "tuntun_edge" / "cli"
    module = module_parent / "ptt.py"
    if mutation == "content":
        module.chmod(0o600)
        module.write_bytes(b"VALUE = 2\n")
        module.chmod(0o400)
    elif mutation == "mode":
        module.chmod(0o600)
    elif mutation == "extra":
        binding.path.chmod(0o700)
        extra = binding.path / "extra.py"
        extra.write_text("VALUE = 2\n", encoding="utf-8")
        extra.chmod(0o400)
        binding.path.chmod(0o500)
    else:
        module_parent.chmod(0o700)
        module.unlink()
        module_parent.chmod(0o500)

    monkeypatch.setattr(os, "execve", lambda *_args: pytest.fail("tamper reached exec"))

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_prepared_handoff(prepared)

    assert not binding.path.exists()


def test_exec_prepared_handoff_rejects_runtime_site_replacement_before_exec(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared = _prepared_handoff_for_launch_test(tmp_path)
    runtime_site = prepared.runtime_site_packages.path
    displaced = tmp_path / "displaced-runtime-site-packages"
    runtime_site.rename(displaced)
    runtime_site.mkdir(mode=0o755)
    runtime_site.chmod(0o755)
    monkeypatch.setattr(
        dispatcher,
        "_revalidate_runtime_interpreter_path",
        lambda _binding: None,
    )
    monkeypatch.setattr(
        os,
        "execve",
        lambda *_args: pytest.fail("replaced runtime site reached exec"),
    )

    with pytest.raises(dispatcher.DispatcherRejected):
        dispatcher._exec_prepared_handoff(prepared)

    for descriptor in (
        prepared.import_snapshot_fd,
        prepared.runtime_site_packages.fd,
        prepared.runtime_interpreter.fd,
    ):
        with pytest.raises(OSError):
            os.fstat(descriptor)
