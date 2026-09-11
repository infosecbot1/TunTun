#!/usr/bin/env python3
"""Verify content-minimized Phase 1 physical POC evidence offline."""

from __future__ import annotations

import argparse
import os
import stat
from collections.abc import Sequence
from pathlib import Path

from tuntun_core.services.poc.phase1_evidence import (
    Phase1PocEvidenceError,
    verify_phase1_poc_evidence,
)

_MAX_EVIDENCE_BYTES = 262_144
_READ_FLAGS = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    parser.add_argument("--expected-source-commit", required=True)
    parser.add_argument("--expected-a05-evidence-sha256", required=True)
    parser.add_argument("--expected-capability-report-sha256", required=True)
    parser.add_argument("--expected-commissioning-state-sha256", required=True)
    parser.add_argument("--expected-runtime-inventory-sha256", required=True)
    parser.add_argument("--expected-wake-model-receipt-sha256", required=True)
    parser.add_argument("--expected-stop-model-receipt-sha256", required=True)
    parser.add_argument("--expected-vad-model-receipt-sha256", required=True)
    parser.add_argument("--require-accepted", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = verify_phase1_poc_evidence(
            _read_owner_evidence_file(Path(args.evidence)),
            expected_source_commit=args.expected_source_commit,
            expected_a05_evidence_sha256=args.expected_a05_evidence_sha256,
            expected_capability_report_sha256=args.expected_capability_report_sha256,
            expected_commissioning_state_sha256=(args.expected_commissioning_state_sha256),
            expected_runtime_inventory_sha256=args.expected_runtime_inventory_sha256,
            expected_wake_model_receipt_sha256=(args.expected_wake_model_receipt_sha256),
            expected_stop_model_receipt_sha256=(args.expected_stop_model_receipt_sha256),
            expected_vad_model_receipt_sha256=args.expected_vad_model_receipt_sha256,
            require_accepted=args.require_accepted,
        )
    except (OSError, Phase1PocEvidenceError):
        parser.exit(70, "phase1-poc-evidence-rejected\n")

    status = "gate-qualified-untrusted" if result.gate_qualified else "not-qualified-untrusted"
    print(f"phase1-poc-evidence={status}")
    return 0


def _read_owner_evidence_file(path: Path) -> bytes:
    fd: int | None = None
    try:
        before = path.stat(follow_symlinks=False)
        _require_owner_evidence_file(before)
        fd = os.open(path, _READ_FLAGS)
        opened = os.fstat(fd)
        _require_owner_evidence_file(opened)
        after = path.stat(follow_symlinks=False)
        _require_owner_evidence_file(after)
        if _file_identity(before) != _file_identity(opened):
            raise Phase1PocEvidenceError
        if _file_identity(opened) != _file_identity(after):
            raise Phase1PocEvidenceError
        raw = _read_exact_evidence(fd, opened.st_size)
        final = os.fstat(fd)
        if _file_identity(opened) != _file_identity(final):
            raise Phase1PocEvidenceError
        return raw
    except Phase1PocEvidenceError:
        raise
    except OSError:
        raise Phase1PocEvidenceError from None
    finally:
        if fd is not None:
            os.close(fd)


def _read_exact_evidence(fd: int, size: int) -> bytes:
    remaining = size
    chunks: list[bytes] = []
    while remaining:
        chunk = os.read(fd, min(remaining, 8192))
        if not chunk:
            raise Phase1PocEvidenceError
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _require_owner_evidence_file(value: os.stat_result) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or stat.S_IMODE(value.st_mode) != 0o600
        or value.st_uid != os.geteuid()
        or value.st_nlink != 1
        or not 1 <= value.st_size <= _MAX_EVIDENCE_BYTES
    ):
        raise Phase1PocEvidenceError


def _file_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        stat.S_IMODE(value.st_mode),
        value.st_uid,
        value.st_nlink,
        value.st_size,
        value.st_ctime_ns,
    )


if __name__ == "__main__":
    raise SystemExit(main())
