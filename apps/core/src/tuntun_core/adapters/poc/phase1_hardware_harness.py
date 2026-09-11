"""Concrete environment and filesystem boundaries for the Phase 1 POC harness."""

from __future__ import annotations

import os
import stat
from collections.abc import Mapping
from pathlib import Path

from tuntun_core.services.poc.phase1_hardware_harness import (
    Phase1PocHardwareCollector,
    Phase1PocHardwareHarnessError,
)

REACHY_HARDWARE_OPT_IN_ENV = "TUNTUN_ALLOW_REACHY_HARDWARE"
PHASE1_POC_HARDWARE_OPT_IN_ENV = "TUNTUN_PHASE1_POC_HARDWARE"
PHASE1_POC_TRUSTED_PREREQUISITES_ENV = "TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES"
_EXPECTED_GATE_VALUE = "1"
_MAX_EVIDENCE_BYTES = 262_144
_OWNER_ONLY_MODE = 0o600
_WRITE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0)


def require_phase1_poc_hardware_gate(environ: Mapping[str, str] | None = None) -> None:
    source = os.environ if environ is None else environ
    if (
        source.get(REACHY_HARDWARE_OPT_IN_ENV) != _EXPECTED_GATE_VALUE
        or source.get(PHASE1_POC_HARDWARE_OPT_IN_ENV) != _EXPECTED_GATE_VALUE
        or source.get(PHASE1_POC_TRUSTED_PREREQUISITES_ENV) != _EXPECTED_GATE_VALUE
    ):
        raise Phase1PocHardwareHarnessError("phase1-poc-hardware-gate-denied")


def write_owner_only_phase1_poc_evidence(path: Path, raw: bytes) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_EVIDENCE_BYTES:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")
    fd: int | None = None
    try:
        fd = os.open(path, _WRITE_FLAGS, _OWNER_ONLY_MODE)
    except FileExistsError:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-exists") from None
    except OSError:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
    try:
        opened = os.fstat(fd)
        if (
            not stat.S_ISREG(opened.st_mode)
            or stat.S_IMODE(opened.st_mode) != _OWNER_ONLY_MODE
            or opened.st_uid != os.geteuid()
            or opened.st_nlink != 1
        ):
            raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected")
        _write_all(fd, raw)
        os.fsync(fd)
    except OSError:
        raise Phase1PocHardwareHarnessError("phase1-poc-output-rejected") from None
    finally:
        if fd is not None:
            os.close(fd)


def build_phase1_poc_hardware_collector() -> Phase1PocHardwareCollector:
    raise Phase1PocHardwareHarnessError("phase1-poc-hardware-collector-unavailable")


def _write_all(fd: int, raw: bytes) -> None:
    written = 0
    while written < len(raw):
        count = os.write(fd, raw[written:])
        if not 1 <= count <= len(raw) - written:
            raise OSError("short evidence write")
        written += count


__all__ = [
    "PHASE1_POC_HARDWARE_OPT_IN_ENV",
    "PHASE1_POC_TRUSTED_PREREQUISITES_ENV",
    "REACHY_HARDWARE_OPT_IN_ENV",
    "build_phase1_poc_hardware_collector",
    "require_phase1_poc_hardware_gate",
    "write_owner_only_phase1_poc_evidence",
]
