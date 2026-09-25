from __future__ import annotations

import hashlib
import os
import re
import stat
from collections.abc import Mapping
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    parse_control_json_bytes,
    signed_envelope_sha256,
)

COMMANDS = {
    "process_tree": ("ps", "-axo", "pid=,ppid=,uid=,comm="),
    "dns": ("scutil", "--dns"),
    "listeners": ("lsof", "-nP", "-iTCP", "-sTCP:LISTEN"),
    "sockets": ("lsof", "-nP", "-i"),
}
PACKET_FACT_COMMAND = ("/usr/sbin/tcpdump", "-q", "-n", "-tt", "-l")
HARDWARE_ID_COMMAND = ("ioreg", "-rd1", "-c", "IOPlatformExpertDevice")
BOOT_ID_COMMAND = ("sysctl", "-n", "kern.boottime")
DEFAULT_RUNTIME_ROOT = Path.home() / "Library/Application Support/Tuntun/runtime"
DEFAULT_CONFIG_ROOT = Path.home() / "Library/Application Support/Tuntun/config"
STREAM_BYTES = 1024 * 1024
MAX_CONFIG_FILES = 100_000
MAX_CONTROL_BYTES = 1_048_576
INSTALLED_RELEASE_RECORD_SUFFIX = ".installed-release.json"


def _read_frozen_bytes(path: Path, limit: int = MAX_CONTROL_BYTES) -> bytes:
    named = path.stat(follow_symlinks=False)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_size > limit
            or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise RuntimeError("target control file invalid")
        identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        chunks = []
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("target control file changed")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("target control file changed")
        after = os.fstat(fd)
        named_after = path.stat(follow_symlinks=False)
        if (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ) != identity or (named_after.st_dev, named_after.st_ino) != (after.st_dev, after.st_ino):
            raise RuntimeError("target control file changed")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _hash_frozen_file(path: Path, relative: bytes, digest: Any) -> None:
    named = path.stat(follow_symlinks=False)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (
            named.st_dev,
            named.st_ino,
        ):
            raise RuntimeError("target config file invalid")
        identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        digest.update(
            len(relative).to_bytes(4, "big") + relative + opened.st_size.to_bytes(8, "big")
        )
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("target config file changed")
            digest.update(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("target config file changed")
        after = os.fstat(fd)
        named_after = path.stat(follow_symlinks=False)
        if (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ) != identity or (named_after.st_dev, named_after.st_ino) != (after.st_dev, after.st_ino):
            raise RuntimeError("target config file changed")
    finally:
        os.close(fd)


def _tree_sha256(root: Path) -> str:
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError("target config root invalid")
    paths = []
    for path in root.rglob("*"):
        paths.append(path)
        if len(paths) > MAX_CONFIG_FILES:
            raise RuntimeError("target config entry limit")
    paths.sort(key=lambda item: item.relative_to(root).as_posix())
    digest = hashlib.sha256()
    for path in paths:
        if path.is_symlink():
            raise RuntimeError("target config symlink forbidden")
        if path.is_file():
            _hash_frozen_file(path, path.relative_to(root).as_posix().encode("utf-8"), digest)
        elif not path.is_dir():
            raise RuntimeError("target config special file forbidden")
    return digest.hexdigest()


def _platform_uuid(raw: str) -> str:
    match = re.search(r'"IOPlatformUUID"\s*=\s*"([0-9A-Fa-f-]{36})"', raw)
    if match is None:
        raise RuntimeError("single target platform UUID required")
    return match.group(1).lower()


def _leaf_sha256(raw: str) -> str:
    match = re.search(r"(?:sha256 )?Fingerprint=([0-9A-Fa-f:]{95})", raw, re.IGNORECASE)
    if match is None:
        raise RuntimeError("target core leaf fingerprint required")
    value = match.group(1).replace(":", "").lower()
    if len(value) != 64:
        raise RuntimeError("target core leaf fingerprint required")
    return value


def _installed_binding(
    runtime_root: Path,
    config_root: Path,
    runner: Any,
    commissioning: Mapping[str, Any],
) -> dict[str, Any]:
    releases = (runtime_root / "releases").resolve(strict=True)
    current_link = runtime_root / "current"
    if not current_link.is_symlink():
        raise RuntimeError("installed release link invalid")
    current = current_link.resolve(strict=True)
    if current == releases or not current.is_relative_to(releases) or not current.is_dir():
        raise RuntimeError("installed release link invalid")
    manifest_path = current.with_name(current.name + INSTALLED_RELEASE_RECORD_SUFFIX)
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise RuntimeError("installed release manifest invalid")
    manifest_bytes = _read_frozen_bytes(manifest_path)
    manifest = parse_control_json_bytes(manifest_bytes, max_bytes=65_536, require_canonical=True)
    if (
        set(manifest) != {"schema_version", "version", "commit", "installed_artifact_sha256"}
        or manifest["schema_version"] != "tuntun.installed-release.v1"
    ):
        raise RuntimeError("installed release manifest invalid")
    if (
        re.fullmatch(r"[A-Za-z0-9._-]{1,64}", manifest["version"]) is None
        or re.fullmatch(r"[0-9a-f]{40}", manifest["commit"]) is None
        or re.fullmatch(r"[0-9a-f]{64}", manifest["installed_artifact_sha256"]) is None
    ):
        raise RuntimeError("installed release manifest invalid")
    hardware_uuid = _platform_uuid(runner.run_checked(HARDWARE_ID_COMMAND).stdout)
    hardware_sha256 = hashlib.sha256(hardware_uuid.encode("ascii")).hexdigest()
    runner.require_target_evidence_identity(
        namespace=commissioning["target_evidence_namespace"],
        key_id=commissioning["target_evidence_key_id"],
        cert_fingerprint=commissioning["target_evidence_cert_fingerprint"],
        hardware_identity_sha256=hardware_sha256,
        qualification_manifest_sha256=commissioning["qualification_manifest_sha256"],
    )
    leaf = _leaf_sha256(
        runner.run_checked(
            (
                "openssl",
                "x509",
                "-in",
                str(config_root / "tls/core-cert.pem"),
                "-noout",
                "-fingerprint",
                "-sha256",
            )
        ).stdout
    )
    boot_raw = runner.run_checked(BOOT_ID_COMMAND).stdout.strip()
    return {
        "candidate_version": manifest["version"],
        "commit": manifest["commit"],
        "installed_artifact_sha256": manifest["installed_artifact_sha256"],
        "installed_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "installed_core_leaf_fingerprint": leaf,
        "target_host_id": commissioning["target_host_id"],
        "hardware_identity_sha256": hardware_sha256,
        "target_evidence_namespace": commissioning["target_evidence_namespace"],
        "target_evidence_key_id": commissioning["target_evidence_key_id"],
        "target_evidence_cert_fingerprint": commissioning["target_evidence_cert_fingerprint"],
        "config_sha256": _tree_sha256(config_root),
        "boot_id": hashlib.sha256(boot_raw.encode("utf-8")).hexdigest(),
    }


def collect_target_runtime(
    commissioning_envelope: SignedEvidence,
    commissioning_schema: dict[str, Any],
    request_envelope: SignedEvidence,
    request_schema: dict[str, Any],
    registry: SignerRegistry,
    runner: Any,
    signer: EvidenceSigningService,
    *,
    runtime_root: Path = DEFAULT_RUNTIME_ROOT,
    config_root: Path = DEFAULT_CONFIG_ROOT,
) -> SignedEvidence:
    if signer.purpose != "target_runtime":
        raise ValueError("target runtime signer required")
    clock_attestation = runner.read_clock_attestation()
    runner.verify_clock_attestation(
        clock_attestation, source="signed_ntp_v1", max_uncertainty_us=2_000_000
    )
    corrected_now = runner.now() - timedelta(microseconds=clock_attestation["offset_us"])
    request = open_signed_evidence(
        request_envelope, request_schema, registry, "collection_request", corrected_now
    )
    commissioning = open_signed_evidence(
        commissioning_envelope,
        commissioning_schema,
        registry,
        "target_commissioning",
        corrected_now,
    )
    if (
        request["role"] != "target_runtime"
        or request["ordinal"] != 0
        or request["max_rtt_ns"] != 30_000_000_000
    ):
        raise RuntimeError("collection request binding")
    request_commitment = sha256(canonical(request)).hexdigest()
    binding = _installed_binding(runtime_root, config_root, runner, commissioning)
    if (
        binding["target_host_id"] != commissioning["target_host_id"]
        or binding["hardware_identity_sha256"] != commissioning["hardware_identity_sha256"]
    ):
        raise RuntimeError("commissioned target identity mismatch")
    observed_from = runner.now()
    raw: dict[str, str] = {}
    for role, command in COMMANDS.items():
        raw[role] = runner.run_checked(command).stdout
    with runner.packet_header_observation(PACKET_FACT_COMMAND) as observation:
        runner.run_content_free_controlled_turn()
    raw["packet_egress"] = observation.stdout
    artifacts = {
        role: runner.write_minimized_fact(role, raw_value) for role, raw_value in raw.items()
    }
    observed_until = runner.now()
    if observed_until - observed_from > timedelta(minutes=15):
        raise RuntimeError("target observation window too long")
    return signer.sign(
        {
            "schema_version": "tuntun.target-runtime.v1",
            **binding,
            "collection_run_id": request["run_id"],
            "collection_request_id": request["request_id"],
            "collection_nonce_b64": request["nonce_b64"],
            "request_bracket_commitment": request_commitment,
            "collection_request_sha256": signed_envelope_sha256(request_envelope),
            "observed_from": observed_from.isoformat(),
            "observed_until": observed_until.isoformat(),
            "clock_attestation": clock_attestation,
            "collector_version": runner.collector_version(),
            "fact_artifacts": artifacts,
            "unexpected_endpoint_count": runner.unexpected_endpoint_count(artifacts, raw_facts=raw),
        }
    )
