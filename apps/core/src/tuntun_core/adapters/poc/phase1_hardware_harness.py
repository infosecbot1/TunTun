"""Concrete environment and filesystem boundaries for the Phase 1 POC harness."""

from __future__ import annotations

import asyncio
import os
import secrets
import stat
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import cast

from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_core.services.poc.phase1_hardware_harness import (
    Phase1PocCollectorReportV1,
    Phase1PocHardwareCollector,
    Phase1PocHardwareHarnessError,
    Phase1PocHardwareObservations,
    Phase1PocRunJournalV1,
    observations_from_phase1_poc_journal_report,
)

REACHY_HARDWARE_OPT_IN_ENV = "TUNTUN_ALLOW_REACHY_HARDWARE"
PHASE1_POC_HARDWARE_OPT_IN_ENV = "TUNTUN_PHASE1_POC_HARDWARE"
PHASE1_POC_TRUSTED_PREREQUISITES_ENV = "TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES"
_EXPECTED_GATE_VALUE = "1"
_MAX_EVIDENCE_BYTES = 262_144
_MAX_OWNER_PRIVATE_INPUT_BYTES = 262_144
_OWNER_ONLY_MODE = 0o600
_UNSAFE_DIRECTORY_MODE_BITS = 0o022
_WRITE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0)
_READ_FLAGS = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
_DIRECTORY_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_DIRECTORY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_OUTPUT_TEMP_ATTEMPTS = 16
_CONTROL_FLOW_EXCEPTIONS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)


def require_phase1_poc_hardware_gate(environ: Mapping[str, str] | None = None) -> None:
    source = os.environ if environ is None else environ
    if (
        source.get(REACHY_HARDWARE_OPT_IN_ENV) != _EXPECTED_GATE_VALUE
        or source.get(PHASE1_POC_HARDWARE_OPT_IN_ENV) != _EXPECTED_GATE_VALUE
        or source.get(PHASE1_POC_TRUSTED_PREREQUISITES_ENV) != _EXPECTED_GATE_VALUE
    ):
        raise Phase1PocHardwareHarnessError("phase1-poc-hardware-gate-denied")


def write_owner_only_phase1_poc_evidence(path: object, raw: bytes) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_EVIDENCE_BYTES:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")
    output_path = _coerce_public_path(path, error_code="phase1-poc-output-rejected")
    fd: int | None = None
    temp_path: Path | None = None
    removable_final_identity: tuple[int, int] | None = None
    try:
        _require_owner_private_path_boundary(
            output_path,
            error_code="phase1-poc-output-rejected",
        )
        _require_absent_output_path(output_path)
        fd, temp_path = _open_owner_private_output_temp(output_path)
        opened = os.fstat(fd)
        _require_owner_private_output_node(opened, expected_size=0, expected_nlink=1)
        _write_all(fd, raw)
        os.fsync(fd)
        written = os.fstat(fd)
        _require_owner_private_output_node(
            written,
            expected_size=len(raw),
            expected_nlink=1,
        )
        temp_identity = _node_identity(written)
        fd_to_close = fd
        fd = None
        _close_fd(fd_to_close, error_code="phase1-poc-output-rejected")

        _require_owner_private_path_boundary(
            output_path,
            error_code="phase1-poc-output-rejected",
        )
        _require_absent_output_path(output_path)
        removable_final_identity = temp_identity
        try:
            os.link(temp_path, output_path, follow_symlinks=False)
        except FileExistsError:
            raise Phase1PocHardwareHarnessError("phase1-poc-output-exists") from None
        linked = output_path.stat(follow_symlinks=False)
        temp = temp_path.stat(follow_symlinks=False)
        _require_owner_private_output_node(
            linked,
            expected_size=len(raw),
            expected_nlink=2,
        )
        _require_owner_private_output_node(
            temp,
            expected_size=len(raw),
            expected_nlink=2,
        )
        if _node_identity(linked) != temp_identity or _node_identity(temp) != temp_identity:
            raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")
        _require_owner_private_path_boundary(
            output_path,
            error_code="phase1-poc-output-rejected",
        )
        _fsync_owner_private_directory(output_path.parent)
        temp_path.unlink()
        temp_path = None
        final = output_path.stat(follow_symlinks=False)
        _require_owner_private_output_node(
            final,
            expected_size=len(raw),
            expected_nlink=1,
        )
    except Phase1PocHardwareHarnessError:
        _cleanup_failed_output(
            temp_path=temp_path,
            output_path=output_path,
            removable_final_identity=removable_final_identity,
        )
        raise
    except OSError:
        _cleanup_failed_output(
            temp_path=temp_path,
            output_path=output_path,
            removable_final_identity=removable_final_identity,
        )
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
    finally:
        if fd is not None:
            fd_to_close = fd
            fd = None
            try:
                _close_fd(fd_to_close, error_code="phase1-poc-output-rejected")
            except Phase1PocHardwareHarnessError:
                _cleanup_failed_output(
                    temp_path=temp_path,
                    output_path=output_path,
                    removable_final_identity=removable_final_identity,
                )
                raise


def read_owner_only_phase1_poc_artifact(
    path: object,
    *,
    expected_sha256: str,
    max_bytes: int = _MAX_OWNER_PRIVATE_INPUT_BYTES,
) -> bytes:
    if not _is_sha256(expected_sha256) or type(max_bytes) is not int or max_bytes <= 0:
        raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")
    artifact_path = _coerce_public_path(
        path,
        error_code="phase1-poc-owner-private-input-rejected",
    )
    fd: int | None = None
    try:
        _require_owner_private_path_boundary(
            artifact_path,
            error_code="phase1-poc-owner-private-input-rejected",
        )
        before = artifact_path.stat(follow_symlinks=False)
        _require_owner_private_artifact(before, max_bytes=max_bytes)
        fd = os.open(artifact_path, _READ_FLAGS)
        opened = os.fstat(fd)
        _require_owner_private_artifact(opened, max_bytes=max_bytes)
        after = artifact_path.stat(follow_symlinks=False)
        _require_owner_private_path_boundary(
            artifact_path,
            error_code="phase1-poc-owner-private-input-rejected",
        )
        _require_owner_private_artifact(after, max_bytes=max_bytes)
        if _artifact_identity(before) != _artifact_identity(opened):
            raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")
        if _artifact_identity(opened) != _artifact_identity(after):
            raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")
        raw = _read_exact(fd, opened.st_size)
        final = os.fstat(fd)
        if _artifact_identity(opened) != _artifact_identity(final):
            raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")
    except Phase1PocHardwareHarnessError:
        raise
    except OSError:
        raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected") from None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                raise Phase1PocHardwareHarnessError(
                    "phase1-poc-owner-private-input-rejected"
                ) from None
    if sha256(raw).hexdigest() != expected_sha256:
        raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")
    return raw


def build_phase1_poc_hardware_collector() -> Phase1PocHardwareCollector:
    raise Phase1PocHardwareHarnessError("phase1-poc-hardware-collector-unavailable")


def build_owner_private_phase1_poc_hardware_collector(
    *,
    run_journal_path: object,
    expected_run_journal_sha256: str,
    collector_report_path: object,
    expected_collector_report_sha256: str,
) -> Phase1PocHardwareCollector:
    return _OwnerPrivateArtifactCollector(
        run_journal_path=_coerce_public_path(
            run_journal_path,
            error_code="phase1-poc-owner-private-input-rejected",
        ),
        expected_run_journal_sha256=expected_run_journal_sha256,
        collector_report_path=_coerce_public_path(
            collector_report_path,
            error_code="phase1-poc-owner-private-input-rejected",
        ),
        expected_collector_report_sha256=expected_collector_report_sha256,
    )


@dataclass(frozen=True, slots=True)
class _OwnerPrivateArtifactCollector:
    run_journal_path: Path
    expected_run_journal_sha256: str
    collector_report_path: Path
    expected_collector_report_sha256: str

    def collect(self) -> Phase1PocHardwareObservations:
        try:
            journal_raw = read_owner_only_phase1_poc_artifact(
                self.run_journal_path,
                expected_sha256=self.expected_run_journal_sha256,
            )
            report_raw = read_owner_only_phase1_poc_artifact(
                self.collector_report_path,
                expected_sha256=self.expected_collector_report_sha256,
            )
            journal = parse_contract_json(
                Phase1PocRunJournalV1,
                journal_raw,
                max_bytes=_MAX_OWNER_PRIVATE_INPUT_BYTES,
                require_canonical=True,
            )
            report = parse_contract_json(
                Phase1PocCollectorReportV1,
                report_raw,
                max_bytes=_MAX_OWNER_PRIVATE_INPUT_BYTES,
                require_canonical=True,
            )
            return observations_from_phase1_poc_journal_report(
                journal,
                report,
                run_journal_sha256=sha256(journal_raw).hexdigest(),
            )
        except (ContractParseError, Phase1PocHardwareHarnessError, TypeError, ValueError):
            raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected") from None


def _write_all(fd: int, raw: bytes) -> None:
    written = 0
    while written < len(raw):
        count = os.write(fd, raw[written:])
        if not 1 <= count <= len(raw) - written:
            raise OSError("short evidence write")
        written += count


def _open_owner_private_output_temp(output_path: Path) -> tuple[int, Path]:
    parent = output_path.parent
    for _attempt in range(_OUTPUT_TEMP_ATTEMPTS):
        temp_path = parent / f".{output_path.name}.tmp-{secrets.token_hex(16)}"
        try:
            fd = os.open(temp_path, _WRITE_FLAGS, _OWNER_ONLY_MODE)
        except FileExistsError:
            continue
        except OSError:
            raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
        return fd, temp_path
    raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")


def _require_absent_output_path(path: Path) -> None:
    try:
        existing = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return
    except OSError:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
    if stat.S_ISLNK(existing.st_mode):
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")
    raise Phase1PocHardwareHarnessError("phase1-poc-output-exists")


def _require_owner_private_output_node(
    value: os.stat_result,
    *,
    expected_size: int,
    expected_nlink: int,
) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or stat.S_IMODE(value.st_mode) != _OWNER_ONLY_MODE
        or value.st_uid != os.geteuid()
        or value.st_nlink != expected_nlink
        or value.st_size != expected_size
    ):
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")


def _close_fd(fd: int, *, error_code: str) -> None:
    try:
        os.close(fd)
    except OSError:
        raise Phase1PocHardwareHarnessError(error_code) from None


def _fsync_owner_private_directory(path: Path) -> None:
    fd: int | None = None
    try:
        _require_owner_private_directory(
            path.stat(follow_symlinks=False),
            error_code="phase1-poc-output-rejected",
        )
        fd = os.open(path, _DIRECTORY_FLAGS)
        opened = os.fstat(fd)
        _require_owner_private_directory(
            opened,
            error_code="phase1-poc-output-rejected",
        )
        os.fsync(fd)
    except Phase1PocHardwareHarnessError:
        raise
    except OSError:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
    finally:
        if fd is not None:
            fd_to_close = fd
            fd = None
            _close_fd(fd_to_close, error_code="phase1-poc-output-rejected")


def _cleanup_failed_output(
    *,
    temp_path: Path | None,
    output_path: Path,
    removable_final_identity: tuple[int, int] | None,
) -> None:
    if removable_final_identity is not None:
        _unlink_if_same_identity(output_path, removable_final_identity)
    if temp_path is not None:
        with suppress(OSError):
            temp_path.unlink()


def _unlink_if_same_identity(path: Path, identity: tuple[int, int]) -> None:
    try:
        value = path.stat(follow_symlinks=False)
    except OSError:
        return
    if _node_identity(value) != identity:
        return
    with suppress(OSError):
        path.unlink()


def _read_exact(fd: int, size: int) -> bytes:
    remaining = size
    chunks: list[bytes] = []
    while remaining:
        chunk = os.read(fd, min(remaining, 8192))
        if not chunk:
            raise OSError("short artifact read")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _require_owner_private_artifact(value: os.stat_result, *, max_bytes: int) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or stat.S_IMODE(value.st_mode) != _OWNER_ONLY_MODE
        or value.st_uid != os.geteuid()
        or value.st_nlink != 1
        or not 1 <= value.st_size <= max_bytes
    ):
        raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected")


def _coerce_public_path(value: object, *, error_code: str) -> Path:
    try:
        raw_path = os.fspath(cast(str | bytes | os.PathLike[str] | os.PathLike[bytes], value))
        if type(raw_path) is not str:
            raise TypeError
        return Path(raw_path)
    except _CONTROL_FLOW_EXCEPTIONS:
        raise
    except BaseException:
        raise Phase1PocHardwareHarnessError(error_code) from None


def _require_owner_private_path_boundary(path: Path, *, error_code: str) -> None:
    if not path.is_absolute() or any(part == ".." for part in path.parts):
        raise Phase1PocHardwareHarnessError(error_code)
    current = Path(path.anchor)
    ancestor_parts = path.parts[1:-1]
    try:
        _require_owner_private_directory(current.lstat(), error_code=error_code)
        for part in ancestor_parts:
            current = current / part
            _require_owner_private_directory(current.lstat(), error_code=error_code)
    except Phase1PocHardwareHarnessError:
        raise
    except OSError:
        raise Phase1PocHardwareHarnessError(error_code) from None


def _require_owner_private_directory(value: os.stat_result, *, error_code: str) -> None:
    mode = stat.S_IMODE(value.st_mode)
    if (
        stat.S_ISLNK(value.st_mode)
        or not stat.S_ISDIR(value.st_mode)
        or value.st_uid not in (0, os.geteuid())
        or mode & _UNSAFE_DIRECTORY_MODE_BITS
    ):
        raise Phase1PocHardwareHarnessError(error_code)


def _node_identity(value: os.stat_result) -> tuple[int, int]:
    return (value.st_dev, value.st_ino)


def _artifact_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        stat.S_IMODE(value.st_mode),
        value.st_uid,
        value.st_nlink,
        value.st_size,
        value.st_ctime_ns,
    )


def _is_sha256(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


__all__ = [
    "PHASE1_POC_HARDWARE_OPT_IN_ENV",
    "PHASE1_POC_TRUSTED_PREREQUISITES_ENV",
    "REACHY_HARDWARE_OPT_IN_ENV",
    "build_owner_private_phase1_poc_hardware_collector",
    "build_phase1_poc_hardware_collector",
    "read_owner_only_phase1_poc_artifact",
    "require_phase1_poc_hardware_gate",
    "write_owner_only_phase1_poc_evidence",
]
