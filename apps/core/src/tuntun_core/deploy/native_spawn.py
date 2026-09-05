from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True, slots=True)
class ExecutableHandle:
    _path: Path
    _fd: int
    _device: int
    _inode: int
    _mode: int
    _size: int
    _mtime_ns: int
    _ctime_ns: int
    _sha256: str

    def revalidate(self) -> None:
        try:
            held = os.fstat(self._fd)
            metadata = os.stat(self._path, follow_symlinks=False)
        except OSError:
            raise RuntimeError("trusted executable unavailable") from None
        if not stat.S_ISREG(held.st_mode) or not stat.S_ISREG(metadata.st_mode):
            raise RuntimeError("trusted executable unavailable")
        if (held.st_dev, held.st_ino) != (metadata.st_dev, metadata.st_ino):
            raise RuntimeError("trusted executable unavailable")
        current = (
            held.st_dev,
            held.st_ino,
            stat.S_IMODE(held.st_mode),
            held.st_size,
            held.st_mtime_ns,
            held.st_ctime_ns,
        )
        expected = (
            self._device,
            self._inode,
            self._mode,
            self._size,
            self._mtime_ns,
            self._ctime_ns,
        )
        if current != expected or _sha256_fd(self._fd) != self._sha256:
            raise RuntimeError("trusted executable unavailable")

    def close(self) -> None:
        with suppress(OSError):
            os.close(self._fd)


@dataclass(frozen=True, slots=True)
class PreparedCommand:
    _executable: ExecutableHandle
    _argv: tuple[str, ...]
    _runtime: Any
    _source_policy_sha256: str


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


def _descriptor_exec_path(fd: int) -> str:
    if sys.platform.startswith("linux"):
        candidate = f"/proc/self/fd/{fd}"
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("trusted executable unavailable")


def _read_prefix(fd: int, size: int) -> bytes:
    offset = 0
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
        os.lseek(fd, 0, os.SEEK_SET)
        return os.read(fd, size)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    finally:
        with suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)


@dataclass(frozen=True, slots=True)
class _ExecutionTarget:
    argv0: str
    pass_fds: tuple[int, ...]
    cleanup_root: Path | None


def _sealed_copy_target(handle: ExecutableHandle) -> _ExecutionTarget:
    base = Path("/private/tmp") if sys.platform == "darwin" else Path("/tmp")
    root = Path(tempfile.mkdtemp(prefix="tuntun-preflight-exec-", dir=base))
    try:
        root.chmod(0o700)
        copied = root / "exec"
        try:
            os.lseek(handle._fd, 0, os.SEEK_SET)
            with copied.open("xb") as target:
                while True:
                    chunk = os.read(handle._fd, 1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
        finally:
            with suppress(OSError):
                os.lseek(handle._fd, 0, os.SEEK_SET)
        copied.chmod(handle._mode)
        copied_metadata = os.stat(copied, follow_symlinks=False)
        copied_fd = os.open(copied, os.O_RDONLY | os.O_CLOEXEC)
        try:
            copied_sha256 = _sha256_fd(copied_fd)
        finally:
            os.close(copied_fd)
        if (
            not stat.S_ISREG(copied_metadata.st_mode)
            or stat.S_IMODE(copied_metadata.st_mode) != handle._mode
            or copied_metadata.st_size != handle._size
            or copied_sha256 != handle._sha256
        ):
            raise RuntimeError("trusted executable unavailable")
        return _ExecutionTarget(str(copied), (), root)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def _execution_target(handle: ExecutableHandle) -> _ExecutionTarget:
    try:
        return _ExecutionTarget(_descriptor_exec_path(handle._fd), (handle._fd,), None)
    except RuntimeError:
        if sys.platform == "darwin" and _read_prefix(handle._fd, 2) != b"#!":
            return _ExecutionTarget(str(handle._path), (), None)
        return _sealed_copy_target(handle)


def open_executable_handle(path: Path) -> ExecutableHandle:
    absolute = Path(os.path.abspath(os.fspath(path)))
    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(absolute, flags)
        metadata = os.fstat(fd)
        named = os.stat(absolute, follow_symlinks=False)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    try:
        if (
            not stat.S_ISREG(metadata.st_mode)
            or not stat.S_ISREG(named.st_mode)
            or (metadata.st_dev, metadata.st_ino) != (named.st_dev, named.st_ino)
            or stat.S_IMODE(metadata.st_mode) & 0o111 == 0
        ):
            raise RuntimeError("trusted executable unavailable")
        return ExecutableHandle(
            _path=absolute,
            _fd=fd,
            _device=metadata.st_dev,
            _inode=metadata.st_ino,
            _mode=stat.S_IMODE(metadata.st_mode),
            _size=metadata.st_size,
            _mtime_ns=metadata.st_mtime_ns,
            _ctime_ns=metadata.st_ctime_ns,
            _sha256=_sha256_fd(fd),
        )
    except BaseException:
        with suppress(OSError):
            os.close(fd)
        raise


def prepare_verified_command(
    *,
    executable: ExecutableHandle,
    argv: tuple[str, ...],
    runtime: Any,
    source_policy_sha256: str,
) -> PreparedCommand:
    if type(executable) is not ExecutableHandle:
        raise RuntimeError("trusted executable unavailable")
    if (
        type(argv) is not tuple
        or not argv
        or any(type(item) is not str or not item or "\x00" in item for item in argv)
    ):
        raise RuntimeError("trusted executable unavailable")
    if len(source_policy_sha256) != 64 or any(
        item not in "0123456789abcdef" for item in source_policy_sha256
    ):
        raise RuntimeError("trusted executable unavailable")
    executable.revalidate()
    return PreparedCommand(executable, argv, runtime, source_policy_sha256)


def spawn_verified(
    prepared: PreparedCommand,
    *,
    environment: dict[str, str],
    output_limit: int,
    timeout_seconds: int,
) -> CommandResult:
    if type(prepared) is not PreparedCommand:
        raise RuntimeError("trusted executable unavailable")
    if type(environment) is not dict or any(
        type(k) is not str or type(v) is not str for k, v in environment.items()
    ):
        raise RuntimeError("trusted executable unavailable")
    if type(output_limit) is not int or not 1 <= output_limit <= 1_048_576:
        raise RuntimeError("trusted executable unavailable")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300:
        raise RuntimeError("trusted executable unavailable")
    target: _ExecutionTarget | None = None
    try:
        prepared._executable.revalidate()
        target = _execution_target(prepared._executable)
        try:
            completed = subprocess.run(
                [target.argv0, *prepared._argv[1:]],
                check=False,
                capture_output=True,
                env=environment,
                pass_fds=target.pass_fds,
                close_fds=True,
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired as error:
            raise TimeoutError("preflight command timeout") from error
        if len(completed.stdout) + len(completed.stderr) > output_limit:
            raise RuntimeError("preflight command output too large")
        try:
            stdout = completed.stdout.decode("utf-8", "strict")
            stderr = completed.stderr.decode("utf-8", "strict")
        except UnicodeDecodeError as error:
            raise RuntimeError("preflight command output not utf-8") from error
        prepared._executable.revalidate()
        return CommandResult(completed.returncode, stdout, stderr)
    finally:
        if target is not None and target.cleanup_root is not None:
            shutil.rmtree(target.cleanup_root, ignore_errors=True)
        if type(prepared._executable) is ExecutableHandle:
            prepared._executable.close()


__all__ = (
    "CommandResult",
    "ExecutableHandle",
    "PreparedCommand",
    "open_executable_handle",
    "prepare_verified_command",
    "spawn_verified",
)
