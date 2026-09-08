from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Final, cast

import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import JSONValue, parse_bounded_json_value
from tuntun_core.config.loader import YamlValue, parse_bounded_strict_yaml
from tuntun_core.config.secure_paths import (
    _require_no_unsafe_acl,
    absolute_lexical_path,
    open_trusted_directory,
)

_READ_FLAGS: Final = os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW
_READ_CHUNK_BYTES: Final = 65_536
_MAX_CONTROL_BYTES: Final = 1_048_576


def _stable_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _require_safe_control(
    descriptor: int,
    opened: os.stat_result,
    named: os.stat_result,
    *,
    parent_device: int,
    max_bytes: int,
) -> None:
    owner = opened.st_uid
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        or opened.st_dev != parent_device
        or opened.st_nlink != 1
        or owner not in {0, os.geteuid()}
        or stat.S_IMODE(opened.st_mode) & 0o022
        or not 1 <= opened.st_size <= max_bytes
    ):
        raise PermissionError("unsafe control file")
    _require_no_unsafe_acl(descriptor, "unsafe control file")


def read_frozen_control(path: Path, *, max_bytes: int) -> bytes:
    # ``Path(...)`` returns the platform-specific concrete subclass
    # (``PosixPath`` on macOS/Linux), so an exact-type check rejects every
    # normal caller.  Keep the boundary typed while accepting pathlib's
    # supported concrete implementations.
    if not isinstance(path, Path):
        raise TypeError("control path must be a Path")
    if type(max_bytes) is not int or not 1 <= max_bytes <= _MAX_CONTROL_BYTES:
        raise ValueError("invalid control byte limit")
    absolute = absolute_lexical_path(path)
    try:
        with open_trusted_directory(absolute.parent) as parent:
            parent.revalidate()
            descriptor = os.open(absolute.name, _READ_FLAGS, dir_fd=parent.fd)
            try:
                before = os.fstat(descriptor)
                named_before = os.stat(absolute.name, dir_fd=parent.fd, follow_symlinks=False)
                _require_safe_control(
                    descriptor,
                    before,
                    named_before,
                    parent_device=parent.device,
                    max_bytes=max_bytes,
                )
                chunks: list[bytes] = []
                total = 0
                while total < before.st_size:
                    chunk = os.read(
                        descriptor,
                        min(_READ_CHUNK_BYTES, before.st_size - total),
                    )
                    if not chunk:
                        raise PermissionError("control file changed during read")
                    chunks.append(chunk)
                    total += len(chunk)
                if os.read(descriptor, 1):
                    raise PermissionError("control file changed during read")
                after = os.fstat(descriptor)
                named_after = os.stat(absolute.name, dir_fd=parent.fd, follow_symlinks=False)
                parent.revalidate()
                _require_safe_control(
                    descriptor,
                    after,
                    named_after,
                    parent_device=parent.device,
                    max_bytes=max_bytes,
                )
                if (
                    total != before.st_size
                    or _stable_identity(before) != _stable_identity(after)
                    or _stable_identity(after) != _stable_identity(named_after)
                ):
                    raise PermissionError("control file changed during read")
                return b"".join(chunks)
            finally:
                os.close(descriptor)
    except (PermissionError, ValueError):
        raise
    except OSError:
        raise PermissionError("unsafe control file") from None


def parse_control_json(
    path: Path,
    *,
    max_bytes: int,
    require_canonical: bool,
) -> JSONValue:
    raw = read_frozen_control(path, max_bytes=max_bytes)
    return parse_control_json_bytes(
        raw,
        max_bytes=max_bytes,
        require_canonical=require_canonical,
    )


def parse_control_json_bytes(
    raw: bytes,
    *,
    max_bytes: int,
    require_canonical: bool,
) -> JSONValue:
    if type(require_canonical) is not bool:
        raise TypeError("canonical control flag must be an exact bool")
    value = parse_bounded_json_value(
        raw,
        max_bytes=max_bytes,
        max_depth=32,
        max_containers=4_096,
        max_structure_tokens=16_384,
    )
    if require_canonical:
        canonical = rfc8785.dumps(cast(Rfc8785Value, value))
        if raw not in {canonical, canonical + b"\n"}:
            raise ValueError("control JSON is not canonical")
    return value


def parse_control_yaml(path: Path, *, max_bytes: int) -> YamlValue:
    raw = read_frozen_control(path, max_bytes=max_bytes)
    return parse_bounded_strict_yaml(
        raw,
        max_bytes=max_bytes,
        max_events=16_384,
        max_depth=32,
    )


__all__ = (
    "parse_control_json",
    "parse_control_json_bytes",
    "parse_control_yaml",
    "read_frozen_control",
)
