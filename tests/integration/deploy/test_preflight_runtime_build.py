from __future__ import annotations

import json
import os
import platform
import stat
import tarfile
from hashlib import sha256
from importlib import resources
from pathlib import Path

import pytest
from tuntun_core.deploy import runtime_materialization
from tuntun_core.deploy.runtime_materialization import materialize_verified_runtime
from tuntun_core.deploy.trusted_commands import (
    PLATFORM_FIXED_EXECUTABLES,
    CommandRunner,
    TrustedCommandRegistry,
)

from scripts import build_preflight_runtime as runtime_builder
from scripts.build_preflight_runtime import LockedRuntimeInput, build_preflight_runtime

CI_PLATFORM_IDS = {
    ("Linux", "x86_64"): "linux-x86_64",
    ("Darwin", "arm64"): "darwin-arm64",
    ("Darwin", "x86_64"): "darwin-x86_64",
}


def _input() -> LockedRuntimeInput:
    return LockedRuntimeInput(
        platform_id=CI_PLATFORM_IDS[(platform.system(), platform.machine())],
        source_commit="1" * 40,
        source_policy_path=Path("security/phase1-preflight-source-policy-v1.json"),
    )


def test_two_builds_are_identical_and_materialized_runtime_is_descriptor_checked(
    tmp_path: Path,
) -> None:
    first = build_preflight_runtime(_input(), tmp_path / "first")
    second = build_preflight_runtime(_input(), tmp_path / "second")

    assert first.manifest_bytes == second.manifest_bytes
    assert first.tar_bytes == second.tar_bytes
    assert (
        first.expected_closure.model_dump()["runtime_manifest_sha256"]
        == sha256(first.manifest_bytes).hexdigest()
    )
    runtime = materialize_verified_runtime(
        first.runtime_tar,
        first.runtime_manifest,
        destination_parent=tmp_path / "runtime-parent",
        _allow_unprivileged_for_tests=True,
    )
    registry = TrustedCommandRegistry.open(
        first.expected_closure,
        runtime.root,
        runtime.manifest,
        expected_source_policy_sha256=first.source_policy_sha256,
    )
    try:
        platform_id = CI_PLATFORM_IDS[(platform.system(), platform.machine())]
        assert first.platform_id == platform_id
        assert registry.command_names == tuple(sorted(PLATFORM_FIXED_EXECUTABLES[platform_id]))
        assert CommandRunner(registry).run(("uname", "-m")).returncode == 0
        imports = CommandRunner(registry).run(
            ("tuntunctl", "diagnostics", "runtime-imports", "--json")
        )
    finally:
        registry.close()
    assert imports.returncode == 0
    probe = json.loads(imports.stdout)
    assert set(probe["imported"]) == {
        "pydantic",
        "pydantic_core._pydantic_core",
        "cryptography",
        "cryptography.hazmat.bindings._rust",
    }
    runtime_root = runtime.root.resolve()
    assert all(Path(path).resolve().is_relative_to(runtime_root) for path in probe["module_paths"])
    assert all(
        Path(path).resolve().is_relative_to(runtime_root) for path in probe["native_module_paths"]
    )
    assert all(Path(path).resolve().is_relative_to(runtime_root) for path in probe["sys_path"])


def test_runtime_python_executable_is_not_a_host_shebang_launcher(tmp_path: Path) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    manifest = json.loads(built.runtime_manifest.read_text())
    with tarfile.open(built.runtime_tar, mode="r:") as archive:
        extracted = archive.extractfile(manifest["python_executable_path"])
        assert extracted is not None
        python_bytes = extracted.read(2)

    assert python_bytes != b"#!"


def test_production_materialization_requires_root_owned_non_writable_runtime(
    tmp_path: Path,
) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")

    if os.geteuid() != 0:
        with pytest.raises(RuntimeError, match="^trusted runtime unavailable$"):
            materialize_verified_runtime(
                built.runtime_tar,
                built.runtime_manifest,
                destination_parent=tmp_path / "runtime-parent",
            )
        return

    runtime = materialize_verified_runtime(
        built.runtime_tar,
        built.runtime_manifest,
        destination_parent=tmp_path / "runtime-parent",
    )
    runtime_root = os.stat(runtime.root, follow_symlinks=False)
    manifest = os.stat(runtime.manifest, follow_symlinks=False)
    python = os.stat(runtime.root / runtime.manifest_model.python_executable_path)

    assert runtime_root.st_uid == 0
    assert manifest.st_uid == 0
    assert python.st_uid == 0
    assert stat.S_IMODE(runtime_root.st_mode) == 0o555
    assert stat.S_IMODE(manifest.st_mode) == 0o444
    assert not os.access(runtime.root, os.W_OK, effective_ids=True)
    with pytest.raises(OSError):
        (runtime.root / "write-sentinel").write_bytes(b"blocked")


def test_linked_library_walker_records_recursive_non_system_dependencies(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "python3.12"
    first_library = tmp_path / "libfirst.dylib"
    second_library = tmp_path / "libsecond.dylib"
    executable.write_bytes(b"python")
    first_library.write_bytes(b"first")
    second_library.write_bytes(b"second")
    dependencies = {
        executable: (
            runtime_builder._LinkedLibraryDependency(
                install_name="/opt/tuntun/libfirst.dylib",
                path=first_library,
            ),
        ),
        first_library: (
            runtime_builder._LinkedLibraryDependency(
                install_name="/opt/tuntun/libsecond.dylib",
                path=second_library,
            ),
        ),
        second_library: (),
    }
    monkeypatch.setattr(
        runtime_builder,
        "_direct_linked_library_dependencies",
        lambda path, platform_id: dependencies[Path(path)],
    )
    monkeypatch.setattr(runtime_builder, "_is_linkable_image", lambda path, platform_id: True)
    monkeypatch.setattr(runtime_builder, "_darwin_cdhash_for_path", lambda path: "a" * 40)

    entries, records = runtime_builder._linked_library_closure_entries(
        platform_id="darwin-arm64",
        roots=(
            runtime_builder._RuntimeEntry(
                "bin/python3.12",
                "regular",
                0o555,
                executable.read_bytes(),
                executable,
            ),
        ),
        existing_paths={"bin/python3.12"},
    )

    assert tuple(entry.path for entry in entries) == (
        "lib/linked/libfirst.dylib",
        "lib/linked/libsecond.dylib",
    )
    assert tuple(record.path for record in records) == (
        "lib/linked/libfirst.dylib",
        "lib/linked/libsecond.dylib",
    )
    assert tuple(record.install_name for record in records) == (
        "/opt/tuntun/libfirst.dylib",
        "/opt/tuntun/libsecond.dylib",
    )
    assert tuple(record.darwin_cdhash for record in records) == ("a" * 40, "a" * 40)


def test_darwin_runtime_manifest_binds_cdhash_for_all_native_images(
    tmp_path: Path,
) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    manifest = json.loads(built.runtime_manifest.read_text())
    file_by_path = {item["path"]: item for item in manifest["files"]}

    if not built.platform_id.startswith("darwin-"):
        assert all(
            "darwin_cdhash" not in item or item["darwin_cdhash"] is None
            for item in manifest["files"]
        )
        return

    for module in manifest["native_modules"]:
        assert module["darwin_cdhash"] == file_by_path[module["path"]]["darwin_cdhash"]
    for library in manifest["linked_libraries"]:
        assert library["darwin_cdhash"] == file_by_path[library["path"]]["darwin_cdhash"]


@pytest.mark.parametrize(
    "mutation",
    ("wrong_platform", "manifest_tamper", "tar_tamper", "path_collision"),
)
def test_runtime_mutations_fail_before_spawn(tmp_path: Path, mutation: str) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    manifest = json.loads(built.runtime_manifest.read_text())
    if mutation == "wrong_platform":
        manifest["platform_id"] = (
            "linux-x86_64" if built.platform_id != "linux-x86_64" else "darwin-arm64"
        )
        built.runtime_manifest.write_text(json.dumps(manifest, sort_keys=True))
    elif mutation == "manifest_tamper":
        manifest["python_sha256"] = "0" * 64
        built.runtime_manifest.write_text(json.dumps(manifest, sort_keys=True))
    elif mutation == "tar_tamper":
        built.runtime_tar.write_bytes(built.runtime_tar.read_bytes() + b"tamper")
    else:
        manifest["files"].append(
            dict(manifest["files"][0], path=manifest["files"][0]["path"].upper())
        )
        built.runtime_manifest.write_text(json.dumps(manifest, sort_keys=True))

    with pytest.raises(RuntimeError, match="^trusted runtime unavailable$"):
        materialize_verified_runtime(
            built.runtime_tar,
            built.runtime_manifest,
            destination_parent=tmp_path / "runtime-parent",
            _allow_unprivileged_for_tests=True,
        )


@pytest.mark.parametrize(
    "path_attr",
    (
        "python_executable_path",
        "native_spawn_bridge_path",
    ),
)
def test_runtime_file_drift_after_materialization_rejects_registry_open(
    tmp_path: Path,
    path_attr: str,
) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    runtime = materialize_verified_runtime(
        built.runtime_tar,
        built.runtime_manifest,
        destination_parent=tmp_path / "runtime-parent",
        _allow_unprivileged_for_tests=True,
    )
    manifest = runtime.manifest_model
    selected = runtime.root / str(getattr(manifest, path_attr))
    selected.chmod(0o755)
    selected.write_bytes(b"x" * selected.stat().st_size)

    with pytest.raises(RuntimeError, match="^trusted executable unavailable$"):
        TrustedCommandRegistry.open(
            built.expected_closure,
            runtime.root,
            runtime.manifest,
            expected_source_policy_sha256=built.source_policy_sha256,
        )


def test_native_module_drift_after_materialization_rejects_registry_open(
    tmp_path: Path,
) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    runtime = materialize_verified_runtime(
        built.runtime_tar,
        built.runtime_manifest,
        destination_parent=tmp_path / "runtime-parent",
        _allow_unprivileged_for_tests=True,
    )
    selected = runtime.root / runtime.manifest_model.native_modules[0].path
    selected.chmod(0o644)
    selected.write_bytes(b"x" * selected.stat().st_size)

    with pytest.raises(RuntimeError, match="^trusted executable unavailable$"):
        TrustedCommandRegistry.open(
            built.expected_closure,
            runtime.root,
            runtime.manifest,
            expected_source_policy_sha256=built.source_policy_sha256,
        )


def test_runtime_tar_size_is_bounded_before_tar_header_parsing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built = build_preflight_runtime(_input(), tmp_path / "build")
    monkeypatch.setattr(runtime_materialization, "MAX_RUNTIME_TAR_BYTES", 1)

    with pytest.raises(RuntimeError, match="^trusted runtime unavailable$"):
        materialize_verified_runtime(
            built.runtime_tar,
            built.runtime_manifest,
            destination_parent=tmp_path / "runtime-parent",
            _allow_unprivileged_for_tests=True,
        )


def test_preflight_package_resources_match_ceremony_sources() -> None:
    package_root = resources.files("tuntun_core").joinpath("_preflight_artifacts")
    repository_root = Path(__file__).resolve().parents[3]
    pairs = {
        "security/phase1-preflight-source-policy-v1.json": (
            "security/phase1-preflight-source-policy-v1.json"
        ),
        "native/preflight-bootstrap/main.c": "native/preflight-bootstrap/main.c",
        "native/preflight-spawn/preflight_spawn.c": "native/preflight-spawn/preflight_spawn.c",
    }

    for package_relative, source_relative in pairs.items():
        assert (
            package_root.joinpath(package_relative).read_bytes()
            == (repository_root / source_relative).read_bytes()
        )


def test_runtime_builder_rejects_source_policy_digest_mismatch(
    tmp_path: Path,
) -> None:
    source_policy = json.loads(Path("security/phase1-preflight-source-policy-v1.json").read_text())
    source_policy["native_spawn_source_sha256"] = sha256(b"not current spawn source").hexdigest()
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(json.dumps(source_policy, sort_keys=True, separators=(",", ":")))

    with pytest.raises(RuntimeError, match="^trusted runtime unavailable$"):
        build_preflight_runtime(
            LockedRuntimeInput(
                platform_id=CI_PLATFORM_IDS[(platform.system(), platform.machine())],
                source_commit="1" * 40,
                source_policy_path=policy_path,
            ),
            tmp_path / "out",
        )
