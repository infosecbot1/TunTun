from __future__ import annotations

import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any

from scripts.commission_release_target import commission_target
from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    signed_envelope_sha256,
)

QUALIFIED_DISTRIBUTABLE_ROLES = frozenset(
    {
        "source_archive",
        "python_wheels",
        "admin_assets",
        "reachy_package",
        "reachy_package_sha256",
        "reachy_package_manifest",
        "python_sbom",
        "npm_sbom",
        "license_inventory",
        "model_manifest",
        "provenance",
    }
)
REACHY_PACKAGE_ROLES = frozenset(
    {"reachy_package", "reachy_package_sha256", "reachy_package_manifest"}
)
MAX_ARTIFACTS = 128
MAX_ARTIFACT_SIZE = 4 * 1024 * 1024 * 1024
STREAM_BYTES = 1024 * 1024


@dataclass(frozen=True, slots=True)
class PreparedEvidenceTarget:
    qualification: SignedEvidence
    commissioning: SignedEvidence


def _safe_artifact_relative(path: str) -> PurePosixPath:
    if (
        not path
        or len(path) > 512
        or "\\" in path
        or any(ord(character) < 32 for character in path)
    ):
        raise RuntimeError("qualified artifact path invalid")
    relative = PurePosixPath(path)
    if relative.is_absolute() or relative.as_posix() != path:
        raise RuntimeError("qualified artifact path invalid")
    if any(part in {"", ".", ".."} for part in relative.parts):
        raise RuntimeError("qualified artifact path invalid")
    return relative


def _open_dir_component(parent_fd: int, name: str) -> int:
    try:
        fd = os.open(
            name,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
            dir_fd=parent_fd,
        )
    except OSError as error:
        raise RuntimeError("qualified artifact path invalid") from error
    opened = os.fstat(fd)
    if not stat.S_ISDIR(opened.st_mode):
        os.close(fd)
        raise RuntimeError("qualified artifact path invalid")
    return fd


def _frozen_digest_beneath(root_fd: int, relative: PurePosixPath) -> tuple[str, int]:
    parent_fd = os.dup(root_fd)
    leaf_fd: int | None = None
    try:
        for part in relative.parts[:-1]:
            next_fd = _open_dir_component(parent_fd, part)
            os.close(parent_fd)
            parent_fd = next_fd
        leaf = relative.parts[-1]
        try:
            named = os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False)
        except OSError as error:
            raise RuntimeError("qualified artifact path invalid") from error
        try:
            leaf_fd = os.open(
                leaf, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=parent_fd
            )
        except OSError as error:
            raise RuntimeError("qualified artifact path invalid") from error
        if not stat.S_ISREG(named.st_mode) or named.st_size > MAX_ARTIFACT_SIZE:
            raise RuntimeError("qualified artifact path invalid")
        hasher = sha256()
        opened = os.fstat(leaf_fd)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            raise RuntimeError("qualified artifact changed")
        identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        remaining = opened.st_size
        while remaining:
            chunk = os.read(leaf_fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("qualified artifact changed")
            hasher.update(chunk)
            remaining -= len(chunk)
        if os.read(leaf_fd, 1):
            raise RuntimeError("qualified artifact changed")
        final = os.fstat(leaf_fd)
        renamed = os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False)
        if (
            final.st_dev,
            final.st_ino,
            final.st_size,
            final.st_mtime_ns,
            final.st_ctime_ns,
        ) != identity or (renamed.st_dev, renamed.st_ino) != (opened.st_dev, opened.st_ino):
            raise RuntimeError("qualified artifact changed")
        return hasher.hexdigest(), opened.st_size
    finally:
        if leaf_fd is not None:
            os.close(leaf_fd)
        os.close(parent_fd)


def _frozen_digest(path: Path) -> tuple[str, int]:
    named = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(named.st_mode) or named.st_size > MAX_ARTIFACT_SIZE:
        raise RuntimeError("qualified artifact path invalid")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    hasher = sha256()
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            raise RuntimeError("qualified artifact changed")
        identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("qualified artifact changed")
            hasher.update(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("qualified artifact changed")
        final = os.fstat(fd)
        renamed = path.stat(follow_symlinks=False)
        if (
            final.st_dev,
            final.st_ino,
            final.st_size,
            final.st_mtime_ns,
            final.st_ctime_ns,
        ) != identity or (renamed.st_dev, renamed.st_ino) != (opened.st_dev, opened.st_ino):
            raise RuntimeError("qualified artifact changed")
        return hasher.hexdigest(), opened.st_size
    finally:
        os.close(fd)


def _validate_artifacts(artifacts: tuple[dict[str, Any], ...]) -> None:
    if not 1 <= len(artifacts) <= MAX_ARTIFACTS:
        raise RuntimeError("qualified artifact roles incomplete")
    roles = [item.get("role") for item in artifacts]
    role_set = set(roles)
    if not role_set >= REACHY_PACKAGE_ROLES:
        raise RuntimeError("Reachy artifact roles incomplete")
    if role_set != QUALIFIED_DISTRIBUTABLE_ROLES or len(roles) != len(role_set):
        raise RuntimeError("qualified artifact roles incomplete")
    paths = [item.get("path") for item in artifacts]
    if len(paths) != len(set(paths)):
        raise RuntimeError("qualified artifact paths duplicate")
    for item in artifacts:
        if not isinstance(item.get("role"), str) or not isinstance(item.get("path"), str):
            raise RuntimeError("qualified artifact path invalid")
        _safe_artifact_relative(item["path"])
        if re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))) is None:
            raise RuntimeError("qualified artifact mismatch")
        size = item.get("size")
        if type(size) is not int or not 0 <= size <= MAX_ARTIFACT_SIZE:
            raise RuntimeError("qualified artifact mismatch")


def qualify(candidate: Any, runner: Any, signer: EvidenceSigningService) -> SignedEvidence:
    if signer.purpose != "qualification":
        raise ValueError("qualification signer required")
    runner.assert_clean_frozen_commit(candidate.commit)
    first = runner.build_qualification(candidate, "qualification-a")
    second = runner.build_qualification(candidate, "qualification-b")
    if first.manifest != second.manifest or first.bytes_by_role != second.bytes_by_role:
        raise RuntimeError("qualification reproducibility mismatch")
    artifacts = tuple(
        sorted((dict(item) for item in first.artifacts), key=lambda item: item["role"])
    )
    _validate_artifacts(artifacts)
    payload = {
        "schema_version": "tuntun.qualification-artifact-manifest.v1",
        "candidate_version": candidate.version,
        "commit": candidate.commit,
        "source_date_epoch": candidate.source_date_epoch,
        "reproducibility": {
            "build_count": 2,
            "identical": True,
            "manifest_sha256": sha256(canonical(artifacts)).hexdigest(),
        },
        "artifacts": artifacts,
    }
    return signer.sign(payload)


def open_qualified_artifacts(
    envelope: SignedEvidence,
    schema: dict[str, Any],
    registry: SignerRegistry,
    now: Any,
    root: Path,
) -> SimpleNamespace:
    payload = open_signed_evidence(envelope, schema, registry, "qualification", now)
    reproducibility = payload["reproducibility"]
    if reproducibility["build_count"] != 2 or not reproducibility["identical"]:
        raise RuntimeError("qualification reproducibility missing")
    artifacts = tuple(dict(item) for item in payload["artifacts"])
    _validate_artifacts(artifacts)
    resolved_root = Path(root).resolve(strict=True)
    root_fd = os.open(
        resolved_root,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    role_paths: dict[str, Path] = {}
    try:
        for item in artifacts:
            relative = _safe_artifact_relative(item["path"])
            path = resolved_root.joinpath(*relative.parts)
            actual_sha256, actual_size = _frozen_digest_beneath(root_fd, relative)
            if actual_size != item["size"] or actual_sha256 != item["sha256"]:
                raise RuntimeError("qualified artifact mismatch")
            role_paths[item["role"]] = path
    finally:
        os.close(root_fd)
    return SimpleNamespace(
        payload=payload,
        artifacts=artifacts,
        role_paths=role_paths,
        sha256=signed_envelope_sha256(envelope),
    )


def prepare_evidence_target(
    candidate: Any,
    runner: Any,
    qualification_signer: EvidenceSigningService,
    commissioning_signer: EvidenceSigningService,
    scanner_identities: Mapping[str, tuple[str, ...]],
    scan_targets: Mapping[str, str],
    valid_until: Any,
) -> PreparedEvidenceTarget:
    qualification = qualify(candidate, runner, qualification_signer)
    qualification_sha = signed_envelope_sha256(qualification)
    commissioning = commission_target(
        runner,
        commissioning_signer,
        scanner_identities,
        scan_targets,
        valid_until,
        qualification_sha,
    )
    runner.install_evidence_pending_exact_bytes(
        qualification, commissioning, expected_manifest_sha256=qualification_sha
    )
    runner.verify_evidence_pending_install(
        qualification, commissioning, expected_manifest_sha256=qualification_sha
    )
    return PreparedEvidenceTarget(qualification, commissioning)
