from __future__ import annotations

# mypy: ignore-errors
# ruff: noqa: E402,I001

import argparse
import asyncio
import json
import os
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Protocol, cast

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import jsonschema

from scripts.assemble_release import (
    FrozenInput,
    MAX_CONTROL_BYTES,
    MAX_SIGNED_EVIDENCE_BYTES,
    REACHY_PACKAGE_ROLES,
    REQUIRED_ROLES,
    SIGNED_BUILD_ROLES,
    ReachyVerifier,
    digest,
    read_frozen_bytes,
    verify_reachy_package_set,
)
from scripts.control_files import parse_control_json, parse_control_json_bytes
from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    parse_signed_evidence,
    signed_envelope_sha256,
)
from scripts.verify_tag import SubprocessGitRunner, TagSignerRegistry, TagVerification, verify_tag
from scripts.release_async import drain

EVIDENCE_PATH_ROLES = {
    "security": "security_evidence",
    "acceptance": "acceptance_evidence",
    "soak_bundle": "soak_evidence",
    "family_trial": "family_trial_evidence",
}
EVIDENCE_SCHEMA_ROLES = frozenset(
    {
        "qualification_artifact",
        "security",
        "acceptance",
        "acceptance_measurements",
        "soak_run",
        "soak_bundle",
        "latency_deviation",
        "family_stage",
        "family_review",
        "family_trial",
        "p1r0_approval",
    }
)
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MAX_JSON_BYTES = 8_388_608


class EvidenceVerifier(Protocol):
    def __call__(
        self,
        evidence_paths: Mapping[str, Path],
        schemas: Mapping[str, dict[str, Any]],
        registry: object,
        version: str,
        commit: str,
        now: datetime,
        dependencies: object,
    ) -> object: ...


class P1R0Verifier(Protocol):
    def __call__(
        self,
        *,
        p1r0_path: Path,
        schemas: Mapping[str, dict[str, Any]],
        registry: object,
        evidence_hashes: Mapping[str, str],
        version: str,
        commit: str,
        now: datetime,
        receipt_verifier: object,
        binding_context: object,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class VerifiedCandidate:
    version: str
    commit: str
    manifest_sha256: str
    evidence_hashes: dict[str, str]
    p1r0_approval_sha256: str


@dataclass(frozen=True, slots=True)
class ReleaseDecision:
    allowed: bool
    failures: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VerifiedPublicationAuthorization:
    envelope: SignedEvidence
    payload: Mapping[str, Any]


def _candidate_artifact_path(value: object) -> PurePosixPath:
    if (
        type(value) is not str
        or not value
        or "\\" in value
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ValueError("artifact path invalid")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(part in {"", ".", ".."} for part in path.parts)
        or path.as_posix() != value
        or path.name in {"release-candidate.json", "SHA256SUMS"}
    ):
        raise ValueError("artifact path invalid")
    return path


def load_evidence_schemas(
    repo_root: Path,
    paths_file: Path,
    paths_schema: Path,
) -> dict[str, dict[str, Any]]:
    root = Path(repo_root).resolve()
    registry_schema = parse_control_json(paths_schema, max_bytes=262_144, require_canonical=False)
    raw = parse_control_json(paths_file, max_bytes=131_072, require_canonical=True)
    try:
        jsonschema.Draft202012Validator.check_schema(registry_schema)
        jsonschema.Draft202012Validator(
            registry_schema,
            format_checker=jsonschema.FormatChecker(),
        ).validate(raw)
    except jsonschema.ValidationError as error:
        raise ValueError("evidence schema registry schema rejected") from error
    if not isinstance(raw, Mapping) or not isinstance(raw.get("schemas"), Sequence):
        raise ValueError("evidence schema registry invalid")
    rows = raw["schemas"]
    roles = [item.get("role") for item in rows if isinstance(item, Mapping)]
    if set(roles) != EVIDENCE_SCHEMA_ROLES or len(roles) != len(EVIDENCE_SCHEMA_ROLES):
        raise ValueError("evidence schema roles are not exact")
    result: dict[str, dict[str, Any]] = {}
    for item in rows:
        if not isinstance(item, Mapping):
            raise ValueError("evidence schema registry invalid")
        role = item["role"]
        status = item.get("status")
        if status != "resolved":
            raise ValueError(f"evidence schema registry has unresolved role: {role}")
        path_value = item["path"]
        checksum = item["sha256"]
        if type(role) is not str or type(path_value) is not str or type(checksum) is not str:
            raise ValueError("evidence schema registry invalid")
        relative = _candidate_artifact_path(path_value)
        path = (root / relative.as_posix()).resolve()
        if not path.is_relative_to(root) or digest(path) != checksum:
            raise ValueError("evidence schema path/hash invalid")
        schema = parse_control_json(path, max_bytes=1_048_576, require_canonical=False)
        if not isinstance(schema, dict):
            raise ValueError("evidence schema invalid")
        jsonschema.Draft202012Validator.check_schema(schema)
        result[role] = schema
    return result


async def verify_candidate(
    manifest_path: Path,
    schema: dict[str, Any],
    evidence_schemas: Mapping[str, dict[str, Any]],
    registry: object,
    now: datetime,
    dependencies: object,
    p1r0_receipt_verifier: object,
    p1r0_binding_context: object,
    *,
    evidence_verifier: EvidenceVerifier | None = None,
    p1r0_verifier: P1R0Verifier | None = None,
    reachy_verifier: ReachyVerifier | None = None,
) -> tuple[VerifiedCandidate, object]:
    manifest_path = Path(manifest_path)
    root = manifest_path.parent.resolve()
    if manifest_path.parent.is_symlink() or not root.is_dir():
        raise ValueError("candidate root invalid")
    with ExitStack() as stack:
        manifest_source = stack.enter_context(FrozenInput(manifest_path))
        sums_source = stack.enter_context(FrozenInput(root / "SHA256SUMS"))
        manifest = parse_control_json_bytes(
            manifest_source.bytes(MAX_CONTROL_BYTES),
            max_bytes=_MAX_JSON_BYTES,
            require_canonical=True,
        )
        jsonschema.Draft202012Validator(
            schema,
            format_checker=jsonschema.FormatChecker(),
        ).validate(manifest)
        by_role = {item["role"]: item for item in manifest["artifacts"]}  # type: ignore[index]
        if set(by_role) != REQUIRED_ROLES or len(by_role) != len(manifest["artifacts"]):  # type: ignore[index]
            raise ValueError("artifact roles are not exact and unique")
        artifact_paths = [_candidate_artifact_path(item["path"]) for item in manifest["artifacts"]]  # type: ignore[index]
        if len(set(artifact_paths)) != len(artifact_paths) or len(
            {path.name for path in artifact_paths}
        ) != len(artifact_paths):
            raise ValueError("artifact paths/basenames are not unique")
        sources: dict[str, FrozenInput] = {}
        for role, item in by_role.items():
            candidate_path = _candidate_artifact_path(item["path"])
            lexical = root / candidate_path.as_posix()
            parent = lexical.parent.resolve()
            if not parent.is_relative_to(root) or lexical.parent.is_symlink():
                raise ValueError("artifact path escapes candidate")
            source = stack.enter_context(FrozenInput(lexical))
            sources[role] = source
            if source.identity[2] != item["size"] or source.digest() != item["sha256"]:
                raise ValueError("artifact sha256 mismatch")
        expected_sums = "".join(
            f"{item['sha256']}  {item['path']}\n"
            for item in sorted(manifest["artifacts"], key=lambda value: value["path"])  # type: ignore[index]
        )
        if sums_source.bytes(MAX_CONTROL_BYTES).decode("utf-8") != expected_sums:
            raise ValueError("SHA256SUMS mismatch")
        with tempfile.TemporaryDirectory(prefix="tuntun-release-gate-") as temporary:
            snapshot = Path(temporary)
            os.chmod(snapshot, 0o700)
            copied: dict[str, Path] = {}
            for role, source in sources.items():
                target = snapshot / source.path.name
                source.copy_to(target)
                copied[role] = target
            verifier = evidence_verifier or _default_evidence_verifier()
            verified = await _maybe_await(
                verifier(
                    {name: copied[role] for name, role in EVIDENCE_PATH_ROLES.items()},
                    evidence_schemas,
                    registry,
                    manifest["version"],  # type: ignore[index]
                    manifest["commit"],  # type: ignore[index]
                    now,
                    dependencies,
                )
            )
            evidence_hashes = dict(_record_mapping(verified, "evidence_hashes"))
            if evidence_hashes != manifest["evidence_hashes"]:  # type: ignore[index]
                raise ValueError("evidence hash binding mismatch")
            artifact_inventory = _record_mapping(verified, "artifact_inventory")
            for role in SIGNED_BUILD_ROLES:
                signed = _record_mapping(artifact_inventory, role)
                item = by_role[role]
                if signed.get("sha256") != item["sha256"] or signed.get("size") != item["size"]:
                    raise ValueError(f"signed artifact mismatch: {role}")
            reachy_paths = {role: copied[role] for role in REACHY_PACKAGE_ROLES}
            try:
                verify_reachy_package_set(reachy_paths, reachy_verifier)
            except RuntimeError as error:
                raise ValueError("Reachy package verification failed") from error
            p1r0_path = copied["p1r0_approval"]
            if digest(p1r0_path) != manifest["p1r0_approval_sha256"]:  # type: ignore[index]
                raise ValueError("contained P1R0 hash mismatch")
            p1r0 = await _maybe_await(
                (p1r0_verifier or _default_p1r0_verifier())(
                    p1r0_path=p1r0_path,
                    schemas=evidence_schemas,
                    registry=registry,
                    evidence_hashes=evidence_hashes,
                    version=manifest["version"],  # type: ignore[index]
                    commit=manifest["commit"],  # type: ignore[index]
                    now=now,
                    receipt_verifier=p1r0_receipt_verifier,
                    binding_context=p1r0_binding_context,
                )
            )
            if not bool(getattr(p1r0, "allowed", False)):
                failures = ",".join(str(item) for item in getattr(p1r0, "failures", ()))
                raise ValueError("contained P1R0 verification failed: " + failures)
        manifest_sha256 = manifest_source.digest()
        manifest_source._verify_unchanged()
        sums_source._verify_unchanged()
        for source in sources.values():
            source._verify_unchanged()
        return (
            VerifiedCandidate(
                str(manifest["version"]),  # type: ignore[index]
                str(manifest["commit"]),  # type: ignore[index]
                manifest_sha256,
                evidence_hashes,
                str(manifest["p1r0_approval_sha256"]),  # type: ignore[index]
            ),
            p1r0,
        )


def decide(
    candidate: VerifiedCandidate,
    p1r0: object,
    tag: TagVerification | object,
    installed_commit: str,
) -> ReleaseDecision:
    failures: list[str] = []
    if candidate.version != "0.1.0-beta.1":
        failures.append("candidate_version")
    if (
        not bool(getattr(p1r0, "allowed", False))
        or getattr(p1r0, "candidate_version", None) != candidate.version
        or getattr(p1r0, "candidate_commit", None) != candidate.commit
        or dict(getattr(p1r0, "evidence_hashes", {})) != candidate.evidence_hashes
    ):
        failures.append("p1r0_binding")
    if not bool(getattr(tag, "valid", False)) or getattr(tag, "commit", None) != candidate.commit:
        failures.append("signed_tag")
    if installed_commit != candidate.commit:
        failures.append("accepted_install_commit")
    return ReleaseDecision(not failures, tuple(failures))


def merge_verified_draft_assets(
    api_rows: list[dict[str, Any]],
    verified_assets: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, str | int]]:
    expected = {"release-candidate.json", "SHA256SUMS", *REQUIRED_ROLES}
    if set(verified_assets) != expected or not isinstance(api_rows, list):
        raise ValueError("draft asset inventory is not exact")
    by_name: dict[str, dict[str, Any]] = {}
    ids: set[int] = set()
    for item in api_rows:
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "name", "size", "digest"}
            or type(item["id"]) is not int
            or item["id"] <= 0
            or type(item["name"]) is not str
            or Path(item["name"]).name != item["name"]
            or type(item["size"]) is not int
            or item["size"] < 0
            or type(item["digest"]) is not str
            or re.fullmatch(r"sha256:[0-9a-f]{64}", item["digest"]) is None
            or item["name"] in by_name
            or item["id"] in ids
        ):
            raise ValueError("draft asset API inventory is invalid")
        by_name[item["name"]] = item
        ids.add(item["id"])
    merged: dict[str, dict[str, str | int]] = {}
    verified_names: list[str] = []
    for key, verified in verified_assets.items():
        if (
            set(verified) != {"name", "size", "sha256"}
            or type(verified["name"]) is not str
            or Path(cast(str, verified["name"])).name != verified["name"]
            or type(verified["size"]) is not int
            or cast(int, verified["size"]) < 0
            or type(verified["sha256"]) is not str
            or _SHA256.fullmatch(cast(str, verified["sha256"])) is None
        ):
            raise ValueError("draft asset frozen inventory is invalid")
        api = by_name.get(cast(str, verified["name"]))
        if (
            api is None
            or api["size"] != verified["size"]
            or api["digest"] != "sha256:" + cast(str, verified["sha256"])
        ):
            raise ValueError("draft asset download/API mismatch")
        merged[key] = {
            "id": api["id"],
            "name": cast(str, verified["name"]),
            "size": cast(int, verified["size"]),
            "sha256": cast(str, verified["sha256"]),
        }
        verified_names.append(cast(str, verified["name"]))
    if set(by_name) != set(verified_names) or len(set(verified_names)) != len(verified_names):
        raise ValueError("draft asset inventory is not exact")
    return merged


def verify_publication_authorization(
    authorization: SignedEvidence,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    now: datetime,
) -> VerifiedPublicationAuthorization:
    payload = _open_publication_envelope(
        authorization,
        schema,
        registry,
        now,
        expected_decision="authorized_for_manual_publication",
        label="authorization",
    )
    return VerifiedPublicationAuthorization(authorization, payload)


def verify_publication_record(
    authorization: VerifiedPublicationAuthorization,
    record: SignedEvidence,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    now: datetime,
) -> Mapping[str, Any]:
    if type(authorization) is not VerifiedPublicationAuthorization:
        raise TypeError("verified publication authorization required")
    payload = _open_publication_envelope(
        record,
        schema,
        registry,
        now,
        expected_decision="draft_assets_verified",
        label="record",
    )
    authorization_payload = authorization.payload
    if (
        payload.get("authorization_sha256") != signed_envelope_sha256(authorization.envelope)
        or payload.get("version") != authorization_payload.get("version")
        or payload.get("commit") != authorization_payload.get("commit")
        or payload.get("candidate_manifest_sha256")
        != authorization_payload.get("candidate_manifest_sha256")
    ):
        raise ValueError("publication record binding invalid")
    return payload


def _open_publication_envelope(
    envelope: SignedEvidence,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    now: datetime,
    *,
    expected_decision: str,
    label: str,
) -> Mapping[str, Any]:
    if type(registry) is not SignerRegistry:
        raise TypeError(f"publication {label} signer registry required")
    try:
        payload = open_signed_evidence(envelope, schema, registry, "publication", now)
    except ValueError as error:
        raise ValueError(f"publication {label} rejected: {error}") from error
    if payload.get("decision") != expected_decision:
        raise ValueError(f"publication {label} decision invalid")
    _require_publication_signer_current(envelope, registry, now, label=label)
    return payload


def _require_publication_signer_current(
    envelope: SignedEvidence,
    registry: SignerRegistry,
    now: datetime,
    *,
    label: str,
) -> None:
    if type(now) is not datetime or now.tzinfo is None:
        raise ValueError(f"publication {label} verification time invalid")
    record = registry.records.get(envelope.protected.key_id)
    current = now.astimezone(UTC)
    if (
        record is None
        or record.revoked_at is not None
        or not record.not_before.astimezone(UTC) <= current <= record.not_after.astimezone(UTC)
    ):
        raise ValueError(f"publication {label} signer lifecycle invalid")


def record_verified_draft(
    authorization: VerifiedPublicationAuthorization,
    draft_release_id: int,
    draft_tag: str,
    hashes: Mapping[str, str],
    asset_inventory: Mapping[str, Mapping[str, Any]],
    signer: EvidenceSigningService,
    now: datetime,
) -> SignedEvidence:
    if type(authorization) is not VerifiedPublicationAuthorization:
        raise TypeError("verified publication authorization required")
    authorization_payload = authorization.payload
    if (
        authorization.envelope.protected.purpose != "publication"
        or authorization_payload.get("decision") != "authorized_for_manual_publication"
    ):
        raise ValueError("invalid publication authorization")
    if getattr(signer, "purpose", None) != "publication":
        raise ValueError("publication signer required")
    if set(hashes) != REQUIRED_ROLES or any(
        _SHA256.fullmatch(value) is None for value in hashes.values()
    ):
        raise ValueError("draft artifact hashes are not exact")
    expected_assets = {"release-candidate.json", "SHA256SUMS", *REQUIRED_ROLES}
    if (
        type(draft_release_id) is not int
        or draft_release_id <= 0
        or draft_tag != "v" + str(authorization_payload["version"])
        or set(asset_inventory) != expected_assets
    ):
        raise ValueError("draft release identity is not exact")
    ids: list[int] = []
    names: list[str] = []
    normalized_assets: dict[str, dict[str, str | int]] = {}
    for key, item in asset_inventory.items():
        if (
            set(item) != {"id", "name", "size", "sha256"}
            or type(item["id"]) is not int
            or item["id"] <= 0
            or type(item["name"]) is not str
            or Path(item["name"]).name != item["name"]
            or type(item["size"]) is not int
            or item["size"] < 0
            or type(item["sha256"]) is not str
            or _SHA256.fullmatch(item["sha256"]) is None
        ):
            raise ValueError("draft asset inventory is invalid")
        ids.append(item["id"])
        names.append(item["name"])
        if key in {"release-candidate.json", "SHA256SUMS"} and item["name"] != key:
            raise ValueError("draft control asset name mismatch")
        if key in REQUIRED_ROLES and item["sha256"] != hashes[key]:
            raise ValueError("draft asset digest mismatch")
        normalized_assets[key] = {
            "id": item["id"],
            "name": item["name"],
            "size": item["size"],
            "sha256": item["sha256"],
        }
    if len(set(ids)) != len(ids) or len(set(names)) != len(names):
        raise ValueError("draft asset IDs/names are not unique")
    if (
        asset_inventory["release-candidate.json"]["sha256"]
        != authorization_payload["candidate_manifest_sha256"]
    ):
        raise ValueError("draft candidate manifest mismatch")
    return signer.sign(
        {
            "schema_version": "tuntun.publication-record.v1",
            "decision": "draft_assets_verified",
            "authorization_sha256": signed_envelope_sha256(authorization.envelope),
            "candidate_manifest_sha256": authorization_payload["candidate_manifest_sha256"],
            "version": authorization_payload["version"],
            "commit": authorization_payload["commit"],
            "draft_release_id": draft_release_id,
            "draft_tag": draft_tag,
            "assets": dict(sorted(normalized_assets.items())),
            "artifact_hashes": dict(sorted(hashes.items())),
            "verified_at": _iso(now),
        }
    )


def _record_mapping(record: object, name: str) -> Mapping[str, Any]:
    value = record[name] if isinstance(record, Mapping) else getattr(record, name)
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} invalid")
    return cast(Mapping[str, Any], value)


async def _maybe_await(value: object) -> object:
    if hasattr(value, "__await__"):
        return await cast(Any, value)
    return value


def _default_evidence_verifier() -> EvidenceVerifier:
    try:
        from scripts.release_evidence_async import verify_evidence_set_async
    except ImportError as error:
        raise RuntimeError("async release evidence verifier is unavailable") from error
    return cast(EvidenceVerifier, verify_evidence_set_async)


def _default_p1r0_verifier() -> P1R0Verifier:
    try:
        from scripts.verify_p1r0 import verify_p1r0
    except ImportError as error:
        raise RuntimeError("Task 8 P1R0 verifier is unavailable") from error

    def verify(
        *,
        p1r0_path: Path,
        schemas: Mapping[str, dict[str, Any]],
        registry: object,
        evidence_hashes: Mapping[str, str],
        version: str,
        commit: str,
        now: datetime,
        receipt_verifier: object,
        binding_context: object,
    ) -> object:
        envelope = parse_signed_evidence(read_frozen_bytes(p1r0_path, MAX_SIGNED_EVIDENCE_BYTES))
        return verify_p1r0(
            envelope,
            schemas["p1r0_approval"],
            registry,
            evidence_hashes,
            version,
            commit,
            now,
            receipt_verifier,
            binding_context,
        )

    return verify


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("publication time must be timezone-aware")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _write_exclusive_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    parent = os.open(
        path.parent,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    try:
        descriptor = os.open(
            path.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=parent,
        )
        try:
            view = memoryview(data)
            while view:
                written = os.write(descriptor, view)
                if written <= 0:
                    raise OSError("publication output write made no progress")
                view = view[written:]
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.fsync(parent)
    finally:
        os.close(parent)


def _write_exclusive_json(path: Path, value: object) -> None:
    _write_exclusive_bytes(
        path,
        (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode(),
    )


def _write_signed_evidence(path: Path, evidence: SignedEvidence) -> None:
    _write_exclusive_bytes(path, canonical(evidence.model_dump(mode="json")))


def _read_signed_evidence(path: Path) -> SignedEvidence:
    return parse_signed_evidence(read_frozen_bytes(path, MAX_SIGNED_EVIDENCE_BYTES))


def _load_publication_schema(path: Path) -> dict[str, Any]:
    schema = parse_control_json(path, max_bytes=262_144, require_canonical=False)
    if not isinstance(schema, dict):
        raise ValueError("publication schema invalid")
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


def _load_publication_registry(args: argparse.Namespace) -> SignerRegistry:
    if args.signer_registry is None or args.signer_registry_schema is None:
        raise ValueError("publication signer registry is required")
    return SignerRegistry.load(args.signer_registry_schema, args.signer_registry)


def _read_verified_publication_authorization(
    args: argparse.Namespace,
    now: datetime,
) -> VerifiedPublicationAuthorization:
    if args.authorization_schema is None:
        raise ValueError("publication authorization schema is required")
    return verify_publication_authorization(
        _read_signed_evidence(args.authorization),
        _load_publication_schema(args.authorization_schema),
        _load_publication_registry(args),
        now,
    )


def _authorization_payload(
    candidate: VerifiedCandidate,
    tag: TagVerification,
    installed_commit: str,
    now: datetime,
) -> dict[str, Any]:
    return {
        "schema_version": "tuntun.publication-authorization.v1",
        "decision": "authorized_for_manual_publication",
        "version": candidate.version,
        "commit": candidate.commit,
        "tag": tag.tag,
        "tag_signer_fingerprint": tag.signer_fingerprint,
        "candidate_manifest_sha256": candidate.manifest_sha256,
        "p1r0_approval_sha256": candidate.p1r0_approval_sha256,
        "evidence_hashes": dict(sorted(candidate.evidence_hashes.items())),
        "installed_commit": installed_commit,
        "authorized_at": _iso(now),
    }


def _load_json_file(path: Path) -> Any:
    return parse_control_json(path, max_bytes=1_048_576, require_canonical=True)


def _load_composition() -> object:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    return load_release_ceremony_composition()


def _candidate_identity(path: Path, schema: Mapping[str, Any]) -> tuple[str, str]:
    candidate = parse_control_json(path, max_bytes=_MAX_JSON_BYTES, require_canonical=True)
    jsonschema.Draft202012Validator(
        schema,
        format_checker=jsonschema.FormatChecker(),
    ).validate(candidate)
    if (
        not isinstance(candidate, Mapping)
        or type(candidate.get("version")) is not str
        or type(candidate.get("commit")) is not str
    ):
        raise ValueError("candidate identity invalid")
    return candidate["version"], candidate["commit"]


def _composition_signer(composition: object, service: str, purpose: str, now: datetime) -> Any:
    class Clock:
        def now(self) -> datetime:
            return now

    return cast(Any, composition).signer(service, purpose, Clock())


async def _run_release_gate(args: argparse.Namespace) -> SignedEvidence:
    now = datetime.now(UTC)
    schema = parse_control_json(args.candidate_schema, max_bytes=262_144, require_canonical=False)
    if not isinstance(schema, dict):
        raise ValueError("candidate schema invalid")
    jsonschema.Draft202012Validator.check_schema(schema)
    current_candidate = _candidate_identity(args.candidate, schema)
    evidence_schemas = load_evidence_schemas(
        Path("."),
        args.evidence_schema_paths,
        args.evidence_schema_paths_schema,
    )
    from scripts.evidence import SignerRegistry

    signer_registry = SignerRegistry.load(args.signer_registry_schema, args.signer_registry)
    composition = _load_composition()
    try:
        from scripts.evidence_schema_paths import load_evidence_schema_paths

        schema_paths = load_evidence_schema_paths(
            args.evidence_schema_paths,
            args.evidence_schema_paths_schema,
        )
        composition.require_release_schema_paths(schema_paths)
        composition.require_signer_registry_paths(
            args.signer_registry,
            args.signer_registry_schema,
        )
        dependencies = composition.async_release_verification_dependencies(
            current_candidate=current_candidate,
            now=now,
        )
        receipt_verifier = composition.p1r0_receipt_verifier(
            current_candidate=current_candidate,
        )
        binding_context = composition.p1r0_binding_context()
        candidate, p1r0 = await verify_candidate(
            args.candidate,
            schema,
            evidence_schemas,
            signer_registry,
            now,
            dependencies,
            receipt_verifier,
            binding_context,
        )
        if (candidate.version, candidate.commit) != current_candidate:
            raise ValueError("candidate identity changed during verification")
        tag_registry = TagSignerRegistry.load(args.tag_signers_schema, args.tag_signers)
        tag = verify_tag(
            args.tag,
            args.version,
            candidate.commit,
            tag_registry,
            now,
            SubprocessGitRunner(),
        )
        decision = decide(candidate, p1r0, tag, args.installed_commit)
        if not decision.allowed:
            raise PermissionError("release gate failed: " + ",".join(decision.failures))
        await asyncio.sleep(0)
        signer = _composition_signer(
            composition,
            args.publication_signer_service,
            "publication",
            now,
        )
        authorization = signer.sign(
            _authorization_payload(candidate, tag, args.installed_commit, now)
        )
        await asyncio.sleep(0)
    except BaseException as primary:
        try:
            await drain(composition.aclose())
        except BaseException as cleanup:
            raise primary from cleanup
        raise
    await drain(composition.aclose())
    return authorization


async def _run_record_verified_draft(
    args: argparse.Namespace,
    authorization: VerifiedPublicationAuthorization,
    hashes: Mapping[str, Any],
    assets: Mapping[str, Any],
    now: datetime,
) -> SignedEvidence:
    composition = _load_composition()
    try:
        await asyncio.sleep(0)
        signer = _composition_signer(
            composition,
            args.publication_signer_service,
            "publication",
            now,
        )
        receipt = record_verified_draft(
            authorization,
            args.draft_release_id,
            args.draft_tag,
            cast(Mapping[str, str], hashes),
            cast(Mapping[str, Mapping[str, Any]], assets),
            signer,
            now,
        )
        await asyncio.sleep(0)
    except BaseException as primary:
        try:
            await drain(cast(Any, composition).aclose())
        except BaseException as cleanup:
            raise primary from cleanup
        raise
    await drain(cast(Any, composition).aclose())
    return receipt


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Authorize owner-controlled Tuntun publication")
    subcommands = parser.add_subparsers(dest="command")

    def add_publication_verifier_arguments(command: argparse.ArgumentParser) -> None:
        command.add_argument("--authorization-schema", type=Path, required=True)
        command.add_argument("--signer-registry", type=Path, required=True)
        command.add_argument("--signer-registry-schema", type=Path, required=True)

    publication_field = subcommands.add_parser("publication-field")
    publication_field.add_argument("--authorization", type=Path, required=True)
    publication_field.add_argument("--field", required=True)
    add_publication_verifier_arguments(publication_field)

    merge = subcommands.add_parser("merge-draft-assets")
    merge.add_argument("--api-inventory", type=Path, required=True)
    merge.add_argument("--verified-assets", type=Path, required=True)
    merge.add_argument("--output", type=Path, required=True)

    record = subcommands.add_parser("record-verified-draft")
    record.add_argument("--authorization", type=Path, required=True)
    record.add_argument("--draft-release-id", type=int, required=True)
    record.add_argument("--draft-tag", required=True)
    record.add_argument("--asset-inventory", type=Path, required=True)
    record.add_argument("--verified-hashes", type=Path, required=True)
    record.add_argument("--publication-signer-service", required=True)
    record.add_argument("--output", type=Path, required=True)
    add_publication_verifier_arguments(record)

    verify_record = subcommands.add_parser("verify-publication-record")
    verify_record.add_argument("--authorization", type=Path, required=True)
    verify_record.add_argument("--record", type=Path, required=True)
    verify_record.add_argument("--schema", type=Path, required=True)
    add_publication_verifier_arguments(verify_record)

    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--candidate-schema", type=Path)
    parser.add_argument("--evidence-schema-paths", type=Path)
    parser.add_argument("--evidence-schema-paths-schema", type=Path)
    parser.add_argument("--signer-registry", type=Path)
    parser.add_argument("--signer-registry-schema", type=Path)
    parser.add_argument("--tag")
    parser.add_argument("--tag-signers", type=Path)
    parser.add_argument("--tag-signers-schema", type=Path)
    parser.add_argument("--installed-commit")
    parser.add_argument("--publication-signer-service")
    parser.add_argument("--version", default="0.1.0-beta.1")
    parser.add_argument("--output", type=Path)
    return parser


def _require_default_args(args: argparse.Namespace) -> None:
    required = (
        "candidate",
        "candidate_schema",
        "evidence_schema_paths",
        "evidence_schema_paths_schema",
        "signer_registry",
        "signer_registry_schema",
        "tag",
        "tag_signers",
        "tag_signers_schema",
        "installed_commit",
        "publication_signer_service",
        "output",
    )
    missing = [name.replace("_", "-") for name in required if getattr(args, name) is None]
    if missing:
        raise SystemExit("missing required release-gate arguments: " + ", ".join(missing))


def main(argv: tuple[str, ...] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "publication-field":
        authorization = _read_verified_publication_authorization(args, datetime.now(UTC))
        value = authorization.payload.get(args.field)
        if type(value) not in {str, int, bool} or value is None:
            raise ValueError("publication authorization field invalid")
        print(value)
        return 0
    if args.command == "merge-draft-assets":
        api = _load_json_file(args.api_inventory)
        verified = _load_json_file(args.verified_assets)
        if not isinstance(api, list) or not isinstance(verified, Mapping):
            raise ValueError("draft asset inputs invalid")
        _write_exclusive_json(args.output, merge_verified_draft_assets(api, cast(Any, verified)))
        return 0
    if args.command == "record-verified-draft":
        hashes = _load_json_file(args.verified_hashes)
        assets = _load_json_file(args.asset_inventory)
        if not isinstance(hashes, Mapping) or not isinstance(assets, Mapping):
            raise ValueError("draft receipt inputs invalid")
        now = datetime.now(UTC)
        authorization = _read_verified_publication_authorization(args, now)
        receipt = asyncio.run(
            _run_record_verified_draft(
                args,
                authorization,
                hashes,
                assets,
                now,
            )
        )
        _write_signed_evidence(args.output, receipt)
        return 0
    if args.command == "verify-publication-record":
        now = datetime.now(UTC)
        authorization = _read_verified_publication_authorization(args, now)
        record = _read_signed_evidence(args.record)
        schema = _load_publication_schema(args.schema)
        verify_publication_record(
            authorization,
            record,
            schema,
            _load_publication_registry(args),
            now,
        )
        print("publication-record: PASS")
        return 0
    _require_default_args(args)
    authorization = asyncio.run(_run_release_gate(args))
    _write_signed_evidence(args.output, authorization)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
