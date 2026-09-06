from __future__ import annotations

import ctypes
import hashlib
import os
import selectors
import signal
import stat
import subprocess
import sys
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Never, cast

_MACHO_MAGICS = {
    b"\xfe\xed\xfa\xce",
    b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca",
    b"\xca\xfe\xba\xbf",
    b"\xbf\xba\xfe\xca",
}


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
    _darwin_cdhash: bytes = b""

    def revalidate(self, *, require_named_identity: bool = True) -> None:
        try:
            held = os.fstat(self._fd)
        except OSError:
            raise RuntimeError("trusted executable unavailable") from None
        if not stat.S_ISREG(held.st_mode):
            raise RuntimeError("trusted executable unavailable")
        current = (
            held.st_dev,
            held.st_ino,
            stat.S_IMODE(held.st_mode),
            held.st_size,
        )
        expected = (
            self._device,
            self._inode,
            self._mode,
            self._size,
        )
        if current != expected or _sha256_fd(self._fd) != self._sha256:
            raise RuntimeError("trusted executable unavailable")
        if not require_named_identity:
            return
        try:
            metadata = os.stat(self._path, follow_symlinks=False)
        except OSError:
            raise RuntimeError("trusted executable unavailable") from None
        if not stat.S_ISREG(metadata.st_mode) or (held.st_dev, held.st_ino) != (
            metadata.st_dev,
            metadata.st_ino,
        ):
            raise RuntimeError("trusted executable unavailable")

    def close(self) -> None:
        with suppress(OSError):
            os.close(self._fd)


_PREPARED_AUTHORITY = object()


class PreparedCommand:
    __slots__ = (
        "_argv",
        "_executable",
        "_native_spawn_bridge",
        "_runtime",
        "_source_policy_sha256",
        "_token",
    )

    def __init__(
        self,
        *,
        executable: ExecutableHandle,
        argv: tuple[str, ...],
        native_spawn_bridge: ExecutableHandle | None,
        runtime: object,
        source_policy_sha256: str,
        _authority: object,
    ) -> None:
        if _authority is not _PREPARED_AUTHORITY:
            raise TypeError("PreparedCommand is registry-created only")
        self._executable = executable
        self._argv = argv
        self._native_spawn_bridge = native_spawn_bridge
        self._runtime = runtime
        self._source_policy_sha256 = source_policy_sha256
        self._token = os.urandom(32)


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


def _read_prefix(fd: int, size: int) -> bytes:
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
        os.lseek(fd, 0, os.SEEK_SET)
        return os.read(fd, size)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    finally:
        with suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)


def _darwin_cdhash_for_path(path: Path, fd: int) -> bytes:
    if not sys.platform.startswith("darwin") or _read_prefix(fd, 4) not in _MACHO_MAGICS:
        return b""
    try:
        process = subprocess.Popen(
            ("codesign", "-d", "-vvvv", os.fspath(path)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
            text=True,
        )
        stdout, stderr = process.communicate(timeout=10)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("trusted executable unavailable") from None
    if process.returncode != 0:
        raise RuntimeError("trusted executable unavailable")
    for line in (stdout + "\n" + stderr).splitlines():
        if line.startswith("CDHash="):
            value = line.removeprefix("CDHash=").strip()
            if len(value) == 40 and all(item in "0123456789abcdef" for item in value):
                return bytes.fromhex(value)
    raise RuntimeError("trusted executable unavailable")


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
            _darwin_cdhash=_darwin_cdhash_for_path(absolute, fd),
        )
    except BaseException:
        with suppress(OSError):
            os.close(fd)
        raise


def open_executable_handle_from_fd(
    path: Path,
    fd: int,
    *,
    darwin_cdhash: bytes | None = None,
) -> ExecutableHandle:
    absolute = Path(os.path.abspath(os.fspath(path)))
    try:
        duplicated = os.dup(fd)
        os.set_inheritable(duplicated, False)
        metadata = os.fstat(duplicated)
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    try:
        if not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) & 0o111 == 0:
            raise RuntimeError("trusted executable unavailable")
        return ExecutableHandle(
            _path=absolute,
            _fd=duplicated,
            _device=metadata.st_dev,
            _inode=metadata.st_ino,
            _mode=stat.S_IMODE(metadata.st_mode),
            _size=metadata.st_size,
            _mtime_ns=metadata.st_mtime_ns,
            _ctime_ns=metadata.st_ctime_ns,
            _sha256=_sha256_fd(duplicated),
            _darwin_cdhash=(
                _darwin_cdhash_for_path(absolute, duplicated)
                if darwin_cdhash is None
                else darwin_cdhash
            ),
        )
    except BaseException:
        with suppress(OSError):
            os.close(duplicated)
        raise


def prepare_verified_command(
    *,
    executable: ExecutableHandle,
    argv: tuple[str, ...],
    runtime: object,
    source_policy_sha256: str,
    native_spawn_bridge: ExecutableHandle | None = None,
) -> PreparedCommand:
    if type(executable) is not ExecutableHandle:
        raise RuntimeError("trusted executable unavailable")
    if native_spawn_bridge is not None and type(native_spawn_bridge) is not ExecutableHandle:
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
    executable.revalidate(require_named_identity=False)
    if native_spawn_bridge is not None:
        native_spawn_bridge.revalidate(require_named_identity=False)
        if sys.platform.startswith("darwin") and (
            len(executable._darwin_cdhash) != 20
            or len(native_spawn_bridge._darwin_cdhash) != 20
        ):
            raise RuntimeError("trusted executable unavailable")
    return PreparedCommand(
        executable=executable,
        argv=argv,
        native_spawn_bridge=native_spawn_bridge,
        runtime=runtime,
        source_policy_sha256=source_policy_sha256,
        _authority=_PREPARED_AUTHORITY,
    )


def _pipe() -> tuple[int, int]:
    if hasattr(os, "pipe2"):
        return cast(tuple[int, int], os.pipe2(os.O_CLOEXEC))
    read_fd, write_fd = os.pipe()
    os.set_inheritable(read_fd, False)
    os.set_inheritable(write_fd, False)
    return read_fd, write_fd


def _returncode_from_status(status: int) -> int:
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return -os.WTERMSIG(status)
    return 70


def _waitpid_deadline(pid: int, deadline: float) -> int | None:
    if pid <= 0:
        return None
    while time.monotonic() < deadline:
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == pid:
            return _returncode_from_status(status)
        time.sleep(0.01)
    return None


def _terminate_child_group(pid: int) -> None:
    if pid <= 0:
        return
    for selected_signal, seconds in ((signal.SIGTERM, 1.0), (signal.SIGKILL, 1.0)):
        with suppress(ProcessLookupError):
            os.killpg(pid, selected_signal)
        result = _waitpid_deadline(pid, time.monotonic() + seconds)
        if result is not None:
            return
    with suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)
    with suppress(ChildProcessError):
        os.waitpid(pid, 0)


def _collect_child(
    *,
    pid: int,
    stdout_fd: int,
    stderr_fd: int,
    output_limit: int,
    timeout_seconds: int,
) -> CommandResult:
    captured = {"stdout": bytearray(), "stderr": bytearray()}
    returncode: int | None = None
    deadline = time.monotonic() + timeout_seconds
    try:
        with selectors.DefaultSelector() as selector:
            for fd, name in ((stdout_fd, "stdout"), (stderr_fd, "stderr")):
                os.set_blocking(fd, False)
                selector.register(fd, selectors.EVENT_READ, name)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _terminate_child_group(pid)
                    raise TimeoutError("preflight command timeout")
                for key, _event in selector.select(min(remaining, 0.1)):
                    try:
                        chunk = os.read(key.fd, 16_384)
                    except BlockingIOError:
                        continue
                    if not chunk:
                        selector.unregister(key.fd)
                        os.close(key.fd)
                        continue
                    captured[key.data].extend(chunk)
                    if len(captured["stdout"]) + len(captured["stderr"]) > output_limit:
                        _terminate_child_group(pid)
                        raise RuntimeError("preflight command output too large")
                if returncode is None:
                    with suppress(ChildProcessError):
                        waited, status = os.waitpid(pid, os.WNOHANG)
                        if waited == pid:
                            returncode = _returncode_from_status(status)
            if returncode is None:
                while time.monotonic() < deadline:
                    with suppress(ChildProcessError):
                        waited, status = os.waitpid(pid, os.WNOHANG)
                        if waited == pid:
                            returncode = _returncode_from_status(status)
                            break
                    time.sleep(0.01)
                if returncode is None:
                    _terminate_child_group(pid)
                    raise TimeoutError("preflight command timeout")
        return CommandResult(
            returncode,
            captured["stdout"].decode("utf-8", "strict"),
            captured["stderr"].decode("utf-8", "strict"),
        )
    except UnicodeDecodeError as error:
        _terminate_child_group(pid)
        raise RuntimeError("preflight command output not utf-8") from error
    finally:
        for fd in (stdout_fd, stderr_fd):
            with suppress(OSError):
                os.close(fd)


def _execveat_child(fd: int, argv: tuple[str, ...], environment: dict[str, str]) -> Never:
    syscall_numbers = {"x86_64": 322, "aarch64": 281}
    syscall_number = syscall_numbers.get(os.uname().machine)
    if syscall_number is None:
        os._exit(126)
    if _read_prefix(fd, 2) == b"#!":
        os.set_inheritable(fd, True)
    argv_bytes = [item.encode("utf-8") for item in argv]
    env_bytes = [f"{key}={value}".encode() for key, value in environment.items()]
    argv_array = (ctypes.c_char_p * (len(argv_bytes) + 1))()
    env_array = (ctypes.c_char_p * (len(env_bytes) + 1))()
    for index, item in enumerate(argv_bytes):
        argv_array[index] = item
    for index, item in enumerate(env_bytes):
        env_array[index] = item
    libc = ctypes.CDLL(None, use_errno=True)
    result = libc.syscall(
        ctypes.c_long(syscall_number),
        ctypes.c_int(fd),
        ctypes.c_char_p(b""),
        ctypes.byref(argv_array),
        ctypes.byref(env_array),
        ctypes.c_int(0x1000),
    )
    if result != 0:
        os._exit(126)
    os._exit(127)


def _spawn_linux_execveat_child(
    *,
    prepared: PreparedCommand,
    environment: dict[str, str],
    output_limit: int,
    timeout_seconds: int,
) -> CommandResult:
    stdout_read, stdout_write = _pipe()
    stderr_read, stderr_write = _pipe()
    pid = os.fork()
    if pid == 0:
        try:
            with suppress(OSError):
                os.setpgid(0, 0)
            os.dup2(stdout_write, 1)
            os.dup2(stderr_write, 2)
            for fd in (stdout_read, stdout_write, stderr_read, stderr_write):
                with suppress(OSError):
                    if fd not in {1, 2}:
                        os.close(fd)
            _execveat_child(prepared._executable._fd, prepared._argv, environment)
        except BaseException:
            os._exit(126)
    os.close(stdout_write)
    os.close(stderr_write)
    try:
        return _collect_child(
            pid=pid,
            stdout_fd=stdout_read,
            stderr_fd=stderr_read,
            output_limit=output_limit,
            timeout_seconds=timeout_seconds,
        )
    except BaseException:
        _terminate_child_group(pid)
        raise


def _char_pointer_array(items: tuple[bytes, ...]) -> ctypes.Array[ctypes.c_char_p]:
    values = (ctypes.c_char_p * (len(items) + 1))()
    for index, item in enumerate(items):
        values[index] = item
    return values


def _load_native_bridge(bridge: ExecutableHandle) -> ctypes.CDLL:
    bridge.revalidate(require_named_identity=False)
    try:
        library = ctypes.CDLL(f"/dev/fd/{bridge._fd}")
    except OSError:
        raise RuntimeError("trusted executable unavailable") from None
    bridge.revalidate(require_named_identity=False)
    present = cast(Any, library.tuntun_preflight_spawn_bridge_present)
    present.argtypes = ()
    present.restype = ctypes.c_int
    if present() != 1:
        raise RuntimeError("trusted executable unavailable")
    return library


def _spawn_darwin_suspended_verified(
    *,
    prepared: PreparedCommand,
    environment: dict[str, str],
    output_limit: int,
    timeout_seconds: int,
) -> CommandResult:
    bridge = prepared._native_spawn_bridge
    if bridge is None:
        raise RuntimeError("trusted executable unavailable")
    prepared._executable.revalidate()
    bridge.revalidate()
    library = _load_native_bridge(bridge)
    start = cast(Any, library.tuntun_spawn_suspended_verified_start)
    start.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_char_p),
        ctypes.POINTER(ctypes.c_char_p),
        ctypes.POINTER(ctypes.c_uint8),
        ctypes.c_size_t,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
    )
    start.restype = ctypes.c_int

    stdout_read, stdout_write = _pipe()
    stderr_read, stderr_write = _pipe()
    pid_out = ctypes.c_int(-1)
    argv_array = _char_pointer_array(tuple(item.encode("utf-8") for item in prepared._argv))
    env_array = _char_pointer_array(
        tuple(f"{key}={value}".encode() for key, value in environment.items())
    )
    cdhash = prepared._executable._darwin_cdhash
    cdhash_array = (ctypes.c_uint8 * max(1, len(cdhash))).from_buffer_copy(cdhash or b"\x00")
    try:
        status = int(
            start(
                ctypes.c_int(prepared._executable._fd),
                ctypes.c_char_p(os.fsencode(prepared._executable._path)),
                argv_array,
                env_array,
                cdhash_array,
                ctypes.c_size_t(len(cdhash)),
                ctypes.c_int(stdout_write),
                ctypes.c_int(stderr_write),
                ctypes.byref(pid_out),
            )
        )
        os.close(stdout_write)
        os.close(stderr_write)
        stdout_write = -1
        stderr_write = -1
        if status != 0 or pid_out.value <= 0:
            raise RuntimeError("trusted executable unavailable")
        return _collect_child(
            pid=pid_out.value,
            stdout_fd=stdout_read,
            stderr_fd=stderr_read,
            output_limit=output_limit,
            timeout_seconds=timeout_seconds,
        )
    except BaseException:
        if pid_out.value > 0:
            _terminate_child_group(pid_out.value)
        raise
    finally:
        for fd in (stdout_read, stdout_write, stderr_read, stderr_write):
            with suppress(OSError):
                if fd >= 0:
                    os.close(fd)
        prepared._executable.revalidate()
        bridge.revalidate()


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
        type(key) is not str or type(value) is not str or "\x00" in key + value
        for key, value in environment.items()
    ):
        raise RuntimeError("trusted executable unavailable")
    if type(output_limit) is not int or not 1 <= output_limit <= 1_048_576:
        raise RuntimeError("trusted executable unavailable")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300:
        raise RuntimeError("trusted executable unavailable")
    try:
        if sys.platform.startswith("linux"):
            prepared._executable.revalidate(require_named_identity=False)
            result = _spawn_linux_execveat_child(
                prepared=prepared,
                environment=environment,
                output_limit=output_limit,
                timeout_seconds=timeout_seconds,
            )
            prepared._executable.revalidate(require_named_identity=False)
            return result
        if sys.platform.startswith("darwin"):
            return _spawn_darwin_suspended_verified(
                prepared=prepared,
                environment=environment,
                output_limit=output_limit,
                timeout_seconds=timeout_seconds,
            )
        raise RuntimeError("trusted executable unavailable")
    finally:
        prepared._executable.close()
        if prepared._native_spawn_bridge is not None:
            prepared._native_spawn_bridge.close()


__all__ = (
    "CommandResult",
    "ExecutableHandle",
    "PreparedCommand",
    "open_executable_handle",
    "open_executable_handle_from_fd",
    "prepare_verified_command",
    "spawn_verified",
)
