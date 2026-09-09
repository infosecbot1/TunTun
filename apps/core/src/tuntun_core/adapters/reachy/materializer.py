"""Offline Reachy A0.5 owner-preparation intent materialization."""

from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass
from datetime import datetime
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
from tuntun_core.config.secure_paths import (
    OwnedDirectory,
    ensure_private_directory,
    open_owned_directory,
    open_trusted_directory,
    require_no_unsafe_acl,
)

from .commissioning import (
    AbsolutePosixPath,
    CommandPosixPath,
    PosixPrincipal,
    ReachyA05CommissioningRepository,
    ReachyA05RuntimeBinding,
    ReachyIPv4,
    Sha256,
    _parse_known_hosts_pin,
    _parse_openssh_ed25519_identity,
)

_MAX_DESCRIPTOR_BYTES = 65_536
_MAX_INTENT_BYTES = 65_536
_MAX_ARTIFACT_BYTES = 1_048_576
_PRIVATE_FILE_MODE = 0o600
_PRIVATE_DIR_MODE = 0o700
_READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_WRITE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_INTENT_FILENAME = "preparation-intent.json"
_AUTHORITATIVE_STATE_FILENAME = "operator-state.json"
_UNSAFE_PRIVATE_FILE_MESSAGE = "unsafe Reachy A0.5 private file"
_SECRET_MARKERS = (
    b"-----BEGIN OPENSSH PRIVATE KEY-----",
    b"-----BEGIN RSA PRIVATE KEY-----",
    b"-----BEGIN EC PRIVATE KEY-----",
    b"-----BEGIN PRIVATE KEY-----",
)
_CapabilityDecision = Literal["accepted", "conditional_mac_key"]
_CapabilityLimitation = Literal[
    "aec_unavailable",
    "doa_unavailable",
    "local_input_unavailable",
    "rtc_unqualified",
]
_ChecklistCode = Literal[
    "prove_recovery_before_ssh_hardening",
    "install_reviewed_dispatcher_without_forced_key",
    "seed_remote_state_v1_before_forced_key",
    "append_exact_forced_key_line",
    "prove_key_only_forced_command_boundary",
    "record_physical_success_only_after_supervised_tests",
]
_CHECKLIST_CODES: tuple[_ChecklistCode, ...] = (
    "prove_recovery_before_ssh_hardening",
    "install_reviewed_dispatcher_without_forced_key",
    "seed_remote_state_v1_before_forced_key",
    "append_exact_forced_key_line",
    "prove_key_only_forced_command_boundary",
    "record_physical_success_only_after_supervised_tests",
)


@dataclass(frozen=True, slots=True)
class _PrivateChildIdentity:
    device: int
    inode: int


class ReachyA05CommissioningMaterializationError(ValueError):
    """A0.5 owner-preparation materialization failed closed."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-preparation-rejected")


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


class ReachyA05PreparationIntentV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-preparation-intent.v1"]
    record_kind: Literal["owner_preparation_intent"]
    commissioning_id: UUID
    preparation_generation: Literal[1]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    boot_identity_sha256: Sha256
    capability_report_sha256: Sha256
    capability_decision: _CapabilityDecision
    capability_limitations: tuple[_CapabilityLimitation, ...]
    ptt_input_mode: PttInputMode
    runtime: ReachyA05RuntimeBinding
    reachy_ipv4: ReachyIPv4
    ssh_port: Literal[22]
    ssh_principal: PosixPrincipal
    remote_home: CommandPosixPath
    remote_root: CommandPosixPath
    dispatcher_path: CommandPosixPath
    dispatcher_protocol_version: Literal["tuntun.reachy-a05-dispatcher.v1"]
    dispatcher_sha256: Sha256
    authorized_key_line_sha256: Sha256
    identity_path: AbsolutePosixPath
    known_hosts_path: AbsolutePosixPath
    identity_public_key_type: Literal["ssh-ed25519"]
    pinned_host_key_type: Literal["ssh-ed25519"]
    identity_public_key_sha256: Sha256
    pinned_host_key_sha256: Sha256
    identity_file_sha256: Sha256
    known_hosts_file_sha256: Sha256
    authority_state: Literal["preparatory"]
    remote_state_observed: Literal[False]
    recovery_proof_observed: Literal[False]
    forced_command_proof_observed: Literal[False]
    deploy_unlock: Literal[False]
    attended_ceremony_checklist: tuple[_ChecklistCode, ...]

    @field_validator("capability_limitations", mode="before")
    @classmethod
    def tuple_capability_limitations(cls, value: object) -> object:
        if type(value) is list:
            return tuple(value)
        return value

    @field_validator("attended_ceremony_checklist", mode="before")
    @classmethod
    def tuple_attended_ceremony_checklist(cls, value: object) -> object:
        if type(value) is list:
            return tuple(value)
        return value

    @model_validator(mode="after")
    def fixed_remote_layout(self) -> ReachyA05PreparationIntentV1:
        expected_root = f"{self.remote_home}/.local/share/tuntun/reachy-a05"
        expected_dispatcher = f"{expected_root}/bootstrap/reachy_a05_forced_dispatcher.py"
        if self.remote_root != expected_root or self.dispatcher_path != expected_dispatcher:
            raise ValueError("remote root or dispatcher path is not fixed")
        return self

    @model_validator(mode="after")
    def exact_checklist(self) -> ReachyA05PreparationIntentV1:
        if self.attended_ceremony_checklist != _CHECKLIST_CODES:
            raise ValueError("attended ceremony checklist is not fixed")
        return self

    @model_validator(mode="after")
    def distinct_artifact_commitments(self) -> ReachyA05PreparationIntentV1:
        if (
            self.identity_path == self.known_hosts_path
            or self.identity_public_key_sha256 == self.pinned_host_key_sha256
        ):
            raise ValueError("preparation artifact commitments are not distinct")
        return self


@dataclass(frozen=True, slots=True)
class ReachyA05CommissioningMaterializationResult:
    status: Literal["prepared", "validated"]
    preparation_intent_sha256: str
    capability_report_sha256: str
    runtime_inventory_sha256: str
    dispatcher_sha256: str
    authorized_key_line_sha256: str

    def public_lines(self) -> tuple[str, ...]:
        return (
            f"reachy-a05-preparation={self.status}",
            "authority=preparatory",
            "deploy_unlock=denied",
            f"preparation_intent_sha256={self.preparation_intent_sha256}",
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
    identity_bytes: bytearray | None = None
    known_hosts_bytes: bytearray | None = None
    try:
        if type(repository) is not ReachyA05CommissioningRepository:
            raise ReachyA05CommissioningMaterializationError
        descriptor = _parse_descriptor(raw_descriptor)
        _require_descriptor_current(descriptor, repository._current_time())
        identity_bytes = _read_private_source_file(Path(descriptor.identity_source_path))
        known_hosts_bytes = _read_private_source_file(Path(descriptor.known_hosts_source_path))
        _require_artifact_semantics(
            descriptor,
            identity_bytes=identity_bytes,
            known_hosts_bytes=known_hosts_bytes,
        )
        intent = _intent_from_descriptor(
            descriptor,
            repository=repository,
            identity_bytes=identity_bytes,
            known_hosts_bytes=known_hosts_bytes,
        )
        return _finalize_preparation_intent(
            descriptor,
            repository=repository,
            intent=intent,
            dry_run=dry_run,
        )
    except ReachyA05CommissioningMaterializationError:
        raise
    except (
        ContractParseError,
        OSError,
        PermissionError,
        TypeError,
        ValueError,
    ):
        raise ReachyA05CommissioningMaterializationError from None
    finally:
        if identity_bytes is not None:
            _zero_bytearray(identity_bytes)
        if known_hosts_bytes is not None:
            _zero_bytearray(known_hosts_bytes)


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


def _require_descriptor_current(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
    observed_at: datetime,
) -> None:
    if not descriptor.issued_at <= observed_at < descriptor.expires_at:
        raise ReachyA05CommissioningMaterializationError


def _require_artifact_semantics(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
    *,
    identity_bytes: bytearray,
    known_hosts_bytes: bytearray,
) -> None:
    identity_type, identity_sha256 = _parse_openssh_ed25519_identity(bytes(identity_bytes))
    host_key_type, host_key_sha256 = _parse_known_hosts_pin(
        bytes(known_hosts_bytes),
        expected_ipv4=descriptor.reachy_ipv4,
    )
    if (
        identity_type != "ssh-ed25519"
        or identity_sha256 != descriptor.identity_public_key_sha256
        or host_key_type != "ssh-ed25519"
        or host_key_sha256 != descriptor.pinned_host_key_sha256
        or identity_sha256 == host_key_sha256
    ):
        raise ValueError("source artifact commitment mismatch")


def _intent_from_descriptor(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
    *,
    repository: ReachyA05CommissioningRepository,
    identity_bytes: bytearray,
    known_hosts_bytes: bytearray,
) -> ReachyA05PreparationIntentV1:
    remote_root = f"{descriptor.remote_home}/.local/share/tuntun/reachy-a05"
    return ReachyA05PreparationIntentV1(
        schema_version="tuntun.reachy-a05-preparation-intent.v1",
        record_kind="owner_preparation_intent",
        commissioning_id=descriptor.commissioning_id,
        preparation_generation=1,
        issued_at=descriptor.issued_at,
        expires_at=descriptor.expires_at,
        boot_identity_sha256=descriptor.boot_identity_sha256,
        capability_report_sha256=descriptor.capability_report_sha256,
        capability_decision=descriptor.capability_decision,
        capability_limitations=descriptor.capability_limitations,
        ptt_input_mode=descriptor.ptt_input_mode,
        runtime=descriptor.runtime,
        reachy_ipv4=descriptor.reachy_ipv4,
        ssh_port=22,
        ssh_principal=descriptor.ssh_principal,
        remote_home=descriptor.remote_home,
        remote_root=remote_root,
        dispatcher_path=f"{remote_root}/bootstrap/reachy_a05_forced_dispatcher.py",
        dispatcher_protocol_version="tuntun.reachy-a05-dispatcher.v1",
        dispatcher_sha256=descriptor.dispatcher_sha256,
        authorized_key_line_sha256=descriptor.authorized_key_line_sha256,
        identity_path=str(repository.root / "identity"),
        known_hosts_path=str(repository.root / "known_hosts"),
        identity_public_key_type="ssh-ed25519",
        pinned_host_key_type="ssh-ed25519",
        identity_public_key_sha256=descriptor.identity_public_key_sha256,
        pinned_host_key_sha256=descriptor.pinned_host_key_sha256,
        identity_file_sha256=hashlib.sha256(identity_bytes).hexdigest(),
        known_hosts_file_sha256=hashlib.sha256(known_hosts_bytes).hexdigest(),
        authority_state="preparatory",
        remote_state_observed=False,
        recovery_proof_observed=False,
        forced_command_proof_observed=False,
        deploy_unlock=False,
        attended_ceremony_checklist=_CHECKLIST_CODES,
    )


def _result_from_intent(
    intent: ReachyA05PreparationIntentV1,
    *,
    status: Literal["prepared", "validated"],
) -> ReachyA05CommissioningMaterializationResult:
    return ReachyA05CommissioningMaterializationResult(
        status=status,
        preparation_intent_sha256=hashlib.sha256(canonical_bytes(intent)).hexdigest(),
        capability_report_sha256=intent.capability_report_sha256,
        runtime_inventory_sha256=intent.runtime.runtime_inventory_sha256,
        dispatcher_sha256=intent.dispatcher_sha256,
        authorized_key_line_sha256=intent.authorized_key_line_sha256,
    )


def _finalize_preparation_intent(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
    *,
    repository: ReachyA05CommissioningRepository,
    intent: ReachyA05PreparationIntentV1,
    dry_run: bool,
) -> ReachyA05CommissioningMaterializationResult:
    raw = canonical_bytes(intent)
    if not 1 <= len(raw) <= _MAX_INTENT_BYTES:
        raise ValueError("preparation intent is outside bounds")
    status: Literal["prepared", "validated"] = "validated" if dry_run else "prepared"
    if dry_run:
        return _validate_preparation_intent_without_publishing(
            descriptor,
            repository=repository,
            raw=raw,
            intent=intent,
            status=status,
        )
    else:
        _prepare_repository_root(repository.root)
    with repository._locked_root() as root:
        _require_descriptor_current(descriptor, repository._current_time())
        _require_preparation_cas(root, raw)
        if dry_run:
            return _result_from_intent(intent, status=status)
        _publish_preparation_intent(root, raw)
        _require_published_preparation_intent(root, raw)
        return _result_from_intent(intent, status=status)


def _validate_preparation_intent_without_publishing(
    descriptor: ReachyA05CommissioningMaterializerInputV1,
    *,
    repository: ReachyA05CommissioningRepository,
    raw: bytes,
    intent: ReachyA05PreparationIntentV1,
    status: Literal["prepared", "validated"],
) -> ReachyA05CommissioningMaterializationResult:
    try:
        with open_owned_directory(repository.root) as root:
            _require_descriptor_current(descriptor, repository._current_time())
            _require_preparation_cas(root, raw)
    except PermissionError:
        if not _repository_root_missing_beneath_safe_existing_parent(repository.root):
            raise
        _require_descriptor_current(descriptor, repository._current_time())
    return _result_from_intent(intent, status=status)


def _repository_root_missing_beneath_safe_existing_parent(path: Path) -> bool:
    candidate = path
    missing = False
    while True:
        try:
            observed = candidate.stat(follow_symlinks=False)
        except FileNotFoundError:
            missing = True
            parent_path = candidate.parent
            if parent_path == candidate:
                raise PermissionError("unsafe Reachy A0.5 repository root") from None
            candidate = parent_path
            continue
        if not stat.S_ISDIR(observed.st_mode):
            raise PermissionError("unsafe Reachy A0.5 repository root")
        if not missing:
            return False
        with open_trusted_directory(candidate) as existing_parent:
            existing_parent.revalidate()
        return True


def _publish_preparation_intent(root: OwnedDirectory, raw: bytes) -> None:
    root.revalidate()
    if _child_matches(root.fd, _INTENT_FILENAME, raw):
        return
    sha256 = hashlib.sha256(raw).hexdigest()
    temporary_name = f".{_INTENT_FILENAME}.{sha256}.tmp"
    created_identity: _PrivateChildIdentity | None = None
    try:
        created_identity = _write_or_reuse_temporary_child(root.fd, temporary_name, raw)
        if created_identity is not None:
            _require_child_same_file(
                root.fd,
                temporary_name,
                created_identity,
                maximum_bytes=_MAX_INTENT_BYTES,
            )
        if not _child_matches(root.fd, temporary_name, raw):
            raise PermissionError("Reachy A0.5 preparation child disappeared")
        root.revalidate()
        _require_preparation_cas(root, raw)
        os.replace(
            temporary_name,
            _INTENT_FILENAME,
            src_dir_fd=root.fd,
            dst_dir_fd=root.fd,
        )
        created_identity = None
    except BaseException:
        if created_identity is not None:
            _unlink_child_if_same_file(root.fd, temporary_name, created_identity)
        raise
    os.fsync(root.fd)
    root.revalidate()


def _require_published_preparation_intent(root: OwnedDirectory, raw: bytes) -> None:
    if not _child_matches(root.fd, _INTENT_FILENAME, raw):
        raise PermissionError("Reachy A0.5 preparation intent publication mismatch")
    _require_preparation_cas(root, raw)


def _require_preparation_cas(root: OwnedDirectory, raw: bytes) -> None:
    root.revalidate()
    if _child_exists(root.fd, _AUTHORITATIVE_STATE_FILENAME):
        raise PermissionError("authoritative Reachy A0.5 state already exists")
    if _child_exists(root.fd, _INTENT_FILENAME) and not _child_matches(
        root.fd,
        _INTENT_FILENAME,
        raw,
    ):
        raise PermissionError("preparation intent CAS mismatch")
    root.revalidate()


def _prepare_repository_root(root: Path) -> None:
    identity = ensure_private_directory(root)
    identity.revalidate()
    observed = root.stat(follow_symlinks=False)
    _require_private_directory(observed)
    if (observed.st_dev, observed.st_ino) != (identity.device, identity.inode):
        raise PermissionError("unsafe Reachy A0.5 repository root")


def _require_private_directory(value: os.stat_result) -> None:
    if (
        not stat.S_ISDIR(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != _PRIVATE_DIR_MODE
    ):
        raise PermissionError("unsafe Reachy A0.5 repository root")


def _child_exists(directory_descriptor: int, name: str) -> bool:
    try:
        os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def _child_matches(directory_descriptor: int, name: str, expected: bytes) -> bool:
    try:
        observed = _read_private_child(
            directory_descriptor,
            name,
            maximum_bytes=max(len(expected), 1),
        )
    except FileNotFoundError:
        return False
    if observed == expected:
        return True
    raise PermissionError("Reachy A0.5 preparation child mismatch")


def _write_or_reuse_temporary_child(
    directory_descriptor: int,
    name: str,
    raw: bytes,
) -> _PrivateChildIdentity | None:
    if _child_matches(directory_descriptor, name, raw):
        return None
    fd: int | None = None
    created_identity: _PrivateChildIdentity | None = None
    try:
        fd = os.open(name, _WRITE_FLAGS, _PRIVATE_FILE_MODE, dir_fd=directory_descriptor)
        created = os.fstat(fd)
        _require_private_regular_file_metadata(created, maximum_bytes=_MAX_INTENT_BYTES, empty=True)
        created_identity = _private_child_identity(created)
        require_no_unsafe_acl(fd, _UNSAFE_PRIVATE_FILE_MESSAGE)
        _write_all(fd, raw)
        os.fsync(fd)
        return created_identity
    except BaseException:
        if created_identity is not None:
            _unlink_child_if_same_file(directory_descriptor, name, created_identity)
        raise
    finally:
        if fd is not None:
            os.close(fd)


def _private_child_identity(value: os.stat_result) -> _PrivateChildIdentity:
    return _PrivateChildIdentity(device=value.st_dev, inode=value.st_ino)


def _unlink_child_if_same_file(
    directory_descriptor: int,
    name: str,
    expected: _PrivateChildIdentity,
) -> None:
    try:
        observed = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
    except FileNotFoundError:
        return
    if _private_child_identity(observed) != expected:
        return
    os.unlink(name, dir_fd=directory_descriptor)
    os.fsync(directory_descriptor)


def _require_child_same_file(
    directory_descriptor: int,
    name: str,
    expected: _PrivateChildIdentity,
    *,
    maximum_bytes: int,
) -> None:
    descriptor = os.open(name, _READ_FLAGS, dir_fd=directory_descriptor)
    try:
        opened = _require_private_regular_file_descriptor(
            descriptor,
            maximum_bytes=maximum_bytes,
        )
        named = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        _require_private_regular_file_metadata(named, maximum_bytes=maximum_bytes)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            raise PermissionError("Reachy A0.5 preparation child changed")
        if _private_child_identity(opened) != expected:
            raise PermissionError("Reachy A0.5 preparation child changed")
    finally:
        os.close(descriptor)


def _read_private_child(
    directory_descriptor: int,
    name: str,
    *,
    maximum_bytes: int,
) -> bytes:
    named_before = _stat_private_child_name(
        directory_descriptor,
        name,
        maximum_bytes=maximum_bytes,
    )
    fd = os.open(name, _READ_FLAGS, dir_fd=directory_descriptor)
    try:
        before = _require_private_regular_file_descriptor(fd, maximum_bytes=maximum_bytes)
        _require_same_private_child(named_before, before)
        raw = _read_fd(fd, maximum_bytes=maximum_bytes)
        after = _require_private_regular_file_descriptor(fd, maximum_bytes=maximum_bytes)
        try:
            named_after = _stat_private_child_name(
                directory_descriptor,
                name,
                maximum_bytes=maximum_bytes,
            )
        except FileNotFoundError:
            raise PermissionError("unstable Reachy A0.5 preparation child") from None
        _require_same_private_child(named_after, after)
        if (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        ) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise PermissionError("unstable Reachy A0.5 preparation child")
        if len(raw) != before.st_size:
            raise PermissionError("unstable Reachy A0.5 preparation child")
        return bytes(raw)
    finally:
        os.close(fd)


def _stat_private_child_name(
    directory_descriptor: int,
    name: str,
    *,
    maximum_bytes: int,
) -> os.stat_result:
    observed = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
    _require_private_regular_file_metadata(observed, maximum_bytes=maximum_bytes)
    return observed


def _require_same_private_child(
    named: os.stat_result,
    opened: os.stat_result,
) -> None:
    if (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino):
        raise PermissionError("unstable Reachy A0.5 preparation child")


def _read_private_source_file(path: Path) -> bytearray:
    fd: int | None = None
    try:
        ancestors = _capture_ancestor_identities(path)
        before = path.stat(follow_symlinks=False)
        _require_private_regular_file_metadata(before, maximum_bytes=_MAX_ARTIFACT_BYTES)
        fd = os.open(path, _READ_FLAGS)
        opened = _require_private_regular_file_descriptor(fd, maximum_bytes=_MAX_ARTIFACT_BYTES)
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise PermissionError("unstable Reachy A0.5 source artifact")
        raw = _read_fd(fd, maximum_bytes=_MAX_ARTIFACT_BYTES)
        after = _require_private_regular_file_descriptor(fd, maximum_bytes=_MAX_ARTIFACT_BYTES)
        _require_ancestor_identities(ancestors)
        named_after = path.stat(follow_symlinks=False)
        _require_private_regular_file_metadata(named_after, maximum_bytes=_MAX_ARTIFACT_BYTES)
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
        if len(raw) != opened.st_size:
            raise PermissionError("unstable Reachy A0.5 source artifact")
        return raw
    finally:
        if fd is not None:
            os.close(fd)


def _capture_ancestor_identities(path: Path) -> tuple[tuple[Path, int, int], ...]:
    if not path.is_absolute():
        raise PermissionError("unsafe Reachy A0.5 path")
    identities: list[tuple[Path, int, int]] = []
    for parent in path.parents:
        observed = parent.stat(follow_symlinks=False)
        if not stat.S_ISDIR(observed.st_mode):
            raise PermissionError("unsafe Reachy A0.5 parent")
        identities.append((parent, observed.st_dev, observed.st_ino))
    return tuple(identities)


def _require_ancestor_identities(ancestors: tuple[tuple[Path, int, int], ...]) -> None:
    for parent, expected_device, expected_inode in ancestors:
        observed = parent.stat(follow_symlinks=False)
        if (
            not stat.S_ISDIR(observed.st_mode)
            or observed.st_dev != expected_device
            or observed.st_ino != expected_inode
        ):
            raise PermissionError("unsafe Reachy A0.5 parent changed")


def _require_no_symlinked_ancestors(path: Path) -> None:
    _capture_ancestor_identities(path)


def _require_private_regular_file_descriptor(
    descriptor: int,
    *,
    maximum_bytes: int,
) -> os.stat_result:
    observed = os.fstat(descriptor)
    _require_private_regular_file_metadata(observed, maximum_bytes=maximum_bytes)
    require_no_unsafe_acl(descriptor, _UNSAFE_PRIVATE_FILE_MESSAGE)
    return observed


def _require_private_regular_file_metadata(
    value: os.stat_result,
    *,
    maximum_bytes: int,
    empty: bool = False,
) -> None:
    if empty:
        size_is_safe = 0 <= value.st_size <= maximum_bytes
    else:
        size_is_safe = 1 <= value.st_size <= maximum_bytes
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != _PRIVATE_FILE_MODE
        or value.st_nlink != 1
        or not size_is_safe
    ):
        raise PermissionError(_UNSAFE_PRIVATE_FILE_MESSAGE)


def _read_fd(fd: int, *, maximum_bytes: int) -> bytearray:
    raw = bytearray()
    remaining = maximum_bytes + 1
    while remaining:
        chunk = os.read(fd, min(remaining, 65_536))
        if not chunk:
            break
        raw.extend(chunk)
        remaining -= len(chunk)
        if remaining <= 0:
            raise PermissionError("oversized Reachy A0.5 private file")
    return raw


def _write_all(fd: int, raw: bytes) -> None:
    view = memoryview(raw)
    written = 0
    while written < len(raw):
        count = os.write(fd, view[written:])
        if count <= 0:
            raise OSError("short Reachy A0.5 preparation write")
        written += count


def _zero_bytearray(raw: bytearray) -> None:
    raw[:] = b"\x00" * len(raw)


__all__ = [
    "ReachyA05CommissioningMaterializationError",
    "ReachyA05CommissioningMaterializationResult",
    "ReachyA05CommissioningMaterializerInputV1",
    "ReachyA05PreparationIntentV1",
    "materialize_reachy_a05_commissioning",
]
