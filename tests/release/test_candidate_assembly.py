from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jsonschema
import pytest

from scripts.assemble_release import (
    EVIDENCE_ROLE_FIELDS,
    REACHY_PACKAGE_ROLES,
    REQUIRED_ROLES,
    SIGNED_BUILD_ROLES,
    FrozenInput,
    ReleaseInputs,
    assemble,
    digest,
)
from scripts.assemble_release import main as assemble_release_main
from scripts.evidence import canonical
from scripts.qualify_release_artifacts import QUALIFIED_DISTRIBUTABLE_ROLES

VERSION = "0.1.0-beta.1"
COMMIT = "4a9af98b3851ac97f04c391454a0a2712f41cb4b"


def _file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _inventory(
    paths: Mapping[str, Path],
    roles: set[str] | frozenset[str],
) -> dict[str, dict[str, Any]]:
    return {
        role: {"sha256": _file_sha256(paths[role]), "size": paths[role].stat().st_size}
        for role in sorted(roles)
    }


def _schema_artifact_path(role: str) -> str:
    if role == "reachy_package":
        return "artifacts/reachy/reachy-phase1.tar.gz"
    if role == "reachy_package_sha256":
        return "artifacts/reachy/reachy-phase1.tar.gz.sha256"
    if role == "reachy_package_manifest":
        return "artifacts/reachy/reachy-phase1.tar.gz.manifest.json"
    return f"artifacts/{role}/{role}.json"


@dataclass
class AssemblyFixture:
    role_paths: dict[str, Path]
    artifact_inventory: dict[str, dict[str, Any]]
    qualified_artifacts: dict[str, dict[str, Any]]
    verifier: RecordingEvidenceVerifier
    p1r0_verifier: RecordingP1R0Verifier
    qualification_verifier: RecordingQualificationVerifier

    def inputs(self) -> ReleaseInputs:
        return ReleaseInputs(
            version=VERSION,
            commit=COMMIT,
            evidence_paths={
                "security": self.role_paths["security_evidence"],
                "acceptance": self.role_paths["acceptance_evidence"],
                "soak": self.role_paths["soak_evidence"],
                "family_trial": self.role_paths["family_trial_evidence"],
            },
            schemas={"p1r0_approval": {"type": "object"}},
            registry=object(),
            now=datetime(2026, 9, 11, 12, 0, tzinfo=UTC),
            dependencies=SimpleNamespace(
                artifact_inventory=self.artifact_inventory,
                qualified_artifacts=self.qualified_artifacts,
            ),
            p1r0_path=self.role_paths["p1r0_approval"],
            p1r0_receipt_verifier=object(),
            p1r0_binding_context=object(),
            role_paths=self.role_paths,
            evidence_verifier=self.verifier,
            p1r0_verifier=self.p1r0_verifier,
            qualification_verifier=self.qualification_verifier,
            reachy_verifier=lambda **_kwargs: None,
        )

    def mutate_qualification_boundary(self, mutation: str) -> None:
        if mutation == "omit_qualification":
            del self.role_paths["qualification_manifest"]
        elif mutation == "wrong_qualified_bytes":
            self.qualified_artifacts["python_wheels"] = {
                **self.qualified_artifacts["python_wheels"],
                "sha256": "0" * 64,
            }
        elif mutation == "later_rebuild":
            self.role_paths["python_wheels"].write_bytes(b"rebuilt wheel bytes\n")
            self.artifact_inventory["python_wheels"] = {
                "sha256": _file_sha256(self.role_paths["python_wheels"]),
                "size": self.role_paths["python_wheels"].stat().st_size,
            }
        else:
            raise AssertionError(mutation)


class RecordingEvidenceVerifier:
    def __init__(self) -> None:
        self.seen_paths: dict[str, Path] = {}

    def __call__(
        self,
        evidence_paths: Mapping[str, Path],
        _schemas: Mapping[str, dict[str, Any]],
        _registry: object,
        version: str,
        commit: str,
        _now: datetime,
        dependencies: SimpleNamespace,
    ) -> SimpleNamespace:
        assert version == VERSION
        assert commit == COMMIT
        self.seen_paths = {name: Path(path) for name, path in evidence_paths.items()}
        role_by_name = {
            "security": "security_evidence",
            "acceptance": "acceptance_evidence",
            "soak": "soak_evidence",
            "soak_bundle": "soak_evidence",
            "family_trial": "family_trial_evidence",
        }
        hashes = {
            EVIDENCE_ROLE_FIELDS[role]: _file_sha256(self.seen_paths[name])
            for name, role in role_by_name.items()
            if name in self.seen_paths
        }
        return SimpleNamespace(
            evidence_hashes=hashes,
            artifact_inventory=dependencies.artifact_inventory,
        )


class RecordingP1R0Verifier:
    def __init__(self, *, allowed: bool = True) -> None:
        self.allowed = allowed
        self.seen: dict[str, Any] = {}

    def __call__(
        self,
        *,
        p1r0_path: Path,
        evidence_hashes: Mapping[str, str],
        version: str,
        commit: str,
        receipt_verifier: object,
        binding_context: object,
        **_kwargs: Any,
    ) -> SimpleNamespace:
        self.seen = {
            "p1r0_path": p1r0_path,
            "evidence_hashes": dict(evidence_hashes),
            "version": version,
            "commit": commit,
            "receipt_verifier": receipt_verifier,
            "binding_context": binding_context,
        }
        return SimpleNamespace(allowed=self.allowed, failures=() if self.allowed else ("p1r0",))


class RecordingQualificationVerifier:
    def __init__(self) -> None:
        self.path: Path | None = None

    def __call__(
        self,
        *,
        qualification_path: Path,
        version: str,
        commit: str,
        dependencies: SimpleNamespace,
        **_kwargs: Any,
    ) -> SimpleNamespace:
        assert version == VERSION
        assert commit == COMMIT
        self.path = qualification_path
        return SimpleNamespace(artifacts=dependencies.qualified_artifacts)


@pytest.fixture
def assembly_fixture(tmp_path: Path) -> AssemblyFixture:
    root = tmp_path / "inputs"
    root.mkdir()
    role_paths: dict[str, Path] = {}
    for role in sorted(REQUIRED_ROLES):
        name = f"{role}.json"
        if role == "reachy_package":
            name = "reachy-phase1.tar.gz"
        elif role == "reachy_package_sha256":
            name = "reachy-phase1.tar.gz.sha256"
        elif role == "reachy_package_manifest":
            name = "reachy-phase1.tar.gz.manifest.json"
        path = root / name
        path.write_bytes(canonical({"role": role, "version": VERSION, "commit": COMMIT}))
        role_paths[role] = path
    archive_digest = _file_sha256(role_paths["reachy_package"])
    role_paths["reachy_package_sha256"].write_text(
        f"{archive_digest}  {role_paths['reachy_package'].name}\n",
        encoding="utf-8",
    )
    role_paths["reachy_package_manifest"].write_bytes(
        canonical({"schema_version": "synthetic.reachy-manifest.v1", "sha256": archive_digest})
    )
    return AssemblyFixture(
        role_paths=role_paths,
        artifact_inventory=_inventory(role_paths, SIGNED_BUILD_ROLES),
        qualified_artifacts=_inventory(role_paths, QUALIFIED_DISTRIBUTABLE_ROLES),
        verifier=RecordingEvidenceVerifier(),
        p1r0_verifier=RecordingP1R0Verifier(),
        qualification_verifier=RecordingQualificationVerifier(),
    )


@pytest.mark.asyncio
async def test_candidate_is_complete_clean_and_bound(
    assembly_fixture: AssemblyFixture, tmp_path: Path
) -> None:
    output = tmp_path / "candidate"

    candidate = await assemble(assembly_fixture.inputs(), output)

    assert output.is_dir()
    assert {item.role for item in candidate.artifacts} == REQUIRED_ROLES
    assert candidate.version == VERSION
    assert candidate.commit == COMMIT
    assert candidate.schema_version == "tuntun.release-candidate.v1"
    assert set(candidate.evidence_hashes) == {
        "acceptance_report_sha256",
        "security_evidence_sha256",
        "soak_evidence_sha256",
        "family_trial_sha256",
    }
    assert candidate.p1r0_approval_sha256 == digest(assembly_fixture.role_paths["p1r0_approval"])
    by_role = {item.role: item for item in candidate.artifacts}
    reachy_paths = [output / by_role[role].path for role in REACHY_PACKAGE_ROLES]
    release_schema = json.loads(
        Path("release/schemas/release-candidate-v1.schema.json").read_text(encoding="utf-8")
    )
    release_manifest = json.loads((output / "release-candidate.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(release_schema).validate(release_manifest)
    assert len({path.parent for path in reachy_paths}) == 1
    assert (output / "SHA256SUMS").read_text(encoding="utf-8").splitlines() == [
        f"{item.sha256}  {item.path}"
        for item in sorted(candidate.artifacts, key=lambda row: row.path)
    ]
    assert all(
        path.parent.parent.parent.parent == output.parent
        and path.parent.parent.parent.name.startswith(".release-candidate-")
        for path in assembly_fixture.verifier.seen_paths.values()
    )
    assert not any(
        path in assembly_fixture.role_paths.values()
        for path in assembly_fixture.verifier.seen_paths.values()
    )
    assert assembly_fixture.qualification_verifier.path is not None
    p1r0_path = assembly_fixture.p1r0_verifier.seen["p1r0_path"]
    assert p1r0_path.parent.parent.parent.parent == output.parent
    assert p1r0_path.parent.parent.parent.name.startswith(".release-candidate-")


def test_assemble_release_cli_rejects_unknown_arguments() -> None:
    with pytest.raises(SystemExit):
        assemble_release_main(("--unknown-release-argument",))


def test_assemble_release_cli_consumes_role_paths_and_writes_candidate(
    assembly_fixture: AssemblyFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.assemble_release as release

    role_paths = tmp_path / "role-paths.json"
    role_paths.write_text(
        json.dumps(
            {role: path.as_posix() for role, path in sorted(assembly_fixture.role_paths.items())},
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "candidate"
    registry = tmp_path / "evidence-signers-v1.json"
    registry_schema = tmp_path / "evidence-signers-v1.schema.json"
    registry.write_text("{}", encoding="utf-8")
    registry_schema.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        release,
        "_load_cli_schemas",
        lambda *_args, **_kwargs: {"p1r0_approval": {"type": "object"}},
    )
    monkeypatch.setattr(release, "_load_cli_registry", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(
        release,
        "_build_cli_verification_context",
        lambda *_args, **_kwargs: release.CliVerificationContext(
            dependencies=SimpleNamespace(
                artifact_inventory=assembly_fixture.artifact_inventory,
                qualified_artifacts=assembly_fixture.qualified_artifacts,
            ),
            p1r0_receipt_verifier=object(),
            p1r0_binding_context=object(),
            close=lambda: None,
        ),
    )
    monkeypatch.setattr(release, "_default_evidence_verifier", lambda: assembly_fixture.verifier)
    monkeypatch.setattr(release, "_default_p1r0_verifier", lambda: assembly_fixture.p1r0_verifier)
    monkeypatch.setattr(
        release,
        "_default_qualification_verifier",
        assembly_fixture.qualification_verifier,
    )
    monkeypatch.setattr(release, "verify_reachy_package_set", lambda *_args, **_kwargs: None)

    result = assemble_release_main(
        (
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--qualification-manifest",
            str(assembly_fixture.role_paths["qualification_manifest"]),
            "--role-paths",
            str(role_paths),
            "--security",
            str(assembly_fixture.role_paths["security_evidence"]),
            "--acceptance",
            str(assembly_fixture.role_paths["acceptance_evidence"]),
            "--soak-bundle",
            str(assembly_fixture.role_paths["soak_evidence"]),
            "--trial",
            str(assembly_fixture.role_paths["family_trial_evidence"]),
            "--p1r0",
            str(assembly_fixture.role_paths["p1r0_approval"]),
            "--evidence-schema-paths",
            "release/evidence-schema-paths-v1.json",
            "--evidence-schema-paths-schema",
            "release/schemas/evidence-schema-paths-v1.schema.json",
            "--signer-registry",
            str(registry),
            "--signer-registry-schema",
            str(registry_schema),
            "--output",
            str(output),
        )
    )

    assert result == 0
    assert (output / "release-candidate.json").is_file()
    assert (output / "SHA256SUMS").is_file()


@pytest.mark.asyncio
async def test_unsafe_artifact_basename_blocks_publication(
    assembly_fixture: AssemblyFixture, tmp_path: Path
) -> None:
    original = assembly_fixture.role_paths["python_wheels"]
    unsafe = original.with_name("python wheels.json")
    unsafe.write_bytes(original.read_bytes())
    assembly_fixture.role_paths["python_wheels"] = unsafe
    updated_row = {"sha256": _file_sha256(unsafe), "size": unsafe.stat().st_size}
    assembly_fixture.artifact_inventory["python_wheels"] = updated_row
    assembly_fixture.qualified_artifacts["python_wheels"] = updated_row

    output = tmp_path / "candidate"

    with pytest.raises(RuntimeError, match="artifact path invalid|release candidate manifest"):
        await assemble(assembly_fixture.inputs(), output)
    assert not output.exists()
    assert tuple(tmp_path.glob(".release-candidate-*")) == ()


def test_release_candidate_schema_is_strict_and_has_no_publication_url(
    assembly_fixture: AssemblyFixture,
) -> None:
    schema = json.loads(
        Path("release/schemas/release-candidate-v1.schema.json").read_text(encoding="utf-8")
    )
    artifact_rows = [
        {
            "role": role,
            "path": _schema_artifact_path(role),
            "sha256": values["sha256"],
            "size": values["size"],
        }
        for role, values in sorted(_inventory(assembly_fixture.role_paths, REQUIRED_ROLES).items())
    ]
    manifest = {
        "schema_version": "tuntun.release-candidate.v1",
        "version": VERSION,
        "commit": COMMIT,
        "evidence_hashes": {
            "acceptance_report_sha256": "a" * 64,
            "security_evidence_sha256": "b" * 64,
            "soak_evidence_sha256": "c" * 64,
            "family_trial_sha256": "d" * 64,
        },
        "p1r0_approval_sha256": "e" * 64,
        "artifacts": artifact_rows,
    }

    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.Draft202012Validator(schema).validate(manifest)

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate({**manifest, "publication_url": "none"})
    extra_artifact = copy.deepcopy(manifest)
    extra_artifact["artifacts"][0]["extra"] = True
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(extra_artifact)
    duplicate_role = copy.deepcopy(manifest)
    duplicate_role["artifacts"][1]["role"] = duplicate_role["artifacts"][0]["role"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(duplicate_role)
    duplicate_path = copy.deepcopy(manifest)
    duplicate_path["artifacts"][1]["path"] = duplicate_path["artifacts"][0]["path"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(duplicate_path)
    unsafe_path = copy.deepcopy(manifest)
    unsafe_path["artifacts"][0]["path"] = "/tmp/escape"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(unsafe_path)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", tuple(sorted(REACHY_PACKAGE_ROLES)))
async def test_missing_reachy_installer_sidecar_blocks_assembly(
    assembly_fixture: AssemblyFixture, tmp_path: Path, role: str
) -> None:
    del assembly_fixture.role_paths[role]

    with pytest.raises(RuntimeError, match="artifact roles incomplete"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ("reachy_package_sha256", "reachy_package_manifest"))
async def test_substituted_reachy_installer_sidecar_blocks_assembly(
    assembly_fixture: AssemblyFixture, tmp_path: Path, role: str
) -> None:
    assembly_fixture.role_paths[role].write_bytes(b"substituted")

    with pytest.raises(RuntimeError, match="signed artifact mismatch"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")


@pytest.mark.asyncio
async def test_build_role_must_equal_signed_security_inventory(
    assembly_fixture: AssemblyFixture, tmp_path: Path
) -> None:
    assembly_fixture.role_paths["python_wheels"].write_bytes(b"different but self-consistent")

    with pytest.raises(RuntimeError, match="signed artifact mismatch"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    ("omit_qualification", "wrong_qualified_bytes", "later_rebuild"),
)
async def test_candidate_must_consume_exact_qualification_without_rebuild(
    assembly_fixture: AssemblyFixture, tmp_path: Path, mutation: str
) -> None:
    assembly_fixture.mutate_qualification_boundary(mutation)

    with pytest.raises(RuntimeError, match="qualification|qualified artifact mismatch"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")


@pytest.mark.asyncio
async def test_p1r0_rejection_blocks_assembly(
    assembly_fixture: AssemblyFixture, tmp_path: Path
) -> None:
    assembly_fixture.p1r0_verifier = RecordingP1R0Verifier(allowed=False)

    with pytest.raises(RuntimeError, match="P1R0 blocked"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role",
    (
        "python_wheels",
        "qualification_manifest",
        "security_evidence",
        "acceptance_evidence",
        "p1r0_approval",
    ),
)
@pytest.mark.parametrize("mutation", ("replace", "grow", "truncate"))
async def test_source_mutation_during_frozen_copy_never_enters_candidate(
    assembly_fixture: AssemblyFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    role: str,
    mutation: str,
) -> None:
    original_copy_to = FrozenInput.copy_to
    target_source = assembly_fixture.role_paths[role]
    mutated = False

    def copy_and_mutate(source: FrozenInput, target: Path) -> None:
        nonlocal mutated
        original_copy_to(source, target)
        if source.path == target_source and not mutated:
            mutated = True
            if mutation == "replace":
                target_source.unlink()
                target_source.write_bytes(b"replacement bytes\n")
            elif mutation == "grow":
                with target_source.open("ab") as stream:
                    stream.write(b"grown\n")
            elif mutation == "truncate":
                target_source.write_bytes(b"")
            else:
                raise AssertionError(mutation)

    monkeypatch.setattr(FrozenInput, "copy_to", copy_and_mutate)

    with pytest.raises(RuntimeError, match="source changed|artifact mismatch"):
        await assemble(assembly_fixture.inputs(), tmp_path / "candidate")
    assert mutated
    assert not (tmp_path / "candidate").exists()
