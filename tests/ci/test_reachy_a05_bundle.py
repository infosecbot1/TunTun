from __future__ import annotations

import hashlib
import json
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from scripts.build_reachy_a05_bundle import (
    LAUNCHER_BYTES,
    ReachyA05BundleBuildError,
    build_reachy_a05_bundle,
)

SOURCE_COMMIT = "a" * 40
CAPABILITY_SHA256 = "b" * 64
COMMISSIONING_SHA256 = "c" * 64
RUNTIME_SHA256 = "d" * 64
DISPATCHER_SHA256 = "e" * 64
RUNTIME_PYTHON_EXECUTABLE = "/venvs/apps_venv/bin/python3"


def _wheel_bytes(
    *,
    distribution: str,
    filename: str,
    extra_members: dict[str, bytes] | None = None,
    root_is_purelib: bool = True,
    tag: str = "py3-none-any",
) -> bytes:
    output = BytesIO()
    wheel_metadata = (
        "Wheel-Version: 1.0\n"
        "Generator: tuntun-test\n"
        f"Root-Is-Purelib: {str(root_is_purelib).lower()}\n"
        f"Tag: {tag}\n"
    ).encode()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
        for name, body in (extra_members or {}).items():
            archive.writestr(name, body)
    path = Path(filename)
    assert path.suffix == ".whl"
    return output.getvalue()


def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    contracts.write_bytes(_wheel_bytes(distribution="tuntun_contracts", filename=contracts.name))
    edge.write_bytes(_wheel_bytes(distribution="tuntun_edge", filename=edge.name))
    return contracts, edge


def test_build_bundle_is_deterministic_and_contains_only_two_project_wheels(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)

    first = build_reachy_a05_bundle(
        wheel_paths=(edge, contracts),
        runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
        source_commit=SOURCE_COMMIT,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        dispatcher_sha256=DISPATCHER_SHA256,
    )
    second = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
        source_commit=SOURCE_COMMIT,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        dispatcher_sha256=DISPATCHER_SHA256,
    )

    assert first.archive_bytes == second.archive_bytes
    assert first.bundle_sha256 == _dispatch_bundle_sha256(first.stage_payload["artifacts"])
    assert first.stage_payload["bundle_sha256"] == first.bundle_sha256
    assert first.descriptor.bundle_sha256 == first.bundle_sha256
    assert first.descriptor.archive_sha256 == hashlib.sha256(first.archive_bytes).hexdigest()
    assert (
        first.descriptor.artifact_bytes_sha256 == hashlib.sha256(first.artifact_bytes).hexdigest()
    )

    with zipfile.ZipFile(BytesIO(first.archive_bytes)) as archive:
        assert archive.namelist() == [
            "manifest.json",
            "bin/python",
            "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
            "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
        ]
        manifest = json.loads(archive.read("manifest.json"))
        launcher = archive.read("bin/python")

    assert manifest["artifacts"] == first.stage_payload["artifacts"][1:]
    assert manifest == {
        "artifacts": manifest["artifacts"],
        "entrypoint": ["bin/python", "-m", "tuntun_edge.cli.ptt"],
        "runtime_python_executable": RUNTIME_PYTHON_EXECUTABLE,
        "schema_version": "tuntun.reachy-a05-bundle-manifest.v1",
    }
    assert launcher == LAUNCHER_BYTES
    assert launcher.startswith(f"#!{RUNTIME_PYTHON_EXECUTABLE}\n".encode())
    assert b"/usr/bin/env" not in launcher
    assert b"env python" not in launcher
    assert [artifact["path"] for artifact in first.stage_payload["artifacts"]] == [
        "manifest.json",
        "bin/python",
        "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
        "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
    ]
    assert first.artifact_bytes.startswith(archive_canonical_manifest_bytes(manifest))


def archive_canonical_manifest_bytes(manifest: dict[str, object]) -> bytes:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _dispatch_bundle_sha256(artifacts: object) -> str:
    assert isinstance(artifacts, list)
    manifest_record = artifacts[0]
    assert isinstance(manifest_record, dict)
    descriptor = {
        "schema_version": "tuntun.reachy-a05-bundle.v1",
        "manifest_sha256": manifest_record["sha256"],
        "artifacts": artifacts,
    }
    return hashlib.sha256(archive_canonical_manifest_bytes(descriptor)).hexdigest()


def test_bundle_rejects_native_or_support_wheel_members_before_archive(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    edge.write_bytes(
        _wheel_bytes(
            distribution="tuntun_edge",
            filename=edge.name,
            extra_members={"tuntun_edge/_native.dylib": b"compiled"},
        )
    )

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


def test_bundle_requires_exact_contracts_and_edge_py3_none_any_wheels(
    tmp_path: Path,
) -> None:
    contracts, _edge = _write_project_wheels(tmp_path)
    support = tmp_path / "typing_extensions-4.16.0-py3-none-any.whl"
    support.write_bytes(_wheel_bytes(distribution="typing_extensions", filename=support.name))

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, support),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            dispatcher_sha256=DISPATCHER_SHA256,
        )
