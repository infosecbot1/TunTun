"""Descriptor-oriented staging for verified Edge local-inference bundles."""

from __future__ import annotations

import asyncio
import errno
import fcntl
import hashlib
import hmac
import json
import os
import secrets
import stat
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Protocol

from tuntun_edge.local_inference import bundle as bundle_module
from tuntun_edge.local_inference.atomic_exchange import (
    AtomicExchangeUnavailable,
    atomic_exchange_roots,
    atomic_publish_new_root,
)
from tuntun_edge.local_inference.bundle import (
    ACTIVE_CONFIG_RELATIVE_PATH,
    MANIFEST_RELATIVE_PATH,
    MAX_ACTIVE_CONFIG_BYTES,
    MAX_MANIFEST_BYTES,
    MAX_MODEL_FILE_BYTES,
    MAX_PUBLIC_KEY_BYTES,
    TRUST_KEY_RELATIVE_PATH,
    LocalInferenceBundleError,
    LocalInferenceRootReader,
    VerifiedBundleFile,
    VerifiedLocalInferenceBundle,
    validate_signed_local_inference_root,
)

CONTROL_FLOW_ERRORS: Final = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
NOFOLLOW: Final = getattr(os, "O_NOFOLLOW", 0)
CLOEXEC: Final = getattr(os, "O_CLOEXEC", 0)
DIRECTORY: Final = getattr(os, "O_DIRECTORY", 0)
TEMP_FILE_PREFIX: Final = ".local-inference-file-"
STAGE_DIRECTORY_PREFIX: Final = ".local-inference-stage-"
JOURNAL_PREFIX: Final = ".local-inference-journal-"
JOURNAL_SUFFIX: Final = ".json"
LOCK_NAME: Final = ".local-inference-materialize.lock"
JOURNAL_SCHEMA_VERSION: Final = "tuntun.local-inference-materialization-journal.v1"
RESULT_SCHEMA_VERSION: Final = "tuntun.local-inference-materialization-result.v1"
MAX_MATERIALIZATION_JOURNALS: Final = 16
MAX_MATERIALIZATION_RESIDUES: Final = 16
STAGED_DIRECTORY_MODE: Final = 0o700
STAGED_FILE_MODE: Final = 0o400
LOCK_FILE_MODE: Final = 0o600
JOURNAL_TOP_LEVEL_KEYS: Final = frozenset(
    {
        "schema_version",
        "operation_kind",
        "state",
        "journal_name",
        "parent",
        "final_name",
        "stage_name",
        "stage",
        "final_before",
        "old_root_residue",
    }
)
JOURNAL_IDENTITY_KEYS: Final = frozenset({"dev", "ino", "mode", "uid"})
JOURNAL_STAGE_KEYS: Final = frozenset(
    {"dev", "ino", "mode", "uid", "generation", "manifest_sha256", "trust_key_sha256"}
)
JOURNAL_FINAL_BASE_KEYS: Final = frozenset(
    {"exists", "generation", "manifest_sha256", "trust_key_sha256"}
)
JOURNAL_FINAL_WITH_IDENTITY_KEYS: Final = JOURNAL_FINAL_BASE_KEYS | JOURNAL_IDENTITY_KEYS


class LocalInferenceMaterializerError(RuntimeError):
    """Content-free materializer rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-materializer-rejected")


class _IncompleteJournalTailError(LocalInferenceMaterializerError):
    """Internal marker for a durable journal with one ignored torn tail."""


@dataclass(frozen=True, slots=True)
class MaterializationPaths:
    root: Path
    active_config: Path
    trust_key: Path
    manifest: Path
    files: tuple[Path, ...]


class RootPublisher(Protocol):
    def publish_new_root(self, parent_fd: int, stage_name: str, final_name: str) -> None: ...

    def exchange_roots(self, parent_fd: int, final_name: str, stage_name: str) -> None: ...


@dataclass(frozen=True, slots=True)
class MaterializationResult:
    schema_version: str
    root: Path
    generation: int
    manifest_sha256: str
    trust_key_sha256: str
    materialized: bool
    network: str
    runtime_loaded: str
    model_quality_claim: str
    bundle: VerifiedLocalInferenceBundle
    journal_path: Path
    operation_kind: str
    old_root_residue: Path | None


@dataclass(frozen=True, slots=True)
class InstalledStateSnapshot:
    exists: bool
    generation: int | None
    manifest_sha256: str | None
    trust_key_sha256: str | None


@dataclass(frozen=True, slots=True)
class _DirectorySnapshot:
    fd: int
    parent_fd: int | None
    component: str | None
    device: int
    inode: int
    mode: int
    uid: int
    nlink: int


@dataclass(frozen=True, slots=True)
class _FileSnapshot:
    device: int
    inode: int
    mode: int
    uid: int
    size: int
    modified_ns: int
    changed_ns: int
    nlink: int


@dataclass(frozen=True, slots=True)
class _CleanupFileSnapshot:
    device: int
    inode: int
    file_type: int
    mode: int
    uid: int
    nlink: int


@dataclass(frozen=True, slots=True)
class _EnsuredDirectory:
    snapshot: _DirectorySnapshot
    created: bool


@dataclass(frozen=True, slots=True)
class _DirectoryIdentity:
    device: int
    inode: int
    mode: int
    uid: int


@dataclass(frozen=True, slots=True)
class _LockedInstalledStateSnapshot:
    exists: bool
    generation: int | None
    manifest_sha256: str | None
    trust_key_sha256: str | None
    root_identity: _DirectoryIdentity | None


@dataclass(frozen=True, slots=True)
class _OpenedStage:
    root: Path
    parent_directories: tuple[_DirectorySnapshot, ...]
    parent_fd: int
    root_fd: int
    stage_name: str
    root_snapshot: _DirectorySnapshot
    owned_directories: dict[str, _DirectorySnapshot]
    owned_files: dict[str, _CleanupFileSnapshot]


@dataclass(frozen=True, slots=True)
class _OpenedRoot:
    root: Path
    trusted_ancestors: tuple[_DirectorySnapshot, ...]
    root_snapshot: _DirectorySnapshot


@dataclass(frozen=True, slots=True)
class _InstallParent:
    final_root: Path
    parent_path: Path
    parent_fd: int
    final_name: str
    trusted_ancestors: tuple[_DirectorySnapshot, ...]
    parent_snapshot: _DirectorySnapshot


@dataclass(frozen=True, slots=True)
class _LockedInstallParent:
    parent: _InstallParent
    lock_fd: int


@dataclass(frozen=True, slots=True)
class _DefaultRootPublisher:
    def publish_new_root(self, parent_fd: int, stage_name: str, final_name: str) -> None:
        atomic_publish_new_root(parent_fd, stage_name, final_name)

    def exchange_roots(self, parent_fd: int, final_name: str, stage_name: str) -> None:
        atomic_exchange_roots(parent_fd, final_name, stage_name)


class DescriptorRootReader(LocalInferenceRootReader):
    """No-follow descriptor reader for an unpacked local-inference root."""

    def __init__(self, root: Path) -> None:
        self._root = _absolute_lexical_path(root)

    def list_relative_paths(self) -> frozenset[str]:
        try:
            opened = _open_existing_loader_root(self._root)
            try:
                paths = _list_loader_relative_paths(opened.root_snapshot.fd, prefix="")
                _revalidate_opened_root(opened)
                return frozenset(paths)
            finally:
                _close_opened_root(opened)
        except LocalInferenceMaterializerError:
            raise
        except CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise LocalInferenceMaterializerError() from None

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes:
        try:
            path = _require_relative_path(relative_path)
            opened = _open_existing_loader_root(self._root)
            opened_directories: list[_DirectorySnapshot] = []
            file_fd = -1
            try:
                current_fd = opened.root_snapshot.fd
                parts = path.split("/")
                for component in parts[:-1]:
                    directory_fd = os.open(
                        component,
                        os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                        dir_fd=current_fd,
                    )
                    directory_snapshot = _snapshot_loader_directory(
                        directory_fd,
                        parent_fd=current_fd,
                        component=component,
                    )
                    opened_directories.append(directory_snapshot)
                    current_fd = directory_fd
                file_fd = os.open(
                    parts[-1],
                    os.O_RDONLY | CLOEXEC | NOFOLLOW,
                    dir_fd=current_fd,
                )
                file_snapshot = _snapshot_loader_file(file_fd)
                if not 1 <= file_snapshot.size <= max_bytes:
                    raise LocalInferenceMaterializerError()
                if exact_size is not None and file_snapshot.size != exact_size:
                    raise LocalInferenceMaterializerError()
                data = _read_exact_fd(file_fd, file_snapshot.size, max_bytes=max_bytes)
                if len(data) != file_snapshot.size:
                    raise LocalInferenceMaterializerError()
                _revalidate_file_component(current_fd, parts[-1], file_snapshot)
                for directory in opened_directories:
                    _revalidate_directory_component(directory, loader_consumed=True)
                _revalidate_opened_root(opened)
                return data
            finally:
                cleanup_errors: list[BaseException] = []
                primary_exception = sys.exc_info()[1]
                if file_fd >= 0:
                    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(file_fd))
                for directory in reversed(opened_directories):
                    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
                _attempt_cleanup(cleanup_errors, _close_opened_root_cleanup(opened))
                _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        except LocalInferenceMaterializerError:
            raise
        except CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise LocalInferenceMaterializerError() from None


class _DescriptorFdRootReader(LocalInferenceRootReader):
    """No-follow descriptor reader bound to one already-open root fd."""

    def __init__(self, root_fd: int, root_snapshot: _DirectorySnapshot) -> None:
        self._root_fd = root_fd
        self._root_snapshot = root_snapshot

    def list_relative_paths(self) -> frozenset[str]:
        try:
            paths = _list_loader_relative_paths(self._root_fd, prefix="")
            self._revalidate_root_fd()
            return frozenset(paths)
        except LocalInferenceMaterializerError:
            raise
        except CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise LocalInferenceMaterializerError() from None

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes:
        try:
            path = _require_relative_path(relative_path)
            opened_directories: list[_DirectorySnapshot] = []
            file_fd = -1
            try:
                current_fd = self._root_fd
                parts = path.split("/")
                for component in parts[:-1]:
                    directory_fd = os.open(
                        component,
                        os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                        dir_fd=current_fd,
                    )
                    directory_snapshot = _snapshot_loader_directory(
                        directory_fd,
                        parent_fd=current_fd,
                        component=component,
                    )
                    opened_directories.append(directory_snapshot)
                    current_fd = directory_fd
                file_fd = os.open(
                    parts[-1],
                    os.O_RDONLY | CLOEXEC | NOFOLLOW,
                    dir_fd=current_fd,
                )
                file_snapshot = _snapshot_loader_file(file_fd)
                if not 1 <= file_snapshot.size <= max_bytes:
                    raise LocalInferenceMaterializerError()
                if exact_size is not None and file_snapshot.size != exact_size:
                    raise LocalInferenceMaterializerError()
                data = _read_exact_fd(file_fd, file_snapshot.size, max_bytes=max_bytes)
                if len(data) != file_snapshot.size:
                    raise LocalInferenceMaterializerError()
                _revalidate_file_component(current_fd, parts[-1], file_snapshot)
                for directory in opened_directories:
                    _revalidate_directory_component(directory, loader_consumed=True)
                self._revalidate_root_fd()
                return data
            finally:
                cleanup_errors: list[BaseException] = []
                primary_exception = sys.exc_info()[1]
                if file_fd >= 0:
                    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(file_fd))
                for directory in reversed(opened_directories):
                    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
                _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        except LocalInferenceMaterializerError:
            raise
        except CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise LocalInferenceMaterializerError() from None

    def _revalidate_root_fd(self) -> None:
        current = _snapshot_loader_directory(
            self._root_fd,
            parent_fd=self._root_snapshot.parent_fd,
            component=self._root_snapshot.component,
        )
        if _directory_identity(current) != _directory_identity(self._root_snapshot):
            raise LocalInferenceMaterializerError()


def stage_verified_local_inference_root(
    bundle: VerifiedLocalInferenceBundle,
    *,
    stage_root: Path,
) -> MaterializationPaths:
    try:
        stage_root = _absolute_lexical_path(stage_root)
        _reject_existing_path(stage_root)
        reader = bundle_module._open_verified_bundle_source_reader(bundle)
        opened_stage: _OpenedStage | None = None
        try:
            reader.revalidate_source_binding()
            reopened = validate_signed_local_inference_root(reader)
            _require_same_verified_bundle(reopened, bundle)
            reader.revalidate_source_binding()

            opened_stage = _create_stage_root(stage_root)
            _fsync_fd(opened_stage.parent_fd)

            for file in bundle.files:
                reader.revalidate_source_binding()
                data = reader.read_required_file(
                    file.relative_path,
                    max_bytes=_max_bytes_for_relative_path(file.relative_path),
                    exact_size=file.size,
                )
                digest = hashlib.sha256(data).hexdigest()
                if not hmac.compare_digest(digest, file.sha256):
                    raise LocalInferenceMaterializerError()
                reader.revalidate_source_binding()
                _write_stage_file(opened_stage, file, data)

            _fsync_stage_tree(opened_stage)
            validate_materialized_local_inference_root(stage_root, expected=bundle)
            return MaterializationPaths(
                root=stage_root,
                active_config=stage_root / ACTIVE_CONFIG_RELATIVE_PATH,
                trust_key=stage_root / TRUST_KEY_RELATIVE_PATH,
                manifest=stage_root / MANIFEST_RELATIVE_PATH,
                files=tuple(stage_root / file.relative_path for file in bundle.files),
            )
        except CONTROL_FLOW_ERRORS:
            if opened_stage is not None:
                _cleanup_stage_after_failure(opened_stage)
            raise
        except BaseException:
            if opened_stage is not None:
                _cleanup_stage_after_failure(opened_stage)
            raise
        finally:
            cleanup_errors: list[BaseException] = []
            primary_exception = sys.exc_info()[1]
            if opened_stage is not None:
                _attempt_cleanup(cleanup_errors, _close_opened_stage_cleanup(opened_stage))
            _attempt_cleanup(cleanup_errors, reader.close)
            _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
    except LocalInferenceMaterializerError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except (LocalInferenceBundleError, OSError, RuntimeError, ValueError, TypeError):
        raise LocalInferenceMaterializerError() from None


def validate_materialized_local_inference_root(
    root: Path,
    *,
    expected: VerifiedLocalInferenceBundle,
) -> None:
    try:
        verified = validate_signed_local_inference_root(DescriptorRootReader(root))
        _require_same_verified_bundle(verified, expected)
    except LocalInferenceMaterializerError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except (LocalInferenceBundleError, OSError, RuntimeError, ValueError, TypeError):
        raise LocalInferenceMaterializerError() from None


def materialize_verified_local_inference_bundle(
    bundle: VerifiedLocalInferenceBundle,
    *,
    install_root: Path,
    expect_current_generation: int | None,
    publisher: RootPublisher | None = None,
    fault_injection: Callable[[str], None] | None = None,
) -> MaterializationResult:
    """Stage and atomically publish a verified local-inference root."""

    try:
        if type(bundle) is not VerifiedLocalInferenceBundle:
            raise LocalInferenceMaterializerError()
        if expect_current_generation is not None and (
            type(expect_current_generation) is not int or expect_current_generation < 1
        ):
            raise LocalInferenceMaterializerError()
        install_root = _absolute_lexical_path(install_root)
        root_publisher: RootPublisher = (
            publisher if publisher is not None else _DefaultRootPublisher()
        )
        parent = _open_install_parent(install_root)
        locked: _LockedInstallParent | None = None
        try:
            locked = _acquire_parent_lock(parent)
            _recover_materialization_journals(
                locked.parent,
                root_publisher,
                fault_injection=fault_injection,
            )
            reconciled = _reconcile_completed_request(
                locked.parent,
                bundle,
                expect_current_generation=expect_current_generation,
            )
            if reconciled is not None:
                return reconciled
            _call_fault(fault_injection, "after_recovery")
            early_snapshot = _read_locked_installed_state_snapshot(locked.parent)
            _call_fault(fault_injection, "after_advisory_snapshot")
            _reserve_materialization_transaction_capacity(locked.parent.parent_fd)

            token = secrets.token_hex(8)
            stage_name = _require_component(f"{STAGE_DIRECTORY_PREFIX}{bundle.generation}-{token}")
            journal_name = _journal_name_for_stage(stage_name)
            stage_root = locked.parent.parent_path / stage_name
            stage_verified_local_inference_root(bundle, stage_root=stage_root)
            _call_fault(fault_injection, "after_stage_fsync_before_journal")

            _revalidate_install_parent(locked.parent)
            stage_identity = _snapshot_named_loader_directory_identity(
                locked.parent.parent_fd,
                stage_name,
            )
            _validate_root_matches_bundle(stage_root, bundle)
            locked_snapshot = _read_locked_installed_state_snapshot(locked.parent)
            operation_kind = _select_operation_kind(
                early_snapshot=early_snapshot,
                locked_snapshot=locked_snapshot,
                bundle=bundle,
                expect_current_generation=expect_current_generation,
            )
            journal = _prepared_journal(
                parent=locked.parent,
                operation_kind=operation_kind,
                journal_name=journal_name,
                stage_name=stage_name,
                stage_identity=stage_identity,
                stage_bundle=bundle,
                final_before=locked_snapshot,
            )
            journal_path = locked.parent.parent_path / journal_name
            _write_new_journal(locked.parent.parent_fd, journal_name, journal)
            _call_fault(fault_injection, f"after_{operation_kind}_journal_before_publish")

            _revalidate_install_parent(locked.parent)
            if operation_kind == "first_install":
                _reject_existing_component(locked.parent.parent_fd, locked.parent.final_name)
                root_publisher.publish_new_root(
                    locked.parent.parent_fd,
                    stage_name,
                    locked.parent.final_name,
                )
                _call_fault(fault_injection, "after_first_install_publish_before_commit")
                _fsync_fd(locked.parent.parent_fd)
                _require_named_loader_directory_identity(
                    locked.parent.parent_fd,
                    locked.parent.final_name,
                    stage_identity,
                )
                verified, _identity = _validate_named_loader_root_signed_state(
                    locked.parent.parent_fd,
                    locked.parent.final_name,
                    expected_identity=stage_identity,
                )
                _require_same_verified_bundle(verified, bundle)
                committed = _committed_journal(journal, old_root_residue=False)
                _overwrite_journal(locked.parent.parent_fd, journal_name, committed)
                _fsync_fd(locked.parent.parent_fd)
                return _materialization_result(
                    root=install_root,
                    bundle=bundle,
                    journal_path=journal_path,
                    operation_kind=operation_kind,
                    old_root_residue=None,
                )

            if locked_snapshot.root_identity is None:
                raise LocalInferenceMaterializerError()
            _require_named_loader_directory_identity(
                locked.parent.parent_fd,
                locked.parent.final_name,
                locked_snapshot.root_identity,
            )
            _require_named_loader_directory_identity(
                locked.parent.parent_fd,
                stage_name,
                stage_identity,
            )
            root_publisher.exchange_roots(
                locked.parent.parent_fd,
                locked.parent.final_name,
                stage_name,
            )
            _call_fault(fault_injection, "after_update_exchange_before_commit")
            _fsync_fd(locked.parent.parent_fd)
            _require_named_loader_directory_identity(
                locked.parent.parent_fd,
                locked.parent.final_name,
                stage_identity,
            )
            verified, _identity = _validate_named_loader_root_signed_state(
                locked.parent.parent_fd,
                locked.parent.final_name,
                expected_identity=stage_identity,
            )
            _require_same_verified_bundle(verified, bundle)
            committed = _committed_journal(journal, old_root_residue=True)
            _overwrite_journal(locked.parent.parent_fd, journal_name, committed)
            _fsync_fd(locked.parent.parent_fd)
            return _materialization_result(
                root=install_root,
                bundle=bundle,
                journal_path=journal_path,
                operation_kind=operation_kind,
                old_root_residue=locked.parent.parent_path / stage_name,
            )
        finally:
            cleanup_errors: list[BaseException] = []
            primary_exception = sys.exc_info()[1]
            if locked is not None:
                _attempt_cleanup(cleanup_errors, _close_locked_parent_cleanup(locked))
            else:
                _attempt_cleanup(cleanup_errors, _close_install_parent_cleanup(parent))
            _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
    except LocalInferenceMaterializerError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except (
        AtomicExchangeUnavailable,
        LocalInferenceBundleError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
    ):
        raise LocalInferenceMaterializerError() from None


def _require_same_verified_bundle(
    observed: VerifiedLocalInferenceBundle,
    expected: VerifiedLocalInferenceBundle,
) -> None:
    if (
        observed.generation != expected.generation
        or not hmac.compare_digest(observed.manifest_sha256, expected.manifest_sha256)
        or not hmac.compare_digest(observed.trust_key_sha256, expected.trust_key_sha256)
        or tuple(observed.files) != tuple(expected.files)
        or dict(observed.materialization_claims) != dict(expected.materialization_claims)
    ):
        raise LocalInferenceMaterializerError()


def _create_stage_root(stage_root: Path) -> _OpenedStage:
    parent_parts = stage_root.parts[1:-1]
    stage_name = _require_component(stage_root.name)
    parent_directories: list[_DirectorySnapshot] = []
    opened_fds: list[int] = []
    stage_fd = -1
    try:
        current_fd = os.open("/", os.O_RDONLY | CLOEXEC | DIRECTORY)
        opened_fds.append(current_fd)
        root_snapshot = _snapshot_trusted_directory(current_fd)
        parent_directories.append(root_snapshot)
        for part in parent_parts:
            component = _require_component(part)
            parent_fd = current_fd
            next_fd = os.open(
                component,
                os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                dir_fd=parent_fd,
            )
            opened_fds.append(next_fd)
            snapshot = _snapshot_trusted_directory(
                next_fd,
                parent_fd=parent_fd,
                component=component,
            )
            parent_directories.append(snapshot)
            current_fd = next_fd
        _reject_existing_component(current_fd, stage_name)
        os.mkdir(stage_name, STAGED_DIRECTORY_MODE, dir_fd=current_fd)
        stage_fd = os.open(
            stage_name,
            os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
            dir_fd=current_fd,
        )
        os.fchmod(stage_fd, STAGED_DIRECTORY_MODE)
        stage_snapshot = _snapshot_loader_directory(
            stage_fd,
            parent_fd=current_fd,
            component=stage_name,
        )
        opened_fds.append(stage_fd)
        _revalidate_parent_directories(tuple(parent_directories))
        return _OpenedStage(
            root=stage_root,
            parent_directories=tuple(parent_directories),
            parent_fd=current_fd,
            root_fd=stage_fd,
            stage_name=stage_name,
            root_snapshot=stage_snapshot,
            owned_directories={},
            owned_files={},
        )
    except BaseException:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        if stage_fd >= 0:
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(stage_fd))
        for fd in reversed(opened_fds):
            if fd != stage_fd:
                _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        raise


def _write_stage_file(opened: _OpenedStage, file: VerifiedBundleFile, data: bytes) -> None:
    if len(data) != file.size or hashlib.sha256(data).hexdigest() != file.sha256:
        raise LocalInferenceMaterializerError()
    relative_path = _require_relative_path(file.relative_path)
    parent_fd = opened.root_fd
    opened_directories: list[_DirectorySnapshot] = []
    temp_name = f"{TEMP_FILE_PREFIX}{os.getpid()}-{secrets.token_hex(8)}"
    temp_fd = -1
    try:
        parts = relative_path.split("/")
        directory_relative = ""
        for component in parts[:-1]:
            directory_relative = (
                component if not directory_relative else f"{directory_relative}/{component}"
            )
            ensured_directory = _ensure_stage_directory(parent_fd, component)
            _record_owned_stage_directory(
                opened,
                directory_relative,
                ensured_directory.snapshot,
                created=ensured_directory.created,
            )
            opened_directories.append(ensured_directory.snapshot)
            parent_fd = ensured_directory.snapshot.fd
        leaf = _require_component(parts[-1])
        _reject_existing_component(parent_fd, leaf)
        temp_fd = os.open(
            temp_name,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | CLOEXEC | NOFOLLOW,
            STAGED_FILE_MODE,
            dir_fd=parent_fd,
        )
        _write_all(temp_fd, data)
        os.fchmod(temp_fd, STAGED_FILE_MODE)
        _fsync_fd(temp_fd)
        snapshot = _snapshot_loader_file(temp_fd)
        if snapshot.size != file.size:
            raise LocalInferenceMaterializerError()
        _hash_exact_fd(temp_fd, snapshot.size, file.sha256)
        _before_file_publish_for_test(parent_fd, leaf)
        _revalidate_stage_for_publish(opened)
        for directory in opened_directories:
            _revalidate_directory_component(directory, loader_consumed=True)
        _reject_existing_component(parent_fd, leaf)
        os.rename(temp_name, leaf, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        opened.owned_files[relative_path] = _snapshot_cleanup_file(temp_fd)
        _fsync_fd(parent_fd)
        _after_file_publish_for_test(opened.root, relative_path)
    finally:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        if temp_fd >= 0:
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(temp_fd))
        for directory in reversed(opened_directories):
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)


def _ensure_stage_directory(parent_fd: int, component: str) -> _EnsuredDirectory:
    name = _require_component(component)
    created = False
    try:
        os.mkdir(name, STAGED_DIRECTORY_MODE, dir_fd=parent_fd)
        created = True
    except FileExistsError:
        pass
    directory_fd = -1
    try:
        directory_fd = os.open(
            name,
            os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
            dir_fd=parent_fd,
        )
        if created:
            os.fchmod(directory_fd, STAGED_DIRECTORY_MODE)
        snapshot = _snapshot_loader_directory(
            directory_fd,
            parent_fd=parent_fd,
            component=name,
        )
        _revalidate_directory_component(snapshot, loader_consumed=True)
        return _EnsuredDirectory(snapshot=snapshot, created=created)
    except BaseException:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        if directory_fd >= 0:
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory_fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        raise


def _record_owned_stage_directory(
    opened: _OpenedStage,
    relative_path: str,
    snapshot: _DirectorySnapshot,
    *,
    created: bool,
) -> None:
    existing = opened.owned_directories.get(relative_path)
    if existing is None:
        if not created:
            raise LocalInferenceMaterializerError()
        opened.owned_directories[relative_path] = snapshot
        return
    if created or _directory_identity(snapshot) != _directory_identity(existing):
        raise LocalInferenceMaterializerError()


def _fsync_stage_tree(opened: _OpenedStage) -> None:
    _fsync_loader_tree(opened.root_fd)
    _fsync_fd(opened.parent_fd)


def _fsync_loader_tree(directory_fd: int) -> None:
    for name in os.listdir(directory_fd):
        component = _require_component(name)
        metadata = os.stat(component, dir_fd=directory_fd, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            child_fd = -1
            try:
                child_fd = os.open(
                    component,
                    os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                    dir_fd=directory_fd,
                )
                _snapshot_loader_directory(child_fd, parent_fd=directory_fd, component=component)
                _fsync_loader_tree(child_fd)
            finally:
                if child_fd >= 0:
                    _close_descriptor(child_fd)
        elif stat.S_ISREG(metadata.st_mode):
            _snapshot_loader_file_stat(metadata)
        else:
            raise LocalInferenceMaterializerError()
    _fsync_fd(directory_fd)


def _list_loader_relative_paths(directory_fd: int, *, prefix: str) -> set[str]:
    paths: set[str] = set()
    names = sorted(os.listdir(directory_fd))
    for name in names:
        component = _require_component(name)
        relative = component if not prefix else f"{prefix}/{component}"
        metadata = os.stat(component, dir_fd=directory_fd, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            child_fd = -1
            try:
                child_fd = os.open(
                    component,
                    os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                    dir_fd=directory_fd,
                )
                snapshot = _snapshot_loader_directory(
                    child_fd,
                    parent_fd=directory_fd,
                    component=component,
                )
                paths.update(_list_loader_relative_paths(snapshot.fd, prefix=relative))
                _revalidate_directory_component(snapshot, loader_consumed=True)
            finally:
                if child_fd >= 0:
                    _close_descriptor(child_fd)
        elif stat.S_ISREG(metadata.st_mode):
            _snapshot_loader_file_stat(metadata)
            paths.add(relative)
        else:
            raise LocalInferenceMaterializerError()
    return paths


def _open_install_parent(final_root: Path) -> _InstallParent:
    final_root = _absolute_lexical_path(final_root)
    parent_parts = final_root.parts[1:-1]
    final_name = _require_component(final_root.name)
    trusted_ancestors: list[_DirectorySnapshot] = []
    opened_fds: list[int] = []
    try:
        current_fd = os.open("/", os.O_RDONLY | CLOEXEC | DIRECTORY)
        opened_fds.append(current_fd)
        root_snapshot = _snapshot_trusted_directory(current_fd)
        trusted_ancestors.append(root_snapshot)
        for part in parent_parts:
            component = _require_component(part)
            parent_fd = current_fd
            next_fd = os.open(
                component,
                os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                dir_fd=parent_fd,
            )
            opened_fds.append(next_fd)
            snapshot = _snapshot_trusted_directory(
                next_fd,
                parent_fd=parent_fd,
                component=component,
            )
            trusted_ancestors.append(snapshot)
            current_fd = next_fd
        parent_snapshot = trusted_ancestors[-1]
        _revalidate_parent_directories(tuple(trusted_ancestors))
        return _InstallParent(
            final_root=final_root,
            parent_path=final_root.parent,
            parent_fd=current_fd,
            final_name=final_name,
            trusted_ancestors=tuple(trusted_ancestors),
            parent_snapshot=parent_snapshot,
        )
    except BaseException:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        for fd in reversed(opened_fds):
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        raise


def _acquire_parent_lock(parent: _InstallParent) -> _LockedInstallParent:
    _revalidate_install_parent(parent)
    lock_fd = -1
    created = False
    try:
        try:
            lock_fd = os.open(
                LOCK_NAME,
                os.O_RDWR | os.O_CREAT | os.O_EXCL | CLOEXEC | NOFOLLOW,
                LOCK_FILE_MODE,
                dir_fd=parent.parent_fd,
            )
            created = True
        except FileExistsError:
            lock_fd = os.open(
                LOCK_NAME,
                os.O_RDWR | CLOEXEC | NOFOLLOW,
                dir_fd=parent.parent_fd,
            )
        if created:
            os.fchmod(lock_fd, LOCK_FILE_MODE)
        _snapshot_lock_or_journal_file(lock_fd)
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _fsync_fd(parent.parent_fd)
        return _LockedInstallParent(parent=parent, lock_fd=lock_fd)
    except BaseException:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        if lock_fd >= 0:
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(lock_fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        raise


def _close_install_parent(parent: _InstallParent) -> None:
    cleanup_errors: list[BaseException] = []
    primary_exception = sys.exc_info()[1]
    for directory in reversed(parent.trusted_ancestors):
        _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
    _finish_cleanup(cleanup_errors, primary_exception=primary_exception)


def _close_locked_parent(locked: _LockedInstallParent) -> None:
    cleanup_errors: list[BaseException] = []
    primary_exception = sys.exc_info()[1]
    _attempt_cleanup(cleanup_errors, _unlock_descriptor_cleanup(locked.lock_fd))
    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(locked.lock_fd))
    _attempt_cleanup(cleanup_errors, _close_install_parent_cleanup(locked.parent))
    _finish_cleanup(cleanup_errors, primary_exception=primary_exception)


def _revalidate_install_parent(parent: _InstallParent) -> None:
    _revalidate_parent_directories(parent.trusted_ancestors)
    current = _snapshot_trusted_directory(
        parent.parent_fd,
        parent_fd=parent.parent_snapshot.parent_fd,
        component=parent.parent_snapshot.component,
    )
    if _directory_identity(current) != _directory_identity(parent.parent_snapshot):
        raise LocalInferenceMaterializerError()
    _revalidate_directory_component(parent.parent_snapshot, loader_consumed=False)


def _read_locked_installed_state_snapshot(parent: _InstallParent) -> _LockedInstalledStateSnapshot:
    try:
        verified, identity = _validate_named_loader_root_signed_state(
            parent.parent_fd,
            parent.final_name,
            expected_identity=None,
        )
    except FileNotFoundError:
        return _LockedInstalledStateSnapshot(
            exists=False,
            generation=None,
            manifest_sha256=None,
            trust_key_sha256=None,
            root_identity=None,
        )
    return _LockedInstalledStateSnapshot(
        exists=True,
        generation=verified.generation,
        manifest_sha256=verified.manifest_sha256,
        trust_key_sha256=verified.trust_key_sha256,
        root_identity=identity,
    )


def _select_operation_kind(
    *,
    early_snapshot: _LockedInstalledStateSnapshot,
    locked_snapshot: _LockedInstalledStateSnapshot,
    bundle: VerifiedLocalInferenceBundle,
    expect_current_generation: int | None,
) -> str:
    if early_snapshot.exists != locked_snapshot.exists:
        raise LocalInferenceMaterializerError()
    if not locked_snapshot.exists:
        if expect_current_generation is not None:
            raise LocalInferenceMaterializerError()
        return "first_install"
    if expect_current_generation is None:
        raise LocalInferenceMaterializerError()
    if locked_snapshot.generation != expect_current_generation:
        raise LocalInferenceMaterializerError()
    if locked_snapshot.generation is None or bundle.generation <= locked_snapshot.generation:
        raise LocalInferenceMaterializerError()
    return "update_exchange"


def _validate_root_matches_bundle(root: Path, bundle: VerifiedLocalInferenceBundle) -> None:
    validate_materialized_local_inference_root(root, expected=bundle)


def _validate_named_loader_root_signed_state(
    parent_fd: int,
    component: str,
    *,
    expected_identity: _DirectoryIdentity | None,
) -> tuple[VerifiedLocalInferenceBundle, _DirectoryIdentity]:
    directory_fd = -1
    try:
        directory_fd = os.open(
            _require_component(component),
            os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
            dir_fd=parent_fd,
        )
        snapshot = _snapshot_loader_directory(
            directory_fd,
            parent_fd=parent_fd,
            component=component,
        )
        identity = _identity_from_directory_snapshot(snapshot)
        if expected_identity is not None and identity != expected_identity:
            raise LocalInferenceMaterializerError()
        _revalidate_directory_component(snapshot, loader_consumed=True)
        verified = validate_signed_local_inference_root(
            _DescriptorFdRootReader(directory_fd, snapshot)
        )
        current = _snapshot_loader_directory(
            directory_fd,
            parent_fd=parent_fd,
            component=component,
        )
        if _directory_identity(current) != _directory_identity(snapshot):
            raise LocalInferenceMaterializerError()
        _revalidate_directory_component(snapshot, loader_consumed=True)
        return verified, identity
    finally:
        if directory_fd >= 0:
            _close_descriptor(directory_fd)


def _snapshot_named_loader_directory_identity(parent_fd: int, component: str) -> _DirectoryIdentity:
    directory_fd = -1
    try:
        directory_fd = os.open(
            _require_component(component),
            os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
            dir_fd=parent_fd,
        )
        snapshot = _snapshot_loader_directory(
            directory_fd,
            parent_fd=parent_fd,
            component=component,
        )
        return _identity_from_directory_snapshot(snapshot)
    finally:
        if directory_fd >= 0:
            _close_descriptor(directory_fd)


def _require_named_loader_directory_identity(
    parent_fd: int,
    component: str,
    expected: _DirectoryIdentity,
) -> None:
    observed = _snapshot_named_loader_directory_identity(parent_fd, component)
    if observed != expected:
        raise LocalInferenceMaterializerError()


def _identity_from_directory_snapshot(snapshot: _DirectorySnapshot) -> _DirectoryIdentity:
    return _DirectoryIdentity(
        device=snapshot.device,
        inode=snapshot.inode,
        mode=snapshot.mode,
        uid=snapshot.uid,
    )


def _identity_dict(identity: _DirectoryIdentity) -> dict[str, int]:
    return {
        "dev": identity.device,
        "ino": identity.inode,
        "mode": identity.mode,
        "uid": identity.uid,
    }


def _identity_from_mapping(value: object) -> _DirectoryIdentity:
    mapping = _require_journal_mapping(value)
    return _DirectoryIdentity(
        device=_require_journal_int(mapping.get("dev")),
        inode=_require_journal_int(mapping.get("ino")),
        mode=_require_journal_int(mapping.get("mode")),
        uid=_require_journal_int(mapping.get("uid")),
    )


def _journal_name_for_stage(stage_name: str) -> str:
    stage_name = _require_component(stage_name)
    if not stage_name.startswith(STAGE_DIRECTORY_PREFIX):
        raise LocalInferenceMaterializerError()
    suffix = stage_name[len(STAGE_DIRECTORY_PREFIX) :]
    return _require_component(f"{JOURNAL_PREFIX}{suffix}{JOURNAL_SUFFIX}")


def _prepared_journal(
    *,
    parent: _InstallParent,
    operation_kind: str,
    journal_name: str,
    stage_name: str,
    stage_identity: _DirectoryIdentity,
    stage_bundle: VerifiedLocalInferenceBundle,
    final_before: _LockedInstalledStateSnapshot,
) -> dict[str, object]:
    parent_identity = _identity_from_directory_snapshot(parent.parent_snapshot)
    final_before_dict = _snapshot_dict(final_before)
    if final_before.exists:
        if final_before.root_identity is None:
            raise LocalInferenceMaterializerError()
        final_before_dict.update(_identity_dict(final_before.root_identity))
    journal: dict[str, object] = {
        "schema_version": JOURNAL_SCHEMA_VERSION,
        "operation_kind": operation_kind,
        "state": "prepared",
        "journal_name": journal_name,
        "parent": _identity_dict(parent_identity),
        "final_name": parent.final_name,
        "stage_name": stage_name,
        "stage": {
            **_identity_dict(stage_identity),
            "generation": stage_bundle.generation,
            "manifest_sha256": stage_bundle.manifest_sha256,
            "trust_key_sha256": stage_bundle.trust_key_sha256,
        },
        "final_before": final_before_dict,
        "old_root_residue": False,
    }
    return journal


def _snapshot_dict(snapshot: _LockedInstalledStateSnapshot) -> dict[str, object]:
    return {
        "exists": snapshot.exists,
        "generation": snapshot.generation,
        "manifest_sha256": snapshot.manifest_sha256,
        "trust_key_sha256": snapshot.trust_key_sha256,
    }


def _committed_journal(
    journal: Mapping[str, object],
    *,
    old_root_residue: bool,
) -> dict[str, object]:
    committed = dict(journal)
    committed["state"] = "committed"
    committed["old_root_residue"] = old_root_residue
    return committed


def _materialization_result(
    *,
    root: Path,
    bundle: VerifiedLocalInferenceBundle,
    journal_path: Path,
    operation_kind: str,
    old_root_residue: Path | None,
) -> MaterializationResult:
    return MaterializationResult(
        schema_version=RESULT_SCHEMA_VERSION,
        root=root,
        generation=bundle.generation,
        manifest_sha256=bundle.manifest_sha256,
        trust_key_sha256=bundle.trust_key_sha256,
        materialized=True,
        network=bundle.materialization_claims["network"],
        runtime_loaded=bundle.materialization_claims["runtime_loaded"],
        model_quality_claim=bundle.materialization_claims["model_quality_claim"],
        bundle=bundle,
        journal_path=journal_path,
        operation_kind=operation_kind,
        old_root_residue=old_root_residue,
    )


def _write_new_journal(
    parent_fd: int,
    journal_name: str,
    journal: Mapping[str, object],
) -> None:
    journal_fd = -1
    try:
        journal_fd = os.open(
            _require_component(journal_name),
            os.O_RDWR | os.O_CREAT | os.O_EXCL | CLOEXEC | NOFOLLOW,
            LOCK_FILE_MODE,
            dir_fd=parent_fd,
        )
        os.fchmod(journal_fd, LOCK_FILE_MODE)
        _write_journal_fd(journal_fd, journal)
        _fsync_fd(parent_fd)
    finally:
        if journal_fd >= 0:
            _close_descriptor(journal_fd)


def _overwrite_journal(
    parent_fd: int,
    journal_name: str,
    journal: Mapping[str, object],
) -> None:
    journal_fd = -1
    try:
        journal_fd = os.open(
            _require_component(journal_name),
            os.O_RDWR | CLOEXEC | NOFOLLOW,
            dir_fd=parent_fd,
        )
        _snapshot_lock_or_journal_file(journal_fd)
        _append_journal_fd(journal_fd, journal)
    except _IncompleteJournalTailError:
        if journal_fd >= 0:
            _close_descriptor(journal_fd)
            journal_fd = -1
        _write_repair_journal(parent_fd, journal_name, journal)
    finally:
        if journal_fd >= 0:
            _close_descriptor(journal_fd)


def _write_journal_fd(journal_fd: int, journal: Mapping[str, object]) -> None:
    data = _journal_bytes(journal)
    _write_all(journal_fd, data)
    os.fchmod(journal_fd, LOCK_FILE_MODE)
    _fsync_fd(journal_fd)


def _append_journal_fd(journal_fd: int, journal: Mapping[str, object]) -> None:
    end_offset = os.lseek(journal_fd, 0, os.SEEK_END)
    if end_offset <= 0:
        raise LocalInferenceMaterializerError()
    if os.pread(journal_fd, 1, end_offset - 1) != b"\n":
        raise _IncompleteJournalTailError()
    _write_all(journal_fd, _journal_bytes(journal))
    os.fchmod(journal_fd, LOCK_FILE_MODE)
    _fsync_fd(journal_fd)


def _write_repair_journal(
    parent_fd: int,
    original_journal_name: str,
    committed_journal: Mapping[str, object],
) -> None:
    repair_name = _repair_journal_name(original_journal_name)
    prepared, committed = _repair_journal_records(repair_name, committed_journal)
    try:
        existing = _read_journal(parent_fd, repair_name)
    except FileNotFoundError:
        pass
    else:
        if existing == committed:
            return
        raise LocalInferenceMaterializerError()
    _reserve_journal_capacity(parent_fd)
    _write_new_journal_sequence(parent_fd, repair_name, (prepared, committed))


def _repair_journal_name(journal_name: str) -> str:
    journal_name = _require_component(journal_name)
    if not journal_name.startswith(JOURNAL_PREFIX) or not journal_name.endswith(JOURNAL_SUFFIX):
        raise LocalInferenceMaterializerError()
    suffix = journal_name[len(JOURNAL_PREFIX) : -len(JOURNAL_SUFFIX)]
    if suffix.startswith("repair-"):
        raise LocalInferenceMaterializerError()
    return _require_component(f"{JOURNAL_PREFIX}repair-{suffix}{JOURNAL_SUFFIX}")


def _repair_journal_records(
    repair_name: str,
    committed_journal: Mapping[str, object],
) -> tuple[dict[str, object], dict[str, object]]:
    committed = dict(committed_journal)
    committed["journal_name"] = repair_name
    committed["state"] = "committed"
    prepared = dict(committed)
    prepared["state"] = "prepared"
    prepared["old_root_residue"] = False
    _require_valid_journal_record_sequence((prepared, committed))
    return prepared, committed


def _write_new_journal_sequence(
    parent_fd: int,
    journal_name: str,
    records: tuple[Mapping[str, object], ...],
) -> None:
    journal_fd = -1
    try:
        journal_fd = os.open(
            _require_component(journal_name),
            os.O_RDWR | os.O_CREAT | os.O_EXCL | CLOEXEC | NOFOLLOW,
            LOCK_FILE_MODE,
            dir_fd=parent_fd,
        )
        os.fchmod(journal_fd, LOCK_FILE_MODE)
        for record in records:
            _write_all(journal_fd, _journal_bytes(record))
        _fsync_fd(journal_fd)
        _fsync_fd(parent_fd)
    finally:
        if journal_fd >= 0:
            _close_descriptor(journal_fd)


def _journal_bytes(journal: Mapping[str, object]) -> bytes:
    return json.dumps(journal, separators=(",", ":"), sort_keys=True).encode("utf-8") + b"\n"


def _snapshot_lock_or_journal_file(fd: int) -> _FileSnapshot:
    metadata = os.fstat(fd)
    mode = stat.S_IMODE(metadata.st_mode)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or mode != LOCK_FILE_MODE
        or metadata.st_nlink != 1
    ):
        raise LocalInferenceMaterializerError()
    return _FileSnapshot(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=mode,
        uid=metadata.st_uid,
        size=metadata.st_size,
        modified_ns=metadata.st_mtime_ns,
        changed_ns=metadata.st_ctime_ns,
        nlink=metadata.st_nlink,
    )


def _recover_materialization_journals(
    parent: _InstallParent,
    publisher: RootPublisher,
    *,
    fault_injection: Callable[[str], None] | None,
) -> None:
    _revalidate_install_parent(parent)
    _enforce_materialization_residue_bounds(parent.parent_fd)
    for name in _journal_names(parent.parent_fd):
        journal = _read_journal(parent.parent_fd, name)
        _recover_materialization_journal(
            parent,
            name,
            journal,
            publisher,
            fault_injection=fault_injection,
        )


def _reconcile_completed_request(
    parent: _InstallParent,
    bundle: VerifiedLocalInferenceBundle,
    *,
    expect_current_generation: int | None,
) -> MaterializationResult | None:
    snapshot = _read_locked_installed_state_snapshot(parent)
    if (
        not snapshot.exists
        or snapshot.generation != bundle.generation
        or snapshot.manifest_sha256 != bundle.manifest_sha256
        or snapshot.trust_key_sha256 != bundle.trust_key_sha256
    ):
        return None
    for name in _journal_names(parent.parent_fd):
        journal = _read_journal(parent.parent_fd, name)
        if _require_journal_string(journal.get("state")) != "committed":
            continue
        if not _journal_stage_matches_bundle(journal, bundle):
            continue
        operation_kind = _require_journal_string(journal.get("operation_kind"))
        final_before = _require_journal_mapping(journal.get("final_before"))
        journal_path = parent.parent_path / name
        if operation_kind == "first_install":
            if final_before.get("exists") is False and expect_current_generation is None:
                return _materialization_result(
                    root=parent.final_root,
                    bundle=bundle,
                    journal_path=journal_path,
                    operation_kind=operation_kind,
                    old_root_residue=None,
                )
            continue
        if (
            operation_kind == "update_exchange"
            and final_before.get("exists") is True
            and _require_journal_int(final_before.get("generation")) == expect_current_generation
        ):
            residue = None
            if journal.get("old_root_residue") is True:
                residue = parent.parent_path / _require_journal_component(journal.get("stage_name"))
            return _materialization_result(
                root=parent.final_root,
                bundle=bundle,
                journal_path=journal_path,
                operation_kind=operation_kind,
                old_root_residue=residue,
            )
    return None


def _journal_names(parent_fd: int) -> tuple[str, ...]:
    names: list[str] = []
    for name in sorted(os.listdir(parent_fd)):
        if (
            isinstance(name, str)
            and name.startswith(JOURNAL_PREFIX)
            and name.endswith(JOURNAL_SUFFIX)
        ):
            names.append(_require_component(name))
    if len(names) > MAX_MATERIALIZATION_JOURNALS:
        raise LocalInferenceMaterializerError()
    return tuple(names)


def _enforce_materialization_residue_bounds(parent_fd: int) -> None:
    if _stage_residue_count(parent_fd) > MAX_MATERIALIZATION_RESIDUES:
        raise LocalInferenceMaterializerError()


def _reserve_materialization_transaction_capacity(parent_fd: int) -> None:
    _reserve_journal_capacity(parent_fd)
    _reserve_stage_residue_capacity(parent_fd)


def _reserve_journal_capacity(parent_fd: int) -> None:
    if len(_journal_names(parent_fd)) >= MAX_MATERIALIZATION_JOURNALS:
        raise LocalInferenceMaterializerError()


def _reserve_stage_residue_capacity(parent_fd: int) -> None:
    if _stage_residue_count(parent_fd) >= MAX_MATERIALIZATION_RESIDUES:
        raise LocalInferenceMaterializerError()


def _stage_residue_count(parent_fd: int) -> int:
    stage_count = 0
    for name in sorted(os.listdir(parent_fd)):
        if not isinstance(name, str):
            continue
        if name.startswith(STAGE_DIRECTORY_PREFIX):
            stage_count += 1
    return stage_count


def _journal_stage_matches_bundle(
    journal: Mapping[str, object],
    bundle: VerifiedLocalInferenceBundle,
) -> bool:
    try:
        _identity, generation, manifest_sha256, trust_key_sha256 = _stage_identity_and_state(
            journal
        )
    except LocalInferenceMaterializerError:
        return False
    return (
        generation == bundle.generation
        and hmac.compare_digest(manifest_sha256, bundle.manifest_sha256)
        and hmac.compare_digest(trust_key_sha256, bundle.trust_key_sha256)
    )


def _read_journal(parent_fd: int, journal_name: str) -> dict[str, object]:
    journal_fd = -1
    try:
        journal_fd = os.open(
            _require_component(journal_name),
            os.O_RDONLY | CLOEXEC | NOFOLLOW,
            dir_fd=parent_fd,
        )
        snapshot = _snapshot_lock_or_journal_file(journal_fd)
        if snapshot.size < 2 or snapshot.size > MAX_MANIFEST_BYTES:
            raise LocalInferenceMaterializerError()
        data = _read_exact_fd(journal_fd, snapshot.size, max_bytes=MAX_MANIFEST_BYTES)
        return _last_complete_journal_record(data)
    finally:
        if journal_fd >= 0:
            _close_descriptor(journal_fd)


def _last_complete_journal_record(data: bytes) -> dict[str, object]:
    records: list[dict[str, object]] = []
    complete_lines = data.split(b"\n")[:-1]
    for line in complete_lines:
        if not line:
            raise LocalInferenceMaterializerError()
        records.append(_decode_canonical_journal_line(line))
    _require_valid_journal_record_sequence(tuple(records))
    return records[-1]


def _decode_canonical_journal_line(line: bytes) -> dict[str, object]:
    try:
        parsed = json.loads(
            line.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_json_object,
        )
    except LocalInferenceMaterializerError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LocalInferenceMaterializerError() from None
    mapping = dict(_require_journal_mapping(parsed))
    if json.dumps(mapping, separators=(",", ":"), sort_keys=True).encode("utf-8") != line:
        raise LocalInferenceMaterializerError()
    return mapping


def _reject_duplicate_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise LocalInferenceMaterializerError()
        result[key] = value
    return result


def _require_valid_journal_record_sequence(records: tuple[dict[str, object], ...]) -> None:
    if len(records) not in {1, 2}:
        raise LocalInferenceMaterializerError()
    for record in records:
        _require_journal_record_schema(record)
    if _require_journal_string(records[0].get("state")) != "prepared":
        raise LocalInferenceMaterializerError()
    if len(records) == 1:
        return
    if _require_journal_string(records[1].get("state")) != "committed":
        raise LocalInferenceMaterializerError()
    _require_committed_journal_preserves_prepared_transaction(records[0], records[1])


def _require_committed_journal_preserves_prepared_transaction(
    prepared: Mapping[str, object],
    committed: Mapping[str, object],
) -> None:
    mutable_keys = {"state", "old_root_residue"}
    prepared_immutable = {key: value for key, value in prepared.items() if key not in mutable_keys}
    committed_immutable = {
        key: value for key, value in committed.items() if key not in mutable_keys
    }
    if prepared_immutable != committed_immutable:
        raise LocalInferenceMaterializerError()
    if "old_root_residue" in prepared and prepared.get("old_root_residue") is not False:
        raise LocalInferenceMaterializerError()
    if "old_root_residue" in committed and type(committed.get("old_root_residue")) is not bool:
        raise LocalInferenceMaterializerError()


def _require_journal_record_schema(record: Mapping[str, object]) -> None:
    if set(record) != JOURNAL_TOP_LEVEL_KEYS:
        raise LocalInferenceMaterializerError()
    if _require_journal_string(record.get("schema_version")) != JOURNAL_SCHEMA_VERSION:
        raise LocalInferenceMaterializerError()
    operation_kind = _require_journal_string(record.get("operation_kind"))
    if operation_kind not in {"first_install", "update_exchange"}:
        raise LocalInferenceMaterializerError()
    state = _require_journal_string(record.get("state"))
    if state not in {"prepared", "committed"}:
        raise LocalInferenceMaterializerError()
    journal_name = _require_journal_component(record.get("journal_name"))
    if not journal_name.startswith(JOURNAL_PREFIX) or not journal_name.endswith(JOURNAL_SUFFIX):
        raise LocalInferenceMaterializerError()
    _require_journal_component(record.get("final_name"))
    stage_name = _require_journal_component(record.get("stage_name"))
    if not stage_name.startswith(STAGE_DIRECTORY_PREFIX):
        raise LocalInferenceMaterializerError()
    _require_journal_identity_mapping(record.get("parent"))
    _require_journal_stage_mapping(record.get("stage"))
    _require_journal_final_before_mapping(
        record.get("final_before"),
        operation_kind=operation_kind,
    )
    if record.get("old_root_residue") is not False and state == "prepared":
        raise LocalInferenceMaterializerError()
    if type(record.get("old_root_residue")) is not bool:
        raise LocalInferenceMaterializerError()


def _require_journal_identity_mapping(value: object) -> Mapping[str, object]:
    mapping = _require_journal_mapping(value)
    if set(mapping) != JOURNAL_IDENTITY_KEYS:
        raise LocalInferenceMaterializerError()
    _identity_from_mapping(mapping)
    return mapping


def _require_journal_stage_mapping(value: object) -> Mapping[str, object]:
    mapping = _require_journal_mapping(value)
    if set(mapping) != JOURNAL_STAGE_KEYS:
        raise LocalInferenceMaterializerError()
    _identity_from_mapping(mapping)
    if _require_journal_int(mapping.get("generation")) < 1:
        raise LocalInferenceMaterializerError()
    _require_journal_digest(mapping.get("manifest_sha256"))
    _require_journal_digest(mapping.get("trust_key_sha256"))
    return mapping


def _require_journal_final_before_mapping(
    value: object,
    *,
    operation_kind: str,
) -> Mapping[str, object]:
    mapping = _require_journal_mapping(value)
    exists = mapping.get("exists")
    if operation_kind == "first_install":
        if exists is not False or set(mapping) != JOURNAL_FINAL_BASE_KEYS:
            raise LocalInferenceMaterializerError()
        if (
            mapping.get("generation") is not None
            or mapping.get("manifest_sha256") is not None
            or mapping.get("trust_key_sha256") is not None
        ):
            raise LocalInferenceMaterializerError()
        return mapping
    if exists is not True or set(mapping) != JOURNAL_FINAL_WITH_IDENTITY_KEYS:
        raise LocalInferenceMaterializerError()
    _identity_from_mapping(mapping)
    if _require_journal_int(mapping.get("generation")) < 1:
        raise LocalInferenceMaterializerError()
    _require_journal_digest(mapping.get("manifest_sha256"))
    _require_journal_digest(mapping.get("trust_key_sha256"))
    return mapping


def _recover_materialization_journal(
    parent: _InstallParent,
    journal_name: str,
    journal: Mapping[str, object],
    publisher: RootPublisher,
    *,
    fault_injection: Callable[[str], None] | None,
) -> None:
    _validate_journal_header(parent, journal_name, journal)
    state = _require_journal_string(journal.get("state"))
    if state == "committed":
        return
    if state != "prepared":
        raise LocalInferenceMaterializerError()
    operation_kind = _require_journal_string(journal.get("operation_kind"))
    if operation_kind == "first_install":
        _recover_first_install_journal(
            parent,
            journal_name,
            journal,
            publisher,
            fault_injection=fault_injection,
        )
        return
    if operation_kind == "update_exchange":
        _recover_update_journal(
            parent,
            journal_name,
            journal,
            publisher,
            fault_injection=fault_injection,
        )
        return
    raise LocalInferenceMaterializerError()


def _validate_journal_header(
    parent: _InstallParent,
    journal_name: str,
    journal: Mapping[str, object],
) -> None:
    if _require_journal_string(journal.get("schema_version")) != JOURNAL_SCHEMA_VERSION:
        raise LocalInferenceMaterializerError()
    if _require_journal_string(journal.get("journal_name")) != journal_name:
        raise LocalInferenceMaterializerError()
    if _require_journal_string(journal.get("final_name")) != parent.final_name:
        raise LocalInferenceMaterializerError()
    parent_identity = _identity_from_mapping(journal.get("parent"))
    if parent_identity != _identity_from_directory_snapshot(parent.parent_snapshot):
        raise LocalInferenceMaterializerError()
    _revalidate_install_parent(parent)


def _recover_first_install_journal(
    parent: _InstallParent,
    journal_name: str,
    journal: Mapping[str, object],
    publisher: RootPublisher,
    *,
    fault_injection: Callable[[str], None] | None,
) -> None:
    stage_name = _require_journal_component(journal.get("stage_name"))
    stage = _stage_identity_and_state(journal)
    try:
        final_identity = _snapshot_named_loader_directory_identity(
            parent.parent_fd, parent.final_name
        )
    except FileNotFoundError:
        _require_named_loader_directory_identity(parent.parent_fd, stage_name, stage[0])
        publisher.publish_new_root(parent.parent_fd, stage_name, parent.final_name)
        _call_fault(fault_injection, "after_recovery_first_install_publish")
        _fsync_fd(parent.parent_fd)
        final_identity = _snapshot_named_loader_directory_identity(
            parent.parent_fd, parent.final_name
        )
    if final_identity != stage[0]:
        raise LocalInferenceMaterializerError()
    _validate_final_against_journal(parent, stage)
    _overwrite_journal(
        parent.parent_fd, journal_name, _committed_journal(journal, old_root_residue=False)
    )
    _fsync_fd(parent.parent_fd)


def _recover_update_journal(
    parent: _InstallParent,
    journal_name: str,
    journal: Mapping[str, object],
    publisher: RootPublisher,
    *,
    fault_injection: Callable[[str], None] | None,
) -> None:
    stage_name = _require_journal_component(journal.get("stage_name"))
    stage = _stage_identity_and_state(journal)
    final_before = _final_before_identity_and_state(journal)
    final_identity = _snapshot_named_loader_directory_identity(parent.parent_fd, parent.final_name)
    stage_identity = _snapshot_named_loader_directory_identity(parent.parent_fd, stage_name)
    if final_identity == final_before[0] and stage_identity == stage[0]:
        publisher.exchange_roots(parent.parent_fd, parent.final_name, stage_name)
        _call_fault(fault_injection, "after_recovery_update_exchange")
        _fsync_fd(parent.parent_fd)
        final_identity = _snapshot_named_loader_directory_identity(
            parent.parent_fd, parent.final_name
        )
        stage_identity = _snapshot_named_loader_directory_identity(parent.parent_fd, stage_name)
    if final_identity != stage[0] or stage_identity != final_before[0]:
        raise LocalInferenceMaterializerError()
    _validate_final_against_journal(parent, stage)
    _overwrite_journal(
        parent.parent_fd, journal_name, _committed_journal(journal, old_root_residue=True)
    )
    _fsync_fd(parent.parent_fd)


def _stage_identity_and_state(
    journal: Mapping[str, object],
) -> tuple[_DirectoryIdentity, int, str, str]:
    stage_mapping = _require_journal_mapping(journal.get("stage"))
    return (
        _identity_from_mapping(stage_mapping),
        _require_journal_int(stage_mapping.get("generation")),
        _require_journal_digest(stage_mapping.get("manifest_sha256")),
        _require_journal_digest(stage_mapping.get("trust_key_sha256")),
    )


def _final_before_identity_and_state(
    journal: Mapping[str, object],
) -> tuple[_DirectoryIdentity, int, str, str]:
    final_before = _require_journal_mapping(journal.get("final_before"))
    if final_before.get("exists") is not True:
        raise LocalInferenceMaterializerError()
    return (
        _identity_from_mapping(final_before),
        _require_journal_int(final_before.get("generation")),
        _require_journal_digest(final_before.get("manifest_sha256")),
        _require_journal_digest(final_before.get("trust_key_sha256")),
    )


def _validate_final_against_journal(
    parent: _InstallParent,
    expected: tuple[_DirectoryIdentity, int, str, str],
) -> None:
    verified, _identity = _validate_named_loader_root_signed_state(
        parent.parent_fd,
        parent.final_name,
        expected_identity=expected[0],
    )
    if (
        verified.generation != expected[1]
        or not hmac.compare_digest(verified.manifest_sha256, expected[2])
        or not hmac.compare_digest(verified.trust_key_sha256, expected[3])
    ):
        raise LocalInferenceMaterializerError()


def _require_journal_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, dict) or any(type(key) is not str for key in value):
        raise LocalInferenceMaterializerError()
    return value


def _require_journal_string(value: object) -> str:
    if type(value) is not str or not value:
        raise LocalInferenceMaterializerError()
    return value


def _require_journal_component(value: object) -> str:
    return _require_component(_require_journal_string(value))


def _require_journal_int(value: object) -> int:
    if type(value) is not int or value < 0:
        raise LocalInferenceMaterializerError()
    return value


def _require_journal_digest(value: object) -> str:
    digest = _require_journal_string(value)
    if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
        raise LocalInferenceMaterializerError()
    return digest


def _call_fault(fault_injection: Callable[[str], None] | None, point: str) -> None:
    if fault_injection is not None:
        fault_injection(point)


def _open_existing_loader_root(root: Path) -> _OpenedRoot:
    root = _absolute_lexical_path(root)
    parent_parts = root.parts[1:-1]
    root_name = _require_component(root.name)
    trusted_ancestors: list[_DirectorySnapshot] = []
    opened_fds: list[int] = []
    root_fd = -1
    try:
        current_fd = os.open("/", os.O_RDONLY | CLOEXEC | DIRECTORY)
        opened_fds.append(current_fd)
        root_ancestor = _snapshot_trusted_directory(current_fd)
        trusted_ancestors.append(root_ancestor)
        for part in parent_parts:
            component = _require_component(part)
            parent_fd = current_fd
            next_fd = os.open(
                component,
                os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                dir_fd=parent_fd,
            )
            opened_fds.append(next_fd)
            snapshot = _snapshot_trusted_directory(
                next_fd,
                parent_fd=parent_fd,
                component=component,
            )
            trusted_ancestors.append(snapshot)
            current_fd = next_fd
        root_fd = os.open(
            root_name,
            os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
            dir_fd=current_fd,
        )
        opened_fds.append(root_fd)
        snapshot = _snapshot_loader_directory(
            root_fd,
            parent_fd=current_fd,
            component=root_name,
        )
        _revalidate_parent_directories(tuple(trusted_ancestors))
        return _OpenedRoot(
            root=root,
            trusted_ancestors=tuple(trusted_ancestors),
            root_snapshot=snapshot,
        )
    except BaseException:
        cleanup_errors: list[BaseException] = []
        primary_exception = sys.exc_info()[1]
        for fd in reversed(opened_fds):
            _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(fd))
        _finish_cleanup(cleanup_errors, primary_exception=primary_exception)
        raise


def _close_opened_root(opened: _OpenedRoot) -> None:
    cleanup_errors: list[BaseException] = []
    primary_exception = sys.exc_info()[1]
    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(opened.root_snapshot.fd))
    for directory in reversed(opened.trusted_ancestors):
        _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
    _finish_cleanup(cleanup_errors, primary_exception=primary_exception)


def _close_opened_stage(opened: _OpenedStage) -> None:
    cleanup_errors: list[BaseException] = []
    primary_exception = sys.exc_info()[1]
    _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(opened.root_fd))
    for directory in reversed(opened.parent_directories):
        _attempt_cleanup(cleanup_errors, _close_descriptor_cleanup(directory.fd))
    _finish_cleanup(cleanup_errors, primary_exception=primary_exception)


def _snapshot_trusted_directory(
    fd: int,
    *,
    parent_fd: int | None = None,
    component: str | None = None,
) -> _DirectorySnapshot:
    metadata = os.fstat(fd)
    mode = stat.S_IMODE(metadata.st_mode)
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid not in {0, os.geteuid()}
        or mode & 0o022
        or metadata.st_nlink < 1
    ):
        raise LocalInferenceMaterializerError()
    return _DirectorySnapshot(
        fd=fd,
        parent_fd=parent_fd,
        component=component,
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=mode,
        uid=metadata.st_uid,
        nlink=metadata.st_nlink,
    )


def _snapshot_loader_directory(
    fd: int,
    *,
    parent_fd: int | None = None,
    component: str | None = None,
) -> _DirectorySnapshot:
    metadata = os.fstat(fd)
    mode = stat.S_IMODE(metadata.st_mode)
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or mode != STAGED_DIRECTORY_MODE
        or metadata.st_nlink < 1
    ):
        raise LocalInferenceMaterializerError()
    return _DirectorySnapshot(
        fd=fd,
        parent_fd=parent_fd,
        component=component,
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=mode,
        uid=metadata.st_uid,
        nlink=metadata.st_nlink,
    )


def _snapshot_loader_file(fd: int) -> _FileSnapshot:
    return _snapshot_loader_file_stat(os.fstat(fd))


def _snapshot_loader_file_stat(metadata: os.stat_result) -> _FileSnapshot:
    mode = stat.S_IMODE(metadata.st_mode)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or mode != STAGED_FILE_MODE
        or metadata.st_nlink != 1
        or metadata.st_size < 1
    ):
        raise LocalInferenceMaterializerError()
    return _FileSnapshot(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=mode,
        uid=metadata.st_uid,
        size=metadata.st_size,
        modified_ns=metadata.st_mtime_ns,
        changed_ns=metadata.st_ctime_ns,
        nlink=metadata.st_nlink,
    )


def _snapshot_cleanup_file(fd: int) -> _CleanupFileSnapshot:
    return _cleanup_file_snapshot_from_stat(os.fstat(fd))


def _cleanup_file_snapshot_from_stat(metadata: os.stat_result) -> _CleanupFileSnapshot:
    file_type = stat.S_IFMT(metadata.st_mode)
    mode = stat.S_IMODE(metadata.st_mode)
    if file_type != stat.S_IFREG or metadata.st_uid != os.geteuid() or metadata.st_nlink != 1:
        raise LocalInferenceMaterializerError()
    return _CleanupFileSnapshot(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        file_type=file_type,
        mode=mode,
        uid=metadata.st_uid,
        nlink=metadata.st_nlink,
    )


def _cleanup_file_identity(snapshot: _CleanupFileSnapshot) -> tuple[int, int, int, int, int, int]:
    return (
        snapshot.device,
        snapshot.inode,
        snapshot.file_type,
        snapshot.mode,
        snapshot.uid,
        snapshot.nlink,
    )


def _revalidate_stage_for_publish(opened: _OpenedStage) -> None:
    _revalidate_parent_directories(opened.parent_directories)
    current_root = _snapshot_loader_directory(
        opened.root_fd,
        parent_fd=opened.parent_fd,
        component=opened.stage_name,
    )
    if _directory_identity(current_root) != _directory_identity(opened.root_snapshot):
        raise LocalInferenceMaterializerError()
    _revalidate_directory_component(opened.root_snapshot, loader_consumed=True)


def _revalidate_opened_root(opened: _OpenedRoot) -> None:
    _revalidate_parent_directories(opened.trusted_ancestors)
    current_root = _snapshot_loader_directory(
        opened.root_snapshot.fd,
        parent_fd=opened.root_snapshot.parent_fd,
        component=opened.root_snapshot.component,
    )
    if _directory_identity(current_root) != _directory_identity(opened.root_snapshot):
        raise LocalInferenceMaterializerError()
    _revalidate_directory_component(opened.root_snapshot, loader_consumed=True)


def _revalidate_parent_directories(directories: tuple[_DirectorySnapshot, ...]) -> None:
    for directory in directories:
        current = _snapshot_trusted_directory(
            directory.fd,
            parent_fd=directory.parent_fd,
            component=directory.component,
        )
        if _directory_identity(current) != _directory_identity(directory):
            raise LocalInferenceMaterializerError()
        _revalidate_directory_component(directory, loader_consumed=False)


def _revalidate_directory_component(
    directory: _DirectorySnapshot,
    *,
    loader_consumed: bool,
) -> None:
    if directory.parent_fd is None or directory.component is None:
        return
    metadata = os.stat(
        directory.component,
        dir_fd=directory.parent_fd,
        follow_symlinks=False,
    )
    mode = stat.S_IMODE(metadata.st_mode)
    if not stat.S_ISDIR(metadata.st_mode):
        raise LocalInferenceMaterializerError()
    uid_ok = (
        metadata.st_uid == os.geteuid() if loader_consumed else metadata.st_uid in {0, os.geteuid()}
    )
    mode_ok = mode == STAGED_DIRECTORY_MODE if loader_consumed else not mode & 0o022
    if (
        not uid_ok
        or not mode_ok
        or (metadata.st_dev, metadata.st_ino, mode, metadata.st_uid)
        != (directory.device, directory.inode, directory.mode, directory.uid)
    ):
        raise LocalInferenceMaterializerError()


def _revalidate_file_component(parent_fd: int, component: str, snapshot: _FileSnapshot) -> None:
    metadata = os.stat(component, dir_fd=parent_fd, follow_symlinks=False)
    mode = stat.S_IMODE(metadata.st_mode)
    if not stat.S_ISREG(metadata.st_mode) or (
        metadata.st_dev,
        metadata.st_ino,
        mode,
        metadata.st_uid,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
        metadata.st_nlink,
    ) != (
        snapshot.device,
        snapshot.inode,
        snapshot.mode,
        snapshot.uid,
        snapshot.size,
        snapshot.modified_ns,
        snapshot.changed_ns,
        snapshot.nlink,
    ):
        raise LocalInferenceMaterializerError()


def _directory_identity(snapshot: _DirectorySnapshot) -> tuple[int, int, int, int]:
    return (snapshot.device, snapshot.inode, snapshot.mode, snapshot.uid)


def _reject_existing_path(path: Path) -> None:
    try:
        path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return
    raise LocalInferenceMaterializerError()


def _reject_existing_component(parent_fd: int, component: str) -> None:
    try:
        os.stat(component, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise LocalInferenceMaterializerError()


def _cleanup_stage_after_failure(opened_stage: _OpenedStage) -> None:
    _cleanup_opened_stage_root(opened_stage)


def _cleanup_opened_stage_root(opened: _OpenedStage) -> None:
    try:
        current_root = _snapshot_loader_directory(
            opened.root_fd,
            parent_fd=opened.parent_fd,
            component=opened.stage_name,
        )
        if _directory_identity(current_root) != _directory_identity(opened.root_snapshot):
            return
        _revalidate_directory_component(opened.root_snapshot, loader_consumed=True)
    except (OSError, LocalInferenceMaterializerError):
        return


def _absolute_lexical_path(path: Path) -> Path:
    if not isinstance(path, Path) or not path.is_absolute():
        raise LocalInferenceMaterializerError()
    if any(part in {"", ".", ".."} for part in path.parts):
        raise LocalInferenceMaterializerError()
    return path


def _require_relative_path(value: object) -> str:
    if type(value) is not str or not value or "\x00" in value or "\\" in value:
        raise LocalInferenceMaterializerError()
    if value.startswith("/"):
        raise LocalInferenceMaterializerError()
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise LocalInferenceMaterializerError()
    for part in parts:
        _require_component(part)
    return value


def _require_component(value: object) -> str:
    if type(value) is not str or value in {"", ".", ".."} or "/" in value or "\x00" in value:
        raise LocalInferenceMaterializerError()
    return value


def _max_bytes_for_relative_path(relative_path: str) -> int:
    if relative_path == ACTIVE_CONFIG_RELATIVE_PATH:
        return MAX_ACTIVE_CONFIG_BYTES
    if relative_path == TRUST_KEY_RELATIVE_PATH:
        return MAX_PUBLIC_KEY_BYTES
    if relative_path == MANIFEST_RELATIVE_PATH:
        return MAX_MANIFEST_BYTES
    return MAX_MODEL_FILE_BYTES


def _write_all(fd: int, data: bytes) -> None:
    offset = 0
    while offset < len(data):
        written = os.write(fd, data[offset : offset + 65_536])
        if written <= 0:
            raise LocalInferenceMaterializerError()
        offset += written


def _read_exact_fd(fd: int, size: int, *, max_bytes: int) -> bytes:
    if size < 0 or size > max_bytes:
        raise LocalInferenceMaterializerError()
    chunks: list[bytes] = []
    total = 0
    while total < size:
        chunk = os.read(fd, min(65_536, size - total))
        if not chunk:
            raise LocalInferenceMaterializerError()
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def _hash_exact_fd(fd: int, size: int, expected_sha256: str) -> None:
    digest = hashlib.sha256()
    offset = 0
    while offset < size:
        chunk = os.pread(fd, min(65_536, size - offset), offset)
        if not chunk:
            raise LocalInferenceMaterializerError()
        digest.update(chunk)
        offset += len(chunk)
    if not hmac.compare_digest(digest.hexdigest(), expected_sha256):
        raise LocalInferenceMaterializerError()


def _fsync_fd(fd: int) -> None:
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno in {errno.EINVAL, errno.ENOTSUP, errno.EBADF}:
            raise
        raise


def _attempt_cleanup(errors: list[BaseException], action: Callable[[], None]) -> None:
    try:
        action()
    except BaseException as exc:
        errors.append(exc)


def _close_descriptor_cleanup(fd: int) -> Callable[[], None]:
    def cleanup() -> None:
        _close_descriptor(fd)

    return cleanup


def _close_opened_root_cleanup(opened: _OpenedRoot) -> Callable[[], None]:
    def cleanup() -> None:
        _close_opened_root(opened)

    return cleanup


def _close_opened_stage_cleanup(opened: _OpenedStage) -> Callable[[], None]:
    def cleanup() -> None:
        _close_opened_stage(opened)

    return cleanup


def _close_install_parent_cleanup(parent: _InstallParent) -> Callable[[], None]:
    def cleanup() -> None:
        _close_install_parent(parent)

    return cleanup


def _close_locked_parent_cleanup(locked: _LockedInstallParent) -> Callable[[], None]:
    def cleanup() -> None:
        _close_locked_parent(locked)

    return cleanup


def _unlock_descriptor_cleanup(fd: int) -> Callable[[], None]:
    def cleanup() -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)

    return cleanup


def _finish_cleanup(
    errors: list[BaseException],
    *,
    primary_exception: BaseException | None,
) -> None:
    if isinstance(primary_exception, CONTROL_FLOW_ERRORS):
        return
    for error in errors:
        if isinstance(error, CONTROL_FLOW_ERRORS):
            raise error
    if errors and primary_exception is None:
        raise LocalInferenceMaterializerError() from None


def _close_descriptor(fd: int) -> None:
    primary_exception_active = sys.exc_info()[0] is not None
    try:
        os.close(fd)
    except OSError:
        if primary_exception_active:
            return
        raise LocalInferenceMaterializerError() from None


def _after_file_publish_for_test(_root: Path, _relative_path: str) -> None:
    return


def _before_file_publish_for_test(_parent_fd: int, _name: str) -> None:
    return
