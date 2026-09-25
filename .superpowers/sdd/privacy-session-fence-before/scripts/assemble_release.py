from __future__ import annotations

import argparse
import asyncio
import hashlib
import inspect
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from collections.abc import Awaitable, Callable, Iterable, Mapping
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, cast

import jsonschema  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.evidence import (  # noqa: E402
    MAX_CONTROL_JSON_BYTES,
    MAX_SIGNED_EVIDENCE_BYTES,
    SignerRegistry,
    open_signed_evidence,
    parse_control_json,
    parse_signed_evidence,
    signed_envelope_sha256,
)
from scripts.qualify_release_artifacts import QUALIFIED_DISTRIBUTABLE_ROLES  # noqa: E402
from scripts.release_async import drain  # noqa: E402

REACHY_PACKAGE_ROLES = frozenset(
    {"reachy_package", "reachy_package_sha256", "reachy_package_manifest"}
)
REQUIRED_ROLES = frozenset(
    {
        "source_archive",
        "python_wheels",
        "admin_assets",
        *REACHY_PACKAGE_ROLES,
        "python_sbom",
        "npm_sbom",
        "license_inventory",
        "model_manifest",
        "qualification_manifest",
        "security_evidence",
        "acceptance_evidence",
        "soak_evidence",
        "family_trial_evidence",
        "p1r0_approval",
        "provenance",
    }
)
SIGNED_BUILD_ROLES = frozenset(
    {
        "source_archive",
        "python_wheels",
        "admin_assets",
        *REACHY_PACKAGE_ROLES,
        "python_sbom",
        "npm_sbom",
        "license_inventory",
        "model_manifest",
        "qualification_manifest",
        "provenance",
    }
)
EVIDENCE_ROLE_FIELDS = {
    "security_evidence": "security_evidence_sha256",
    "acceptance_evidence": "acceptance_report_sha256",
    "soak_evidence": "soak_evidence_sha256",
    "family_trial_evidence": "family_trial_sha256",
}
STREAM_BYTES = 1024 * 1024
MAX_CONTROL_BYTES = 16 * 1024 * 1024
MAX_ARTIFACT_BYTES = 4 * 1024 * 1024 * 1024
SAFE_ARTIFACT_BASENAME = re.compile(r"^[A-Za-z0-9._+\-]+$")
RELEASE_CANDIDATE_SCHEMA_PATH = ROOT / "release" / "schemas" / "release-candidate-v1.schema.json"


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


class QualificationVerifier(Protocol):
    def __call__(
        self,
        *,
        qualification_path: Path,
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


class ReachyVerifier(Protocol):
    def __call__(
        self,
        *,
        archive: Path,
        expected_sha256: str,
        manifest_path: Path,
        extract: Path | None,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class ReleaseInputs:
    version: str
    commit: str
    evidence_paths: Mapping[str, Path]
    schemas: Mapping[str, dict[str, Any]]
    registry: object
    now: datetime
    dependencies: object
    p1r0_path: Path
    p1r0_receipt_verifier: object
    p1r0_binding_context: object
    role_paths: Mapping[str, Path]
    evidence_verifier: EvidenceVerifier | None = None
    p1r0_verifier: P1R0Verifier | None = None
    qualification_verifier: QualificationVerifier | None = None
    reachy_verifier: ReachyVerifier | None = None


@dataclass(frozen=True, slots=True)
class Artifact:
    role: str
    path: str
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class ReleaseCandidate:
    schema_version: str
    version: str
    commit: str
    evidence_hashes: dict[str, str]
    p1r0_approval_sha256: str
    artifacts: tuple[Artifact, ...]


@dataclass(frozen=True, slots=True)
class CliVerificationContext:
    dependencies: object
    p1r0_receipt_verifier: object
    p1r0_binding_context: object
    close: Callable[[], Awaitable[None]]


class FrozenInput:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        try:
            named = self.path.stat(follow_symlinks=False)
        except OSError as error:
            raise RuntimeError("source path invalid") from error
        if not stat.S_ISREG(named.st_mode) or named.st_size > MAX_ARTIFACT_BYTES:
            raise RuntimeError("source path invalid")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            self.fd = os.open(self.path, flags)
        except OSError as error:
            raise RuntimeError("source path invalid") from error
        opened = os.fstat(self.fd)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            os.close(self.fd)
            raise RuntimeError("source changed")
        self.identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )

    def __enter__(self) -> FrozenInput:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        os.close(self.fd)

    def _rewind(self) -> None:
        os.lseek(self.fd, 0, os.SEEK_SET)

    def _verify_unchanged(self) -> None:
        opened = os.fstat(self.fd)
        try:
            named = self.path.stat(follow_symlinks=False)
        except OSError as error:
            raise RuntimeError("source changed") from error
        current = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        if current != self.identity or (named.st_dev, named.st_ino) != (
            opened.st_dev,
            opened.st_ino,
        ):
            raise RuntimeError("source changed")

    def digest(self) -> str:
        self._rewind()
        hasher = hashlib.sha256()
        remaining = self.identity[2]
        while remaining:
            chunk = os.read(self.fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("source changed")
            hasher.update(chunk)
            remaining -= len(chunk)
        if os.read(self.fd, 1):
            raise RuntimeError("source changed")
        self._verify_unchanged()
        return hasher.hexdigest()

    def bytes(self, limit: int = MAX_CONTROL_BYTES) -> bytes:
        if self.identity[2] > limit:
            raise RuntimeError("control file size limit")
        self._rewind()
        chunks: list[bytes] = []
        remaining = self.identity[2]
        while remaining:
            chunk = os.read(self.fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("source changed")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(self.fd, 1):
            raise RuntimeError("source changed")
        self._verify_unchanged()
        return b"".join(chunks)

    def copy_to(self, target: Path) -> None:
        target = Path(target)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        output = os.open(target, flags, 0o600)
        self._rewind()
        remaining = self.identity[2]
        try:
            while remaining:
                chunk = os.read(self.fd, min(STREAM_BYTES, remaining))
                if not chunk:
                    raise RuntimeError("source changed")
                view = memoryview(chunk)
                while view:
                    written = os.write(output, view)
                    view = view[written:]
                remaining -= len(chunk)
            if os.read(self.fd, 1):
                raise RuntimeError("source changed")
            os.fsync(output)
        finally:
            os.close(output)
        self._verify_unchanged()


def digest(path: Path) -> str:
    with FrozenInput(path) as source:
        return source.digest()


def read_frozen_bytes(path: Path, limit: int = MAX_CONTROL_BYTES) -> bytes:
    with FrozenInput(path) as source:
        return source.bytes(limit)


def _record_mapping(record: object, name: str) -> Mapping[str, Any]:
    value = record[name] if isinstance(record, Mapping) else getattr(record, name)
    if not isinstance(value, Mapping):
        raise RuntimeError(f"{name} invalid")
    return cast(Mapping[str, Any], value)


def _optional_record_string(record: object, name: str) -> str | None:
    value = record.get(name) if isinstance(record, Mapping) else getattr(record, name, None)
    if value is None:
        return None
    if not isinstance(value, str):
        raise RuntimeError(f"{name} invalid")
    return value


def _artifact_digest_row(path: Path) -> dict[str, int | str]:
    return {"sha256": digest(path), "size": path.stat(follow_symlinks=False).st_size}


def _normalize_artifacts(raw: object) -> dict[str, dict[str, Any]]:
    rows: object = raw if isinstance(raw, Mapping) else getattr(raw, "artifacts", None)
    result: dict[str, dict[str, Any]] = {}
    if isinstance(rows, Mapping):
        for role, item in rows.items():
            if not isinstance(role, str) or not isinstance(item, Mapping):
                raise RuntimeError("qualification artifact invalid")
            checksum = item.get("sha256")
            size = item.get("size")
            if role in result or not isinstance(checksum, str) or not isinstance(size, int):
                raise RuntimeError("qualification artifact invalid")
            result[role] = {"sha256": checksum, "size": size}
        return result
    if not isinstance(rows, Iterable) or isinstance(rows, (str, bytes)):
        raise RuntimeError("qualification artifact invalid")
    source: Iterable[object] = rows
    for item in source:
        if not isinstance(item, Mapping) or not isinstance(item.get("role"), str):
            raise RuntimeError("qualification artifact invalid")
        role = item["role"]
        size = item.get("size")
        checksum = item.get("sha256")
        if (
            role in result
            or not isinstance(checksum, str)
            or not isinstance(size, int)
            or len(checksum) != 64
        ):
            raise RuntimeError("qualification artifact invalid")
        result[role] = {"sha256": checksum, "size": size}
    return result


def _same_named_path_map(paths: Mapping[str, Path]) -> dict[str, str]:
    result: dict[str, str] = {}
    for role, path in paths.items():
        absolute = os.path.abspath(path)
        if absolute in result:
            raise RuntimeError("artifact source paths duplicate")
        result[absolute] = role
    return result


def _artifact_relative_path(role: str, basename: str) -> str:
    if not SAFE_ARTIFACT_BASENAME.fullmatch(basename):
        raise RuntimeError("artifact path invalid")
    if role == "reachy_package" and not basename.endswith(".tar.gz"):
        raise RuntimeError("artifact path invalid")
    if role == "reachy_package_manifest" and not basename.endswith(".tar.gz.manifest.json"):
        raise RuntimeError("artifact path invalid")
    if role == "reachy_package_sha256" and not basename.endswith(".tar.gz.sha256"):
        raise RuntimeError("artifact path invalid")
    family = "reachy" if role in REACHY_PACKAGE_ROLES else role
    return f"artifacts/{family}/{basename}"


def _release_candidate_payload(candidate: ReleaseCandidate) -> dict[str, Any]:
    payload = asdict(candidate)
    payload["artifacts"] = list(payload["artifacts"])
    return payload


def _validate_release_candidate_manifest(payload: Mapping[str, Any]) -> None:
    schema = json.loads(RELEASE_CANDIDATE_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        validator.validate(payload)
    except jsonschema.SchemaError as error:
        raise RuntimeError("release candidate schema invalid") from error
    except jsonschema.ValidationError as error:
        raise RuntimeError("release candidate manifest invalid") from error


def _default_evidence_verifier() -> EvidenceVerifier:
    try:
        from scripts.release_evidence_async import verify_evidence_set_async
    except ImportError as error:
        raise RuntimeError("async release evidence verifier is unavailable") from error
    return cast(EvidenceVerifier, verify_evidence_set_async)


def _default_qualification_verifier(
    *,
    qualification_path: Path,
    schemas: Mapping[str, dict[str, Any]],
    registry: object,
    version: str,
    commit: str,
    now: datetime,
    dependencies: object,
) -> object:
    if "qualification_artifact" not in schemas:
        raise RuntimeError("qualification schema missing")
    envelope = parse_signed_evidence(
        read_frozen_bytes(qualification_path, MAX_SIGNED_EVIDENCE_BYTES)
    )
    payload = open_signed_evidence(
        envelope,
        schemas["qualification_artifact"],
        cast(SignerRegistry, registry),
        "qualification",
        now,
    )
    if payload.get("candidate_version") != version or payload.get("commit") != commit:
        raise RuntimeError("qualification binding mismatch")
    expected = getattr(dependencies, "qualification_manifest_sha256", None)
    if expected is not None and signed_envelope_sha256(envelope) != expected:
        raise RuntimeError("qualification binding mismatch")
    return {"artifacts": payload["artifacts"]}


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
            cast(SignerRegistry, registry),
            evidence_hashes,
            version,
            commit,
            now,
            cast(Any, receipt_verifier),
            cast(Any, binding_context),
        )

    return verify


async def _maybe_await(value: object) -> object:
    if inspect.isawaitable(value):
        return await value
    return value


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(
        path,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_fsynced(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def verify_reachy_package_set(
    paths: Mapping[str, Path],
    verifier: ReachyVerifier | None = None,
) -> None:
    if set(paths) != REACHY_PACKAGE_ROLES:
        raise RuntimeError("Reachy artifact roles incomplete")
    archive = Path(paths["reachy_package"])
    checksum = Path(paths["reachy_package_sha256"])
    manifest = Path(paths["reachy_package_manifest"])
    if checksum.name != archive.name + ".sha256":
        raise RuntimeError("Reachy sidecar names mismatch")
    if manifest.name != archive.name + ".manifest.json":
        raise RuntimeError("Reachy sidecar names mismatch")
    expected = digest(archive)
    lines = read_frozen_bytes(checksum).decode("utf-8").splitlines()
    if lines != [f"{expected}  {archive.name}"]:
        raise RuntimeError("Reachy checksum sidecar mismatch")
    selected_verifier: ReachyVerifier
    if verifier is None:
        from scripts.verify_reachy_archive import verify as reachy_archive_verify

        selected_verifier = cast(ReachyVerifier, reachy_archive_verify)
    else:
        selected_verifier = verifier
    selected_verifier(
        archive=archive,
        expected_sha256=expected,
        manifest_path=manifest,
        extract=None,
    )


async def assemble(inputs: ReleaseInputs, output: Path) -> ReleaseCandidate:
    if set(inputs.role_paths) != REQUIRED_ROLES:
        if "qualification_manifest" not in inputs.role_paths:
            raise RuntimeError("qualification artifact missing")
        raise RuntimeError("artifact roles incomplete")
    if len({Path(path).name for path in inputs.role_paths.values()}) != len(inputs.role_paths):
        raise RuntimeError("artifact basenames are not unique")
    artifact_paths = {
        role: _artifact_relative_path(role, Path(path).name)
        for role, path in sorted(inputs.role_paths.items())
    }
    if len(set(artifact_paths.values())) != len(artifact_paths):
        raise RuntimeError("artifact paths are not unique")

    source_roles = _same_named_path_map(inputs.role_paths)
    evidence_roles: dict[str, str] = {}
    for name, path in inputs.evidence_paths.items():
        role = source_roles.get(os.path.abspath(path))
        if role is None:
            raise RuntimeError("evidence input differs from candidate role")
        evidence_roles[name] = role
    if source_roles.get(os.path.abspath(inputs.p1r0_path)) != "p1r0_approval":
        raise RuntimeError("P1R0 input differs from contained P1R0")

    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".release-candidate-", dir=output.parent))
    os.chmod(stage, 0o700)

    try:
        with ExitStack() as stack:
            frozen = {
                role: stack.enter_context(FrozenInput(path))
                for role, path in sorted(inputs.role_paths.items())
            }
            copied: dict[str, Path] = {}
            for role, source in sorted(frozen.items()):
                target = stage / artifact_paths[role]
                target.parent.mkdir(parents=True, exist_ok=True)
                source.copy_to(target)
                copied[role] = target

            staged_evidence = {name: copied[role] for name, role in evidence_roles.items()}
            for role in (*EVIDENCE_ROLE_FIELDS, "qualification_manifest", "p1r0_approval"):
                if copied[role].stat(follow_symlinks=False).st_size > MAX_SIGNED_EVIDENCE_BYTES:
                    raise RuntimeError("signed evidence size limit")
            evidence_verifier = inputs.evidence_verifier or _default_evidence_verifier()
            verified = evidence_verifier(
                staged_evidence,
                inputs.schemas,
                inputs.registry,
                inputs.version,
                inputs.commit,
                inputs.now,
                inputs.dependencies,
            )
            verified = await _maybe_await(verified)
            evidence_hashes = dict(_record_mapping(verified, "evidence_hashes"))
            artifact_inventory = _record_mapping(verified, "artifact_inventory")
            qualification_manifest_sha256 = _optional_record_string(
                verified,
                "qualification_manifest_sha256",
            )

            qualification_verifier = (
                inputs.qualification_verifier or _default_qualification_verifier
            )
            qualification = qualification_verifier(
                qualification_path=copied["qualification_manifest"],
                schemas=inputs.schemas,
                registry=inputs.registry,
                version=inputs.version,
                commit=inputs.commit,
                now=inputs.now,
                dependencies=inputs.dependencies,
            )
            qualification = await _maybe_await(qualification)
            qualified = _normalize_artifacts(qualification)
            if set(qualified) != QUALIFIED_DISTRIBUTABLE_ROLES:
                raise RuntimeError("qualification artifact roles invalid")

            artifacts = tuple(
                Artifact(
                    role=role,
                    path=target.relative_to(stage).as_posix(),
                    sha256=cast(str, (row := _artifact_digest_row(target))["sha256"]),
                    size=cast(int, row["size"]),
                )
                for role, target in sorted(copied.items())
            )
            by_role = {item.role: item for item in artifacts}
            if (
                qualification_manifest_sha256 is not None
                and by_role["qualification_manifest"].sha256 != qualification_manifest_sha256
            ):
                raise RuntimeError("qualification binding mismatch")
            for role in SIGNED_BUILD_ROLES:
                expected = artifact_inventory.get(role)
                item = by_role[role]
                if (
                    not isinstance(expected, Mapping)
                    or item.sha256 != expected.get("sha256")
                    or item.size != expected.get("size")
                ):
                    raise RuntimeError(f"signed artifact mismatch: {role}")
            for role, expected in qualified.items():
                qualified_item = by_role.get(role)
                if (
                    qualified_item is None
                    or qualified_item.sha256 != expected["sha256"]
                    or qualified_item.size != expected["size"]
                ):
                    raise RuntimeError(f"qualified artifact mismatch: {role}")

            verify_reachy_package_set(
                {role: copied[role] for role in REACHY_PACKAGE_ROLES},
                inputs.reachy_verifier,
            )

            for role, field in EVIDENCE_ROLE_FIELDS.items():
                if by_role[role].sha256 != evidence_hashes.get(field):
                    raise RuntimeError(f"evidence file is not canonical: {role}")

            p1r0_verifier = inputs.p1r0_verifier or _default_p1r0_verifier()
            p1r0 = p1r0_verifier(
                p1r0_path=copied["p1r0_approval"],
                schemas=inputs.schemas,
                registry=inputs.registry,
                evidence_hashes=evidence_hashes,
                version=inputs.version,
                commit=inputs.commit,
                now=inputs.now,
                receipt_verifier=inputs.p1r0_receipt_verifier,
                binding_context=inputs.p1r0_binding_context,
            )
            p1r0 = await _maybe_await(p1r0)
            if not bool(getattr(p1r0, "allowed", False)):
                raise RuntimeError("P1R0 blocked")

            if len({item.path for item in artifacts}) != len(artifacts):
                raise RuntimeError("artifact paths are not unique")

            sums = "".join(
                f"{item.sha256}  {item.path}\n"
                for item in sorted(artifacts, key=lambda row: row.path)
            )
            _write_fsynced(stage / "SHA256SUMS", sums.encode("utf-8"))

            result = ReleaseCandidate(
                "tuntun.release-candidate.v1",
                inputs.version,
                inputs.commit,
                evidence_hashes,
                by_role["p1r0_approval"].sha256,
                artifacts,
            )
            payload = _release_candidate_payload(result)
            _validate_release_candidate_manifest(payload)
            manifest = (
                json.dumps(
                    payload,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
                + b"\n"
            )
            _write_fsynced(stage / "release-candidate.json", manifest)

            for item in artifacts:
                target = stage / item.path
                if (
                    digest(target) != item.sha256
                    or target.stat(follow_symlinks=False).st_size != item.size
                ):
                    raise RuntimeError("staged artifact changed before publication")
            for source in frozen.values():
                source._verify_unchanged()
            directories = {stage, stage / "artifacts", *(path.parent for path in copied.values())}
            for directory in directories:
                _fsync_directory(directory)

        os.replace(stage, output)
        _fsync_directory(output.parent)
        return result
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Assemble a Tuntun Phase 1 release candidate")
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--qualification-manifest", type=Path, required=True)
    parser.add_argument("--role-paths", type=Path, required=True)
    parser.add_argument("--security", type=Path, required=True)
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--soak-bundle", type=Path, required=True)
    parser.add_argument("--trial", type=Path, required=True)
    parser.add_argument("--p1r0", type=Path, required=True)
    parser.add_argument("--evidence-schema-paths", type=Path, required=True)
    parser.add_argument("--evidence-schema-paths-schema", type=Path, required=True)
    parser.add_argument("--signer-registry", type=Path, required=True)
    parser.add_argument("--signer-registry-schema", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def _resolve_cli_path(path: Path) -> Path:
    return path if path.is_absolute() else Path.cwd() / path


def _load_cli_role_paths(path: Path) -> dict[str, Path]:
    raw = parse_control_json(path, max_bytes=MAX_CONTROL_JSON_BYTES, require_canonical=False)
    if isinstance(raw, Mapping) and isinstance(raw.get("role_paths"), Mapping):
        raw = raw["role_paths"]
    if not isinstance(raw, Mapping):
        raise RuntimeError("role paths invalid")
    result: dict[str, Path] = {}
    for role, value in raw.items():
        if type(role) is not str or type(value) is not str or not value:
            raise RuntimeError("role paths invalid")
        result[role] = _resolve_cli_path(Path(value))
    return result


def _load_cli_schemas(document_path: Path, schema_path: Path) -> dict[str, dict[str, Any]]:
    from scripts.evidence_schema_paths import load_evidence_schema_paths

    paths = load_evidence_schema_paths(document_path, schema_path)
    result: dict[str, dict[str, Any]] = {}
    for role, path in paths.items():
        value = parse_control_json(path, max_bytes=512 * 1024, require_canonical=False)
        if type(value) is not dict:
            raise RuntimeError("release evidence schema invalid")
        jsonschema.Draft202012Validator.check_schema(value)
        result[role] = value
    return result


def _load_cli_registry(registry_path: Path, registry_schema_path: Path) -> SignerRegistry:
    return SignerRegistry.load(registry_schema_path, registry_path)


async def _build_cli_verification_context(
    *,
    version: str,
    commit: str,
    now: datetime,
    arguments: argparse.Namespace,
) -> CliVerificationContext:
    from scripts.evidence_schema_paths import load_evidence_schema_paths
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    composition = load_release_ceremony_composition()
    try:
        schema_paths = load_evidence_schema_paths(
            arguments.evidence_schema_paths,
            arguments.evidence_schema_paths_schema,
        )
        composition.require_release_schema_paths(schema_paths)
        composition.require_signer_registry_paths(
            arguments.signer_registry,
            arguments.signer_registry_schema,
        )
        dependencies = composition.async_release_verification_dependencies(
            current_candidate=(version, commit),
            now=now,
        )
        receipt_verifier = composition.p1r0_receipt_verifier(
            current_candidate=(version, commit),
        )
        binding_context = composition.p1r0_binding_context()
    except BaseException as primary:
        try:
            await drain(composition.aclose())
        except BaseException as cleanup:
            raise primary from cleanup
        raise
    return CliVerificationContext(
        dependencies=dependencies,
        p1r0_receipt_verifier=receipt_verifier,
        p1r0_binding_context=binding_context,
        close=composition.aclose,
    )


async def _cmd_assemble(arguments: argparse.Namespace) -> int:
    now = datetime.now(UTC)
    schemas = _load_cli_schemas(
        arguments.evidence_schema_paths,
        arguments.evidence_schema_paths_schema,
    )
    registry = _load_cli_registry(arguments.signer_registry, arguments.signer_registry_schema)
    context = await _build_cli_verification_context(
        version=arguments.version,
        commit=arguments.commit,
        now=now,
        arguments=arguments,
    )
    with ExitStack() as staging:
        try:
            output = Path(arguments.output)
            if output.exists() or output.is_symlink():
                raise FileExistsError(output)
            output.parent.mkdir(parents=True, exist_ok=True)
            private_root = Path(
                staging.enter_context(
                    tempfile.TemporaryDirectory(prefix=".release-assembly-", dir=output.parent)
                )
            )
            private_candidate = private_root / "candidate"
            role_paths = _load_cli_role_paths(arguments.role_paths)
            role_paths.update(
                {
                    "qualification_manifest": _resolve_cli_path(arguments.qualification_manifest),
                    "security_evidence": _resolve_cli_path(arguments.security),
                    "acceptance_evidence": _resolve_cli_path(arguments.acceptance),
                    "soak_evidence": _resolve_cli_path(arguments.soak_bundle),
                    "family_trial_evidence": _resolve_cli_path(arguments.trial),
                    "p1r0_approval": _resolve_cli_path(arguments.p1r0),
                }
            )
            inputs = ReleaseInputs(
                version=arguments.version,
                commit=arguments.commit,
                evidence_paths={
                    "security": role_paths["security_evidence"],
                    "acceptance": role_paths["acceptance_evidence"],
                    "soak_bundle": role_paths["soak_evidence"],
                    "family_trial": role_paths["family_trial_evidence"],
                },
                schemas=schemas,
                registry=registry,
                now=now,
                dependencies=context.dependencies,
                p1r0_path=role_paths["p1r0_approval"],
                p1r0_receipt_verifier=context.p1r0_receipt_verifier,
                p1r0_binding_context=context.p1r0_binding_context,
                role_paths=role_paths,
            )
            # The direct API still assembles atomically, but the CLI keeps its
            # candidate private until owned verification resources finish closing.
            await assemble(inputs, private_candidate)
        except BaseException as primary:
            try:
                await drain(context.close())
            except BaseException as cleanup:
                raise primary from cleanup
            raise
        await drain(context.close())
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        os.replace(private_candidate, output)
        _fsync_directory(output.parent)
    return 0


def main(argv: Iterable[str] | None = None) -> int:
    arguments = _build_parser().parse_args(tuple(argv) if argv is not None else None)
    try:
        return asyncio.run(_cmd_assemble(arguments))
    except Exception as error:
        print(f"release assembly: FAIL: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
