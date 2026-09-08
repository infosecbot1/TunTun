"""Offline Reachy A0.5 commissioning-state materialization."""

from __future__ import annotations

import hashlib
import os
import stat
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_contracts.base import (
    ContractModel,
    ContractParseError,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_contracts.poc.framing import PttInputMode

from .commissioning import (
    AbsolutePosixPath,
    CommandPosixPath,
    PosixPrincipal,
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05DeploymentBinding,
    ReachyA05RemoteStateV1,
    ReachyA05RepositoryError,
    ReachyA05RuntimeBinding,
    ReachyA05StateStatus,
    ReachyIPv4,
    Sha256,
)

_MAX_DESCRIPTOR_BYTES = 65_536
_MAX_ARTIFACT_BYTES = 1_048_576
_PRIVATE_FILE_MODE = 0o600
_PRIVATE_DIR_MODE = 0o700
_READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_WRITE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_SECRET_MARKERS = (
    b"-----BEGIN OPENSSH PRIVATE KEY-----",
    b"-----BEGIN RSA PRIVATE KEY-----",
    b"-----BEGIN EC PRIVATE KEY-----",
    b"-----BEGIN PRIVATE KEY-----",
)
_CHECKLIST_CODES = (
    "prove_recovery_before_ssh_hardening",
    "install_reviewed_dispatcher_without_forced_key",
    "seed_remote_state_v1_before_forced_key",
    "append_exact_forced_key_line",
    "prove_key_only_forced_command_boundary",
    "record_physical_success_only_after_supervised_tests",
)
_CapabilityDecision = Literal["accepted", "conditional_mac_key"]
_CapabilityLimitation = Literal[
    "aec_unavailable",
    "doa_unavailable",
    "local_input_unavailable",
    "rtc_unqualified",
]


class ReachyA05CommissioningMaterializationError(ValueError):
    """A0.5 commissioning materialization failed closed."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-commissioning-rejected")


class ReachyA05CommissioningMaterializerInputV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-materializer-input.v1"]
    commissioning_id: UUID
    expected_generation: Literal[0]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    boot_identity_sha256: Sha256
    capability_report_sha256: Sha256
    capability_decision: _CapabilityDecision
    capability_limitations: Annotated[tuple[_CapabilityLimitation, ...], Field(max_length=4)]
    ptt_input_mode: PttInputMode
    runtime: ReachyA05RuntimeBinding
    reachy_ipv4: ReachyIPv4
    ssh_port: Literal[22]
    ssh_principal: PosixPrincipal
    remote_home: CommandPosixPath
    identity_source_path: AbsolutePosixPath
    known_hosts_source_path: AbsolutePosixPath
    identity_public_key_sha256: Sha256
    pinned_host_key_sha256: Sha256
    dispatcher_sha256: Sha256
    authorized_key_line_sha256: Sha256

    @field_validator("capability_limitations", mode="before")
    @classmethod
    def tuple_capability_limitations(cls, value: object) -> object:
        if type(value) is list:
            return tuple(value)
        return value

    @model_validator(mode="after")
    def capability_decision_matches_input_mode(self) -> ReachyA05CommissioningMaterializerInputV1:
        limitations = set(self.capability_limitations)
        if len(limitations) != len(self.capability_limitations):
            raise ValueError("duplicate capability limitation")
        if self.capability_decision == "accepted":
            if (
                self.ptt_input_mode is not PttInputMode.REACHY_LOCAL
                or "local_input_unavailable" in limitations
            ):
                raise ValueError("accepted capability requires Reachy-local input")
            return self
        if (
            self.ptt_input_mode is not PttInputMode.CORE_TERMINAL_TOGGLE
            or "local_input_unavailable" not in limitations
        ):
            raise ValueError("conditional capability requires terminal input")
        return self


@dataclass(frozen=True, slots=True)
class ReachyA05CommissioningMaterializationResult:
    status: Literal["published", "validated"]
    state_generation: int
    state_sha256: str
    remote_state_sha256: str
    capability_report_sha256: str
    runtime_inventory_sha256: str
    dispatcher_sha256: str
    authorized_key_line_sha256: str

    def public_lines(self) -> tuple[str, ...]:
        return (
            f"reachy-a05-commissioning={self.status}",
            f"state_generation={self.state_generation}",
            f"state_sha256={self.state_sha256}",
            f"remote_state_sha256={self.remote_state_sha256}",
            f"capability_report_sha256={self.capability_report_sha256}",
            f"runtime_inventory_sha256={self.runtime_inventory_sha256}",
            f"dispatcher_sha256={self.dispatcher_sha256}",
            f"authorized_key_line_sha256={self.authorized_key_line_sha256}",
            "attended_ceremony=required",
            "physical_success=not_claimed",
            f"checklist={','.join(_CHECKLIST_CODES)}",
        )


def materialize_reachy_a05_commissioning(
    raw_descriptor: bytes,
    *,
    repository: ReachyA05CommissioningRepository,
    dry_run: bool = False,
) -> ReachyA05CommissioningMaterializationResult:
    try:
        if type(repository) is not ReachyA05CommissioningRepository:
            raise ReachyA05CommissioningMaterializationError
        descriptor = _parse_descriptor(raw_descriptor)
        identity_bytes = _read_private_source_file(Path(descriptor.identity_source_path))
        known_hosts_bytes = _read_private_source_file(Path(descriptor.known_hosts_source_path))
        deployment = _deployment_from_descriptor(descriptor)
        state = ReachyA05CommissioningStateV1(
            schema_version="tuntun.reachy-a05-operator-state.v1",
            record_kind="bound",
            deployment=deployment,
            reachy_ipv4=descriptor.reachy_ipv4,
            ssh_port=22,
            identity_path=str(repository.root / "identity"),
            known_hosts_path=str(repository.root / "known_hosts"),
            identity_public_key_type="ssh-ed25519",
            pinned_host_key_type="ssh-ed25519",
            identity_public_key_sha256=descriptor.identity_public_key_sha256,
            pinned_host_key_sha256=descriptor.pinned_host_key_sha256,
            identity_file_sha256=hashlib.sha256(identity_bytes).hexdigest(),
            known_hosts_file_sha256=hashlib.sha256(known_hosts_bytes).hexdigest(),
        )
        remote_state = ReachyA05RemoteStateV1(
            schema_version="tuntun.reachy-a05-remote-state.v1",
            deployment=deployment,
        )
        if dry_run:
            return _result_from_state(state, remote_state, status="validated")
        _prepare_repository_root(repository.root)
        _require_no_existing_operator_state(repository.root)
        _require_no_existing_private_artifacts(repository.root)
        try:
            _write_private_artifact(repository.root / "identity", identity_bytes)
            _write_private_artifact(repository.root / "known_hosts", known_hosts_bytes)
            repository.replace_atomic(
                state,
                expected_generation=descriptor.expected_generation,
                matching_remote_state=remote_state,
            )
        except BaseException:
            _remove_artifacts_if_state_absent(repository.root)
            raise
        return _result_from_state(state, remote_state, status="published")
    except ReachyA05CommissioningMaterializationError:
        raise
    except (
        ContractParseError,
        OSError,
        PermissionError,
        ReachyA05RepositoryError,
        TypeError,
        ValueError,
    ):
        raise ReachyA05CommissioningMaterializationError from None


def _parse_descriptor(raw_descriptor: bytes) -> ReachyA05CommissioningMaterializerInputV1:
    if type(raw_descriptor) is not bytes or not 1 <= len(raw_descriptor) <= _MAX_DESCRIPTOR_BYTES:
        raise ReachyA05CommissioningMaterializationError
    if any(marker in raw_descriptor for marker in _SECRET_MARKERS):
        raise ReachyA05CommissioningMaterializationError
    return parse_contract_json(
        ReachyA05CommissioningMaterializerInputV1,
        raw_descriptor,
        max_bytes=_MAX_DESCRIPTOR_BYTES,
    )


def _deployment_from_descriptor(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
) -> ReachyA05DeploymentBinding:
    remote_root = f"{descriptor.remote_home}/.local/share/tuntun/reachy-a05"
    return ReachyA05DeploymentBinding(
        commissioning_id=descriptor.commissioning_id,
        state_generation=descriptor.expected_generation + 1,
        status=ReachyA05StateStatus.COMMISSIONED,
        issued_at=descriptor.issued_at,
        expires_at=descriptor.expires_at,
        boot_identity_sha256=descriptor.boot_identity_sha256,
        capability_report_sha256=descriptor.capability_report_sha256,
        ptt_input_mode=descriptor.ptt_input_mode,
        runtime=descriptor.runtime,
        ssh_principal=descriptor.ssh_principal,
        remote_home=descriptor.remote_home,
        remote_root=remote_root,
        dispatcher_path=f"{remote_root}/bootstrap/reachy_a05_forced_dispatcher.py",
        dispatcher_protocol_version="tuntun.reachy-a05-dispatcher.v1",
        dispatcher_sha256=descriptor.dispatcher_sha256,
        authorized_key_line_sha256=descriptor.authorized_key_line_sha256,
        staged_bundle_sha256=None,
        active_bundle_sha256=None,
    )


def _result_from_state(
    state: ReachyA05CommissioningStateV1,
    remote_state: ReachyA05RemoteStateV1,
    *,
    status: Literal["published", "validated"],
) -> ReachyA05CommissioningMaterializationResult:
    return ReachyA05CommissioningMaterializationResult(
        status=status,
        state_generation=state.deployment.state_generation,
        state_sha256=hashlib.sha256(canonical_bytes(state)).hexdigest(),
        remote_state_sha256=hashlib.sha256(canonical_bytes(remote_state)).hexdigest(),
        capability_report_sha256=state.deployment.capability_report_sha256,
        runtime_inventory_sha256=state.deployment.runtime.runtime_inventory_sha256,
        dispatcher_sha256=state.deployment.dispatcher_sha256,
        authorized_key_line_sha256=state.deployment.authorized_key_line_sha256,
    )


def _prepare_repository_root(root: Path) -> None:
    root.mkdir(mode=_PRIVATE_DIR_MODE, parents=True, exist_ok=True)
    observed = root.stat(follow_symlinks=False)
    if (
        not stat.S_ISDIR(observed.st_mode)
        or observed.st_uid != os.geteuid()
        or stat.S_IMODE(observed.st_mode) != _PRIVATE_DIR_MODE
    ):
        raise PermissionError("unsafe Reachy A0.5 repository root")


def _require_no_existing_operator_state(root: Path) -> None:
    try:
        (root / "operator-state.json").stat(follow_symlinks=False)
    except FileNotFoundError:
        return
    raise ReachyA05CommissioningMaterializationError


def _require_no_existing_private_artifacts(root: Path) -> None:
    for name in ("identity", "known_hosts"):
        try:
            (root / name).stat(follow_symlinks=False)
        except FileNotFoundError:
            continue
        raise ReachyA05CommissioningMaterializationError


def _remove_artifacts_if_state_absent(root: Path) -> None:
    try:
        (root / "operator-state.json").stat(follow_symlinks=False)
        return
    except FileNotFoundError:
        pass
    for name in ("identity", "known_hosts"):
        with suppress(FileNotFoundError):
            (root / name).unlink()


def _read_private_source_file(path: Path) -> bytes:
    fd: int | None = None
    try:
        _require_no_symlinked_ancestors(path)
        before = path.stat(follow_symlinks=False)
        _require_private_regular_file(before)
        fd = os.open(path, _READ_FLAGS)
        opened = os.fstat(fd)
        _require_private_regular_file(opened)
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise PermissionError("unstable Reachy A0.5 source artifact")
        chunks: list[bytes] = []
        remaining = _MAX_ARTIFACT_BYTES + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 65_536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
            if remaining <= 0:
                raise PermissionError("oversized Reachy A0.5 source artifact")
        after = os.fstat(fd)
        named_after = path.stat(follow_symlinks=False)
        if (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        ) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) or (
            opened.st_dev,
            opened.st_ino,
        ) != (named_after.st_dev, named_after.st_ino):
            raise PermissionError("unstable Reachy A0.5 source artifact")
        raw = b"".join(chunks)
        if len(raw) != opened.st_size:
            raise PermissionError("unstable Reachy A0.5 source artifact")
        return raw
    finally:
        if fd is not None:
            os.close(fd)


def _require_no_symlinked_ancestors(path: Path) -> None:
    if not path.is_absolute():
        raise PermissionError("unsafe Reachy A0.5 source artifact path")
    for parent in path.parents:
        observed = parent.stat(follow_symlinks=False)
        if not stat.S_ISDIR(observed.st_mode):
            raise PermissionError("unsafe Reachy A0.5 source artifact parent")


def _require_private_regular_file(value: os.stat_result) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != _PRIVATE_FILE_MODE
        or value.st_nlink != 1
        or not 1 <= value.st_size <= _MAX_ARTIFACT_BYTES
    ):
        raise PermissionError("unsafe Reachy A0.5 source artifact")


def _write_private_artifact(path: Path, raw: bytes) -> None:
    if path.name not in {"identity", "known_hosts"}:
        raise PermissionError("unsafe Reachy A0.5 artifact name")
    temporary = path.with_name(f".{path.name}.materializer.tmp")
    parent_fd = os.open(path.parent, os.O_RDONLY | os.O_CLOEXEC)
    fd: int | None = None
    try:
        with suppress(FileNotFoundError):
            temporary.unlink()
        fd = os.open(temporary, _WRITE_FLAGS, _PRIVATE_FILE_MODE)
        _write_all(fd, raw)
        os.fsync(fd)
        os.close(fd)
        fd = None
        os.replace(temporary, path)
        os.fsync(parent_fd)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent_fd)
        with suppress(FileNotFoundError):
            temporary.unlink()


def _write_all(fd: int, raw: bytes) -> None:
    view = memoryview(raw)
    written = 0
    while written < len(raw):
        count = os.write(fd, view[written:])
        if count <= 0:
            raise OSError("short Reachy A0.5 artifact write")
        written += count


__all__ = [
    "ReachyA05CommissioningMaterializationError",
    "ReachyA05CommissioningMaterializationResult",
    "ReachyA05CommissioningMaterializerInputV1",
    "materialize_reachy_a05_commissioning",
]
