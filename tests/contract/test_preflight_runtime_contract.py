from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from pydantic import ValidationError
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.preflight_runtime import (
    LinkedLibraryRecordV1,
    NativeModuleRecordV1,
    PreflightRuntimeManifestV1,
    PreflightSourcePolicyV1,
    RuntimeFileV1,
)

DIGEST = "a" * 64
DARWIN_COMMANDS = {
    "uname": "/usr/bin/uname",
    "id": "/usr/bin/id",
    "fdesetup": "/usr/bin/fdesetup",
    "security": "/usr/bin/security",
    "route": "/sbin/route",
    "ipconfig": "/usr/sbin/ipconfig",
    "stat": "/usr/bin/stat",
    "plutil": "/usr/bin/plutil",
    "lsof": "/usr/sbin/lsof",
}
LINUX_COMMANDS = {
    "uname": "/usr/bin/uname",
    "id": "/usr/bin/id",
    "stat": "/usr/bin/stat",
}


def _manifest(**updates: Any) -> PreflightRuntimeManifestV1:
    data: dict[str, Any] = {
        "schema_version": "1.0",
        "runtime_id": "preflight-runtime-darwin-arm64",
        "candidate_version": "0.1.0-beta.1",
        "release_tag": "v0.1.0-beta.1",
        "platform_id": "darwin-arm64",
        "cpython_abi": "cp312",
        "cpython_tag": "cpython-312-darwin-arm64",
        "source_commit": "1" * 40,
        "source_policy_sha256": "2" * 64,
        "preflight_runtime_tar_sha256": "3" * 64,
        "python_executable_path": "bin/python3.12",
        "python_sha256": "4" * 64,
        "native_spawn_bridge_path": "lib/preflight_spawn.so",
        "native_spawn_bridge_sha256": "5" * 64,
        "runtime_inventory_sha256": "6" * 64,
        "native_modules": (
            {
                "module": "cryptography.hazmat.bindings._rust",
                "path": "site-packages/cryptography/hazmat/bindings/_rust.abi3.so",
                "sha256": "7" * 64,
                "platform_tag": "darwin-arm64",
                "darwin_cdhash": "3" * 40,
            },
            {
                "module": "pydantic_core._pydantic_core",
                "path": "site-packages/pydantic_core/_pydantic_core.cpython-312-darwin.so",
                "sha256": "8" * 64,
                "platform_tag": "darwin-arm64",
                "darwin_cdhash": "4" * 40,
            },
        ),
        "linked_libraries": (
            {
                "path": "lib/linked/libcrypto.dylib",
                "sha256": "9" * 64,
                "install_name": "/opt/tuntun/libcrypto.dylib",
                "darwin_cdhash": "9" * 40,
            },
        ),
        "files": (
            {
                "path": "bin",
                "kind": "directory",
                "mode": 0o555,
                "size": 0,
                "sha256": "0" * 64,
                "darwin_cdhash": None,
            },
            {
                "path": "bin/python3.12",
                "kind": "regular",
                "mode": 0o555,
                "size": 12_345,
                "sha256": "4" * 64,
                "darwin_cdhash": "1" * 40,
            },
            {
                "path": "lib/linked/libcrypto.dylib",
                "kind": "regular",
                "mode": 0o555,
                "size": 12_345,
                "sha256": "9" * 64,
                "darwin_cdhash": "9" * 40,
            },
            {
                "path": "lib/preflight_spawn.so",
                "kind": "regular",
                "mode": 0o555,
                "size": 12_345,
                "sha256": "5" * 64,
                "darwin_cdhash": "2" * 40,
            },
            {
                "path": "site-packages/cryptography/hazmat/bindings/_rust.abi3.so",
                "kind": "regular",
                "mode": 0o444,
                "size": 12_345,
                "sha256": "7" * 64,
                "darwin_cdhash": "3" * 40,
            },
            {
                "path": "site-packages/pydantic_core/_pydantic_core.cpython-312-darwin.so",
                "kind": "regular",
                "mode": 0o444,
                "size": 12_345,
                "sha256": "8" * 64,
                "darwin_cdhash": "4" * 40,
            },
        ),
    }
    data.update(updates)
    return PreflightRuntimeManifestV1(**data)


def test_preflight_runtime_manifest_is_closed_sorted_and_schema_valid() -> None:
    manifest = _manifest()
    schema = json.loads(Path("docs/evidence/preflight-runtime-manifest.schema.json").read_text())

    assert manifest.files == tuple(sorted(manifest.files, key=lambda item: item.path))
    assert manifest.candidate_version == "0.1.0-beta.1"
    assert manifest.release_tag == "v0.1.0-beta.1"
    assert set(manifest.required_native_module_names) == {
        "cryptography.hazmat.bindings._rust",
        "pydantic_core._pydantic_core",
    }
    assert schema["additionalProperties"] is False
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        manifest.model_dump(mode="json")
    )
    assert (
        parse_contract_json(
            PreflightRuntimeManifestV1,
            canonical_bytes(manifest),
            max_bytes=262_144,
            require_canonical=True,
        )
        == manifest
    )


@pytest.mark.parametrize(
    "path",
    (
        "/absolute",
        "./dot",
        "a/../b",
        "a\\b",
        "a/\x01/b",
        "A",
    ),
)
def test_runtime_paths_reject_escape_control_and_casefold_collisions(path: str) -> None:
    files = list(_manifest().files)
    if path == "A":
        files = [
            RuntimeFileV1(path="a", kind="directory", mode=0o555, size=0, sha256="0" * 64),
            RuntimeFileV1(path="A", kind="directory", mode=0o555, size=0, sha256="0" * 64),
        ]
        with pytest.raises(ValidationError):
            _manifest(files=tuple(files))
        return
    with pytest.raises(ValidationError):
        RuntimeFileV1(path=path, kind="regular", mode=0o444, size=1, sha256=DIGEST)


def test_darwin_runtime_executables_require_manifest_bound_cdhash() -> None:
    manifest = _manifest()
    files = tuple(
        item.model_copy(update={"darwin_cdhash": None}) if item.path == "bin/python3.12" else item
        for item in manifest.files
    )

    with pytest.raises(ValidationError):
        _manifest(files=files)


def test_darwin_native_images_require_record_cdhash_bound_to_inventory() -> None:
    manifest = _manifest()
    file_by_path = {item.path: item for item in manifest.files}

    assert tuple(module.darwin_cdhash for module in manifest.native_modules) == (
        "3" * 40,
        "4" * 40,
    )
    assert tuple(library.darwin_cdhash for library in manifest.linked_libraries) == ("9" * 40,)
    for module in manifest.native_modules:
        assert module.darwin_cdhash == file_by_path[module.path].darwin_cdhash
    for library in manifest.linked_libraries:
        assert library.darwin_cdhash == file_by_path[library.path].darwin_cdhash

    with pytest.raises(ValidationError):
        _manifest(
            native_modules=tuple(
                module.model_copy(update={"darwin_cdhash": None})
                if module.module == "cryptography.hazmat.bindings._rust"
                else module
                for module in manifest.native_modules
            )
        )
    with pytest.raises(ValidationError):
        _manifest(
            native_modules=tuple(
                module.model_copy(update={"darwin_cdhash": "5" * 40})
                if module.module == "cryptography.hazmat.bindings._rust"
                else module
                for module in manifest.native_modules
            )
        )
    with pytest.raises(ValidationError):
        _manifest(
            linked_libraries=(
                manifest.linked_libraries[0].model_copy(update={"darwin_cdhash": None}),
            )
        )


def test_runtime_manifest_rejects_unsorted_duplicate_or_missing_native_modules() -> None:
    manifest = _manifest()
    with pytest.raises(ValidationError):
        _manifest(files=tuple(reversed(manifest.files)))
    with pytest.raises(ValidationError):
        _manifest(files=(*manifest.files, manifest.files[-1]))
    with pytest.raises(ValidationError):
        _manifest(native_modules=(manifest.native_modules[0],))
    with pytest.raises(ValidationError):
        NativeModuleRecordV1(
            module="pydantic_core._pydantic_core",
            path="site-packages/pydantic_core/_pydantic_core.py",
            sha256=DIGEST,
            platform_tag="linux-x86_64",
        )
    with pytest.raises(ValidationError):
        LinkedLibraryRecordV1(
            path="/absolute/libcrypto.dylib",
            sha256=DIGEST,
            install_name="/opt/tuntun/libcrypto.dylib",
            darwin_cdhash=None,
        )


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("candidate_version", "0.1.0.dev0"),
        ("release_tag", "v0.1.0-dev0"),
    ),
)
def test_runtime_manifest_rejects_wrong_candidate_identity(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        _manifest(**{field: value})


def test_source_policy_artifact_is_canonical_and_platform_exact() -> None:
    policy_path = Path("security/phase1-preflight-source-policy-v1.json")
    schema = json.loads(
        Path("security/schemas/phase1-preflight-source-policy.schema.json").read_text()
    )
    raw = policy_path.read_bytes()
    policy = parse_contract_json(
        PreflightSourcePolicyV1,
        raw,
        max_bytes=262_144,
        require_canonical=True,
    )

    assert canonical_bytes(policy) == raw
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        policy.model_dump(mode="json")
    )
    assert policy.platform_fixed_system_executables.as_wire_mapping() == {
        "darwin-arm64": DARWIN_COMMANDS,
        "darwin-x86_64": DARWIN_COMMANDS,
        "linux-x86_64": LINUX_COMMANDS,
    }
    assert schema["$id"] == (
        "https://tuntun.local/schemas/security/phase1-preflight-source-policy.schema.json"
    )


@pytest.mark.parametrize(
    "mutation",
    ("missing_linux", "extra_command", "relative_path", "wrong_entrypoint"),
)
def test_source_policy_rejects_missing_extra_relative_or_wrong_entrypoint(mutation: str) -> None:
    policy = json.loads(Path("security/phase1-preflight-source-policy-v1.json").read_text())
    if mutation == "missing_linux":
        policy["platform_fixed_system_executables"].pop("linux-x86_64")
    elif mutation == "extra_command":
        policy["platform_fixed_system_executables"]["linux-x86_64"]["curl"] = "/usr/bin/curl"
    elif mutation == "relative_path":
        policy["platform_fixed_system_executables"]["linux-x86_64"]["uname"] = "uname"
    else:
        policy["entrypoint_module"] = "tuntun_core.debug"
    with pytest.raises(ValidationError):
        PreflightSourcePolicyV1(**policy)


@pytest.mark.parametrize(
    "mutation",
    ("extra_environment_key", "extra_command", "missing_platform", "wrong_command_path"),
)
def test_checked_in_source_policy_schema_rejects_non_exact_policy_json(
    mutation: str,
) -> None:
    schema = json.loads(
        Path("security/schemas/phase1-preflight-source-policy.schema.json").read_text()
    )
    policy = json.loads(Path("security/phase1-preflight-source-policy-v1.json").read_text())
    if mutation == "extra_environment_key":
        policy["environment"]["PYTHONPATH"] = "/tmp/attacker"
    elif mutation == "extra_command":
        policy["platform_fixed_system_executables"]["linux-x86_64"]["curl"] = "/usr/bin/curl"
    elif mutation == "missing_platform":
        policy["platform_fixed_system_executables"].pop("darwin-x86_64")
    else:
        policy["platform_fixed_system_executables"]["darwin-arm64"]["route"] = "/usr/bin/route"

    validator = Draft202012Validator(
        schema,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    assert list(validator.iter_errors(policy))
