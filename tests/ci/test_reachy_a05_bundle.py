from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from collections.abc import Mapping, Sequence
from io import BytesIO
from pathlib import Path
from typing import cast

import pytest
from tuntun_contracts.base import canonical_mapping_bytes

from scripts.build_reachy_a05_bundle import (
    LAUNCHER_BYTES,
    ReachyA05BundleBuildError,
    build_reachy_a05_bundle,
)
from scripts.build_workspace_pure_wheel import build_workspace_pure_wheel

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_COMMIT = "a" * 40
CAPABILITY_SHA256 = "b" * 64
COMMISSIONING_SHA256 = "c" * 64
DISPATCHER_SHA256 = "e" * 64
RUNTIME_PYTHON_EXECUTABLE = "/venvs/apps_venv/bin/python3"
RUNTIME_PACKAGES = (
    {"name": "python", "version": "3.12.8"},
    {"name": "reachy-mini", "version": "1.2.3"},
    {"name": "websockets", "version": "15.0.1"},
)
RUNTIME_SHA256 = hashlib.sha256(
    canonical_mapping_bytes({"runtime_packages": RUNTIME_PACKAGES})
).hexdigest()
NATIVE_WHEEL_TAG = "cp312-cp312-manylinux_2_28_aarch64"
EDGE_PTT_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def ptt():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)
EDGE_WAKE_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def wake():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)
EDGE_WAKE_PLAYBACK_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def wake_playback():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)


def _wheel_bytes(
    *,
    distribution: str,
    filename: str,
    extra_members: dict[str, bytes] | None = None,
    root_is_purelib: bool = True,
    tag: str = "py3-none-any",
    dist_info: str | None = None,
    wheel_metadata: bytes | None = None,
) -> bytes:
    output = BytesIO()
    dist_info = f"{distribution}-0.1.0.dev0.dist-info" if dist_info is None else dist_info
    if wheel_metadata is None:
        wheel_metadata = (
            "Wheel-Version: 1.0\n"
            "Generator: tuntun-test\n"
            f"Root-Is-Purelib: {str(root_is_purelib).lower()}\n"
            f"Tag: {tag}\n"
        ).encode()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{dist_info}/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
        for name, body in (extra_members or {}).items():
            archive.writestr(name, body)
    path = Path(filename)
    assert path.suffix == ".whl"
    return output.getvalue()


def _metadata_only_wheel_bytes(*, distribution: str, version: str) -> bytes:
    output = BytesIO()
    dist_info = f"{distribution}-{version}.dist-info"
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(
            f"{dist_info}/METADATA",
            f"Metadata-Version: 2.5\nName: {distribution}\nVersion: {version}\n".encode(),
        )
        archive.writestr(
            f"{dist_info}/WHEEL",
            (
                b"Wheel-Version: 1.0\n"
                b"Generator: tuntun-test\n"
                b"Root-Is-Purelib: true\n"
                b"Tag: py3-none-any\n"
            ),
        )
        archive.writestr(f"{distribution}/__init__.py", b"")
        archive.writestr(f"{dist_info}/RECORD", b"")
    return output.getvalue()


def _write_offline_install_support_wheels(wheel_dir: Path) -> None:
    for distribution, version in (
        ("cryptography", "49.0.0"),
        ("packaging", "26.0"),
        ("pydantic", "2.11.0"),
        ("rfc8785", "0.1.4"),
        ("typer", "0.16.0"),
        ("websockets", "15.0.1"),
    ):
        (wheel_dir / f"{distribution}-{version}-py3-none-any.whl").write_bytes(
            _metadata_only_wheel_bytes(distribution=distribution, version=version)
        )


def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    contracts.write_bytes(_wheel_bytes(distribution="tuntun_contracts", filename=contracts.name))
    edge.write_bytes(
        _wheel_bytes(
            distribution="tuntun_edge",
            filename=edge.name,
            extra_members={
                "tuntun_edge/cli/__init__.py": b"",
                "tuntun_edge/cli/ptt.py": EDGE_PTT_MODULE,
                "tuntun_edge/cli/wake.py": EDGE_WAKE_MODULE,
                "tuntun_edge/cli/wake_playback.py": EDGE_WAKE_PLAYBACK_MODULE,
            },
        )
    )
    return contracts, edge


def _write_native_runtime_wheels(tmp_path: Path) -> tuple[Path, Path]:
    numpy = tmp_path / f"numpy-2.4.0-{NATIVE_WHEEL_TAG}.whl"
    onnxruntime = tmp_path / f"onnxruntime-1.23.2-{NATIVE_WHEEL_TAG}.whl"
    numpy.write_bytes(
        _wheel_bytes(
            distribution="numpy",
            filename=numpy.name,
            extra_members={"numpy/_core/_multiarray_umath.so": b"native-numpy"},
            root_is_purelib=False,
            tag=NATIVE_WHEEL_TAG,
        )
    )
    onnxruntime.write_bytes(
        _wheel_bytes(
            distribution="onnxruntime",
            filename=onnxruntime.name,
            extra_members={"onnxruntime/capi/onnxruntime_pybind11_state.so": b"native-onnx"},
            root_is_purelib=False,
            tag=NATIVE_WHEEL_TAG,
        )
    )
    return numpy, onnxruntime


def test_build_bundle_accepts_exact_contracts_and_edge_project_wheels(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)

    built = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
        source_commit=SOURCE_COMMIT,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        runtime_packages=RUNTIME_PACKAGES,
        dispatcher_sha256=DISPATCHER_SHA256,
    )

    with zipfile.ZipFile(BytesIO(built.archive_bytes)) as archive:
        manifest = cast(dict[str, object], json.loads(archive.read("manifest.json")))
        assert archive.namelist() == [
            "manifest.json",
            "bin/python",
            "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
            "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
        ]

    assert "native_runtime_packages" not in manifest
    assert manifest["wake_playback_entrypoint"] == [
        "bin/python",
        "-m",
        "tuntun_edge.cli.wake_playback",
    ]
    assert [artifact["path"] for artifact in built.stage_payload["artifacts"]] == [
        "manifest.json",
        "bin/python",
        "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
        "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
    ]


def test_build_bundle_rejects_edge_wheel_without_wake_entrypoint_chain(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    edge.write_bytes(_wheel_bytes(distribution="tuntun_edge", filename=edge.name))

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


@pytest.mark.parametrize(
    "entrypoint_module",
    (
        "tuntun_edge/cli/ptt.py",
        "tuntun_edge/cli/wake.py",
        "tuntun_edge/cli/wake_playback.py",
    ),
)
def test_build_bundle_rejects_edge_wheel_without_callable_entrypoint(
    tmp_path: Path,
    entrypoint_module: str,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    entrypoint_modules = {
        "tuntun_edge/cli/ptt.py": EDGE_PTT_MODULE,
        "tuntun_edge/cli/wake.py": EDGE_WAKE_MODULE,
        "tuntun_edge/cli/wake_playback.py": EDGE_WAKE_PLAYBACK_MODULE,
    }
    entrypoint_modules[entrypoint_module] = b"VALUE = 1\n"
    edge.write_bytes(
        _wheel_bytes(
            distribution="tuntun_edge",
            filename=edge.name,
            extra_members={
                "tuntun_edge/cli/__init__.py": b"",
                **entrypoint_modules,
            },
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
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


def test_build_bundle_rejects_extra_native_runtime_wheels(tmp_path: Path) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    numpy, onnxruntime = _write_native_runtime_wheels(tmp_path)

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge, numpy, onnxruntime),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


def test_real_edge_package_wheel_satisfies_declared_wake_entrypoint_chain(
    tmp_path: Path,
) -> None:
    real_wheel_dir = tmp_path / "real-wheels"
    install_venv = tmp_path / "install-venv"
    real_wheel_dir.mkdir()
    contracts_wheel = build_workspace_pure_wheel(
        REPO_ROOT / "packages" / "contracts",
        real_wheel_dir,
    ).path
    edge_wheel = build_workspace_pure_wheel(REPO_ROOT / "apps" / "edge", real_wheel_dir).path
    _write_offline_install_support_wheels(real_wheel_dir)

    build_reachy_a05_bundle(
        wheel_paths=(contracts_wheel, edge_wheel),
        runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
        source_commit=SOURCE_COMMIT,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        runtime_packages=RUNTIME_PACKAGES,
        dispatcher_sha256=DISPATCHER_SHA256,
    )
    venv = subprocess.run(
        [sys.executable, "-m", "venv", str(install_venv)],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert venv.returncode == 0, venv.stderr
    install = subprocess.run(
        [
            str(install_venv / "bin" / "python"),
            "-m",
            "pip",
            "install",
            "--no-index",
            "--find-links",
            str(real_wheel_dir),
            "tuntun-edge",
        ],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert install.returncode == 0, install.stderr
    imported = subprocess.run(
        [
            str(install_venv / "bin" / "python"),
            "-c",
            (
                "from importlib.metadata import requires, version; "
                "from pathlib import Path; "
                "from tuntun_edge.cli import wake; "
                "assert version('tuntun-contracts') == '0.1.0b1'; "
                "assert version('tuntun-edge') == '0.1.0b1'; "
                "assert 'tuntun-contracts==0.1.0-beta.1' in (requires('tuntun-edge') or []); "
                "assert callable(wake.main); "
                "from tuntun_edge.cli import wake_playback; "
                "assert callable(wake_playback.main); "
                "assert callable(wake_playback.wake_playback); "
                "assert callable(wake.wake); "
                "assert Path(wake.__file__).resolve().is_relative_to("
                f"{str(install_venv / 'lib').__repr__()}"
                ")"
            ),
        ],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert imported.returncode == 0, imported.stderr


def test_build_bundle_is_deterministic_and_contains_only_project_wheels(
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
        runtime_packages=RUNTIME_PACKAGES,
        dispatcher_sha256=DISPATCHER_SHA256,
    )
    second = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
        source_commit=SOURCE_COMMIT,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        runtime_packages=RUNTIME_PACKAGES,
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
        manifest = cast(dict[str, object], json.loads(archive.read("manifest.json")))
        launcher = archive.read("bin/python")

    stage_artifacts = cast(list[dict[str, object]], first.stage_payload["artifacts"])
    assert manifest["artifacts"] == stage_artifacts[1:]
    assert manifest == {
        "artifacts": manifest["artifacts"],
        "entrypoint": ["bin/python", "-m", "tuntun_edge.cli.ptt"],
        "runtime_python_executable": RUNTIME_PYTHON_EXECUTABLE,
        "runtime_inventory_sha256": RUNTIME_SHA256,
        "runtime_packages": [dict(package) for package in RUNTIME_PACKAGES],
        "schema_version": "tuntun.reachy-a05-bundle-manifest.v1",
        "wake_entrypoint": ["bin/python", "-m", "tuntun_edge.cli.wake"],
        "wake_playback_entrypoint": ["bin/python", "-m", "tuntun_edge.cli.wake_playback"],
    }
    assert launcher == LAUNCHER_BYTES
    assert launcher.startswith(f"#!{RUNTIME_PYTHON_EXECUTABLE}\n".encode())
    assert b"/usr/bin/env" not in launcher
    assert b"env python" not in launcher
    assert [artifact["path"] for artifact in stage_artifacts] == [
        "manifest.json",
        "bin/python",
        "wheels/tuntun_contracts-0.1.0.dev0-py3-none-any.whl",
        "wheels/tuntun_edge-0.1.0.dev0-py3-none-any.whl",
    ]
    assert first.artifact_bytes.startswith(archive_canonical_manifest_bytes(manifest))


def test_bundle_rejects_runtime_packages_not_bound_to_runtime_inventory(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256="0" * 64,
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


def test_bundle_rejects_non_ascii_runtime_package_version_even_when_digest_matches(
    tmp_path: Path,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    runtime_packages = (
        {"name": "python", "version": "３.12.8"},
        {"name": "reachy-mini", "version": "1.2.3"},
        {"name": "websockets", "version": "15.0.1"},
    )
    runtime_inventory_sha256 = hashlib.sha256(
        canonical_mapping_bytes({"runtime_packages": runtime_packages})
    ).hexdigest()

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=runtime_inventory_sha256,
            runtime_packages=runtime_packages,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


@pytest.mark.parametrize(
    "runtime_packages",
    (
        (),
        (
            {"name": "reachy-mini", "version": "1.2.3"},
            {"name": "python", "version": "3.12.8"},
            {"name": "websockets", "version": "15.0.1"},
        ),
        (
            {"name": "python", "version": "3.12.8"},
            {"name": "reachy-mini", "version": "1.2.3"},
            {"name": "websockets", "version": "15.0.1", "hash": "x"},
        ),
    ),
)
def test_bundle_rejects_non_canonical_runtime_package_manifest(
    tmp_path: Path,
    runtime_packages: Sequence[Mapping[str, object]],
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            runtime_packages=runtime_packages,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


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


@pytest.mark.parametrize(
    "member",
    (
        pytest.param("tuntun_edge/_native.dylib", id="plain-dylib"),
        pytest.param("tuntun_edge/.libs/libonnxruntime.so.1.23.2", id="versioned-so"),
        pytest.param("tuntun_edge/.libs/libaccelerate.dylib.1", id="versioned-dylib"),
        pytest.param(
            "tuntun_edge-0.1.0.dev0.dist-info/libonnxruntime.so.1.23.2",
            id="dist-info-versioned-so",
        ),
        pytest.param("tuntun_edge/vendor/site-packages/numpy/__init__.py", id="hidden-numpy"),
        pytest.param(
            "tuntun_edge-0.1.0.dev0.dist-info/site-packages/numpy/__init__.py",
            id="dist-info-hidden-numpy",
        ),
    ),
)
def test_bundle_rejects_native_or_support_wheel_members_before_archive(
    tmp_path: Path,
    member: str,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    edge.write_bytes(
        _wheel_bytes(
            distribution="tuntun_edge",
            filename=edge.name,
            extra_members={
                "tuntun_edge/cli/__init__.py": b"",
                "tuntun_edge/cli/ptt.py": EDGE_PTT_MODULE,
                "tuntun_edge/cli/wake.py": EDGE_WAKE_MODULE,
                "tuntun_edge/cli/wake_playback.py": EDGE_WAKE_PLAYBACK_MODULE,
                member: b"compiled",
            },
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
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


@pytest.mark.parametrize(
    ("dist_info", "wheel_metadata"),
    (
        pytest.param("tuntun_edge-9.9.9.dist-info", None, id="dist-info-version-mismatch"),
        pytest.param(
            "tuntun_edge/fake.dist-info",
            None,
            id="package-internal-fake-dist-info-wheel",
        ),
        pytest.param(
            None,
            (
                b"Wheel-Version: 1.0\n"
                b"Generator: tuntun-test\n"
                b"Root-Is-Purelib: true\n"
                b" false\n"
                b"Tag: py3-none-any\n"
            ),
            id="folded-root-is-purelib",
        ),
        pytest.param(
            None,
            (
                b"Wheel-Version: 1.0\n"
                b"Generator: tuntun-test\n"
                b"Root-Is-Purelib: true\n"
                b"Malformed-Wheel-Line\n"
                b"Tag: py3-none-any\n"
            ),
            id="malformed-wheel-field",
        ),
    ),
)
def test_bundle_rejects_mismatched_or_malformed_project_wheel_metadata(
    tmp_path: Path,
    dist_info: str | None,
    wheel_metadata: bytes | None,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    edge.write_bytes(
        _wheel_bytes(
            distribution="tuntun_edge",
            filename=edge.name,
            dist_info=dist_info,
            wheel_metadata=wheel_metadata,
            extra_members={
                "tuntun_edge/cli/__init__.py": b"",
                "tuntun_edge/cli/ptt.py": EDGE_PTT_MODULE,
                "tuntun_edge/cli/wake.py": EDGE_WAKE_MODULE,
                "tuntun_edge/cli/wake_playback.py": EDGE_WAKE_PLAYBACK_MODULE,
            },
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
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )


@pytest.mark.parametrize("extra_distribution", ("numpy", "onnxruntime", "typing_extensions"))
def test_bundle_rejects_any_extra_wheel(
    tmp_path: Path,
    extra_distribution: str,
) -> None:
    contracts, edge = _write_project_wheels(tmp_path)
    if extra_distribution in {"numpy", "onnxruntime"}:
        numpy, onnxruntime = _write_native_runtime_wheels(tmp_path)
        extra = numpy if extra_distribution == "numpy" else onnxruntime
    else:
        extra = tmp_path / "typing_extensions-4.16.0-py3-none-any.whl"
        extra.write_bytes(_wheel_bytes(distribution=extra_distribution, filename=extra.name))

    with pytest.raises(ReachyA05BundleBuildError, match="^reachy-a05-bundle-rejected$"):
        build_reachy_a05_bundle(
            wheel_paths=(contracts, edge, extra),
            runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE,
            source_commit=SOURCE_COMMIT,
            capability_report_sha256=CAPABILITY_SHA256,
            commissioning_state_sha256=COMMISSIONING_SHA256,
            runtime_inventory_sha256=RUNTIME_SHA256,
            runtime_packages=RUNTIME_PACKAGES,
            dispatcher_sha256=DISPATCHER_SHA256,
        )
