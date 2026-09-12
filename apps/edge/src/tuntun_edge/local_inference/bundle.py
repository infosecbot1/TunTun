"""Offline verification for pre-signed Edge local-inference bundles."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import math
import os
import re
import stat
import struct
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, Literal, Protocol, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import (
    HELLO_WAKE_MODEL_ID,
    STOP_KEYWORD_MODEL_ID,
    WAKE_FRAME_BYTES,
)

CALIBRATION_REPORT_PATH: Final = "calibration-report.json"
LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN: Final = "tuntun.local-inference-active.v1"
LOCAL_INFERENCE_MANIFEST_DOMAIN: Final = "tuntun.local-inference-manifest.v1"
ACTIVE_CONFIG_RELATIVE_PATH: Final = "state/active-local-inference.json"
TRUST_KEY_RELATIVE_PATH: Final = "trust/local-inference-ed25519.pub"
MANIFEST_RELATIVE_PATH: Final = "manifests/local-inference-manifest.json"
LOCAL_VAD_MODEL_ID: Final = "vad-local-v1"
MAX_ACTIVE_CONFIG_BYTES: Final = 8_192
MAX_MANIFEST_BYTES: Final = 65_536
MAX_PUBLIC_KEY_BYTES: Final = 32
MAX_MODEL_FILE_BYTES: Final = 32 * 1024 * 1024
MAX_TOTAL_MODEL_BYTES: Final = 256 * 1024 * 1024
MAX_BUNDLE_BYTES: Final = 258 * 1024 * 1024
MAX_ZIP_ENTRIES: Final = 256
MAX_ZIP_CENTRAL_DIRECTORY_BYTES: Final = 1_048_576
MAX_ZIP_MEMBER_NAME_BYTES: Final = 256
JCS_MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991
GOVERNED_ONNX_RUNTIME_NAME: Final = "tuntun.governed-onnx-local-runtime.v1"
GOVERNED_ONNX_RUNTIME_VERSION: Final = "onnxruntime==1.23.2"
GOVERNED_NUMPY_RUNTIME_VERSION: Final = "numpy==2.4.0"
GOVERNED_ONNX_RUNTIME_MODULE: Final = "tuntun_edge.audio.model_adapters"
GOVERNED_ONNX_RUNTIME_FACTORY: Final = "_load_governed_onnx_local_runtime"
OPENWAKEWORD_ONNX_PIPELINE_SCHEMA: Final = "tuntun.openwakeword-onnx-pipeline.v1"
SILERO_VAD_ONNX_STATEFUL_SCHEMA: Final = "tuntun.silero-vad-onnx-stateful.v1"
MAX_CALIBRATION_REPORT_BYTES: Final = 8_192
GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256: Final = hashlib.sha256(
    b"tuntun.governed-onnx-local-runtime.v1\0"
    b"tuntun_edge.audio.model_adapters\0"
    b"_load_governed_onnx_local_runtime\0"
    b"onnxruntime==1.23.2\0"
    b"numpy==2.4.0\0"
    b"schema=tuntun.openwakeword-onnx-pipeline.v1:raw-context=480:"
    b"melspec=1760-to-8x32:mel-window=76x32:embedding-input=1x76x32x1\0"
    b"schema=tuntun.silero-vad-onnx-stateful.v1:resettable",
).hexdigest()
MODEL_ID_RE: Final = re.compile(r"^[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?$")
REVISION_RE: Final = re.compile(r"^[0-9a-f]{40,64}$")
DIGEST_RE: Final = re.compile(r"^[0-9a-f]{64}$")
FILE_PATH_RE: Final = re.compile(r"^[A-Za-z0-9_.-]+\.(?:onnx|json|txt|tflite|safetensors)$")
ONNX_IO_NAME_RE: Final = re.compile(r"^[A-Za-z_][A-Za-z0-9_./:-]{0,127}$")
NOFOLLOW: Final = getattr(os, "O_NOFOLLOW", 0)
CLOEXEC: Final = getattr(os, "O_CLOEXEC", 0)
DIRECTORY: Final = getattr(os, "O_DIRECTORY", 0)
CONTROL_FLOW_ERRORS: Final = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
MATERIALIZATION_CLAIMS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "network": "not_used",
        "runtime_loaded": "not_run",
        "model_quality_claim": "not_made",
    }
)
ALLOWED_ZIP_COMPRESSION: Final = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
ZIP_REJECTED_ENCRYPTION_FLAGS: Final = 0x1 | 0x40 | 0x2000
ZIP64_LIMIT_SENTINEL: Final = 0xFFFFFFFF
ZIP_EOCD_MAX_SEARCH_BYTES: Final = 65_535 + 22
MAX_ZIP_LOCAL_EXTRA_BYTES: Final = 4_096

ScoreMethodName = Literal["infer_score", "infer_voice_score"]
Purpose = Literal["wake", "stop", "vad"]


class LocalInferenceBundleError(RuntimeError):
    """Content-free verifier rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-materializer-rejected")


class LocalInferenceRootReader(Protocol):
    """Read files from an already-unpacked candidate local-inference root."""

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes: ...

    def list_relative_paths(self) -> frozenset[str]: ...


@dataclass(frozen=True, slots=True)
class VerifiedBundleFile:
    relative_path: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class _PathComponentBinding:
    component: str | None
    device: int
    inode: int
    mode: int
    uid: int


@dataclass(frozen=True, slots=True)
class _BoundFileIdentity:
    device: int
    inode: int
    mode: int
    uid: int
    size: int
    modified_ns: int
    changed_ns: int


@dataclass(frozen=True, slots=True)
class _VerifiedZipMemberBinding:
    relative_path: str
    size: int
    sha256: str
    compressed_size: int
    crc32: int
    header_offset: int
    compression: int
    flag_bits: int
    external_attr: int


@dataclass(frozen=True, slots=True)
class _VerifiedBundleSourceBinding:
    source_path: Path
    parents: tuple[_PathComponentBinding, ...]
    leaf: _BoundFileIdentity
    members: tuple[_VerifiedZipMemberBinding, ...]


@dataclass(frozen=True, slots=True, init=False)
class VerifiedLocalInferenceBundle:
    generation: int
    manifest_sha256: str
    trust_key_sha256: str
    files: tuple[VerifiedBundleFile, ...]
    materialization_claims: Mapping[str, str]
    _source: _VerifiedBundleSourceBinding | None = field(
        default=None,
        compare=False,
        repr=False,
        init=False,
    )

    def __init__(
        self,
        *,
        generation: int,
        manifest_sha256: str,
        trust_key_sha256: str,
        files: tuple[VerifiedBundleFile, ...],
        materialization_claims: Mapping[str, str],
    ) -> None:
        object.__setattr__(self, "generation", generation)
        object.__setattr__(self, "manifest_sha256", manifest_sha256)
        object.__setattr__(self, "trust_key_sha256", trust_key_sha256)
        object.__setattr__(self, "files", files)
        object.__setattr__(
            self,
            "materialization_claims",
            MappingProxyType(dict(materialization_claims)),
        )
        object.__setattr__(self, "_source", None)

    @classmethod
    def _with_source(
        cls,
        verified: VerifiedLocalInferenceBundle,
        source: _VerifiedBundleSourceBinding,
    ) -> VerifiedLocalInferenceBundle:
        bound = cls(
            generation=verified.generation,
            manifest_sha256=verified.manifest_sha256,
            trust_key_sha256=verified.trust_key_sha256,
            files=verified.files,
            materialization_claims=verified.materialization_claims,
        )
        object.__setattr__(bound, "_source", source)
        return bound

    def _require_source_binding(self) -> _VerifiedBundleSourceBinding:
        if self._source is None:
            raise LocalInferenceBundleError()
        return self._source


@dataclass(frozen=True, slots=True)
class _SignedEnvelope:
    raw_sha256: str
    body: dict[str, object]
    signature: bytes


@dataclass(frozen=True, slots=True)
class _ActiveConfig:
    generation: int
    manifest_path: str
    manifest_sha256: str
    trust_key_path: str
    trust_key_sha256: str


@dataclass(frozen=True, slots=True)
class _RuntimeSpec:
    name: str
    version: str
    import_module: str
    factory: str
    inventory_sha256: str


@dataclass(frozen=True, slots=True)
class _ModelFile:
    path: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class _ModelBinding:
    model_id: str
    revision: str
    purpose: Purpose
    method_name: ScoreMethodName
    frame_bytes: int
    frame_label: str
    calibration_report_sha256: str
    loaded_sha256: str
    files: tuple[_ModelFile, ...]


@dataclass(frozen=True, slots=True)
class _Manifest:
    generation: int
    runtime: _RuntimeSpec
    models: tuple[_ModelBinding, ...]
    raw_sha256: str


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


@dataclass(frozen=True, slots=True)
class _DescriptorBundleOpen:
    directories: tuple[_DirectorySnapshot, ...]
    leaf_fd: int
    leaf_parent_fd: int
    leaf_name: str
    leaf_before: _FileSnapshot


@dataclass(frozen=True, slots=True)
class _ZipDirectoryBounds:
    total_entries: int
    central_directory_size: int
    central_directory_offset: int


@dataclass(frozen=True, slots=True)
class _ZipMemberRecord:
    relative_path: str
    size: int
    compressed_size: int
    crc32: int
    header_offset: int
    compression: int
    flag_bits: int
    external_attr: int


class _BoundedPreadFile:
    def __init__(self, fd: int, size: int) -> None:
        self._fd = fd
        self._size = size
        self._position = 0
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def readable(self) -> bool:
        return not self._closed

    def seekable(self) -> bool:
        return not self._closed

    def tell(self) -> int:
        self._require_open()
        return self._position

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        self._require_open()
        if whence == os.SEEK_SET:
            new_position = offset
        elif whence == os.SEEK_CUR:
            new_position = self._position + offset
        elif whence == os.SEEK_END:
            new_position = self._size + offset
        else:
            raise ValueError("unsupported seek mode")
        if not 0 <= new_position <= self._size:
            raise ValueError("invalid seek")
        self._position = new_position
        return self._position

    def read(self, size: int = -1) -> bytes:
        self._require_open()
        if size is None or size < 0:
            count = self._size - self._position
        else:
            count = min(size, self._size - self._position)
        if count <= 0:
            return b""
        data = os.pread(self._fd, count, self._position)
        self._position += len(data)
        return data

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        _close_descriptor(self._fd)

    def _require_open(self) -> None:
        if self._closed:
            raise ValueError("closed descriptor reader")


class _ZipRootReader:
    def __init__(
        self,
        *,
        archive: zipfile.ZipFile,
        descriptor_file: _BoundedPreadFile,
        members: dict[str, _ZipMemberRecord],
        infos: dict[str, zipfile.ZipInfo],
        opened: _DescriptorBundleOpen | None = None,
        source: _VerifiedBundleSourceBinding | None = None,
    ) -> None:
        self._archive = archive
        self._descriptor_file = descriptor_file
        self._members = members
        self._infos = infos
        self._opened = opened
        self._source = source
        self._closed = False

    def __enter__(self) -> _ZipRootReader:
        self._require_open()
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._archive.close()
        finally:
            try:
                self._descriptor_file.close()
            finally:
                if self._opened is not None:
                    _close_opened_bundle(self._opened)

    def list_relative_paths(self) -> frozenset[str]:
        self._require_open()
        return frozenset(self._members)

    def member_records(self) -> dict[str, _ZipMemberRecord]:
        self._require_open()
        return dict(self._members)

    def revalidate_source_binding(self) -> None:
        self._require_open()
        if self._opened is None or self._source is None:
            raise LocalInferenceBundleError()
        _require_opened_bundle_matches_source(self._opened, self._source)
        _require_zip_reader_matches_source(self, self._source)
        _revalidate_opened_bundle(self._opened)

    def source_member_bindings(
        self,
        verified_files: tuple[VerifiedBundleFile, ...],
    ) -> tuple[_VerifiedZipMemberBinding, ...]:
        self._require_open()
        digest_by_path = {file.relative_path: file.sha256 for file in verified_files}
        if set(digest_by_path) != set(self._members):
            raise LocalInferenceBundleError()
        return tuple(
            _VerifiedZipMemberBinding(
                relative_path=record.relative_path,
                size=record.size,
                sha256=digest_by_path[record.relative_path],
                compressed_size=record.compressed_size,
                crc32=record.crc32,
                header_offset=record.header_offset,
                compression=record.compression,
                flag_bits=record.flag_bits,
                external_attr=record.external_attr,
            )
            for record in self._members.values()
        )

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes:
        self._require_open()
        path = _require_relative_path(relative_path)
        try:
            record = self._members[path]
            info = self._infos[path]
        except KeyError:
            raise LocalInferenceBundleError() from None
        if not 1 <= record.size <= max_bytes:
            raise LocalInferenceBundleError()
        if exact_size is not None and record.size != exact_size:
            raise LocalInferenceBundleError()
        try:
            _require_zip_info_matches_record(info, record)
            return _read_zip_member(self._archive, info)
        except LocalInferenceBundleError:
            raise
        except (
            KeyError,
            OSError,
            RuntimeError,
            ValueError,
            zipfile.BadZipFile,
            NotImplementedError,
        ):
            raise LocalInferenceBundleError() from None

    def _require_open(self) -> None:
        if self._closed:
            raise LocalInferenceBundleError()


def validate_signed_local_inference_root(
    reader: LocalInferenceRootReader,
) -> VerifiedLocalInferenceBundle:
    try:
        return _validate_signed_local_inference_root(reader)
    except LocalInferenceBundleError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBundleError() from None


def verify_local_inference_bundle(
    bundle_path: Path,
    *,
    expected_trust_key_sha256: str,
) -> VerifiedLocalInferenceBundle:
    try:
        _require_digest_text(expected_trust_key_sha256)
        source_path = _absolute_lexical_path(bundle_path)
        opened = _open_bundle_via_descriptors(bundle_path)
        try:
            with _open_descriptor_zip_reader(opened) as reader:
                verified = _validate_signed_local_inference_root(reader)
                if not hmac.compare_digest(verified.trust_key_sha256, expected_trust_key_sha256):
                    raise LocalInferenceBundleError()
                expected_members = frozenset(file.relative_path for file in verified.files)
                if reader.list_relative_paths() != expected_members:
                    raise LocalInferenceBundleError()
                _revalidate_opened_bundle(opened)
                source = _source_binding_from_opened(
                    source_path=source_path,
                    opened=opened,
                    reader=reader,
                    verified=verified,
                )
                return _verified_bundle_with_source(verified, source)
        finally:
            _close_opened_bundle(opened)
    except LocalInferenceBundleError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBundleError() from None


def _validate_signed_local_inference_root(
    reader: LocalInferenceRootReader,
) -> VerifiedLocalInferenceBundle:
    active_bytes = reader.read_required_file(
        ACTIVE_CONFIG_RELATIVE_PATH,
        max_bytes=MAX_ACTIVE_CONFIG_BYTES,
    )
    active_envelope = _parse_signed_envelope(
        active_bytes,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    )
    active = _active_config_from_body(active_envelope.body)

    trust_key = reader.read_required_file(
        active.trust_key_path,
        max_bytes=MAX_PUBLIC_KEY_BYTES,
        exact_size=MAX_PUBLIC_KEY_BYTES,
    )
    trust_key_sha256 = hashlib.sha256(trust_key).hexdigest()
    if not hmac.compare_digest(trust_key_sha256, active.trust_key_sha256):
        raise LocalInferenceBundleError()
    _verify_signed_envelope(
        active_envelope,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        public_key_bytes=trust_key,
    )

    manifest_bytes = reader.read_required_file(
        active.manifest_path,
        max_bytes=MAX_MANIFEST_BYTES,
    )
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
    if not hmac.compare_digest(manifest_sha256, active.manifest_sha256):
        raise LocalInferenceBundleError()
    manifest_envelope = _parse_signed_envelope(
        manifest_bytes,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
    )
    _verify_signed_envelope(
        manifest_envelope,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        public_key_bytes=trust_key,
    )
    manifest = _manifest_from_body(manifest_envelope.body, raw_sha256=manifest_sha256)
    if manifest.generation != active.generation:
        raise LocalInferenceBundleError()

    verified_files: list[VerifiedBundleFile] = [
        VerifiedBundleFile(
            ACTIVE_CONFIG_RELATIVE_PATH,
            len(active_bytes),
            hashlib.sha256(active_bytes).hexdigest(),
        ),
        VerifiedBundleFile(TRUST_KEY_RELATIVE_PATH, len(trust_key), trust_key_sha256),
        VerifiedBundleFile(MANIFEST_RELATIVE_PATH, len(manifest_bytes), manifest_sha256),
    ]
    total_model_bytes = 0
    for binding in manifest.models:
        loaded_paths: set[str] = set()
        loaded_sha256 = hashlib.sha256()
        seen_paths: set[str] = set()
        calibration_sha256: str | None = None
        calibration_bytes: bytes | None = None
        for item in binding.files:
            if item.path in seen_paths or item.size > MAX_MODEL_FILE_BYTES:
                raise LocalInferenceBundleError()
            seen_paths.add(item.path)
            relative_path = f"models/{binding.model_id}/{binding.revision}/{item.path}"
            data = reader.read_required_file(
                relative_path,
                max_bytes=MAX_MODEL_FILE_BYTES,
                exact_size=item.size,
            )
            digest = hashlib.sha256(data).hexdigest()
            if not hmac.compare_digest(digest, item.sha256):
                raise LocalInferenceBundleError()
            if item.path == CALIBRATION_REPORT_PATH:
                calibration_sha256 = digest
                calibration_bytes = data
            total_model_bytes += len(data)
            if total_model_bytes > MAX_TOTAL_MODEL_BYTES:
                raise LocalInferenceBundleError()
            loaded_paths.add(item.path)
            loaded_sha256.update(data)
            verified_files.append(VerifiedBundleFile(relative_path, len(data), digest))
        if calibration_sha256 != binding.calibration_report_sha256:
            raise LocalInferenceBundleError()
        if calibration_bytes is None:
            raise LocalInferenceBundleError()
        if not hmac.compare_digest(loaded_sha256.hexdigest(), binding.loaded_sha256):
            raise LocalInferenceBundleError()
        _validate_calibration_profile(
            model_id=binding.model_id,
            file_paths=frozenset(loaded_paths),
            calibration_bytes=calibration_bytes,
            method_name=binding.method_name,
        )

    expected_inventory = frozenset(file.relative_path for file in verified_files)
    if reader.list_relative_paths() != expected_inventory:
        raise LocalInferenceBundleError()

    return VerifiedLocalInferenceBundle(
        generation=active.generation,
        manifest_sha256=manifest.raw_sha256,
        trust_key_sha256=trust_key_sha256,
        files=tuple(verified_files),
        materialization_claims=MATERIALIZATION_CLAIMS,
    )


def _verified_bundle_with_source(
    verified: VerifiedLocalInferenceBundle,
    source: _VerifiedBundleSourceBinding,
) -> VerifiedLocalInferenceBundle:
    return VerifiedLocalInferenceBundle._with_source(verified, source)


def _source_binding_from_opened(
    *,
    source_path: Path,
    opened: _DescriptorBundleOpen,
    reader: _ZipRootReader,
    verified: VerifiedLocalInferenceBundle,
) -> _VerifiedBundleSourceBinding:
    return _VerifiedBundleSourceBinding(
        source_path=source_path,
        parents=tuple(_path_component_binding(directory) for directory in opened.directories),
        leaf=_bound_file_identity(opened.leaf_before),
        members=reader.source_member_bindings(verified.files),
    )


def _path_component_binding(directory: _DirectorySnapshot) -> _PathComponentBinding:
    return _PathComponentBinding(
        component=directory.component,
        device=directory.device,
        inode=directory.inode,
        mode=directory.mode,
        uid=directory.uid,
    )


def _bound_file_identity(snapshot: _FileSnapshot) -> _BoundFileIdentity:
    return _BoundFileIdentity(
        device=snapshot.device,
        inode=snapshot.inode,
        mode=snapshot.mode,
        uid=snapshot.uid,
        size=snapshot.size,
        modified_ns=snapshot.modified_ns,
        changed_ns=snapshot.changed_ns,
    )


def _open_verified_bundle_source_reader(verified: VerifiedLocalInferenceBundle) -> _ZipRootReader:
    """Reopen the exact verified bundle transport binding for Task 2.

    The returned reader owns a duplicated source fd and must be closed by the caller. This
    helper only rebinds the source path to the previously verified parent/leaf/member
    identities; it is not staging authority. The Task 2 stage writer must call the shared
    signed-root validator on the returned reader and exact-compare the recomputed
    generation, signatures, inventory, sizes, and SHA-256 values before writing anything.
    """

    try:
        source = verified._require_source_binding()
        opened = _open_bundle_via_descriptors(source.source_path)
        reader: _ZipRootReader | None = None
        opened_transferred = False
        try:
            _require_opened_bundle_matches_source(opened, source)
            reader = _open_descriptor_zip_reader(opened, source=source)
            opened_transferred = True
            reader.revalidate_source_binding()
            return reader
        except BaseException:
            if reader is not None:
                reader.close()
            raise
        finally:
            if not opened_transferred:
                _close_opened_bundle(opened)
    except LocalInferenceBundleError:
        raise
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBundleError() from None


def _require_opened_bundle_matches_source(
    opened: _DescriptorBundleOpen,
    source: _VerifiedBundleSourceBinding,
) -> None:
    if _bound_file_identity(opened.leaf_before) != source.leaf:
        raise LocalInferenceBundleError()
    parent_bindings = tuple(_path_component_binding(directory) for directory in opened.directories)
    if parent_bindings != source.parents:
        raise LocalInferenceBundleError()


def _require_zip_reader_matches_source(
    reader: _ZipRootReader,
    source: _VerifiedBundleSourceBinding,
) -> None:
    records_by_path = reader.member_records()
    source_by_path = {member.relative_path: member for member in source.members}
    if set(records_by_path) != set(source_by_path):
        raise LocalInferenceBundleError()
    for relative_path, record in records_by_path.items():
        member = source_by_path[relative_path]
        if (
            record.relative_path,
            record.size,
            record.compressed_size,
            record.crc32,
            record.header_offset,
            record.compression,
            record.flag_bits,
            record.external_attr,
        ) != (
            member.relative_path,
            member.size,
            member.compressed_size,
            member.crc32,
            member.header_offset,
            member.compression,
            member.flag_bits,
            member.external_attr,
        ):
            raise LocalInferenceBundleError()


def _open_bundle_via_descriptors(bundle_path: Path) -> _DescriptorBundleOpen:
    path = _absolute_lexical_path(bundle_path)
    parent_parts = path.parts[1:-1]
    directories: list[_DirectorySnapshot] = []
    opened_fds: list[int] = []
    try:
        current_fd = os.open("/", os.O_RDONLY | CLOEXEC | DIRECTORY)
        opened_fds.append(current_fd)
        root_snapshot = _snapshot_trusted_directory(current_fd)
        directories.append(root_snapshot)
        for part in parent_parts:
            parent_fd = current_fd
            next_fd = os.open(
                part,
                os.O_RDONLY | CLOEXEC | DIRECTORY | NOFOLLOW,
                dir_fd=parent_fd,
            )
            opened_fds.append(next_fd)
            snapshot = _snapshot_trusted_directory(
                next_fd,
                parent_fd=parent_fd,
                component=part,
            )
            directories.append(snapshot)
            current_fd = next_fd
        leaf_fd = os.open(path.name, os.O_RDONLY | CLOEXEC | NOFOLLOW, dir_fd=current_fd)
        opened_fds.append(leaf_fd)
        leaf_before = _snapshot_bundle_leaf(leaf_fd)
        return _DescriptorBundleOpen(
            directories=tuple(directories),
            leaf_fd=leaf_fd,
            leaf_parent_fd=current_fd,
            leaf_name=path.name,
            leaf_before=leaf_before,
        )
    except BaseException:
        for fd in reversed(opened_fds):
            _close_descriptor(fd)
        raise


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
        raise LocalInferenceBundleError()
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


def _snapshot_bundle_leaf(fd: int) -> _FileSnapshot:
    metadata = os.fstat(fd)
    mode = stat.S_IMODE(metadata.st_mode)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or mode & 0o022
        or not 1 <= metadata.st_size <= MAX_BUNDLE_BYTES
    ):
        raise LocalInferenceBundleError()
    return _FileSnapshot(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=mode,
        uid=metadata.st_uid,
        size=metadata.st_size,
        modified_ns=metadata.st_mtime_ns,
        changed_ns=metadata.st_ctime_ns,
    )


def _revalidate_opened_bundle(opened: _DescriptorBundleOpen) -> None:
    leaf_after = _snapshot_bundle_leaf(opened.leaf_fd)
    if leaf_after != opened.leaf_before:
        raise LocalInferenceBundleError()
    _revalidate_leaf_component(opened)
    for directory in opened.directories:
        after = _snapshot_trusted_directory(
            directory.fd,
            parent_fd=directory.parent_fd,
            component=directory.component,
        )
        if (
            after.device,
            after.inode,
            after.mode,
            after.uid,
        ) != (
            directory.device,
            directory.inode,
            directory.mode,
            directory.uid,
        ):
            raise LocalInferenceBundleError()
        _revalidate_directory_component(directory)


def _revalidate_directory_component(directory: _DirectorySnapshot) -> None:
    if directory.parent_fd is None or directory.component is None:
        return
    metadata = os.stat(
        directory.component,
        dir_fd=directory.parent_fd,
        follow_symlinks=False,
    )
    mode = stat.S_IMODE(metadata.st_mode)
    if not stat.S_ISDIR(metadata.st_mode) or (
        metadata.st_dev,
        metadata.st_ino,
        mode,
        metadata.st_uid,
    ) != (directory.device, directory.inode, directory.mode, directory.uid):
        raise LocalInferenceBundleError()


def _revalidate_leaf_component(opened: _DescriptorBundleOpen) -> None:
    metadata = os.stat(
        opened.leaf_name,
        dir_fd=opened.leaf_parent_fd,
        follow_symlinks=False,
    )
    mode = stat.S_IMODE(metadata.st_mode)
    if not stat.S_ISREG(metadata.st_mode) or (
        metadata.st_dev,
        metadata.st_ino,
        mode,
        metadata.st_uid,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    ) != (
        opened.leaf_before.device,
        opened.leaf_before.inode,
        opened.leaf_before.mode,
        opened.leaf_before.uid,
        opened.leaf_before.size,
        opened.leaf_before.modified_ns,
        opened.leaf_before.changed_ns,
    ):
        raise LocalInferenceBundleError()


def _close_descriptor(fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        return


def _close_opened_bundle(opened: _DescriptorBundleOpen) -> None:
    _close_descriptor(opened.leaf_fd)
    for directory in opened.directories:
        _close_descriptor(directory.fd)


def _open_descriptor_zip_reader(
    opened: _DescriptorBundleOpen,
    *,
    source: _VerifiedBundleSourceBinding | None = None,
) -> _ZipRootReader:
    bounds = _validate_zip_directory_bounds(opened.leaf_fd, opened.leaf_before.size)
    members: dict[str, _ZipMemberRecord] = {}
    infos: dict[str, zipfile.ZipInfo] = {}
    total_uncompressed = 0
    reader_fd = -1
    descriptor_file: _BoundedPreadFile | None = None
    archive: zipfile.ZipFile | None = None
    try:
        reader_fd = os.dup(opened.leaf_fd)
        descriptor_file = _BoundedPreadFile(reader_fd, opened.leaf_before.size)
        reader_fd = -1
        archive = zipfile.ZipFile(cast(Any, descriptor_file), "r")
        zip_infos = archive.infolist()
        if len(zip_infos) != bounds.total_entries:
            raise LocalInferenceBundleError()
        for info in zip_infos:
            relative_path = _validate_zip_info(
                opened.leaf_fd, opened.leaf_before.size, bounds, info
            )
            if relative_path in members:
                raise LocalInferenceBundleError()
            total_uncompressed = _checked_add_zip_size(total_uncompressed, info.file_size)
            members[relative_path] = _zip_member_record(relative_path, info)
            infos[relative_path] = info
    except LocalInferenceBundleError:
        if archive is not None:
            archive.close()
        if descriptor_file is not None:
            descriptor_file.close()
        if reader_fd >= 0:
            _close_descriptor(reader_fd)
        raise
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, NotImplementedError):
        if archive is not None:
            archive.close()
        if descriptor_file is not None:
            descriptor_file.close()
        if reader_fd >= 0:
            _close_descriptor(reader_fd)
        raise LocalInferenceBundleError() from None
    if archive is None or descriptor_file is None:
        raise LocalInferenceBundleError()
    return _ZipRootReader(
        archive=archive,
        descriptor_file=descriptor_file,
        members=members,
        infos=infos,
        opened=opened if source is not None else None,
        source=source,
    )


def _validate_zip_directory_bounds(fd: int, file_size: int) -> _ZipDirectoryBounds:
    tail_size = min(file_size, ZIP_EOCD_MAX_SEARCH_BYTES)
    tail_offset = file_size - tail_size
    tail = _pread_exact_range(
        fd,
        tail_offset,
        tail_size,
        max_bytes=ZIP_EOCD_MAX_SEARCH_BYTES,
    )
    eocd_in_tail = tail.rfind(b"PK\x05\x06")
    if eocd_in_tail < 0 or eocd_in_tail + 22 > len(tail):
        raise LocalInferenceBundleError()
    eocd = tail_offset + eocd_in_tail
    (
        disk_number,
        central_directory_disk,
        disk_entries,
        total_entries,
        central_directory_size,
        central_directory_offset,
        comment_length,
    ) = struct.unpack("<HHHHLLH", tail[eocd_in_tail + 4 : eocd_in_tail + 22])
    if (
        eocd + 22 + comment_length != file_size
        or disk_number != 0
        or central_directory_disk != 0
        or disk_entries != total_entries
        or not 1 <= total_entries <= MAX_ZIP_ENTRIES
        or total_entries == 0xFFFF
        or central_directory_size == ZIP64_LIMIT_SENTINEL
        or central_directory_offset == ZIP64_LIMIT_SENTINEL
        or not 1 <= central_directory_size <= MAX_ZIP_CENTRAL_DIRECTORY_BYTES
        or central_directory_offset + central_directory_size > eocd
    ):
        raise LocalInferenceBundleError()
    return _ZipDirectoryBounds(
        total_entries=total_entries,
        central_directory_size=central_directory_size,
        central_directory_offset=central_directory_offset,
    )


def _validate_zip_info(
    fd: int,
    file_size: int,
    bounds: _ZipDirectoryBounds,
    info: zipfile.ZipInfo,
) -> str:
    if (
        info.flag_bits & ZIP_REJECTED_ENCRYPTION_FLAGS
        or info.flag_bits & 0x8
        or info.compress_type not in ALLOWED_ZIP_COMPRESSION
        or type(info.file_size) is not int
        or type(info.compress_size) is not int
        or type(info.header_offset) is not int
        or not 1 <= info.file_size <= MAX_MODEL_FILE_BYTES
        or not 0 <= info.compress_size <= MAX_BUNDLE_BYTES
        or info.file_size == ZIP64_LIMIT_SENTINEL
        or info.compress_size == ZIP64_LIMIT_SENTINEL
        or info.header_offset == ZIP64_LIMIT_SENTINEL
        or not 0 <= info.header_offset < bounds.central_directory_offset
        or info.is_dir()
    ):
        raise LocalInferenceBundleError()
    _validate_zip_external_attributes(info)
    relative_path = _require_relative_path(info.filename)
    _validate_local_zip_header(fd, file_size, bounds, info, relative_path)
    return relative_path


def _zip_member_record(relative_path: str, info: zipfile.ZipInfo) -> _ZipMemberRecord:
    return _ZipMemberRecord(
        relative_path=relative_path,
        size=info.file_size,
        compressed_size=info.compress_size,
        crc32=info.CRC,
        header_offset=info.header_offset,
        compression=info.compress_type,
        flag_bits=info.flag_bits,
        external_attr=info.external_attr,
    )


def _require_zip_info_matches_record(info: zipfile.ZipInfo, record: _ZipMemberRecord) -> None:
    if (
        info.filename,
        info.file_size,
        info.compress_size,
        info.CRC,
        info.header_offset,
        info.compress_type,
        info.flag_bits,
        info.external_attr,
    ) != (
        record.relative_path,
        record.size,
        record.compressed_size,
        record.crc32,
        record.header_offset,
        record.compression,
        record.flag_bits,
        record.external_attr,
    ):
        raise LocalInferenceBundleError()


def _validate_zip_external_attributes(info: zipfile.ZipInfo) -> None:
    mode = (info.external_attr >> 16) & 0xFFFF
    if not stat.S_ISREG(mode):
        raise LocalInferenceBundleError()


def _validate_local_zip_header(
    fd: int,
    file_size: int,
    bounds: _ZipDirectoryBounds,
    info: zipfile.ZipInfo,
    relative_path: str,
) -> None:
    offset = info.header_offset
    if type(offset) is not int or offset < 0 or offset + 30 > file_size:
        raise LocalInferenceBundleError()
    header = _pread_exact_range(fd, offset, 30, max_bytes=30)
    if header[:4] != b"PK\x03\x04":
        raise LocalInferenceBundleError()
    (
        flags,
        compression,
        _modified_time,
        _modified_date,
        crc32,
        compressed_size,
        uncompressed_size,
        name_length,
        extra_length,
    ) = struct.unpack("<HHHHLLLHH", header[6:30])
    name_start = offset + 30
    name_end = name_start + name_length
    extra_end = name_end + extra_length
    data_end = extra_end + compressed_size
    if (
        flags != info.flag_bits
        or flags & (ZIP_REJECTED_ENCRYPTION_FLAGS | 0x8)
        or compression != info.compress_type
        or crc32 != info.CRC
        or compressed_size != info.compress_size
        or uncompressed_size != info.file_size
        or compressed_size == ZIP64_LIMIT_SENTINEL
        or uncompressed_size == ZIP64_LIMIT_SENTINEL
        or name_length > MAX_ZIP_MEMBER_NAME_BYTES
        or extra_length > MAX_ZIP_LOCAL_EXTRA_BYTES
        or data_end > file_size
        or data_end > bounds.central_directory_offset
    ):
        raise LocalInferenceBundleError()
    local_name = _pread_exact_range(
        fd,
        name_start,
        name_length,
        max_bytes=MAX_ZIP_MEMBER_NAME_BYTES,
    )
    if local_name != relative_path.encode("utf-8"):
        raise LocalInferenceBundleError()


def _pread_exact_range(fd: int, offset: int, size: int, *, max_bytes: int) -> bytes:
    if offset < 0 or size < 0 or size > max_bytes:
        raise LocalInferenceBundleError()
    chunks: list[bytes] = []
    cursor = 0
    while cursor < size:
        chunk = os.pread(fd, size - cursor, offset + cursor)
        if not chunk:
            raise LocalInferenceBundleError()
        chunks.append(chunk)
        cursor += len(chunk)
    return b"".join(chunks)


def _checked_add_zip_size(total: int, size: int) -> int:
    if type(size) is not int or size < 0:
        raise LocalInferenceBundleError()
    result = total + size
    if result < total or result > MAX_BUNDLE_BYTES:
        raise LocalInferenceBundleError()
    return result


def _read_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    chunks: list[bytes] = []
    total = 0
    with archive.open(info, "r") as stream:
        while True:
            chunk = stream.read(65_536)
            if not chunk:
                break
            total += len(chunk)
            if total > info.file_size or total > MAX_MODEL_FILE_BYTES:
                raise LocalInferenceBundleError()
            chunks.append(chunk)
    data = b"".join(chunks)
    if len(data) != info.file_size:
        raise LocalInferenceBundleError()
    return data


def _active_config_from_body(body: dict[str, object]) -> _ActiveConfig:
    _require_exact_keys(
        body,
        ("generation", "manifest_path", "manifest_sha256", "trust_key_path", "trust_key_sha256"),
    )
    return _ActiveConfig(
        generation=_read_required_generation(body, "generation"),
        manifest_path=_require_exact_relative_path(
            _read_required_string(body, "manifest_path"),
            expected=MANIFEST_RELATIVE_PATH,
        ),
        manifest_sha256=_read_required_digest(body, "manifest_sha256"),
        trust_key_path=_require_exact_relative_path(
            _read_required_string(body, "trust_key_path"),
            expected=TRUST_KEY_RELATIVE_PATH,
        ),
        trust_key_sha256=_read_required_digest(body, "trust_key_sha256"),
    )


def _manifest_from_body(body: dict[str, object], *, raw_sha256: str) -> _Manifest:
    _require_exact_keys(body, ("generation", "models", "runtime"))
    return _Manifest(
        generation=_read_required_generation(body, "generation"),
        runtime=_runtime_spec_from_body(_read_required_mapping(body, "runtime")),
        models=_models_from_body(_read_required_sequence(body, "models")),
        raw_sha256=_require_digest_text(raw_sha256),
    )


def _runtime_spec_from_body(body: dict[str, object]) -> _RuntimeSpec:
    _require_exact_keys(
        body,
        ("factory", "import_module", "inventory_sha256", "name", "runtime_download", "version"),
    )
    name = _read_required_string(body, "name")
    version = _read_required_string(body, "version")
    import_module = _read_required_string(body, "import_module")
    factory = _read_required_string(body, "factory")
    inventory_sha256 = _read_required_digest(body, "inventory_sha256")
    if (
        body.get("runtime_download") is not False
        or name != GOVERNED_ONNX_RUNTIME_NAME
        or version != GOVERNED_ONNX_RUNTIME_VERSION
        or import_module != GOVERNED_ONNX_RUNTIME_MODULE
        or factory != GOVERNED_ONNX_RUNTIME_FACTORY
        or not hmac.compare_digest(inventory_sha256, GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256)
    ):
        raise LocalInferenceBundleError()
    return _RuntimeSpec(
        name=name,
        version=version,
        import_module=import_module,
        factory=factory,
        inventory_sha256=inventory_sha256,
    )


def _models_from_body(values: tuple[object, ...]) -> tuple[_ModelBinding, ...]:
    if len(values) != 3:
        raise LocalInferenceBundleError()
    models = tuple(_model_binding_from_body(value) for value in values)
    identities = tuple((model.purpose, model.model_id) for model in models)
    if len(set(identities)) != len(identities):
        raise LocalInferenceBundleError()
    expected = {
        ("wake", HELLO_WAKE_MODEL_ID),
        ("stop", STOP_KEYWORD_MODEL_ID),
        ("vad", LOCAL_VAD_MODEL_ID),
    }
    if set(identities) != expected:
        raise LocalInferenceBundleError()
    return models


def _model_binding_from_body(value: object) -> _ModelBinding:
    body = _require_mapping(value)
    _require_exact_keys(
        body,
        (
            "calibration_report_sha256",
            "files",
            "frame_bytes",
            "frame_label",
            "loaded_sha256",
            "method_name",
            "model_id",
            "purpose",
            "revision",
        ),
    )
    purpose = _read_required_string(body, "purpose")
    method_name = _read_required_string(body, "method_name")
    frame_bytes = _read_required_int(body, "frame_bytes")
    frame_label = _read_required_string(body, "frame_label")
    if purpose == "wake":
        expected = (HELLO_WAKE_MODEL_ID, "infer_score", WAKE_FRAME_BYTES, "wake-frame-contract")
    elif purpose == "stop":
        expected = (STOP_KEYWORD_MODEL_ID, "infer_score", WAKE_FRAME_BYTES, "stop-frame-contract")
    elif purpose == "vad":
        expected = (LOCAL_VAD_MODEL_ID, "infer_voice_score", VAD_FRAME_BYTES, "vad-frame-contract")
    else:
        raise LocalInferenceBundleError()
    model_id = _read_required_string(body, "model_id")
    if (model_id, method_name, frame_bytes, frame_label) != expected:
        raise LocalInferenceBundleError()
    files = tuple(_model_file_from_body(item) for item in _read_required_sequence(body, "files"))
    _validate_model_file_set(
        files, calibration_sha256=_read_required_digest(body, "calibration_report_sha256")
    )
    return _ModelBinding(
        model_id=_require_model_id(model_id),
        revision=_require_revision(_read_required_string(body, "revision")),
        purpose=cast(Purpose, purpose),
        method_name=cast(ScoreMethodName, method_name),
        frame_bytes=frame_bytes,
        frame_label=frame_label,
        calibration_report_sha256=_read_required_digest(body, "calibration_report_sha256"),
        loaded_sha256=_read_required_digest(body, "loaded_sha256"),
        files=files,
    )


def _model_file_from_body(value: object) -> _ModelFile:
    body = _require_mapping(value)
    _require_exact_keys(body, ("path", "sha256", "size"))
    return _ModelFile(
        path=_require_exact_artifact_path(_read_required_string(body, "path")),
        size=_read_model_file_size(body, "size"),
        sha256=_read_required_digest(body, "sha256"),
    )


def _validate_model_file_set(files: tuple[_ModelFile, ...], *, calibration_sha256: str) -> None:
    if not 1 <= len(files) <= 64:
        raise LocalInferenceBundleError()
    paths = tuple(item.path for item in files)
    if len(set(paths)) != len(paths):
        raise LocalInferenceBundleError()
    calibration = tuple(item.sha256 for item in files if item.path == CALIBRATION_REPORT_PATH)
    if len(calibration) != 1 or calibration[0] != calibration_sha256:
        raise LocalInferenceBundleError()


def _validate_calibration_profile(
    *,
    model_id: str,
    file_paths: frozenset[str],
    calibration_bytes: bytes,
    method_name: ScoreMethodName,
) -> None:
    value = _parse_canonical_json(
        calibration_bytes,
        max_bytes=MAX_CALIBRATION_REPORT_BYTES,
    )
    body = _require_mapping(value)
    schema_version = _read_required_string(body, "schema_version")
    if schema_version == OPENWAKEWORD_ONNX_PIPELINE_SCHEMA:
        _validate_openwakeword_profile(
            body=body, model_id=model_id, method_name=method_name, file_paths=file_paths
        )
        return
    if schema_version == SILERO_VAD_ONNX_STATEFUL_SCHEMA:
        _validate_silero_vad_profile(
            body=body, model_id=model_id, method_name=method_name, file_paths=file_paths
        )
        return
    raise LocalInferenceBundleError()


def _validate_openwakeword_profile(
    *,
    body: dict[str, object],
    model_id: str,
    method_name: ScoreMethodName,
    file_paths: frozenset[str],
) -> None:
    _require_exact_keys(
        body,
        (
            "classifier_model",
            "embedding_model",
            "initial_zero_prediction_frames",
            "melspectrogram_model",
            "method_name",
            "output_kind",
            "pcm_frame_bytes",
            "pcm_frame_samples",
            "raw_context_samples",
            "sample_rate_hz",
            "schema_version",
        ),
    )
    if (
        model_id not in {HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID}
        or method_name != "infer_score"
        or body["schema_version"] != OPENWAKEWORD_ONNX_PIPELINE_SCHEMA
        or body["output_kind"] != "probability_float32"
        or _read_required_string(body, "method_name") != method_name
        or _read_required_int(body, "sample_rate_hz") != 16_000
        or _read_required_int(body, "pcm_frame_samples") != WAKE_FRAME_BYTES // 2
        or _read_required_int(body, "pcm_frame_bytes") != WAKE_FRAME_BYTES
        or _read_required_int(body, "raw_context_samples") != 480
        or file_paths
        != frozenset(
            {"melspectrogram.onnx", "embedding_model.onnx", "model.onnx", CALIBRATION_REPORT_PATH}
        )
    ):
        raise LocalInferenceBundleError()
    melspectrogram = _read_required_mapping(body, "melspectrogram_model")
    embedding = _read_required_mapping(body, "embedding_model")
    classifier = _read_required_mapping(body, "classifier_model")
    if (
        _validate_openwakeword_melspectrogram(melspectrogram) != "melspectrogram.onnx"
        or _validate_openwakeword_embedding(embedding) != "embedding_model.onnx"
        or _validate_openwakeword_classifier(classifier) != "model.onnx"
    ):
        raise LocalInferenceBundleError()
    initial_zero_prediction_frames = _read_required_int(body, "initial_zero_prediction_frames")
    if not 0 <= initial_zero_prediction_frames <= 100:
        raise LocalInferenceBundleError()


def _validate_openwakeword_melspectrogram(body: dict[str, object]) -> str:
    _require_exact_keys(
        body,
        (
            "input_name",
            "mel_bins",
            "mel_frames",
            "mel_increment_frames",
            "mel_transform_add",
            "mel_transform_divide",
            "output_index",
            "path",
            "pcm_input_samples",
        ),
    )
    if (
        _read_required_int(body, "pcm_input_samples") != 1_760
        or _read_required_int(body, "mel_increment_frames") != 8
        or _read_required_int(body, "mel_frames") != 76
        or _read_required_int(body, "mel_bins") != 32
        or _read_required_float(body, "mel_transform_divide") != 10.0
        or _read_required_float(body, "mel_transform_add") != 2.0
    ):
        raise LocalInferenceBundleError()
    _require_onnx_io_name(_read_required_string(body, "input_name"))
    _read_output_index(body, "output_index")
    return _require_exact_artifact_path(_read_required_string(body, "path"))


def _validate_openwakeword_embedding(body: dict[str, object]) -> str:
    _require_exact_keys(
        body,
        ("embedding_dim", "input_name", "input_shape", "output_index", "path"),
    )
    if _read_required_int(body, "embedding_dim") != 96 or _read_shape4(body, "input_shape") != (
        1,
        76,
        32,
        1,
    ):
        raise LocalInferenceBundleError()
    _require_onnx_io_name(_read_required_string(body, "input_name"))
    _read_output_index(body, "output_index")
    return _require_exact_artifact_path(_read_required_string(body, "path"))


def _validate_openwakeword_classifier(body: dict[str, object]) -> str:
    _require_exact_keys(
        body,
        ("feature_frames", "input_name", "output_index", "path", "positive_output_index"),
    )
    if _read_required_int(body, "feature_frames") != 16:
        raise LocalInferenceBundleError()
    _require_onnx_io_name(_read_required_string(body, "input_name"))
    _read_output_index(body, "output_index")
    _read_output_index(body, "positive_output_index")
    return _require_exact_artifact_path(_read_required_string(body, "path"))


def _validate_silero_vad_profile(
    *,
    body: dict[str, object],
    model_id: str,
    method_name: ScoreMethodName,
    file_paths: frozenset[str],
) -> None:
    _require_exact_keys(
        body,
        (
            "context_samples",
            "method_name",
            "model",
            "output_kind",
            "pcm_window_bytes",
            "pcm_window_samples",
            "sample_rate_hz",
            "schema_version",
            "state_shape",
        ),
    )
    if (
        model_id != LOCAL_VAD_MODEL_ID
        or method_name != "infer_voice_score"
        or body["schema_version"] != SILERO_VAD_ONNX_STATEFUL_SCHEMA
        or body["output_kind"] != "probability_float32"
        or _read_required_string(body, "method_name") != method_name
        or _read_required_int(body, "sample_rate_hz") != 16_000
        or _read_required_int(body, "pcm_window_samples") != 512
        or _read_required_int(body, "pcm_window_bytes") != VAD_FRAME_BYTES
        or _read_required_int(body, "context_samples") != 64
        or _read_shape3(body, "state_shape") != (2, 1, 128)
        or file_paths != frozenset({"model.onnx", CALIBRATION_REPORT_PATH})
    ):
        raise LocalInferenceBundleError()
    model = _read_required_mapping(body, "model")
    if _validate_silero_vad_model(model) != "model.onnx":
        raise LocalInferenceBundleError()


def _validate_silero_vad_model(body: dict[str, object]) -> str:
    _require_exact_keys(
        body,
        (
            "input_name",
            "output_name",
            "path",
            "sample_rate_input_name",
            "state_input_name",
            "state_output_name",
        ),
    )
    _require_onnx_io_name(_read_required_string(body, "input_name"))
    _require_onnx_io_name(_read_required_string(body, "state_input_name"))
    _require_onnx_io_name(_read_required_string(body, "sample_rate_input_name"))
    _require_onnx_io_name(_read_required_string(body, "output_name"))
    _require_onnx_io_name(_read_required_string(body, "state_output_name"))
    return _require_exact_artifact_path(_read_required_string(body, "path"))


def _parse_signed_envelope(raw: bytes, *, domain: str) -> _SignedEnvelope:
    value = _parse_canonical_json(raw, max_bytes=max(MAX_ACTIVE_CONFIG_BYTES, MAX_MANIFEST_BYTES))
    envelope = _require_mapping(value)
    _require_exact_keys(envelope, ("body", "schema_version", "signature_b64"))
    if envelope["schema_version"] != domain:
        raise LocalInferenceBundleError()
    body = _require_mapping(envelope["body"])
    signature_b64 = envelope["signature_b64"]
    if type(signature_b64) is not str or not signature_b64:
        raise LocalInferenceBundleError()
    try:
        signature = base64.b64decode(signature_b64, validate=True)
    except (binascii.Error, ValueError):
        raise LocalInferenceBundleError() from None
    if len(signature) != 64:
        raise LocalInferenceBundleError()
    return _SignedEnvelope(
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        body=body,
        signature=signature,
    )


def _verify_signed_envelope(
    envelope: _SignedEnvelope,
    *,
    domain: str,
    public_key_bytes: bytes,
) -> None:
    if type(public_key_bytes) is not bytes or len(public_key_bytes) != MAX_PUBLIC_KEY_BYTES:
        raise LocalInferenceBundleError()
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(
            envelope.signature,
            domain.encode("ascii") + b"\0" + _canonical_json_bytes(envelope.body),
        )
    except (InvalidSignature, TypeError, ValueError):
        raise LocalInferenceBundleError() from None


def _parse_canonical_json(raw: bytes, *, max_bytes: int) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise LocalInferenceBundleError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LocalInferenceBundleError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise LocalInferenceBundleError()
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except LocalInferenceBundleError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise LocalInferenceBundleError() from None
    if _canonical_json_bytes(value) != raw:
        raise LocalInferenceBundleError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise LocalInferenceBundleError() from None


def _absolute_lexical_path(path: Path) -> Path:
    if not isinstance(path, Path) or not path.is_absolute():
        raise LocalInferenceBundleError()
    if any(part in {"", ".", ".."} for part in path.parts):
        raise LocalInferenceBundleError()
    return path


def _require_relative_path(value: object) -> str:
    if (
        type(value) is not str
        or not value
        or len(value.encode("utf-8")) > MAX_ZIP_MEMBER_NAME_BYTES
    ):
        raise LocalInferenceBundleError()
    if "\x00" in value or "\\" in value or value.startswith("/"):
        raise LocalInferenceBundleError()
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise LocalInferenceBundleError()
    return value


def _require_exact_relative_path(value: object, *, expected: str) -> str:
    path = _require_relative_path(value)
    if path != expected:
        raise LocalInferenceBundleError()
    return path


def _require_exact_artifact_path(value: str) -> str:
    if (
        type(value) is not str
        or FILE_PATH_RE.fullmatch(value) is None
        or value != Path(value).name
        or "/" in value
        or "\\" in value
    ):
        raise LocalInferenceBundleError()
    return value


def _require_model_id(value: str) -> str:
    if type(value) is not str or MODEL_ID_RE.fullmatch(value) is None:
        raise LocalInferenceBundleError()
    return value


def _require_revision(value: str) -> str:
    if type(value) is not str or REVISION_RE.fullmatch(value) is None:
        raise LocalInferenceBundleError()
    return value


def _require_digest_text(value: object) -> str:
    if type(value) is not str or DIGEST_RE.fullmatch(value) is None:
        raise LocalInferenceBundleError()
    return value


def _require_mapping(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise LocalInferenceBundleError()
    return cast(dict[str, object], value)


def _read_required_mapping(body: dict[str, object], key: str) -> dict[str, object]:
    return _require_mapping(_read_required(body, key))


def _read_required_sequence(body: dict[str, object], key: str) -> tuple[object, ...]:
    value = _read_required(body, key)
    if type(value) is not list:
        raise LocalInferenceBundleError()
    return tuple(value)


def _read_required_string(body: dict[str, object], key: str) -> str:
    value = _read_required(body, key)
    if type(value) is not str or not value or len(value) > 256:
        raise LocalInferenceBundleError()
    return value


def _read_required_digest(body: dict[str, object], key: str) -> str:
    return _require_digest_text(_read_required_string(body, key))


def _read_required_int(body: dict[str, object], key: str) -> int:
    value = _read_required(body, key)
    if type(value) is not int:
        raise LocalInferenceBundleError()
    return value


def _read_required_generation(body: dict[str, object], key: str) -> int:
    value = _read_required_int(body, key)
    if not 1 <= value <= JCS_MAX_SAFE_INTEGER:
        raise LocalInferenceBundleError()
    return value


def _read_model_file_size(body: dict[str, object], key: str) -> int:
    value = _read_required_int(body, key)
    if not 1 <= value <= 4_000_000_000:
        raise LocalInferenceBundleError()
    return value


def _read_required_float(body: dict[str, object], key: str) -> float:
    value = _read_required(body, key)
    if type(value) not in {float, int}:
        raise LocalInferenceBundleError()
    checked = float(cast(float | int, value))
    if not math.isfinite(checked):
        raise LocalInferenceBundleError()
    return checked


def _read_output_index(body: dict[str, object], key: str) -> int:
    value = _read_required_int(body, key)
    if not 0 <= value <= 64:
        raise LocalInferenceBundleError()
    return value


def _read_shape3(body: dict[str, object], key: str) -> tuple[int, int, int]:
    values = _read_required_sequence(body, key)
    if len(values) != 3 or any(type(value) is not int for value in values):
        raise LocalInferenceBundleError()
    return cast(tuple[int, int, int], values)


def _read_shape4(body: dict[str, object], key: str) -> tuple[int, int, int, int]:
    values = _read_required_sequence(body, key)
    if len(values) != 4 or any(type(value) is not int for value in values):
        raise LocalInferenceBundleError()
    return cast(tuple[int, int, int, int], values)


def _require_onnx_io_name(value: str) -> str:
    if type(value) is not str or ONNX_IO_NAME_RE.fullmatch(value) is None:
        raise LocalInferenceBundleError()
    return value


def _read_required(body: dict[str, object], key: str) -> object:
    if key not in body:
        raise LocalInferenceBundleError()
    return body[key]


def _require_exact_keys(body: dict[str, object], keys: tuple[str, ...]) -> None:
    if tuple(sorted(body)) != tuple(sorted(keys)) or set(body) != set(keys):
        raise LocalInferenceBundleError()
