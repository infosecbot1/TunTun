from __future__ import annotations

import re
from typing import Annotated, Literal, Self
from unicodedata import normalize

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .base import ContractModel
from .host_approval import Digest

PlatformId = Literal["darwin-arm64", "darwin-x86_64", "linux-x86_64"]
RuntimePath = Annotated[str, Field(min_length=1, max_length=512)]
CodeDirectoryHash = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
CandidateVersion = Literal["0.1.0-beta.1"]
ReleaseTag = Literal["v0.1.0-beta.1"]
REQUIRED_NATIVE_MODULES = frozenset(
    {
        "cryptography.hazmat.bindings._rust",
        "pydantic_core._pydantic_core",
    }
)
DARWIN_FIXED_SYSTEM_EXECUTABLES = {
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
LINUX_FIXED_SYSTEM_EXECUTABLES = {
    "uname": "/usr/bin/uname",
    "id": "/usr/bin/id",
    "stat": "/usr/bin/stat",
}
EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES = {
    "darwin-arm64": DARWIN_FIXED_SYSTEM_EXECUTABLES,
    "darwin-x86_64": DARWIN_FIXED_SYSTEM_EXECUTABLES,
    "linux-x86_64": LINUX_FIXED_SYSTEM_EXECUTABLES,
}
CLOSED_PREFLIGHT_ENVIRONMENT = {
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
}
_CLOSED_MODEL_CONFIG = ConfigDict(
    extra="forbid",
    frozen=True,
    strict=True,
    allow_inf_nan=False,
    validate_assignment=True,
)


class _ClosedLiteralModel(BaseModel):
    model_config = _CLOSED_MODEL_CONFIG


class _PreflightCommandEnvironment(_ClosedLiteralModel):
    LANG: Literal["C"]
    LC_ALL: Literal["C"]
    PATH: Literal["/usr/bin:/bin:/usr/sbin:/sbin"]

    def as_mapping(self) -> dict[str, str]:
        return {"LANG": self.LANG, "LC_ALL": self.LC_ALL, "PATH": self.PATH}


class _DarwinFixedSystemExecutablePaths(_ClosedLiteralModel):
    fdesetup: Literal["/usr/bin/fdesetup"]
    id: Literal["/usr/bin/id"]
    ipconfig: Literal["/usr/sbin/ipconfig"]
    lsof: Literal["/usr/sbin/lsof"]
    plutil: Literal["/usr/bin/plutil"]
    route: Literal["/sbin/route"]
    security: Literal["/usr/bin/security"]
    stat: Literal["/usr/bin/stat"]
    uname: Literal["/usr/bin/uname"]

    def as_mapping(self) -> dict[str, str]:
        return {
            "fdesetup": self.fdesetup,
            "id": self.id,
            "ipconfig": self.ipconfig,
            "lsof": self.lsof,
            "plutil": self.plutil,
            "route": self.route,
            "security": self.security,
            "stat": self.stat,
            "uname": self.uname,
        }


class _LinuxFixedSystemExecutablePaths(_ClosedLiteralModel):
    id: Literal["/usr/bin/id"]
    stat: Literal["/usr/bin/stat"]
    uname: Literal["/usr/bin/uname"]

    def as_mapping(self) -> dict[str, str]:
        return {"id": self.id, "stat": self.stat, "uname": self.uname}


class _PlatformFixedSystemExecutablePaths(_ClosedLiteralModel):
    model_config = ConfigDict(
        **_CLOSED_MODEL_CONFIG,
        populate_by_name=True,
        serialize_by_alias=True,
    )

    darwin_arm64: _DarwinFixedSystemExecutablePaths = Field(alias="darwin-arm64")
    darwin_x86_64: _DarwinFixedSystemExecutablePaths = Field(alias="darwin-x86_64")
    linux_x86_64: _LinuxFixedSystemExecutablePaths = Field(alias="linux-x86_64")

    def as_wire_mapping(self) -> dict[str, dict[str, str]]:
        return {
            "darwin-arm64": self.darwin_arm64.as_mapping(),
            "darwin-x86_64": self.darwin_x86_64.as_mapping(),
            "linux-x86_64": self.linux_x86_64.as_mapping(),
        }


def _valid_relative_posix_path(value: str) -> bool:
    if (
        type(value) is not str
        or not value
        or value.startswith("/")
        or "\\" in value
        or "\x00" in value
    ):
        return False
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return False
    return all(not any(ord(character) < 32 for character in part) for part in parts)


def _validate_runtime_path(value: str) -> str:
    normalized = normalize("NFC", value)
    if normalized != value or not _valid_relative_posix_path(value):
        raise ValueError("runtime path must be canonical relative POSIX")
    return value


class RuntimeFileV1(ContractModel):
    path: RuntimePath
    kind: Literal["regular", "directory"]
    mode: Literal[0o444, 0o555]
    size: Annotated[int, Field(ge=0, le=268_435_456)]
    sha256: Digest
    darwin_cdhash: CodeDirectoryHash | None = None

    @field_validator("path")
    @classmethod
    def canonical_path(cls, value: str) -> str:
        return _validate_runtime_path(value)

    @model_validator(mode="after")
    def mode_matches_kind(self) -> Self:
        if self.kind == "directory" and self.mode != 0o555:
            raise ValueError("runtime directory mode invalid")
        if self.kind == "directory" and self.darwin_cdhash is not None:
            raise ValueError("runtime directory cannot carry a CodeDirectory hash")
        return self


class NativeModuleRecordV1(ContractModel):
    module: Literal["cryptography.hazmat.bindings._rust", "pydantic_core._pydantic_core"]
    path: RuntimePath
    sha256: Digest
    platform_tag: PlatformId
    darwin_cdhash: CodeDirectoryHash | None = None

    @field_validator("path")
    @classmethod
    def canonical_path(cls, value: str) -> str:
        value = _validate_runtime_path(value)
        if not value.endswith((".so", ".dylib", ".pyd")):
            raise ValueError("native module path must name a dynamic module")
        return value


class LinkedLibraryRecordV1(ContractModel):
    path: RuntimePath
    sha256: Digest
    install_name: Annotated[str, Field(min_length=1, max_length=512)]
    darwin_cdhash: CodeDirectoryHash | None = None

    @field_validator("path")
    @classmethod
    def canonical_path(cls, value: str) -> str:
        return _validate_runtime_path(value)


class PreflightRuntimeManifestV1(ContractModel):
    schema_version: Literal["1.0"]
    runtime_id: Annotated[str, Field(pattern=r"^preflight-runtime-[a-z0-9_-]{8,64}$")]
    candidate_version: CandidateVersion
    release_tag: ReleaseTag
    platform_id: PlatformId
    cpython_abi: Annotated[str, Field(pattern=r"^cp3(11|12)$")]
    cpython_tag: Annotated[str, Field(pattern=r"^cpython-3(11|12)-[A-Za-z0-9_.-]+$")]
    source_commit: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    source_policy_sha256: Digest
    preflight_runtime_tar_sha256: Digest
    python_executable_path: RuntimePath
    python_sha256: Digest
    native_spawn_bridge_path: RuntimePath
    native_spawn_bridge_sha256: Digest
    runtime_inventory_sha256: Digest
    native_modules: Annotated[tuple[NativeModuleRecordV1, ...], Field(min_length=2, max_length=16)]
    linked_libraries: Annotated[tuple[LinkedLibraryRecordV1, ...], Field(max_length=1024)]
    files: Annotated[tuple[RuntimeFileV1, ...], Field(min_length=1, max_length=50_000)]

    @field_validator("python_executable_path", "native_spawn_bridge_path")
    @classmethod
    def canonical_path(cls, value: str) -> str:
        return _validate_runtime_path(value)

    @model_validator(mode="after")
    def closed_inventory(self) -> Self:
        paths = tuple(item.path for item in self.files)
        if paths != tuple(sorted(paths)):
            raise ValueError("runtime files must be sorted")
        lowered = tuple(path.casefold() for path in paths)
        if len(set(paths)) != len(paths) or len(set(lowered)) != len(lowered):
            raise ValueError("runtime file paths must be unique after casefold")
        native_names = tuple(item.module for item in self.native_modules)
        if set(native_names) != REQUIRED_NATIVE_MODULES or len(set(native_names)) != len(
            native_names
        ):
            raise ValueError("runtime native module inventory incomplete")
        if any(item.platform_tag != self.platform_id for item in self.native_modules):
            raise ValueError("runtime native module platform mismatch")
        file_by_path = {item.path: item for item in self.files}
        for selected in (self.python_executable_path, self.native_spawn_bridge_path):
            if selected not in file_by_path or file_by_path[selected].kind != "regular":
                raise ValueError("runtime executable path missing from inventory")
        if self.platform_id.startswith("darwin-"):
            for selected in (self.python_executable_path, self.native_spawn_bridge_path):
                if file_by_path[selected].darwin_cdhash is None:
                    raise ValueError("Darwin runtime executable CodeDirectory hash missing")
        elif any(item.darwin_cdhash is not None for item in self.files):
            raise ValueError("non-Darwin runtime cannot carry CodeDirectory hashes")
        for module in self.native_modules:
            if module.path not in file_by_path:
                raise ValueError("runtime native module missing from files")
            module_file = file_by_path[module.path]
            if module_file.kind != "regular" or module_file.sha256 != module.sha256:
                raise ValueError("runtime native module inventory mismatch")
            if self.platform_id.startswith("darwin-"):
                if (
                    module.darwin_cdhash is None
                    or module_file.darwin_cdhash is None
                    or module.darwin_cdhash != module_file.darwin_cdhash
                ):
                    raise ValueError("Darwin native module CodeDirectory hash mismatch")
            elif module.darwin_cdhash is not None:
                raise ValueError("non-Darwin native module cannot carry a CodeDirectory hash")
        for library in self.linked_libraries:
            if library.path not in file_by_path:
                raise ValueError("runtime linked library missing from files")
            library_file = file_by_path[library.path]
            if library_file.kind != "regular" or library_file.sha256 != library.sha256:
                raise ValueError("runtime linked library inventory mismatch")
            if self.platform_id.startswith("darwin-"):
                if (
                    library.darwin_cdhash is None
                    or library_file.darwin_cdhash is None
                    or library.darwin_cdhash != library_file.darwin_cdhash
                ):
                    raise ValueError("Darwin linked library CodeDirectory hash mismatch")
            elif library.darwin_cdhash is not None:
                raise ValueError("non-Darwin linked library cannot carry a CodeDirectory hash")
        return self

    @property
    def required_native_module_names(self) -> tuple[str, ...]:
        return tuple(sorted(item.module for item in self.native_modules))


class PreflightSourcePolicyV1(ContractModel):
    schema_version: Literal["1.0"]
    policy_id: Literal["phase1-preflight-source-policy-v1"]
    native_bootstrap_source_sha256: Digest
    native_spawn_source_sha256: Digest
    entrypoint_module: Literal["tuntun_core.cli"]
    isolation_flags: tuple[Literal["-I"], Literal["-S"]]
    environment: _PreflightCommandEnvironment
    output_limit_bytes: Annotated[int, Field(ge=1024, le=1_048_576)]
    timeout_seconds: Annotated[int, Field(ge=1, le=300)]
    max_json_bytes: Annotated[int, Field(ge=1024, le=1_048_576)]
    platform_fixed_system_executables: _PlatformFixedSystemExecutablePaths

    @model_validator(mode="after")
    def exact_policy(self) -> Self:
        if self.isolation_flags != ("-I", "-S"):
            raise ValueError("preflight Python isolation flags invalid")
        if self.environment.as_mapping() != CLOSED_PREFLIGHT_ENVIRONMENT:
            raise ValueError("preflight environment must be closed")
        if (
            self.platform_fixed_system_executables.as_wire_mapping()
            != EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES
        ):
            raise ValueError("preflight system executable policy mismatch")
        absolute_path = re.compile(r"^/(usr/bin|usr/sbin|sbin)/[A-Za-z0-9_.-]+$")
        for commands in self.platform_fixed_system_executables.as_wire_mapping().values():
            for path in commands.values():
                if absolute_path.fullmatch(path) is None:
                    raise ValueError("preflight command path must be fixed absolute")
        return self


__all__ = (
    "DARWIN_FIXED_SYSTEM_EXECUTABLES",
    "CodeDirectoryHash",
    "EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES",
    "LINUX_FIXED_SYSTEM_EXECUTABLES",
    "LinkedLibraryRecordV1",
    "NativeModuleRecordV1",
    "PlatformId",
    "PreflightRuntimeManifestV1",
    "PreflightSourcePolicyV1",
    "RuntimeFileV1",
)
