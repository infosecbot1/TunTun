"""Fail-closed Edge-local inference adapter contracts for detector protocols.

This module does not implement openWakeWord, Silero, or any model runtime. Phase 1 exposes
adapter contracts and a content-free fail-closed public loader only; production construction
still requires an Edge-local pinned bundle/trust root and loader boundary that are not present
in this repository. The underscored receipt/manifest helpers below exist only to exercise the
adapter behavior in tests and are not a production trust boundary.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import os
import re
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import (
    HELLO_WAKE_MODEL_ID,
    STOP_KEYWORD_MODEL_ID,
    WAKE_FRAME_BYTES,
)

CALIBRATION_REPORT_PATH: Final = "calibration-report.json"
RUNTIME_RECEIPT_DOMAIN: Final = "tuntun.runtime-model-loader-receipt.v1"

LocalInferenceScoreMethodName = Literal["infer_score", "infer_voice_score"]

_MODEL_ID: Final = re.compile(r"^[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?$")
_REVISION: Final = re.compile(r"^[0-9a-f]{40,64}$")
_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_FILE_PATH: Final = re.compile(r"^[A-Za-z0-9_.-]+\.(?:onnx|json|txt|tflite|safetensors)$")
_CONTROL_FLOW_ERRORS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
_NOFOLLOW: Final = getattr(os, "O_NOFOLLOW", 0)
_CLOEXEC: Final = getattr(os, "O_CLOEXEC", 0)
_MISSING: Final = object()
_CAPABILITY_TOKEN: Final = object()


class LocalInferenceBindingError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("local-inference-binding-rejected")


class LocalInferenceRuntimeUnavailable(RuntimeError):
    def __init__(self) -> None:
        super().__init__("local-inference-runtime-unavailable")


@dataclass(frozen=True, slots=True)
class _LocalInferenceModelFile:
    path: str
    size: int
    sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.path) is not str
            or _FILE_PATH.fullmatch(self.path) is None
            or Path(self.path).name != self.path
            or type(self.size) is not int
            or not 1 <= self.size <= 4_000_000_000
            or type(self.sha256) is not str
            or _DIGEST.fullmatch(self.sha256) is None
        ):
            raise LocalInferenceBindingError()


@dataclass(frozen=True, slots=True)
class _LocalInferenceModelManifest:
    model_id: str
    revision: str
    runtime_download: bool
    calibration_report_sha256: str
    files: tuple[_LocalInferenceModelFile, ...]

    def __post_init__(self) -> None:
        if (
            type(self.model_id) is not str
            or _MODEL_ID.fullmatch(self.model_id) is None
            or type(self.revision) is not str
            or _REVISION.fullmatch(self.revision) is None
            or self.runtime_download is not False
            or type(self.calibration_report_sha256) is not str
            or _DIGEST.fullmatch(self.calibration_report_sha256) is None
            or type(self.files) is not tuple
            or not 1 <= len(self.files) <= 64
            or any(type(item) is not _LocalInferenceModelFile for item in self.files)
        ):
            raise LocalInferenceBindingError()
        bindings = tuple((item.path, item.size, item.sha256) for item in self.files)
        if len({path for path, _size, _sha256 in bindings}) != len(bindings):
            raise LocalInferenceBindingError()
        calibration = tuple(
            sha256 for path, _size, sha256 in bindings if path == CALIBRATION_REPORT_PATH
        )
        if len(calibration) != 1 or calibration[0] != self.calibration_report_sha256:
            raise LocalInferenceBindingError()


@dataclass(frozen=True, slots=True)
class _LocalInferenceRuntimeReceipt:
    signature_domain: str
    key_generation: int
    expires_at: int
    model_id: str
    revision: str
    files: tuple[_LocalInferenceModelFile, ...]
    loaded_sha256: str
    signature_b64: str

    def __post_init__(self) -> None:
        if (
            self.signature_domain != RUNTIME_RECEIPT_DOMAIN
            or type(self.key_generation) is not int
            or self.key_generation < 1
            or type(self.expires_at) is not int
            or self.expires_at <= 0
            or type(self.model_id) is not str
            or _MODEL_ID.fullmatch(self.model_id) is None
            or type(self.revision) is not str
            or _REVISION.fullmatch(self.revision) is None
            or type(self.files) is not tuple
            or not 1 <= len(self.files) <= 64
            or any(type(item) is not _LocalInferenceModelFile for item in self.files)
            or type(self.loaded_sha256) is not str
            or _DIGEST.fullmatch(self.loaded_sha256) is None
            or type(self.signature_b64) is not str
            or not self.signature_b64
        ):
            raise LocalInferenceBindingError()


class _PinnedLocalInferenceReceiptVerifier:
    __slots__ = ("_clock", "_key_generation", "_public_key")

    def __init__(
        self,
        *,
        public_key_bytes: bytes,
        key_generation: int,
        clock: Callable[[], int] | None = None,
    ) -> None:
        if (
            type(public_key_bytes) is not bytes
            or len(public_key_bytes) != 32
            or type(key_generation) is not int
            or key_generation < 1
            or (clock is not None and not callable(clock))
        ):
            raise LocalInferenceBindingError()
        try:
            self._public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        except (TypeError, ValueError):
            raise LocalInferenceBindingError() from None
        self._key_generation = key_generation
        self._clock = clock or _epoch_seconds

    def require_exact_signed_current(
        self,
        receipt: _LocalInferenceRuntimeReceipt,
        *,
        model_id: str,
        revision: str,
        files: tuple[tuple[str, int, str], ...],
    ) -> None:
        if type(receipt) is not _LocalInferenceRuntimeReceipt:
            raise LocalInferenceBindingError()
        observed = tuple((item.path, item.size, item.sha256) for item in receipt.files)
        if (
            receipt.key_generation != self._key_generation
            or receipt.expires_at <= self._clock()
            or receipt.model_id != model_id
            or receipt.revision != revision
            or observed != files
        ):
            raise LocalInferenceBindingError()
        try:
            signature = base64.b64decode(receipt.signature_b64, validate=True)
        except (binascii.Error, ValueError):
            raise LocalInferenceBindingError() from None
        if len(signature) != 64:
            raise LocalInferenceBindingError()
        try:
            self._public_key.verify(signature, _runtime_receipt_signing_payload(receipt))
        except InvalidSignature:
            raise LocalInferenceBindingError() from None


class _LocalArtifactLease:
    __slots__ = ("_files",)

    def __init__(self, files: tuple[tuple[Path, int, int, int, str], ...]) -> None:
        self._files = files

    @property
    def all_files_verified(self) -> bool:
        for path, device, inode, size, sha256 in self._files:
            descriptor = -1
            try:
                descriptor = os.open(path, os.O_RDONLY | _CLOEXEC | _NOFOLLOW)
                metadata = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_uid != os.geteuid()
                    or stat.S_IMODE(metadata.st_mode) != 0o400
                    or (metadata.st_dev, metadata.st_ino) != (device, inode)
                    or metadata.st_size != size
                ):
                    return False
                _hash_exact_fd(descriptor, size, sha256)
            except (OSError, PermissionError, ValueError):
                return False
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
        return True


class VerifiedLocalInferenceCapability:
    _lease: _LocalArtifactLease
    _token: object
    calibration_report_sha256: str
    frame_bytes: int
    frame_label: str
    method: Callable[[bytes], object]
    model_id: str
    revision: str

    __slots__ = (
        "_lease",
        "_token",
        "calibration_report_sha256",
        "frame_bytes",
        "frame_label",
        "method",
        "model_id",
        "revision",
    )

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise LocalInferenceBindingError()

    @property
    def activated(self) -> bool:
        return self._lease.all_files_verified


def load_verified_local_inference_capability(
    *_args: object,
    **_kwargs: object,
) -> VerifiedLocalInferenceCapability:
    """Fail closed until Edge has an authenticated local model loader boundary.

    A production constructor cannot accept caller-supplied manifests, receipt keys, or backends:
    that would let the caller self-attest arbitrary files. The real bootstrap must instead bind
    to an Edge-local pinned bundle/trust root and either load from retained verified file
    descriptors or consume a serializable receipt from a pinned local loader identity.
    """
    raise LocalInferenceBindingError()


def _load_test_verified_local_inference_capability(
    manifest: _LocalInferenceModelManifest,
    *,
    model_root: Path,
    runtime_receipt: _LocalInferenceRuntimeReceipt,
    receipt_verifier: _PinnedLocalInferenceReceiptVerifier,
    backend: object,
    expected_model_id: str,
    method_name: LocalInferenceScoreMethodName,
    frame_bytes: int,
    frame_label: str,
) -> VerifiedLocalInferenceCapability:
    if (
        type(manifest) is not _LocalInferenceModelManifest
        or not isinstance(model_root, Path)
        or type(runtime_receipt) is not _LocalInferenceRuntimeReceipt
        or type(receipt_verifier) is not _PinnedLocalInferenceReceiptVerifier
        or type(expected_model_id) is not str
        or _MODEL_ID.fullmatch(expected_model_id) is None
        or method_name not in ("infer_score", "infer_voice_score")
        or manifest.model_id != expected_model_id
        or type(frame_bytes) is not int
        or frame_bytes < 1
        or type(frame_label) is not str
        or not frame_label
    ):
        raise LocalInferenceBindingError()
    expected_files = tuple((item.path, item.size, item.sha256) for item in manifest.files)
    lease = _verify_edge_local_manifest_files(manifest, model_root=model_root)
    receipt_verifier.require_exact_signed_current(
        runtime_receipt,
        model_id=manifest.model_id,
        revision=manifest.revision,
        files=expected_files,
    )
    method = _capture_backend_method(
        backend,
        manifest=manifest,
        receipt=runtime_receipt,
        method_name=method_name,
    )
    return _new_verified_capability(
        lease=lease,
        model_id=manifest.model_id,
        revision=manifest.revision,
        calibration_report_sha256=manifest.calibration_report_sha256,
        frame_bytes=frame_bytes,
        frame_label=frame_label,
        method=method,
    )


def _runtime_receipt_signing_payload(receipt: _LocalInferenceRuntimeReceipt) -> bytes:
    if type(receipt) is not _LocalInferenceRuntimeReceipt:
        raise LocalInferenceBindingError()
    body = {
        "expires_at": receipt.expires_at,
        "files": [
            {"path": item.path, "sha256": item.sha256, "size": item.size} for item in receipt.files
        ],
        "key_generation": receipt.key_generation,
        "loaded_sha256": receipt.loaded_sha256,
        "model_id": receipt.model_id,
        "revision": receipt.revision,
        "signature_domain": receipt.signature_domain,
    }
    return (
        RUNTIME_RECEIPT_DOMAIN.encode("ascii")
        + b"\0"
        + json.dumps(
            body,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    )


def _verify_edge_local_manifest_files(
    manifest: _LocalInferenceModelManifest,
    *,
    model_root: Path,
) -> _LocalArtifactLease:
    files: list[tuple[Path, int, int, int, str]] = []
    revision_root = model_root / manifest.model_id / manifest.revision
    for item in manifest.files:
        path = revision_root / item.path
        descriptor = -1
        try:
            descriptor = os.open(path, os.O_RDONLY | _CLOEXEC | _NOFOLLOW)
            metadata = os.fstat(descriptor)
            if (
                not stat.S_ISREG(metadata.st_mode)
                or metadata.st_uid != os.geteuid()
                or stat.S_IMODE(metadata.st_mode) != 0o400
                or metadata.st_size != item.size
            ):
                raise LocalInferenceBindingError()
            _hash_exact_fd(descriptor, item.size, item.sha256)
        except (OSError, PermissionError, ValueError):
            raise LocalInferenceBindingError() from None
        finally:
            if descriptor >= 0:
                os.close(descriptor)
        files.append((path, metadata.st_dev, metadata.st_ino, item.size, item.sha256))
    return _LocalArtifactLease(tuple(files))


def _capture_backend_method(
    backend: object,
    *,
    manifest: _LocalInferenceModelManifest,
    receipt: _LocalInferenceRuntimeReceipt,
    method_name: LocalInferenceScoreMethodName,
) -> Callable[[bytes], object]:
    model_id = _require_model_id(_read_attr(backend, "model_id"))
    revision = _require_revision(_read_attr(backend, "revision"))
    calibration_report_sha256 = _require_digest(
        _read_attr(backend, "calibration_report_sha256"),
    )
    loaded_sha256 = _require_digest(_read_attr(backend, "loaded_sha256"))
    method = _read_attr(backend, method_name)
    if (
        model_id != manifest.model_id
        or revision != manifest.revision
        or calibration_report_sha256 != manifest.calibration_report_sha256
        or loaded_sha256 != receipt.loaded_sha256
        or not callable(method)
    ):
        raise LocalInferenceBindingError()
    _reject_external_surfaces(backend)
    return cast(Callable[[bytes], object], method)


def _new_verified_capability(
    *,
    lease: _LocalArtifactLease,
    model_id: str,
    revision: str,
    calibration_report_sha256: str,
    frame_bytes: int,
    frame_label: str,
    method: Callable[[bytes], object],
) -> VerifiedLocalInferenceCapability:
    capability = object.__new__(VerifiedLocalInferenceCapability)
    object.__setattr__(capability, "_lease", lease)
    object.__setattr__(capability, "_token", _CAPABILITY_TOKEN)
    object.__setattr__(capability, "model_id", model_id)
    object.__setattr__(capability, "revision", revision)
    object.__setattr__(capability, "calibration_report_sha256", calibration_report_sha256)
    object.__setattr__(capability, "frame_bytes", frame_bytes)
    object.__setattr__(capability, "frame_label", frame_label)
    object.__setattr__(capability, "method", method)
    return capability


def _hash_exact_fd(descriptor: int, size: int, expected_sha256: str) -> None:
    digest = hashlib.sha256()
    offset = 0
    while offset < size:
        chunk = os.pread(descriptor, min(1_048_576, size - offset), offset)
        if not chunk:
            raise LocalInferenceBindingError()
        digest.update(chunk)
        offset += len(chunk)
    if offset != size or digest.hexdigest() != expected_sha256:
        raise LocalInferenceBindingError()


def _read_attr(source: object, name: str) -> object:
    value: object = _MISSING
    try:
        value = getattr(source, name)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None
    if value is _MISSING:
        raise LocalInferenceBindingError()
    return value


def _read_optional_attr(source: object, name: str) -> object:
    try:
        return getattr(source, name, None)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None


def _reject_external_surfaces(source: object) -> None:
    if callable(_read_optional_attr(source, "download")):
        raise LocalInferenceBindingError()
    if callable(_read_optional_attr(source, "download_model")):
        raise LocalInferenceBindingError()
    if _read_optional_attr(source, "cloud_endpoint") is not None:
        raise LocalInferenceBindingError()
    runtime_download = _read_optional_attr(source, "runtime_download")
    if runtime_download is not None and runtime_download is not False:
        raise LocalInferenceBindingError()


def _require_model_id(value: object) -> str:
    if type(value) is not str or _MODEL_ID.fullmatch(value) is None:
        raise LocalInferenceBindingError()
    return value


def _require_revision(value: object) -> str:
    if type(value) is not str or _REVISION.fullmatch(value) is None:
        raise LocalInferenceBindingError()
    return value


def _require_digest(value: object) -> str:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise LocalInferenceBindingError()
    return value


def _epoch_seconds() -> int:
    return int(time.time())


def _has_valid_capability_token(capability: VerifiedLocalInferenceCapability) -> bool:
    try:
        return capability._token is _CAPABILITY_TOKEN
    except AttributeError:
        return False


class _BaseLocalInferenceAdapter:
    __slots__ = ("_capability",)

    def __init__(
        self,
        capability: object,
        *,
        expected_model_id: str,
        expected_frame_bytes: int,
        frame_label: str,
        unexpected: tuple[object, ...],
    ) -> None:
        if (
            unexpected
            or type(capability) is not VerifiedLocalInferenceCapability
            or not _has_valid_capability_token(capability)
            or capability.model_id != expected_model_id
            or capability.frame_bytes != expected_frame_bytes
            or capability.frame_label != frame_label
            or capability.activated is not True
        ):
            raise LocalInferenceBindingError()
        self._capability = capability

    @property
    def model_id(self) -> str:
        return self._capability.model_id

    @property
    def revision(self) -> str:
        return self._capability.revision

    @property
    def activated(self) -> bool:
        return self._capability.activated

    @property
    def runtime_download(self) -> bool:
        return False

    @property
    def calibration_report_sha256(self) -> str:
        return self._capability.calibration_report_sha256

    def _infer(self, frame: bytes) -> object:
        if type(frame) is not bytes:
            raise TypeError(self._capability.frame_label)
        if len(frame) != self._capability.frame_bytes:
            raise ValueError(self._capability.frame_label)
        if self.activated is not True:
            raise LocalInferenceRuntimeUnavailable()
        failed = False
        result: object = None
        try:
            result = self._capability.method(frame)
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            failed = True
        if failed:
            raise LocalInferenceRuntimeUnavailable()
        return result


class LocalWakeInferenceAdapter(_BaseLocalInferenceAdapter):
    def __init__(
        self,
        capability: object,
        *unexpected: object,
    ) -> None:
        super().__init__(
            capability,
            expected_model_id=HELLO_WAKE_MODEL_ID,
            expected_frame_bytes=WAKE_FRAME_BYTES,
            frame_label="wake-frame-contract",
            unexpected=unexpected,
        )

    def infer_score(self, frame: bytes) -> float:
        return cast(float, self._infer(frame))


class LocalStopInferenceAdapter(_BaseLocalInferenceAdapter):
    def __init__(
        self,
        capability: object,
        *unexpected: object,
    ) -> None:
        super().__init__(
            capability,
            expected_model_id=STOP_KEYWORD_MODEL_ID,
            expected_frame_bytes=WAKE_FRAME_BYTES,
            frame_label="stop-frame-contract",
            unexpected=unexpected,
        )

    def infer_score(self, frame: bytes) -> float:
        return cast(float, self._infer(frame))


class LocalVadInferenceAdapter(_BaseLocalInferenceAdapter):
    def __init__(
        self,
        capability: object,
        *unexpected: object,
        expected_model_id: str,
    ) -> None:
        super().__init__(
            capability,
            expected_model_id=expected_model_id,
            expected_frame_bytes=VAD_FRAME_BYTES,
            frame_label="vad-frame-contract",
            unexpected=unexpected,
        )

    def infer_voice_score(self, frame: bytes) -> int:
        return cast(int, self._infer(frame))


__all__ = [
    "CALIBRATION_REPORT_PATH",
    "RUNTIME_RECEIPT_DOMAIN",
    "LocalInferenceBindingError",
    "LocalInferenceRuntimeUnavailable",
    "LocalInferenceScoreMethodName",
    "LocalStopInferenceAdapter",
    "LocalVadInferenceAdapter",
    "LocalWakeInferenceAdapter",
    "VerifiedLocalInferenceCapability",
    "load_verified_local_inference_capability",
]
