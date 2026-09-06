from __future__ import annotations

import hashlib
import os
import platform
import signal
import stat
import subprocess
import time
from contextlib import suppress
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from types import MappingProxyType
from typing import cast

from tuntun_contracts.base import canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    LinuxTrustedExecutionClosure,
)
from tuntun_contracts.preflight_runtime import (
    PreflightRuntimeManifestV1,
    PreflightSourcePolicyV1,
    RuntimeFileV1,
)

from tuntun_core.deploy import native_spawn
from tuntun_core.deploy.native_spawn import CommandResult, PreparedCommand

DARWIN_FIXED_EXECUTABLES = MappingProxyType(
    {
        "uname": Path("/usr/bin/uname"),
        "id": Path("/usr/bin/id"),
        "fdesetup": Path("/usr/bin/fdesetup"),
        "security": Path("/usr/bin/security"),
        "route": Path("/sbin/route"),
        "ipconfig": Path("/usr/sbin/ipconfig"),
        "stat": Path("/usr/bin/stat"),
        "plutil": Path("/usr/bin/plutil"),
        "lsof": Path("/usr/sbin/lsof"),
    }
)
LINUX_FIXED_EXECUTABLES = MappingProxyType(
    {
        "uname": Path("/usr/bin/uname"),
        "id": Path("/usr/bin/id"),
        "stat": Path("/usr/bin/stat"),
    }
)
PLATFORM_FIXED_EXECUTABLES = MappingProxyType(
    {
        "darwin-arm64": DARWIN_FIXED_EXECUTABLES,
        "darwin-x86_64": DARWIN_FIXED_EXECUTABLES,
        "linux-x86_64": LINUX_FIXED_EXECUTABLES,
    }
)
HOST_PLATFORM_IDS = MappingProxyType(
    {
        ("Darwin", "arm64"): "darwin-arm64",
        ("Darwin", "x86_64"): "darwin-x86_64",
        ("Linux", "x86_64"): "linux-x86_64",
    }
)
CLOSED_COMMAND_ENV = {"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
MAX_COMMAND_OUTPUT_BYTES = 65_536
MAX_RUNTIME_MANIFEST_BYTES = 512 * 1024
MAX_RUNTIME_MANIFEST_CONTAINERS = 8_192
MAX_RUNTIME_MANIFEST_STRUCTURE_TOKENS = 32_768
SOURCE_POLICY_RESOURCE = "_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

ExpectedClosure = DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure


def _sha256_fd(fd: int) -> str:
    digest = hashlib.sha256()
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    finally:
        with suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)
    return digest.hexdigest()


def _read_fd_exact(fd: int, size: int, max_bytes: int) -> bytes:
    if size > max_bytes:
        raise RuntimeError("trusted executable unavailable")
    chunks: list[bytes] = []
    remaining = size
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        while remaining:
            chunk = os.read(fd, min(remaining, 65_536))
            if not chunk:
                raise RuntimeError("trusted executable unavailable")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("trusted executable unavailable")
        return b"".join(chunks)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    finally:
        with suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)


@dataclass(slots=True)
class _FrozenPath:
    path: Path
    fd: int
    kind: str
    device: int
    inode: int
    mode: int
    size: int
    mtime_ns: int
    ctime_ns: int
    sha256: str
    darwin_cdhash: bytes | None

    @classmethod
    def capture(cls, path: Path, *, expected: RuntimeFileV1 | None = None) -> _FrozenPath:
        absolute = Path(os.path.abspath(os.fspath(path)))
        flags = os.O_RDONLY | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = -1
        try:
            fd = os.open(absolute, flags)
            metadata = os.fstat(fd)
            named = os.stat(absolute, follow_symlinks=False)
            is_regular = stat.S_ISREG(metadata.st_mode)
            is_directory = stat.S_ISDIR(metadata.st_mode)
            if (
                not (is_regular or is_directory)
                or not (stat.S_ISREG(named.st_mode) or stat.S_ISDIR(named.st_mode))
                or (metadata.st_dev, metadata.st_ino) != (named.st_dev, named.st_ino)
            ):
                raise RuntimeError("trusted executable unavailable")
            kind = "regular" if is_regular else "directory"
            digest = "0" * 64 if is_directory else _sha256_fd(fd)
            darwin_cdhash = (
                bytes.fromhex(expected.darwin_cdhash)
                if expected is not None and expected.darwin_cdhash is not None
                else None
            )
            mode = stat.S_IMODE(metadata.st_mode)
            if expected is not None:
                if kind != expected.kind or mode != expected.mode:
                    raise RuntimeError("trusted executable unavailable")
                if is_regular and (
                    metadata.st_size != expected.size or digest != expected.sha256
                ):
                    raise RuntimeError("trusted executable unavailable")
                if is_directory and (expected.size != 0 or expected.sha256 != "0" * 64):
                    raise RuntimeError("trusted executable unavailable")
            value = cls(
                path=absolute,
                fd=fd,
                kind=kind,
                device=metadata.st_dev,
                inode=metadata.st_ino,
                mode=mode,
                size=metadata.st_size,
                mtime_ns=metadata.st_mtime_ns,
                ctime_ns=metadata.st_ctime_ns,
                sha256=digest,
                darwin_cdhash=darwin_cdhash,
            )
            fd = -1
            return value
        except OSError:
            raise RuntimeError("trusted executable unavailable") from None
        finally:
            if fd >= 0:
                with suppress(OSError):
                    os.close(fd)

    def revalidate(self) -> bool:
        if self.fd < 0:
            return False
        try:
            metadata = os.fstat(self.fd)
        except OSError:
            return False
        if self.kind == "regular" and not stat.S_ISREG(metadata.st_mode):
            return False
        if self.kind == "directory" and not stat.S_ISDIR(metadata.st_mode):
            return False
        identity = (
            metadata.st_dev,
            metadata.st_ino,
            stat.S_IMODE(metadata.st_mode),
            metadata.st_size,
        )
        expected = (
            self.device,
            self.inode,
            self.mode,
            self.size,
        )
        if identity != expected:
            return False
        return not (self.kind == "regular" and _sha256_fd(self.fd) != self.sha256)

    def open_executable_handle(self) -> native_spawn.ExecutableHandle:
        if self.kind != "regular" or self.fd < 0:
            raise RuntimeError("trusted executable unavailable")
        return native_spawn.open_executable_handle_from_fd(
            self.path,
            self.fd,
            darwin_cdhash=self.darwin_cdhash,
        )

    def close(self) -> None:
        if self.fd >= 0:
            fd = self.fd
            self.fd = -1
            with suppress(OSError):
                os.close(fd)


@dataclass(slots=True)
class HeldRuntimeClosure:
    release_root: Path
    manifest_path: Path
    manifest: PreflightRuntimeManifestV1
    source_policy: PreflightSourcePolicyV1
    policy_sha256: str
    execution_closure: dict[str, object]
    _manifest_file: _FrozenPath
    _runtime_paths: tuple[_FrozenPath, ...]
    _system_paths: dict[str, _FrozenPath]

    def close_all(self) -> None:
        self._manifest_file.close()
        for item in self._runtime_paths:
            item.close()
        for item in self._system_paths.values():
            item.close()

    def revalidate_every_identity_and_digest(self) -> bool:
        if not self._manifest_file.revalidate():
            return False
        if not all(item.revalidate() for item in self._runtime_paths):
            return False
        if not all(item.revalidate() for item in self._system_paths.values()):
            return False
        try:
            policy_raw = _read_packaged_source_policy_bytes()
        except OSError:
            return False
        return (
            hashlib.sha256(policy_raw).hexdigest() == self.policy_sha256
            and self._manifest_file.sha256 == self.execution_closure["runtime_manifest_sha256"]
        )

    def open_python_handle(self) -> native_spawn.ExecutableHandle:
        return self._runtime_entry(self.manifest.python_executable_path).open_executable_handle()

    def open_system_handle(self, name: str) -> native_spawn.ExecutableHandle:
        try:
            frozen = self._system_paths[name]
        except KeyError:
            raise RuntimeError("trusted executable unavailable") from None
        return frozen.open_executable_handle()

    def open_native_spawn_bridge_handle(self) -> native_spawn.ExecutableHandle:
        return self._runtime_entry(self.manifest.native_spawn_bridge_path).open_executable_handle()

    def native_runtime_handle(self) -> Path:
        return self.release_root

    def _runtime_entry(self, relative: str) -> _FrozenPath:
        absolute = self.release_root / relative
        for item in self._runtime_paths:
            if item.path == absolute:
                return item
        raise RuntimeError("trusted executable unavailable")


def _read_policy() -> tuple[PreflightSourcePolicyV1, bytes, str]:
    raw = _read_packaged_source_policy_bytes()
    policy = parse_contract_json(
        PreflightSourcePolicyV1,
        raw,
        max_bytes=262_144,
        require_canonical=True,
    )
    return policy, raw, hashlib.sha256(raw).hexdigest()


def _read_packaged_source_policy_bytes() -> bytes:
    return resources.files("tuntun_core").joinpath(SOURCE_POLICY_RESOURCE).read_bytes()


def _expected_policy_commands() -> dict[str, dict[str, str]]:
    return {
        platform_id: {name: str(path) for name, path in commands.items()}
        for platform_id, commands in PLATFORM_FIXED_EXECUTABLES.items()
    }


def _runtime_inventory_sha256(files: tuple[RuntimeFileV1, ...]) -> str:
    return hashlib.sha256(
        canonical_mapping_bytes({"files": [item.model_dump(mode="python") for item in files]})
    ).hexdigest()


def _regular_record(manifest: PreflightRuntimeManifestV1, path: str) -> RuntimeFileV1:
    for item in manifest.files:
        if item.path == path and item.kind == "regular":
            return item
    raise RuntimeError("trusted executable unavailable")


def _verify_runtime_manifest_bindings(manifest: PreflightRuntimeManifestV1) -> None:
    if _runtime_inventory_sha256(manifest.files) != manifest.runtime_inventory_sha256:
        raise RuntimeError("trusted executable unavailable")
    python = _regular_record(manifest, manifest.python_executable_path)
    if python.sha256 != manifest.python_sha256:
        raise RuntimeError("trusted executable unavailable")
    bridge = _regular_record(manifest, manifest.native_spawn_bridge_path)
    if bridge.sha256 != manifest.native_spawn_bridge_sha256:
        raise RuntimeError("trusted executable unavailable")
    for module in manifest.native_modules:
        record = _regular_record(manifest, module.path)
        if record.sha256 != module.sha256:
            raise RuntimeError("trusted executable unavailable")
    for library in manifest.linked_libraries:
        record = _regular_record(manifest, library.path)
        if record.sha256 != library.sha256:
            raise RuntimeError("trusted executable unavailable")


def _as_path_for_closure(value: object) -> Path:
    if isinstance(value, str | Path):
        return Path(value)
    return cast(Path, value)


def open_runtime_closure(
    release_root: Path,
    manifest_path: Path,
    fixed_executables: MappingProxyType[str, Path],
    *,
    expected_platform_id: str,
) -> HeldRuntimeClosure:
    manifest_file: _FrozenPath | None = None
    runtime_paths_list: list[_FrozenPath] = []
    system_paths: dict[str, _FrozenPath] = {}
    try:
        manifest_file = _FrozenPath.capture(Path(manifest_path))
        if manifest_file.kind != "regular":
            raise RuntimeError
        manifest_raw = _read_fd_exact(
            manifest_file.fd,
            manifest_file.size,
            MAX_RUNTIME_MANIFEST_BYTES,
        )
        manifest = parse_contract_json(
            PreflightRuntimeManifestV1,
            manifest_raw,
            max_bytes=MAX_RUNTIME_MANIFEST_BYTES,
            max_containers=MAX_RUNTIME_MANIFEST_CONTAINERS,
            max_structure_tokens=MAX_RUNTIME_MANIFEST_STRUCTURE_TOKENS,
            require_canonical=True,
        )
        policy, _policy_raw, policy_sha256 = _read_policy()
        if manifest.platform_id != expected_platform_id:
            raise RuntimeError
        if (
            policy.platform_fixed_system_executables.as_wire_mapping()
            != _expected_policy_commands()
        ):
            raise RuntimeError
        _verify_runtime_manifest_bindings(manifest)
        root = Path(release_root)
        for manifest_entry in manifest.files:
            runtime_paths_list.append(
                _FrozenPath.capture(root / manifest_entry.path, expected=manifest_entry)
            )
        runtime_paths = tuple(runtime_paths_list)
        system_paths = {
            name: _FrozenPath.capture(path) for name, path in fixed_executables.items()
        }
        execution_closure: dict[str, object] = {
            "platform_id": manifest.platform_id,
            "system_executable_sha256": {
                name: frozen.sha256 for name, frozen in system_paths.items()
            },
            "python_sha256": manifest.python_sha256,
            "runtime_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
            "preflight_runtime_tar_sha256": manifest.preflight_runtime_tar_sha256,
            "native_spawn_bridge_sha256": manifest.native_spawn_bridge_sha256,
        }
        held = HeldRuntimeClosure(
            release_root=root,
            manifest_path=Path(manifest_path),
            manifest=manifest,
            source_policy=policy,
            policy_sha256=policy_sha256,
            execution_closure=execution_closure,
            _manifest_file=manifest_file,
            _runtime_paths=runtime_paths,
            _system_paths=system_paths,
        )
        if not held.revalidate_every_identity_and_digest():
            raise RuntimeError
        return held
    except BaseException:
        if manifest_file is not None:
            manifest_file.close()
        for frozen in runtime_paths_list:
            frozen.close()
        for frozen in system_paths.values():
            frozen.close()
        raise RuntimeError("trusted executable unavailable") from None


def record_content_free_cleanup_failure() -> None:
    return None


def terminate_process_group_bounded(
    process: subprocess.Popen[bytes],
    *,
    terminate_seconds: int,
    kill_seconds: int,
) -> bool:
    cleanup_failed = False
    for selected_signal, timeout in (
        (signal.SIGTERM, terminate_seconds),
        (signal.SIGKILL, kill_seconds),
    ):
        try:
            os.killpg(process.pid, selected_signal)
        except ProcessLookupError:
            return cleanup_failed
        except BaseException:
            cleanup_failed = True
        try:
            process.wait(timeout=timeout)
            return cleanup_failed
        except subprocess.TimeoutExpired:
            continue
        except BaseException:
            cleanup_failed = True
    return True


def bounded_wait(
    process: subprocess.Popen[bytes],
    limit: int,
    seconds: int,
    *,
    terminate_seconds: int = 1,
    kill_seconds: int = 1,
) -> CommandResult:
    deadline = time.monotonic() + seconds
    try:
        stdout, stderr = process.communicate(timeout=max(0.001, deadline - time.monotonic()))
    except BaseException:
        if terminate_process_group_bounded(
            process,
            terminate_seconds=terminate_seconds,
            kill_seconds=kill_seconds,
        ):
            with suppress(BaseException):
                record_content_free_cleanup_failure()
        raise
    if len(stdout) + len(stderr) > limit:
        raise RuntimeError("preflight command output too large")
    return CommandResult(
        process.returncode,
        stdout.decode("utf-8", "strict"),
        stderr.decode("utf-8", "strict"),
    )


class TrustedCommandRegistry:
    @classmethod
    def open(
        cls,
        expected: ExpectedClosure,
        release_root: object,
        manifest_path: object,
        *,
        expected_source_policy_sha256: str,
    ) -> TrustedCommandRegistry:
        try:
            platform_id = expected.platform_id
            current_platform_id = HOST_PLATFORM_IDS[(platform.system(), platform.machine())]
            if type(platform_id) is not str or platform_id != current_platform_id:
                raise RuntimeError
            fixed_executables = PLATFORM_FIXED_EXECUTABLES[platform_id]
            if set(expected.system_executable_sha256.model_dump()) != set(fixed_executables):
                raise RuntimeError
        except BaseException:
            raise RuntimeError("trusted executable unavailable") from None
        held = open_runtime_closure(
            _as_path_for_closure(release_root),
            _as_path_for_closure(manifest_path),
            fixed_executables,
            expected_platform_id=platform_id,
        )
        try:
            if held.manifest.platform_id != platform_id:
                raise RuntimeError
            if (
                held.source_policy.platform_fixed_system_executables.as_wire_mapping()
                != _expected_policy_commands()
            ):
                raise RuntimeError
            if held.manifest.source_policy_sha256 != expected_source_policy_sha256:
                raise RuntimeError
            if held.policy_sha256 != expected_source_policy_sha256:
                raise RuntimeError
            closure = getattr(held, "execution_closure", getattr(held, "expected", None))
            if closure != expected.model_dump():
                raise RuntimeError
            return cls(held, expected, fixed_executables)
        except BaseException:
            with suppress(BaseException):
                held.close_all()
            raise RuntimeError("trusted executable unavailable") from None

    def __init__(
        self,
        held: HeldRuntimeClosure,
        expected: ExpectedClosure,
        fixed_executables: MappingProxyType[str, Path],
    ) -> None:
        self._held = held
        self._expected = expected
        self._fixed_executables = fixed_executables

    @property
    def release_root(self) -> object:
        return self._held.release_root

    @property
    def expected_closure(self) -> ExpectedClosure:
        return self._expected

    @property
    def command_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._fixed_executables))

    def close(self) -> None:
        self._held.close_all()

    def _revalidate(self) -> None:
        if not self._held.revalidate_every_identity_and_digest():
            raise RuntimeError("trusted executable unavailable")

    def prepare(self, argv: tuple[str, ...]) -> PreparedCommand:
        self._revalidate()
        if type(argv) is not tuple or not argv:
            raise RuntimeError("trusted executable unavailable")
        platform_id = self._expected.platform_id
        name, *tail = argv
        executable: object
        if name == "tuntunctl":
            executable = self._held.open_python_handle()
            child_argv = ("python", "-I", "-S", "-m", "tuntun_core.cli", *tail)
        elif name in self._fixed_executables:
            executable = self._held.open_system_handle(name)
            child_argv = (name, *tail)
        else:
            raise RuntimeError("trusted executable unavailable")
        native_spawn_bridge = (
            self._held.open_native_spawn_bridge_handle()
            if platform_id.startswith("darwin-")
            else None
        )
        self._revalidate()
        return native_spawn.prepare_verified_command(
            executable=executable,
            argv=tuple(child_argv),
            native_spawn_bridge=native_spawn_bridge,
            runtime=self._held,
            source_policy_sha256=self._held.policy_sha256,
        )


class CommandRunner:
    def __init__(self, registry: TrustedCommandRegistry) -> None:
        self._registry = registry

    def run(self, argv: tuple[str, ...]) -> CommandResult:
        try:
            prepared = self._registry.prepare(argv)
            return self.run_prepared(prepared)
        except BaseException:
            with suppress(BaseException):
                self._registry.close()
            raise

    def run_prepared(self, prepared: PreparedCommand) -> CommandResult:
        try:
            self._registry._revalidate()
            result = native_spawn.spawn_verified(
                prepared,
                environment=CLOSED_COMMAND_ENV,
                output_limit=MAX_COMMAND_OUTPUT_BYTES,
                timeout_seconds=30,
            )
            self._registry._revalidate()
            return result
        except BaseException:
            with suppress(BaseException):
                self._registry.close()
            raise


__all__ = (
    "CLOSED_COMMAND_ENV",
    "CommandResult",
    "CommandRunner",
    "DARWIN_FIXED_EXECUTABLES",
    "HOST_PLATFORM_IDS",
    "LINUX_FIXED_EXECUTABLES",
    "MAX_COMMAND_OUTPUT_BYTES",
    "PLATFORM_FIXED_EXECUTABLES",
    "PreparedCommand",
    "TrustedCommandRegistry",
    "bounded_wait",
    "native_spawn",
    "open_runtime_closure",
)
