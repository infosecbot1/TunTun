from __future__ import annotations

import secrets
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Literal

from tuntun_contracts.base import parse_bounded_json_value

from tuntun_core.deploy.host_approval import read_owner_only_nofollow_bounded

MAX_BOOTSTRAP_JSON_BYTES = 65_536
RELEASE_MANIFEST_NAME = "release-manifest.json"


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


@dataclass(frozen=True, slots=True)
class VerificationSeal:
    candidate_root: Path
    candidate_commit: str
    candidate_tree: str
    candidate_manifest_sha256: str
    source_policy_sha256: str
    preflight_runtime_manifest_sha256: str
    preflight_runtime_tar_sha256: str
    _seal_nonce: bytes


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
        return CandidateContext(root, manifest_path, manifest, sha256(raw).hexdigest())
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def read_bootstrap_kit_file(path: Path) -> bytes:
    try:
        return read_owner_only_nofollow_bounded(path, MAX_BOOTSTRAP_JSON_BYTES)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def seal_verified_candidate_context(context: CandidateContext) -> VerificationSeal:
    return VerificationSeal(
        candidate_root=context.root,
        candidate_commit=context.manifest.candidate_commit,
        candidate_tree=context.manifest.candidate_tree,
        candidate_manifest_sha256=context.manifest_file_sha256,
        source_policy_sha256=context.manifest.source_policy_sha256,
        preflight_runtime_manifest_sha256=context.manifest.preflight_runtime_manifest_sha256,
        preflight_runtime_tar_sha256=context.manifest.preflight_runtime_tar_sha256,
        _seal_nonce=secrets.token_bytes(32),
    )


__all__ = (
    "CandidateContext",
    "MAX_BOOTSTRAP_JSON_BYTES",
    "RELEASE_MANIFEST_NAME",
    "ReleaseCandidateManifest",
    "VerificationSeal",
    "read_bootstrap_kit_file",
    "read_candidate_manifest",
    "seal_verified_candidate_context",
)
