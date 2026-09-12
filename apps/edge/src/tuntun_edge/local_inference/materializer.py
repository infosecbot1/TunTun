"""Descriptor-oriented staging for verified Edge local-inference bundles."""

from __future__ import annotations

import asyncio
import errno
import hashlib
import hmac
import os
import secrets
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tuntun_edge.local_inference import bundle as bundle_module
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
STAGED_DIRECTORY_MODE: Final = 0o700
STAGED_FILE_MODE: Final = 0o400


class LocalInferenceMaterializerError(RuntimeError):
    """Content-free materializer rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-materializer-rejected")


@dataclass(frozen=True, slots=True)
class MaterializationPaths:
    root: Path
    active_config: Path
    trust_key: Path
    manifest: Path
    files: tuple[Path, ...]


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
