from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from tuntun_core.deploy.host_approval import read_owner_only_nofollow_bounded

if TYPE_CHECKING:
    from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapApproval
    from tuntun_core.deploy.preflight import PreflightReport

MAX_BOOTSTRAP_JSON_BYTES = 65_536
RELEASE_MANIFEST_NAME = "release-manifest.json"
_SEAL_AUTHORITY = object()
_ACTIVE_CONTEXTS: list[NativeBootstrapContext] = []


@dataclass(frozen=True, slots=True)
class ReleaseCandidateManifest:
    schema_version: Literal["tuntun.release-candidate.manifest.v1"]
    candidate_commit: str
    candidate_tree: str
    source_policy_sha256: str
    preflight_runtime_manifest_sha256: str
    preflight_runtime_tar_sha256: str


@dataclass(frozen=True, slots=True)
class CandidateContext:
    root: Path
    manifest_path: Path
    manifest: ReleaseCandidateManifest
    manifest_file_sha256: str


class VerificationSeal:
    __slots__ = (
        "candidate_root",
        "candidate_commit",
        "candidate_tree",
        "candidate_manifest_sha256",
        "claim_dir",
        "source_policy_sha256",
        "preflight_runtime_manifest_sha256",
        "preflight_runtime_tar_sha256",
        "target_id",
        "one_use_nonce",
        "approval_commitment_sha256",
        "report_sha256",
        "expires_at",
        "_consumed",
        "_native_token",
    )

    def __init__(
        self,
        *,
        candidate_root: Path,
        candidate_commit: str,
        candidate_tree: str,
        candidate_manifest_sha256: str,
        claim_dir: Path,
        source_policy_sha256: str,
        preflight_runtime_manifest_sha256: str,
        preflight_runtime_tar_sha256: str,
        target_id: str,
        one_use_nonce: str,
        approval_commitment_sha256: str,
        report_sha256: str,
        expires_at: datetime,
        _authority: object,
    ) -> None:
        if _authority is not _SEAL_AUTHORITY:
            raise TypeError("VerificationSeal is native-created only")
        self.candidate_root = candidate_root
        self.candidate_commit = candidate_commit
        self.candidate_tree = candidate_tree
        self.candidate_manifest_sha256 = candidate_manifest_sha256
        self.claim_dir = claim_dir
        self.source_policy_sha256 = source_policy_sha256
        self.preflight_runtime_manifest_sha256 = preflight_runtime_manifest_sha256
        self.preflight_runtime_tar_sha256 = preflight_runtime_tar_sha256
        self.target_id = target_id
        self.one_use_nonce = one_use_nonce
        self.approval_commitment_sha256 = approval_commitment_sha256
        self.report_sha256 = report_sha256
        self.expires_at = expires_at.astimezone(UTC)
        self._consumed = False
        self._native_token = os.urandom(32)


@dataclass(frozen=True, slots=True)
class BootstrapConsumptionClaim:
    claim_path: Path
    claim_sha256: str
    one_use_nonce: str
    report_sha256: str
    candidate_manifest_sha256: str


@dataclass(frozen=True, slots=True)
class NativeBootstrapContext:
    candidate: CandidateContext
    runner: object
    claim_dir: Path

    @property
    def root(self) -> Path:
        return self.candidate.root

    @property
    def manifest_path(self) -> Path:
        return self.candidate.manifest_path

    @property
    def manifest(self) -> ReleaseCandidateManifest:
        return self.candidate.manifest

    @property
    def manifest_file_sha256(self) -> str:
        return self.candidate.manifest_file_sha256

    def open_owner_kit_file(self, path: Path) -> bytes:
        return read_bootstrap_kit_file(path)

    def command_runner(self) -> object:
        return self.runner


def _is_digest(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_git_object_id(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 40
        and all(character in "0123456789abcdef" for character in value)
    )


def read_candidate_manifest(candidate_dir: Path) -> CandidateContext:
    root = Path(candidate_dir)
    manifest_path = root / RELEASE_MANIFEST_NAME
    try:
        raw = manifest_path.read_bytes()
        value = parse_bounded_json_value(
            raw,
            max_bytes=MAX_BOOTSTRAP_JSON_BYTES,
            max_depth=4,
            max_containers=16,
            max_structure_tokens=128,
        )
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "candidate_commit",
            "candidate_tree",
            "source_policy_sha256",
            "preflight_runtime_manifest_sha256",
            "preflight_runtime_tar_sha256",
        }:
            raise RuntimeError
        manifest = ReleaseCandidateManifest(
            schema_version=value["schema_version"],  # type: ignore[arg-type]
            candidate_commit=value["candidate_commit"],  # type: ignore[arg-type]
            candidate_tree=value["candidate_tree"],  # type: ignore[arg-type]
            source_policy_sha256=value["source_policy_sha256"],  # type: ignore[arg-type]
            preflight_runtime_manifest_sha256=value["preflight_runtime_manifest_sha256"],  # type: ignore[arg-type]
            preflight_runtime_tar_sha256=value["preflight_runtime_tar_sha256"],  # type: ignore[arg-type]
        )
        if (
            manifest.schema_version != "tuntun.release-candidate.manifest.v1"
            or not _is_git_object_id(manifest.candidate_commit)
            or not _is_git_object_id(manifest.candidate_tree)
            or not _is_digest(manifest.source_policy_sha256)
            or not _is_digest(manifest.preflight_runtime_manifest_sha256)
            or not _is_digest(manifest.preflight_runtime_tar_sha256)
        ):
            raise RuntimeError
        return CandidateContext(root, manifest_path, manifest, hashlib.sha256(raw).hexdigest())
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def read_bootstrap_kit_file(path: Path) -> bytes:
    try:
        return read_owner_only_nofollow_bounded(path, MAX_BOOTSTRAP_JSON_BYTES)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _report_sha256(report: PreflightReport) -> str:
    try:
        checks = [
            {
                "check_id": item.check_id,
                "passed": item.passed,
                "reason": item.reason,
            }
            for item in report.checks
        ]
        body = {
            "schema_version": report.schema_version,
            "mode": report.mode,
            "ok": report.ok,
            "checks": checks,
            "candidate_commit": report.candidate_commit,
            "candidate_tree": report.candidate_tree,
            "source_policy_sha256": report.source_policy_sha256,
            "authority_kind": report.authority_kind,
        }
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    return hashlib.sha256(canonical_mapping_bytes(body)).hexdigest()


def seal_verified_candidate_context(
    context: NativeBootstrapContext,
    *,
    approval: VerifiedBootstrapApproval,
    report: PreflightReport,
    expires_at: datetime,
) -> VerificationSeal:
    if getattr(report, "ok", None) is not True:
        raise RuntimeError("trusted bootstrap unavailable")
    candidate = context.candidate
    try:
        if approval.candidate_commit != candidate.manifest.candidate_commit:
            raise RuntimeError
        if approval.candidate_tree != candidate.manifest.candidate_tree:
            raise RuntimeError
        if approval.candidate_manifest_sha256 != candidate.manifest_file_sha256:
            raise RuntimeError
        if approval.source_policy_sha256 != candidate.manifest.source_policy_sha256:
            raise RuntimeError
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    return VerificationSeal(
        candidate_root=candidate.root,
        candidate_commit=candidate.manifest.candidate_commit,
        candidate_tree=candidate.manifest.candidate_tree,
        candidate_manifest_sha256=candidate.manifest_file_sha256,
        claim_dir=context.claim_dir,
        source_policy_sha256=candidate.manifest.source_policy_sha256,
        preflight_runtime_manifest_sha256=candidate.manifest.preflight_runtime_manifest_sha256,
        preflight_runtime_tar_sha256=candidate.manifest.preflight_runtime_tar_sha256,
        target_id=approval.target_id,
        one_use_nonce=approval.one_use_nonce,
        approval_commitment_sha256=approval.approval_commitment_sha256,
        report_sha256=_report_sha256(report),
        expires_at=expires_at,
        _authority=_SEAL_AUTHORITY,
    )


def _claim_filename(one_use_nonce: str) -> str:
    return hashlib.sha256(one_use_nonce.encode("utf-8")).hexdigest() + ".json"


def consume_verified_preflight_seal(
    seal: VerificationSeal,
    *,
    installer_id: str,
) -> BootstrapConsumptionClaim:
    if type(seal) is not VerificationSeal:
        raise RuntimeError("trusted bootstrap unavailable")
    if seal._consumed or datetime.now(UTC) >= seal.expires_at:
        raise RuntimeError("trusted bootstrap unavailable")
    if type(installer_id) is not str or installer_id != "installer:phase1-task2":
        raise RuntimeError("trusted bootstrap unavailable")
    try:
        claim_dir = seal.claim_dir
        claim_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        claim_path = claim_dir / _claim_filename(seal.one_use_nonce)
        body = {
            "schema_version": "tuntun.bootstrap-consumption-claim.v1",
            "installer_id": installer_id,
            "one_use_nonce": seal.one_use_nonce,
            "target_id": seal.target_id,
            "approval_commitment_sha256": seal.approval_commitment_sha256,
            "candidate_commit": seal.candidate_commit,
            "candidate_tree": seal.candidate_tree,
            "candidate_manifest_sha256": seal.candidate_manifest_sha256,
            "source_policy_sha256": seal.source_policy_sha256,
            "preflight_runtime_manifest_sha256": seal.preflight_runtime_manifest_sha256,
            "preflight_runtime_tar_sha256": seal.preflight_runtime_tar_sha256,
            "report_sha256": seal.report_sha256,
            "expires_at": seal.expires_at.isoformat().replace("+00:00", "Z"),
        }
        raw = canonical_mapping_bytes(body)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(claim_path, flags, 0o600)
        try:
            os.write(fd, raw)
            os.fsync(fd)
        finally:
            os.close(fd)
        directory_fd = os.open(claim_dir, os.O_RDONLY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        if claim_path.read_bytes() != raw:
            raise RuntimeError
        seal._consumed = True
        return BootstrapConsumptionClaim(
            claim_path=claim_path,
            claim_sha256=hashlib.sha256(raw).hexdigest(),
            one_use_nonce=seal.one_use_nonce,
            report_sha256=seal.report_sha256,
            candidate_manifest_sha256=seal.candidate_manifest_sha256,
        )
    except FileExistsError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    except Exception:
        with suppress(Exception):
            if "claim_path" in locals():
                claim_path.unlink()
        raise RuntimeError("trusted bootstrap unavailable") from None


class _TestOnlyCleanBootstrapRunner:
    def __init__(self) -> None:
        from tuntun_core.deploy.trusted_commands import CommandResult

        self._command_result_type = CommandResult

    def run(self, argv: tuple[str, ...]) -> object:
        command_result = self._command_result_type
        values = {
            ("uname", "-m"): "arm64\n",
            ("fdesetup", "status"): "FileVault is On.\n",
            ("security", "list-keychains", "-d", "user"): (
                '    "/Users/test/Library/Keychains/login.keychain-db"\n'
            ),
            ("route", "-n", "get", "default"): "interface: en0\n",
            ("ipconfig", "getifaddr", "en0"): "192.168.50.10\n",
            (
                "lsof",
                "-nP",
                "-iTCP:8787",
                "-iTCP:7443",
                "-iTCP:8443",
                "-sTCP:LISTEN",
            ): "",
        }
        try:
            return command_result(0, values[argv], "")
        except KeyError:
            return command_result(78, "", "")


def claim_verified_candidate_context(candidate_dir: Path) -> NativeBootstrapContext:
    try:
        candidate_root = Path(candidate_dir).resolve(strict=True)
    except OSError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    for context in reversed(_ACTIVE_CONTEXTS):
        try:
            if context.candidate.root.resolve(strict=True) == candidate_root:
                return context
        except OSError:
            continue
    raise RuntimeError("trusted bootstrap unavailable")


@contextmanager
def test_only_verified_candidate_context(
    candidate_dir: Path,
    *,
    runner: object | None = None,
    claim_dir: Path | None = None,
) -> Iterator[NativeBootstrapContext]:
    context = NativeBootstrapContext(
        candidate=read_candidate_manifest(candidate_dir),
        runner=runner or _TestOnlyCleanBootstrapRunner(),
        claim_dir=claim_dir or Path(candidate_dir).parent / "bootstrap-claims",
    )
    _ACTIVE_CONTEXTS.append(context)
    try:
        yield context
    finally:
        _ACTIVE_CONTEXTS.remove(context)


test_only_verified_candidate_context.__test__ = False  # type: ignore[attr-defined]


__all__ = (
    "CandidateContext",
    "BootstrapConsumptionClaim",
    "MAX_BOOTSTRAP_JSON_BYTES",
    "NativeBootstrapContext",
    "RELEASE_MANIFEST_NAME",
    "ReleaseCandidateManifest",
    "VerificationSeal",
    "claim_verified_candidate_context",
    "consume_verified_preflight_seal",
    "read_bootstrap_kit_file",
    "read_candidate_manifest",
    "seal_verified_candidate_context",
    "test_only_verified_candidate_context",
)
