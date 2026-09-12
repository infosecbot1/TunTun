"""Descriptor-relative atomic root publication primitives."""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import sys
from typing import Final


class AtomicExchangeUnavailable(RuntimeError):
    """Atomic directory publication is unavailable or failed closed."""

    def __init__(self) -> None:
        super().__init__("local-inference-atomic-exchange-unavailable")


_MACOS_RENAME_SWAP: Final = 0x00000002
_MACOS_RENAME_EXCL: Final = 0x00000004
_LINUX_RENAME_NOREPLACE: Final = 1
_LINUX_RENAME_EXCHANGE: Final = 2
_LINUX_RENAMEAT2_SYSCALLS: Final = {
    "x86_64": 316,
    "amd64": 316,
    "aarch64": 276,
    "arm64": 276,
    "i386": 353,
    "i686": 353,
}


def atomic_publish_new_root(parent_fd: int, stage_name: str, final_name: str) -> None:
    """Atomically rename stage to final only when final does not exist."""

    _atomic_rename(
        parent_fd,
        stage_name,
        final_name,
        linux_flag=_LINUX_RENAME_NOREPLACE,
        macos_flag=_MACOS_RENAME_EXCL,
    )


def atomic_exchange_roots(parent_fd: int, final_name: str, stage_name: str) -> None:
    """Atomically exchange the final root and staged root under one parent fd."""

    _atomic_rename(
        parent_fd,
        final_name,
        stage_name,
        linux_flag=_LINUX_RENAME_EXCHANGE,
        macos_flag=_MACOS_RENAME_SWAP,
    )


def _atomic_rename(
    parent_fd: int,
    old_name: str,
    new_name: str,
    *,
    linux_flag: int,
    macos_flag: int,
) -> None:
    if type(parent_fd) is not int or parent_fd < 0:
        raise AtomicExchangeUnavailable()
    old_name_bytes = _require_component_bytes(old_name)
    new_name_bytes = _require_component_bytes(new_name)
    if sys.platform == "darwin":
        _renameatx_np(parent_fd, old_name_bytes, new_name_bytes, macos_flag)
        return
    if sys.platform.startswith("linux"):
        _renameat2(parent_fd, old_name_bytes, new_name_bytes, linux_flag)
        return
    raise AtomicExchangeUnavailable()


def _require_component_bytes(value: object) -> bytes:
    if type(value) is not str or value in {"", ".", ".."} or "/" in value or "\x00" in value:
        raise AtomicExchangeUnavailable()
    return os.fsencode(value)


def _renameatx_np(parent_fd: int, old_name: bytes, new_name: bytes, flags: int) -> None:
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        renameatx_np = libc.renameatx_np
    except (AttributeError, OSError):
        raise AtomicExchangeUnavailable() from None
    renameatx_np.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    renameatx_np.restype = ctypes.c_int
    result = renameatx_np(
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(old_name),
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(new_name),
        ctypes.c_uint(flags),
    )
    _require_success(result)


def _renameat2(parent_fd: int, old_name: bytes, new_name: bytes, flags: int) -> None:
    syscall_number = _LINUX_RENAMEAT2_SYSCALLS.get(platform.machine().lower())
    if syscall_number is None:
        raise AtomicExchangeUnavailable()
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        syscall = libc.syscall
    except (AttributeError, OSError):
        raise AtomicExchangeUnavailable() from None
    syscall.restype = ctypes.c_long
    result = syscall(
        ctypes.c_long(syscall_number),
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(old_name),
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(new_name),
        ctypes.c_uint(flags),
    )
    _require_success(result)


def _require_success(result: int) -> None:
    if result == 0:
        return
    err = ctypes.get_errno()
    if err in {0, errno.ENOSYS, errno.ENOTSUP, errno.EINVAL, errno.EPERM, errno.EXDEV}:
        raise AtomicExchangeUnavailable() from None
    raise AtomicExchangeUnavailable() from None
