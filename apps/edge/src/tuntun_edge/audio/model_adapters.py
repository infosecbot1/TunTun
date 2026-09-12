"""Fail-closed Edge-local inference adapter contracts for detector protocols.

The production loader only accepts a signed installed-state binding for the governed local ONNX
runtime. Test helper seams remain private and caller supplied runtime/backend objects are rejected
by the public loader.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import importlib
import json
import math
import os
import re
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, Protocol, cast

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
LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN: Final = "tuntun.local-inference-active.v1"
LOCAL_INFERENCE_MANIFEST_DOMAIN: Final = "tuntun.local-inference-manifest.v1"
LOCAL_VAD_MODEL_ID: Final = "vad-local-v1"

LocalInferenceScoreMethodName = Literal["infer_score", "infer_voice_score"]

_FIXED_LOCAL_INFERENCE_ROOT: Path = Path("/opt/tuntun/edge/local-inference")
_ACTIVE_CONFIG_RELATIVE_PATH: Final = "state/active-local-inference.json"
_TRUST_KEY_RELATIVE_PATH: Final = "trust/local-inference-ed25519.pub"
_MANIFEST_RELATIVE_PATH: Final = "manifests/local-inference-manifest.json"
_MAX_ACTIVE_CONFIG_BYTES: Final = 8_192
_MAX_MANIFEST_BYTES: Final = 65_536
_MAX_PUBLIC_KEY_BYTES: Final = 32
_MAX_MODEL_FILE_BYTES: Final = 32 * 1024 * 1024
_MAX_TOTAL_MODEL_BYTES: Final = 256 * 1024 * 1024
_JCS_MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991
_GOVERNED_ONNX_RUNTIME_NAME: Final = "tuntun.governed-onnx-local-runtime.v1"
_GOVERNED_ONNX_RUNTIME_VERSION: Final = "onnxruntime==1.23.2"
_GOVERNED_NUMPY_RUNTIME_VERSION: Final = "numpy==2.4.0"
_GOVERNED_ONNX_RUNTIME_MODULE: Final = "tuntun_edge.audio.model_adapters"
_GOVERNED_ONNX_RUNTIME_FACTORY: Final = "_load_governed_onnx_local_runtime"
_OPENWAKEWORD_ONNX_PIPELINE_SCHEMA: Final = "tuntun.openwakeword-onnx-pipeline.v1"
_SILERO_VAD_ONNX_STATEFUL_SCHEMA: Final = "tuntun.silero-vad-onnx-stateful.v1"
_MAX_CALIBRATION_REPORT_BYTES: Final = 8_192
_GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256: Final = hashlib.sha256(
    b"tuntun.governed-onnx-local-runtime.v1\0"
    b"tuntun_edge.audio.model_adapters\0"
    b"_load_governed_onnx_local_runtime\0"
    b"onnxruntime==1.23.2\0"
    b"numpy==2.4.0\0"
    b"schema=tuntun.openwakeword-onnx-pipeline.v1:raw-context=480:"
    b"melspec=1760-to-8x32:mel-window=76x32:embedding-input=1x76x32x1\0"
    b"schema=tuntun.silero-vad-onnx-stateful.v1:resettable",
).hexdigest()
_ONNX_IO_NAME: Final = re.compile(r"^[A-Za-z_][A-Za-z0-9_./:-]{0,127}$")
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


class _NumpyArrayLike(Protocol):
    def astype(self, dtype: object) -> _NumpyArrayLike: ...

    def reshape(self, rows: int, columns: int) -> _NumpyArrayLike: ...

    def __getitem__(self, key: object) -> _NumpyArrayLike: ...

    def __setitem__(self, key: object, value: object) -> None: ...

    def __add__(self, addend: float) -> _NumpyArrayLike: ...

    def __truediv__(self, scale: float) -> _NumpyArrayLike: ...

    def fill(self, value: object) -> None: ...


class _NumpyModule(Protocol):
    int16: object
    int64: object
    float32: object

    def array(self, value: object, *, dtype: object) -> object: ...

    def frombuffer(self, buffer: bytes, *, dtype: object) -> _NumpyArrayLike: ...

    def ones(self, shape: tuple[int, ...], *, dtype: object) -> _NumpyArrayLike: ...

    def zeros(self, shape: tuple[int, ...], *, dtype: object) -> _NumpyArrayLike: ...


class _OnnxSession(Protocol):
    def run(self, output_names: object, inputs: dict[str, object]) -> object: ...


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


@dataclass(frozen=True, slots=True)
class LocalInferenceCapabilities:
    """Sealed capabilities loaded from the fixed production local-inference installation."""

    wake: VerifiedLocalInferenceCapability
    stop: VerifiedLocalInferenceCapability
    vad: VerifiedLocalInferenceCapability
    state_generation: int
    manifest_sha256: str
    runtime_inventory_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.wake) is not VerifiedLocalInferenceCapability
            or type(self.stop) is not VerifiedLocalInferenceCapability
            or type(self.vad) is not VerifiedLocalInferenceCapability
            or type(self.state_generation) is not int
            or not 1 <= self.state_generation <= _JCS_MAX_SAFE_INTEGER
            or type(self.manifest_sha256) is not str
            or _DIGEST.fullmatch(self.manifest_sha256) is None
            or type(self.runtime_inventory_sha256) is not str
            or _DIGEST.fullmatch(self.runtime_inventory_sha256) is None
        ):
            raise LocalInferenceBindingError()


@dataclass(frozen=True, slots=True)
class _SecureFileRead:
    path: Path
    device: int
    inode: int
    size: int
    modified_ns: int
    changed_ns: int
    sha256: str
    data: bytes


@dataclass(frozen=True, slots=True)
class _SignedEnvelope:
    raw_sha256: str
    body: dict[str, object]
    signature: bytes


@dataclass(frozen=True, slots=True)
class _ActiveLocalInferenceConfig:
    generation: int
    manifest_path: str
    manifest_sha256: str
    trust_key_path: str
    trust_key_sha256: str


@dataclass(frozen=True, slots=True)
class _LocalRuntimeSpec:
    name: str
    version: str
    import_module: str
    factory: str
    inventory_sha256: str


@dataclass(frozen=True, slots=True)
class _ProductionModelBinding:
    model_id: str
    revision: str
    purpose: Literal["wake", "stop", "vad"]
    method_name: LocalInferenceScoreMethodName
    frame_bytes: int
    frame_label: str
    calibration_report_sha256: str
    loaded_sha256: str
    files: tuple[_LocalInferenceModelFile, ...]


@dataclass(frozen=True, slots=True)
class _ProductionManifest:
    generation: int
    runtime: _LocalRuntimeSpec
    models: tuple[_ProductionModelBinding, ...]
    raw_sha256: str


@dataclass(frozen=True, slots=True)
class _LoadedArtifactBundle:
    lease: _LocalArtifactLease
    files: tuple[tuple[str, bytes], ...]
    loaded_sha256: str


@dataclass(frozen=True, slots=True)
class _GovernedOnnxCalibration:
    input_name: str
    output_name: str
    method_name: LocalInferenceScoreMethodName
    frame_bytes: int


@dataclass(frozen=True, slots=True)
class _OpenWakeWordMelspectrogramProfile:
    path: str
    input_name: str
    output_index: int
    pcm_input_samples: int
    mel_increment_frames: int
    mel_frames: int
    mel_bins: int
    mel_transform_divide: float
    mel_transform_add: float


@dataclass(frozen=True, slots=True)
class _OpenWakeWordEmbeddingProfile:
    path: str
    input_name: str
    output_index: int
    input_shape: tuple[int, int, int, int]
    embedding_dim: int


@dataclass(frozen=True, slots=True)
class _OpenWakeWordClassifierProfile:
    path: str
    input_name: str
    output_index: int
    feature_frames: int
    positive_output_index: int


@dataclass(frozen=True, slots=True)
class _OpenWakeWordPipelineProfile:
    method_name: Literal["infer_score"]
    sample_rate_hz: int
    pcm_frame_samples: int
    pcm_frame_bytes: int
    raw_context_samples: int
    melspectrogram_model: _OpenWakeWordMelspectrogramProfile
    embedding_model: _OpenWakeWordEmbeddingProfile
    classifier_model: _OpenWakeWordClassifierProfile
    initial_zero_prediction_frames: int


@dataclass(frozen=True, slots=True)
class _SileroVadModelProfile:
    path: str
    input_name: str
    state_input_name: str
    sample_rate_input_name: str
    output_name: str
    state_output_name: str


@dataclass(frozen=True, slots=True)
class _SileroVadStatefulProfile:
    method_name: Literal["infer_voice_score"]
    sample_rate_hz: int
    pcm_window_samples: int
    pcm_window_bytes: int
    context_samples: int
    state_shape: tuple[int, int, int]
    model: _SileroVadModelProfile


_LOCAL_RUNTIME_ALLOWLIST: Final = {
    _GOVERNED_ONNX_RUNTIME_NAME: _LocalRuntimeSpec(
        name=_GOVERNED_ONNX_RUNTIME_NAME,
        version=_GOVERNED_ONNX_RUNTIME_VERSION,
        import_module=_GOVERNED_ONNX_RUNTIME_MODULE,
        factory=_GOVERNED_ONNX_RUNTIME_FACTORY,
        inventory_sha256=_GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    )
}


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

    def __init__(self, files: tuple[tuple[Path, int, int, int, int, int, str], ...]) -> None:
        self._files = files

    @property
    def all_files_verified(self) -> bool:
        for path, device, inode, size, modified_ns, changed_ns, sha256 in self._files:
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
                    or metadata.st_mtime_ns != modified_ns
                    or metadata.st_ctime_ns != changed_ns
                ):
                    return False
                _hash_exact_fd(descriptor, size, sha256)
            except (OSError, PermissionError, ValueError, LocalInferenceBindingError):
                return False
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
        return True

    @property
    def metadata_unchanged(self) -> bool:
        for path, device, inode, size, modified_ns, changed_ns, _sha256 in self._files:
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
                    or metadata.st_mtime_ns != modified_ns
                    or metadata.st_ctime_ns != changed_ns
                ):
                    return False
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
    reset: Callable[[], object]
    revision: str

    __slots__ = (
        "_lease",
        "_token",
        "calibration_report_sha256",
        "frame_bytes",
        "frame_label",
        "method",
        "model_id",
        "reset",
        "revision",
    )

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise LocalInferenceBindingError()

    @property
    def activated(self) -> bool:
        return self._lease.all_files_verified


def load_verified_local_inference_capability(
    *args: object,
    model_id: str | None = None,
    purpose: Literal["wake", "stop", "vad"] | None = None,
    **kwargs: object,
) -> VerifiedLocalInferenceCapability:
    """Load one sealed capability from the fixed owner-installed local inference root.

    The production entrypoint intentionally accepts no root, manifest, trust key, receipt verifier,
    backend, or runtime object from the caller. Those are discovered from the fixed installation
    and verified before model bytes are handed to an allowlisted local runtime.
    """

    if args or kwargs or type(model_id) is not str or purpose not in {"wake", "stop", "vad"}:
        raise LocalInferenceBindingError()
    capabilities = load_verified_local_inference_capabilities()
    if purpose == "wake" and model_id == capabilities.wake.model_id:
        return capabilities.wake
    if purpose == "stop" and model_id == capabilities.stop.model_id:
        return capabilities.stop
    if purpose == "vad" and model_id == capabilities.vad.model_id:
        return capabilities.vad
    raise LocalInferenceBindingError()


def load_verified_local_inference_capabilities(
    *args: object,
    **kwargs: object,
) -> LocalInferenceCapabilities:
    if args or kwargs:
        raise LocalInferenceBindingError()
    try:
        return _load_verified_local_inference_capabilities_from_fixed_root()
    except LocalInferenceBindingError:
        raise
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None


def _load_verified_local_inference_capabilities_from_fixed_root() -> LocalInferenceCapabilities:
    root = _require_fixed_install_root()
    active = _read_active_config(root)
    manifest = _read_production_manifest(root, active)
    if manifest.generation != active.generation or manifest.raw_sha256 != active.manifest_sha256:
        raise LocalInferenceBindingError()
    bindings = {binding.purpose: binding for binding in manifest.models}
    if set(bindings) != {"wake", "stop", "vad"}:
        raise LocalInferenceBindingError()
    wake = _load_production_capability(
        root=root,
        runtime=manifest.runtime,
        binding=bindings["wake"],
    )
    stop = _load_production_capability(
        root=root,
        runtime=manifest.runtime,
        binding=bindings["stop"],
    )
    vad = _load_production_capability(
        root=root,
        runtime=manifest.runtime,
        binding=bindings["vad"],
    )
    revalidated = _read_active_config(root)
    if (
        revalidated.generation != active.generation
        or revalidated.manifest_sha256 != active.manifest_sha256
        or revalidated.trust_key_sha256 != active.trust_key_sha256
    ):
        raise LocalInferenceBindingError()
    return LocalInferenceCapabilities(
        wake=wake,
        stop=stop,
        vad=vad,
        state_generation=active.generation,
        manifest_sha256=active.manifest_sha256,
        runtime_inventory_sha256=manifest.runtime.inventory_sha256,
    )


def _require_fixed_install_root() -> Path:
    root = _absolute_lexical_path(_FIXED_LOCAL_INFERENCE_ROOT)
    _require_secure_directory(root)
    return root


def _read_active_config(root: Path) -> _ActiveLocalInferenceConfig:
    active_file = _read_secure_relative_file(
        root,
        _ACTIVE_CONFIG_RELATIVE_PATH,
        max_bytes=_MAX_ACTIVE_CONFIG_BYTES,
    )
    envelope = _parse_signed_envelope(
        active_file.data,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    )
    unsigned_body = envelope.body
    trust_key_path = _require_exact_relative_path(
        _read_required_string(unsigned_body, "trust_key_path"),
        expected=_TRUST_KEY_RELATIVE_PATH,
    )
    trust_key = _read_secure_relative_file(
        root,
        trust_key_path,
        max_bytes=_MAX_PUBLIC_KEY_BYTES,
        exact_size=_MAX_PUBLIC_KEY_BYTES,
    )
    trust_key_sha256 = _read_required_digest(unsigned_body, "trust_key_sha256")
    if not hmac.compare_digest(trust_key.sha256, trust_key_sha256):
        raise LocalInferenceBindingError()
    _verify_signed_envelope(
        envelope,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        public_key_bytes=trust_key.data,
    )
    return _active_config_from_body(envelope.body)


def _active_config_from_body(body: dict[str, object]) -> _ActiveLocalInferenceConfig:
    _require_exact_keys(
        body,
        ("generation", "manifest_path", "manifest_sha256", "trust_key_path", "trust_key_sha256"),
    )
    manifest_path = _require_exact_relative_path(
        _read_required_string(body, "manifest_path"),
        expected=_MANIFEST_RELATIVE_PATH,
    )
    trust_key_path = _require_exact_relative_path(
        _read_required_string(body, "trust_key_path"),
        expected=_TRUST_KEY_RELATIVE_PATH,
    )
    return _ActiveLocalInferenceConfig(
        generation=_read_required_generation(body, "generation"),
        manifest_path=manifest_path,
        manifest_sha256=_read_required_digest(body, "manifest_sha256"),
        trust_key_path=trust_key_path,
        trust_key_sha256=_read_required_digest(body, "trust_key_sha256"),
    )


def _read_production_manifest(
    root: Path,
    active: _ActiveLocalInferenceConfig,
) -> _ProductionManifest:
    trust_key = _read_secure_relative_file(
        root,
        active.trust_key_path,
        max_bytes=_MAX_PUBLIC_KEY_BYTES,
        exact_size=_MAX_PUBLIC_KEY_BYTES,
        expected_sha256=active.trust_key_sha256,
    )
    manifest_file = _read_secure_relative_file(
        root,
        active.manifest_path,
        max_bytes=_MAX_MANIFEST_BYTES,
        expected_sha256=active.manifest_sha256,
    )
    envelope = _parse_signed_envelope(
        manifest_file.data,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
    )
    _verify_signed_envelope(
        envelope,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        public_key_bytes=trust_key.data,
    )
    body = envelope.body
    _require_exact_keys(body, ("generation", "models", "runtime"))
    generation = _read_required_generation(body, "generation")
    runtime = _runtime_spec_from_body(_read_required_mapping(body, "runtime"))
    models = _models_from_body(_read_required_sequence(body, "models"))
    return _ProductionManifest(
        generation=generation,
        runtime=runtime,
        models=models,
        raw_sha256=manifest_file.sha256,
    )


def _runtime_spec_from_body(body: dict[str, object]) -> _LocalRuntimeSpec:
    _require_exact_keys(
        body,
        ("factory", "import_module", "inventory_sha256", "name", "runtime_download", "version"),
    )
    name = _read_required_string(body, "name")
    version = _read_required_string(body, "version")
    import_module = _read_required_string(body, "import_module")
    factory = _read_required_string(body, "factory")
    inventory_sha256 = _read_required_digest(body, "inventory_sha256")
    if body.get("runtime_download") is not False:
        raise LocalInferenceBindingError()
    allowed = _LOCAL_RUNTIME_ALLOWLIST.get(name)
    if (
        allowed is None
        or version != allowed.version
        or import_module != allowed.import_module
        or factory != allowed.factory
        or not hmac.compare_digest(inventory_sha256, allowed.inventory_sha256)
    ):
        raise LocalInferenceBindingError()
    return allowed


def _models_from_body(values: tuple[object, ...]) -> tuple[_ProductionModelBinding, ...]:
    if len(values) != 3:
        raise LocalInferenceBindingError()
    models = tuple(_model_binding_from_body(value) for value in values)
    identities = tuple((model.purpose, model.model_id) for model in models)
    if len(set(identities)) != len(identities):
        raise LocalInferenceBindingError()
    expected = {
        ("wake", HELLO_WAKE_MODEL_ID),
        ("stop", STOP_KEYWORD_MODEL_ID),
        ("vad", LOCAL_VAD_MODEL_ID),
    }
    if set(identities) != expected:
        raise LocalInferenceBindingError()
    return models


def _model_binding_from_body(value: object) -> _ProductionModelBinding:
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
    frame_label = _read_required_string(body, "frame_label")
    frame_bytes = _read_required_int(body, "frame_bytes")
    if purpose == "wake":
        expected = (HELLO_WAKE_MODEL_ID, "infer_score", WAKE_FRAME_BYTES, "wake-frame-contract")
    elif purpose == "stop":
        expected = (STOP_KEYWORD_MODEL_ID, "infer_score", WAKE_FRAME_BYTES, "stop-frame-contract")
    elif purpose == "vad":
        expected = (LOCAL_VAD_MODEL_ID, "infer_voice_score", VAD_FRAME_BYTES, "vad-frame-contract")
    else:
        raise LocalInferenceBindingError()
    model_id = _read_required_string(body, "model_id")
    if (model_id, method_name, frame_bytes, frame_label) != expected:
        raise LocalInferenceBindingError()
    files = tuple(_model_file_from_body(item) for item in _read_required_sequence(body, "files"))
    manifest = _LocalInferenceModelManifest(
        model_id=model_id,
        revision=_read_required_string(body, "revision"),
        runtime_download=False,
        calibration_report_sha256=_read_required_digest(body, "calibration_report_sha256"),
        files=files,
    )
    return _ProductionModelBinding(
        model_id=manifest.model_id,
        revision=manifest.revision,
        purpose=cast(Literal["wake", "stop", "vad"], purpose),
        method_name=cast(LocalInferenceScoreMethodName, method_name),
        frame_bytes=frame_bytes,
        frame_label=frame_label,
        calibration_report_sha256=manifest.calibration_report_sha256,
        loaded_sha256=_read_required_digest(body, "loaded_sha256"),
        files=manifest.files,
    )


def _model_file_from_body(value: object) -> _LocalInferenceModelFile:
    body = _require_mapping(value)
    _require_exact_keys(body, ("path", "sha256", "size"))
    return _LocalInferenceModelFile(
        path=_read_required_string(body, "path"),
        size=_read_required_int(body, "size"),
        sha256=_read_required_digest(body, "sha256"),
    )


def _load_production_capability(
    *,
    root: Path,
    runtime: _LocalRuntimeSpec,
    binding: _ProductionModelBinding,
) -> VerifiedLocalInferenceCapability:
    artifacts = _read_model_artifacts(root=root, binding=binding)
    backend = _load_allowlisted_runtime_backend(
        runtime=runtime,
        binding=binding,
        artifacts=artifacts,
    )
    method, reset = _capture_backend_methods_from_manifest_backend(
        backend,
        binding=binding,
    )
    return _new_verified_capability(
        lease=artifacts.lease,
        model_id=binding.model_id,
        revision=binding.revision,
        calibration_report_sha256=binding.calibration_report_sha256,
        frame_bytes=binding.frame_bytes,
        frame_label=binding.frame_label,
        method=method,
        reset=reset,
    )


def _read_model_artifacts(
    *,
    root: Path,
    binding: _ProductionModelBinding,
) -> _LoadedArtifactBundle:
    lease_files: list[tuple[Path, int, int, int, int, int, str]] = []
    loaded_files: list[tuple[str, bytes]] = []
    total = 0
    for item in binding.files:
        if item.size > _MAX_MODEL_FILE_BYTES:
            raise LocalInferenceBindingError()
        relative_path = f"models/{binding.model_id}/{binding.revision}/{item.path}"
        read = _read_secure_relative_file(
            root,
            relative_path,
            max_bytes=_MAX_MODEL_FILE_BYTES,
            exact_size=item.size,
            expected_sha256=item.sha256,
        )
        total += read.size
        if total > _MAX_TOTAL_MODEL_BYTES:
            raise LocalInferenceBindingError()
        lease_files.append(
            (
                read.path,
                read.device,
                read.inode,
                read.size,
                read.modified_ns,
                read.changed_ns,
                read.sha256,
            )
        )
        loaded_files.append((item.path, read.data))
    loaded_sha256 = hashlib.sha256(b"".join(data for _path, data in loaded_files)).hexdigest()
    if not hmac.compare_digest(loaded_sha256, binding.loaded_sha256):
        raise LocalInferenceBindingError()
    return _LoadedArtifactBundle(
        lease=_LocalArtifactLease(tuple(lease_files)),
        files=tuple(loaded_files),
        loaded_sha256=loaded_sha256,
    )


def _load_allowlisted_runtime_backend(
    *,
    runtime: _LocalRuntimeSpec,
    binding: _ProductionModelBinding,
    artifacts: _LoadedArtifactBundle,
) -> object:
    allowed = _LOCAL_RUNTIME_ALLOWLIST.get(runtime.name)
    if allowed != runtime:
        raise LocalInferenceBindingError()
    try:
        module = importlib.import_module(runtime.import_module)
        factory = getattr(module, runtime.factory)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None
    if not callable(factory):
        raise LocalInferenceBindingError()
    try:
        return factory(
            model_id=binding.model_id,
            revision=binding.revision,
            calibration_report_sha256=binding.calibration_report_sha256,
            loaded_sha256=artifacts.loaded_sha256,
            method_name=binding.method_name,
            files=artifacts.files,
        )
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None


def _capture_backend_methods_from_manifest_backend(
    backend: object,
    *,
    binding: _ProductionModelBinding,
) -> tuple[Callable[[bytes], object], Callable[[], object]]:
    model_id = _require_model_id(_read_attr(backend, "model_id"))
    revision = _require_revision(_read_attr(backend, "revision"))
    calibration_report_sha256 = _require_digest(
        _read_attr(backend, "calibration_report_sha256"),
    )
    loaded_sha256 = _require_digest(_read_attr(backend, "loaded_sha256"))
    method = _read_attr(backend, binding.method_name)
    reset = _read_attr(backend, "reset")
    if (
        model_id != binding.model_id
        or revision != binding.revision
        or calibration_report_sha256 != binding.calibration_report_sha256
        or loaded_sha256 != binding.loaded_sha256
        or not callable(method)
        or not callable(reset)
    ):
        raise LocalInferenceBindingError()
    _reject_external_surfaces(backend)
    return cast(Callable[[bytes], object], method), cast(Callable[[], object], reset)


def _load_governed_onnx_local_runtime(
    *,
    model_id: str,
    revision: str,
    calibration_report_sha256: str,
    loaded_sha256: str,
    method_name: LocalInferenceScoreMethodName,
    files: tuple[tuple[str, bytes], ...],
) -> object:
    return _GovernedOnnxLocalRuntime(
        model_id=model_id,
        revision=revision,
        calibration_report_sha256=calibration_report_sha256,
        loaded_sha256=loaded_sha256,
        method_name=method_name,
        files=files,
    )


class _GovernedOnnxLocalRuntime:
    __slots__ = (
        "_runtime",
        "calibration_report_sha256",
        "loaded_sha256",
        "model_id",
        "revision",
        "runtime_download",
    )

    def __init__(
        self,
        *,
        model_id: str,
        revision: str,
        calibration_report_sha256: str,
        loaded_sha256: str,
        method_name: LocalInferenceScoreMethodName,
        files: tuple[tuple[str, bytes], ...],
    ) -> None:
        self.model_id = model_id
        self.revision = revision
        self.calibration_report_sha256 = calibration_report_sha256
        self.loaded_sha256 = loaded_sha256
        self.runtime_download = False
        self._runtime = _load_governed_onnx_profile_runtime(
            model_id=model_id,
            method_name=method_name,
            files=files,
        )

    def infer_score(self, frame: bytes) -> float:
        method = getattr(self._runtime, "infer_score", None)
        if not callable(method):
            raise LocalInferenceRuntimeUnavailable()
        return cast(float, method(frame))

    def infer_voice_score(self, frame: bytes) -> int:
        method = getattr(self._runtime, "infer_voice_score", None)
        if not callable(method):
            raise LocalInferenceRuntimeUnavailable()
        return cast(int, method(frame))

    def reset(self) -> None:
        method = getattr(self._runtime, "reset", None)
        if not callable(method):
            raise LocalInferenceRuntimeUnavailable()
        method()


def _load_governed_onnx_profile_runtime(
    *,
    model_id: str,
    method_name: LocalInferenceScoreMethodName,
    files: tuple[tuple[str, bytes], ...],
) -> object:
    profile = _governed_onnx_calibration(
        model_id=model_id,
        files=files,
        method_name=method_name,
    )
    artifacts = _artifact_data_by_path(files)
    numpy = _load_pinned_numpy_module()
    if type(profile) is _OpenWakeWordPipelineProfile:
        return _OpenWakeWordOnnxPipelineRuntime(profile=profile, artifacts=artifacts, numpy=numpy)
    if type(profile) is _SileroVadStatefulProfile:
        return _SileroVadOnnxStatefulRuntime(profile=profile, artifacts=artifacts, numpy=numpy)
    raise LocalInferenceBindingError()


class _OpenWakeWordOnnxPipelineRuntime:
    __slots__ = (
        "_classifier_session",
        "_embedding_session",
        "_feature_history",
        "_mel_history",
        "_melspectrogram_session",
        "_numpy",
        "_prediction_frames",
        "_profile",
        "_raw_context",
        "_raw_context_bytes",
    )

    def __init__(
        self,
        *,
        profile: _OpenWakeWordPipelineProfile,
        artifacts: dict[str, bytes],
        numpy: _NumpyModule,
    ) -> None:
        self._profile = profile
        self._numpy = numpy
        self._melspectrogram_session = _new_pinned_onnx_session(
            artifacts[profile.melspectrogram_model.path],
        )
        self._embedding_session = _new_pinned_onnx_session(artifacts[profile.embedding_model.path])
        self._classifier_session = _new_pinned_onnx_session(
            artifacts[profile.classifier_model.path],
        )
        self._raw_context_bytes = profile.raw_context_samples * 2
        self._raw_context = bytearray(self._raw_context_bytes)
        self._mel_history: list[_NumpyArrayLike] = []
        self._feature_history: list[object] = []
        self._prediction_frames = 0

    def infer_score(self, frame: bytes) -> float:
        if type(frame) is not bytes or len(frame) != self._profile.pcm_frame_bytes:
            raise LocalInferenceRuntimeUnavailable()
        transient_arrays: list[object] = []
        candidate_state_arrays: list[object] = []
        try:
            raw_input = bytes(self._raw_context) + frame
            pcm = _pcm16_bytes_to_signed_float_array(
                self._numpy,
                raw_input,
                self._profile.melspectrogram_model.pcm_input_samples,
            )
            transient_arrays.append(pcm)
            mel_output = _select_onnx_output(
                self._melspectrogram_session.run(
                    None,
                    {self._profile.melspectrogram_model.input_name: pcm},
                ),
                index=self._profile.melspectrogram_model.output_index,
            )
            transient_arrays.append(mel_output)
            _require_shape(
                mel_output,
                (
                    1,
                    self._profile.melspectrogram_model.mel_increment_frames,
                    self._profile.melspectrogram_model.mel_bins,
                ),
            )
            mel_scaled = (
                cast(_NumpyArrayLike, mel_output)
                / self._profile.melspectrogram_model.mel_transform_divide
            )
            transient_arrays.append(mel_scaled)
            mel_increment = mel_scaled + self._profile.melspectrogram_model.mel_transform_add
            candidate_state_arrays.append(mel_increment)
            candidate_mel_history, evicted_mel_history = self._candidate_mel_history(
                mel_increment,
            )
            mel_window = self._mel_window(candidate_mel_history)
            transient_arrays.append(mel_window)
            embedding_output = _select_onnx_output(
                self._embedding_session.run(
                    None,
                    {self._profile.embedding_model.input_name: mel_window},
                ),
                index=self._profile.embedding_model.output_index,
            )
            candidate_state_arrays.append(embedding_output)
            _require_shape(embedding_output, (1, self._profile.embedding_model.embedding_dim))
            candidate_feature_history, evicted_feature_history = self._candidate_feature_history(
                embedding_output,
            )
            history = self._classifier_feature_history(candidate_feature_history)
            transient_arrays.append(history)
            classifier_output = _select_onnx_output(
                self._classifier_session.run(
                    None,
                    {self._profile.classifier_model.input_name: history},
                ),
                index=self._profile.classifier_model.output_index,
            )
            transient_arrays.append(classifier_output)
            probability = _require_probability_at_index(
                classifier_output,
                index=self._profile.classifier_model.positive_output_index,
            )
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(evicted_mel_history)
            _wipe_runtime_values(evicted_feature_history)
            self._raw_context[:] = frame[-self._raw_context_bytes :]
            self._mel_history = candidate_mel_history
            self._feature_history = candidate_feature_history
            self._prediction_frames += 1
            if self._prediction_frames <= self._profile.initial_zero_prediction_frames:
                return 0.0
            return probability
        except LocalInferenceRuntimeUnavailable:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_state_arrays)
            self.reset()
            raise
        except _CONTROL_FLOW_ERRORS:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_state_arrays)
            self.reset()
            raise
        except BaseException:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_state_arrays)
            self.reset()
            raise LocalInferenceRuntimeUnavailable() from None

    def reset(self) -> None:
        _wipe_bytearray(self._raw_context)
        self._raw_context[:] = b"\x00" * self._raw_context_bytes
        _wipe_runtime_values(self._mel_history)
        self._mel_history.clear()
        _wipe_runtime_values(self._feature_history)
        self._feature_history.clear()
        self._prediction_frames = 0

    def _candidate_mel_history(
        self,
        mel_increment: _NumpyArrayLike,
    ) -> tuple[list[_NumpyArrayLike], list[_NumpyArrayLike]]:
        max_chunks = (
            self._profile.melspectrogram_model.mel_frames
            + self._profile.melspectrogram_model.mel_increment_frames
            - 1
        ) // self._profile.melspectrogram_model.mel_increment_frames
        history = [*self._mel_history, mel_increment]
        evicted: list[_NumpyArrayLike] = []
        if len(history) > max_chunks:
            evicted = history[: len(history) - max_chunks]
            history = history[len(history) - max_chunks :]
        return history, evicted

    def _candidate_feature_history(self, embedding: object) -> tuple[list[object], list[object]]:
        history = [*self._feature_history, embedding]
        evicted: list[object] = []
        if len(history) > self._profile.classifier_model.feature_frames:
            evicted = history[: len(history) - self._profile.classifier_model.feature_frames]
            history = history[len(history) - self._profile.classifier_model.feature_frames :]
        return history, evicted

    def _mel_window(self, mel_history: list[_NumpyArrayLike]) -> _NumpyArrayLike:
        profile = self._profile.melspectrogram_model
        history = self._numpy.ones(
            self._profile.embedding_model.input_shape,
            dtype=self._numpy.float32,
        )
        total_frames = len(mel_history) * profile.mel_increment_frames
        cursor = max(profile.mel_frames - total_frames, 0)
        skip_frames = max(total_frames - profile.mel_frames, 0)
        for mel_increment in mel_history:
            chunk = mel_increment
            chunk_frames = profile.mel_increment_frames
            if skip_frames:
                if skip_frames >= profile.mel_increment_frames:
                    skip_frames -= profile.mel_increment_frames
                    continue
                chunk = _select_mel_increment_frames(mel_increment, skip_frames)
                chunk_frames -= skip_frames
                skip_frames = 0
            else:
                chunk = _select_mel_increment_frames(mel_increment, 0)
            _require_shape(chunk, (chunk_frames, profile.mel_bins))
            history[0, cursor : cursor + chunk_frames, :, 0] = chunk
            cursor += chunk_frames
        _require_shape(history, self._profile.embedding_model.input_shape)
        return history

    def _classifier_feature_history(self, feature_history: list[object]) -> _NumpyArrayLike:
        feature_frames = self._profile.classifier_model.feature_frames
        embedding_dim = self._profile.embedding_model.embedding_dim
        history = self._numpy.zeros((1, feature_frames, embedding_dim), dtype=self._numpy.float32)
        start = feature_frames - len(feature_history)
        for offset, embedding in enumerate(feature_history):
            features = _select_embedding_features(embedding, embedding_dim=embedding_dim)
            history[0, start + offset, :] = features
        return history


class _SileroVadOnnxStatefulRuntime:
    __slots__ = ("_context", "_context_bytes", "_numpy", "_profile", "_session", "_state")

    def __init__(
        self,
        *,
        profile: _SileroVadStatefulProfile,
        artifacts: dict[str, bytes],
        numpy: _NumpyModule,
    ) -> None:
        self._profile = profile
        self._numpy = numpy
        self._session = _new_pinned_onnx_session(artifacts[profile.model.path])
        self._context_bytes = profile.context_samples * 2
        self._context = bytearray(self._context_bytes)
        self._state = self._numpy.zeros(profile.state_shape, dtype=self._numpy.float32)

    def infer_voice_score(self, frame: bytes) -> int:
        if type(frame) is not bytes or len(frame) != self._profile.pcm_window_bytes:
            raise LocalInferenceRuntimeUnavailable()
        candidate_arrays: list[object] = []
        transient_arrays: list[object] = []
        try:
            audio = _pcm16_bytes_to_float_array(
                self._numpy,
                bytes(self._context) + frame,
                self._profile.context_samples + self._profile.pcm_window_samples,
            )
            transient_arrays.append(audio)
            outputs = self._session.run(
                [self._profile.model.output_name, self._profile.model.state_output_name],
                {
                    self._profile.model.input_name: audio,
                    self._profile.model.state_input_name: self._state,
                    self._profile.model.sample_rate_input_name: self._numpy.array(
                        self._profile.sample_rate_hz,
                        dtype=self._numpy.int64,
                    ),
                },
            )
            probability, next_state = _require_silero_outputs(outputs)
            transient_arrays.append(probability)
            candidate_arrays.append(next_state)
            _require_shape(next_state, self._profile.state_shape)
            score = int(round(_require_probability(probability) * 1_000_000))
            _wipe_runtime_values(transient_arrays)
            _wipe_array_like(self._state)
            self._state = cast(_NumpyArrayLike, next_state)
            self._context[:] = frame[-self._context_bytes :]
            return score
        except LocalInferenceRuntimeUnavailable:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_arrays)
            self.reset()
            raise
        except _CONTROL_FLOW_ERRORS:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_arrays)
            self.reset()
            raise
        except BaseException:
            _wipe_runtime_values(transient_arrays)
            _wipe_runtime_values(candidate_arrays)
            self.reset()
            raise LocalInferenceRuntimeUnavailable() from None

    def reset(self) -> None:
        _wipe_array_like(self._state)
        _wipe_bytearray(self._context)
        self._state = self._numpy.zeros(self._profile.state_shape, dtype=self._numpy.float32)
        self._context[:] = b"\x00" * self._context_bytes


def _governed_onnx_calibration(
    *,
    model_id: str,
    files: tuple[tuple[str, bytes], ...],
    method_name: LocalInferenceScoreMethodName,
) -> _OpenWakeWordPipelineProfile | _SileroVadStatefulProfile:
    calibration_files = tuple(data for path, data in files if path == CALIBRATION_REPORT_PATH)
    if len(calibration_files) != 1:
        raise LocalInferenceBindingError()
    value = _parse_canonical_json(calibration_files[0], max_bytes=_MAX_CALIBRATION_REPORT_BYTES)
    body = _require_mapping(value)
    schema_version = _read_required_string(body, "schema_version")
    if schema_version == _OPENWAKEWORD_ONNX_PIPELINE_SCHEMA:
        return _openwakeword_pipeline_profile(
            body=body,
            model_id=model_id,
            method_name=method_name,
            files=files,
        )
    if schema_version == _SILERO_VAD_ONNX_STATEFUL_SCHEMA:
        return _silero_vad_stateful_profile(
            body=body,
            model_id=model_id,
            method_name=method_name,
            files=files,
        )
    raise LocalInferenceBindingError()


def _openwakeword_pipeline_profile(
    *,
    body: dict[str, object],
    model_id: str,
    method_name: LocalInferenceScoreMethodName,
    files: tuple[tuple[str, bytes], ...],
) -> _OpenWakeWordPipelineProfile:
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
    raw_context_samples = _read_required_int(body, "raw_context_samples")
    if (
        model_id not in {HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID}
        or method_name != "infer_score"
        or body["schema_version"] != _OPENWAKEWORD_ONNX_PIPELINE_SCHEMA
        or body["output_kind"] != "probability_float32"
        or _read_required_string(body, "method_name") != method_name
        or _read_required_int(body, "sample_rate_hz") != 16_000
        or _read_required_int(body, "pcm_frame_samples") != WAKE_FRAME_BYTES // 2
        or _read_required_int(body, "pcm_frame_bytes") != WAKE_FRAME_BYTES
        or raw_context_samples != 480
    ):
        raise LocalInferenceBindingError()
    expected_paths = {
        "melspectrogram.onnx",
        "embedding_model.onnx",
        "model.onnx",
        CALIBRATION_REPORT_PATH,
    }
    if {path for path, _data in files} != expected_paths:
        raise LocalInferenceBindingError()
    melspectrogram = _openwakeword_melspectrogram_profile(
        _read_required_mapping(body, "melspectrogram_model"),
    )
    embedding = _openwakeword_embedding_profile(_read_required_mapping(body, "embedding_model"))
    classifier = _openwakeword_classifier_profile(_read_required_mapping(body, "classifier_model"))
    if (
        melspectrogram.path != "melspectrogram.onnx"
        or embedding.path != "embedding_model.onnx"
        or classifier.path != "model.onnx"
    ):
        raise LocalInferenceBindingError()
    initial_zero_prediction_frames = _read_required_int(body, "initial_zero_prediction_frames")
    if not 0 <= initial_zero_prediction_frames <= 100:
        raise LocalInferenceBindingError()
    return _OpenWakeWordPipelineProfile(
        method_name="infer_score",
        sample_rate_hz=16_000,
        pcm_frame_samples=WAKE_FRAME_BYTES // 2,
        pcm_frame_bytes=WAKE_FRAME_BYTES,
        raw_context_samples=raw_context_samples,
        melspectrogram_model=melspectrogram,
        embedding_model=embedding,
        classifier_model=classifier,
        initial_zero_prediction_frames=initial_zero_prediction_frames,
    )


def _openwakeword_melspectrogram_profile(
    body: dict[str, object],
) -> _OpenWakeWordMelspectrogramProfile:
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
    pcm_input_samples = _read_required_int(body, "pcm_input_samples")
    mel_increment_frames = _read_required_int(body, "mel_increment_frames")
    mel_frames = _read_required_int(body, "mel_frames")
    mel_bins = _read_required_int(body, "mel_bins")
    mel_transform_divide = _read_required_float(body, "mel_transform_divide")
    mel_transform_add = _read_required_float(body, "mel_transform_add")
    if (
        pcm_input_samples != 1_760
        or mel_increment_frames != 8
        or mel_frames != 76
        or mel_bins != 32
        or mel_transform_divide != 10.0
        or mel_transform_add != 2.0
    ):
        raise LocalInferenceBindingError()
    return _OpenWakeWordMelspectrogramProfile(
        path=_require_exact_artifact_path(_read_required_string(body, "path")),
        input_name=_require_onnx_io_name(_read_required_string(body, "input_name")),
        output_index=_read_output_index(body, "output_index"),
        pcm_input_samples=pcm_input_samples,
        mel_increment_frames=mel_increment_frames,
        mel_frames=mel_frames,
        mel_bins=mel_bins,
        mel_transform_divide=mel_transform_divide,
        mel_transform_add=mel_transform_add,
    )


def _openwakeword_embedding_profile(
    body: dict[str, object],
) -> _OpenWakeWordEmbeddingProfile:
    _require_exact_keys(
        body,
        ("embedding_dim", "input_name", "input_shape", "output_index", "path"),
    )
    embedding_dim = _read_required_int(body, "embedding_dim")
    input_shape = _read_shape4(body, "input_shape")
    if embedding_dim != 96 or input_shape != (1, 76, 32, 1):
        raise LocalInferenceBindingError()
    return _OpenWakeWordEmbeddingProfile(
        path=_require_exact_artifact_path(_read_required_string(body, "path")),
        input_name=_require_onnx_io_name(_read_required_string(body, "input_name")),
        output_index=_read_output_index(body, "output_index"),
        input_shape=input_shape,
        embedding_dim=embedding_dim,
    )


def _openwakeword_classifier_profile(
    body: dict[str, object],
) -> _OpenWakeWordClassifierProfile:
    _require_exact_keys(
        body,
        ("feature_frames", "input_name", "output_index", "path", "positive_output_index"),
    )
    feature_frames = _read_required_int(body, "feature_frames")
    if feature_frames != 16:
        raise LocalInferenceBindingError()
    return _OpenWakeWordClassifierProfile(
        path=_require_exact_artifact_path(_read_required_string(body, "path")),
        input_name=_require_onnx_io_name(_read_required_string(body, "input_name")),
        output_index=_read_output_index(body, "output_index"),
        feature_frames=feature_frames,
        positive_output_index=_read_output_index(body, "positive_output_index"),
    )


def _silero_vad_stateful_profile(
    *,
    body: dict[str, object],
    model_id: str,
    method_name: LocalInferenceScoreMethodName,
    files: tuple[tuple[str, bytes], ...],
) -> _SileroVadStatefulProfile:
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
        or body["schema_version"] != _SILERO_VAD_ONNX_STATEFUL_SCHEMA
        or body["output_kind"] != "probability_float32"
        or _read_required_string(body, "method_name") != method_name
        or _read_required_int(body, "sample_rate_hz") != 16_000
        or _read_required_int(body, "pcm_window_samples") != 512
        or _read_required_int(body, "pcm_window_bytes") != VAD_FRAME_BYTES
        or _read_required_int(body, "context_samples") != 64
        or _read_state_shape(body, "state_shape") != (2, 1, 128)
        or {path for path, _data in files} != {"model.onnx", CALIBRATION_REPORT_PATH}
    ):
        raise LocalInferenceBindingError()
    model = _silero_vad_model_profile(_read_required_mapping(body, "model"))
    if model.path != "model.onnx":
        raise LocalInferenceBindingError()
    return _SileroVadStatefulProfile(
        method_name="infer_voice_score",
        sample_rate_hz=16_000,
        pcm_window_samples=512,
        pcm_window_bytes=VAD_FRAME_BYTES,
        context_samples=64,
        state_shape=(2, 1, 128),
        model=model,
    )


def _silero_vad_model_profile(body: dict[str, object]) -> _SileroVadModelProfile:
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
    return _SileroVadModelProfile(
        path=_require_exact_artifact_path(_read_required_string(body, "path")),
        input_name=_require_onnx_io_name(_read_required_string(body, "input_name")),
        state_input_name=_require_onnx_io_name(_read_required_string(body, "state_input_name")),
        sample_rate_input_name=_require_onnx_io_name(
            _read_required_string(body, "sample_rate_input_name"),
        ),
        output_name=_require_onnx_io_name(_read_required_string(body, "output_name")),
        state_output_name=_require_onnx_io_name(_read_required_string(body, "state_output_name")),
    )


def _artifact_data_by_path(files: tuple[tuple[str, bytes], ...]) -> dict[str, bytes]:
    artifacts = dict(files)
    if len(artifacts) != len(files):
        raise LocalInferenceBindingError()
    return artifacts


def _new_pinned_onnx_session(model_bytes: bytes) -> _OnnxSession:
    try:
        onnxruntime = importlib.import_module("onnxruntime")
        if getattr(onnxruntime, "__version__", None) != "1.23.2":
            raise LocalInferenceBindingError()
        options_factory = onnxruntime.SessionOptions
        session_factory = onnxruntime.InferenceSession
        options = options_factory()
        if hasattr(options, "enable_mem_pattern"):
            options.enable_mem_pattern = False
        if hasattr(options, "enable_cpu_mem_arena"):
            options.enable_cpu_mem_arena = False
        if hasattr(options, "intra_op_num_threads"):
            options.intra_op_num_threads = 1
        if hasattr(options, "inter_op_num_threads"):
            options.inter_op_num_threads = 1
        if hasattr(options, "execution_mode"):
            execution_mode = getattr(onnxruntime, "ExecutionMode", None)
            sequential = getattr(execution_mode, "ORT_SEQUENTIAL", None)
            if sequential is None:
                raise LocalInferenceBindingError()
            options.execution_mode = sequential
        session = session_factory(
            model_bytes,
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        return cast(_OnnxSession, session)
    except LocalInferenceBindingError:
        raise
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None


def _load_pinned_numpy_module() -> _NumpyModule:
    try:
        numpy = importlib.import_module("numpy")
        if getattr(numpy, "__version__", None) != _GOVERNED_NUMPY_RUNTIME_VERSION.removeprefix(
            "numpy=="
        ):
            raise LocalInferenceBindingError()
        return cast(_NumpyModule, numpy)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceBindingError() from None


def _require_onnx_io_name(value: str) -> str:
    if type(value) is not str or _ONNX_IO_NAME.fullmatch(value) is None:
        raise LocalInferenceBindingError()
    return value


def _require_exact_artifact_path(value: str) -> str:
    if type(value) is not str or _FILE_PATH.fullmatch(value) is None or Path(value).name != value:
        raise LocalInferenceBindingError()
    return value


def _read_output_index(body: dict[str, object], key: str) -> int:
    value = _read_required_int(body, key)
    if not 0 <= value <= 64:
        raise LocalInferenceBindingError()
    return value


def _read_state_shape(body: dict[str, object], key: str) -> tuple[int, int, int]:
    values = _read_required_sequence(body, key)
    if len(values) != 3 or any(type(value) is not int for value in values):
        raise LocalInferenceBindingError()
    return cast(tuple[int, int, int], values)


def _read_shape4(body: dict[str, object], key: str) -> tuple[int, int, int, int]:
    values = _read_required_sequence(body, key)
    if len(values) != 4 or any(type(value) is not int for value in values):
        raise LocalInferenceBindingError()
    return cast(tuple[int, int, int, int], values)


def _read_required_float(body: dict[str, object], key: str) -> float:
    value = _read_required(body, key)
    if type(value) not in {float, int}:
        raise LocalInferenceBindingError()
    checked = float(cast(float | int, value))
    if not math.isfinite(checked):
        raise LocalInferenceBindingError()
    return checked


def _pcm16_bytes_to_float_array(
    numpy: _NumpyModule,
    frame: bytes,
    samples: int,
) -> _NumpyArrayLike:
    if type(frame) is not bytes or type(samples) is not int or len(frame) != samples * 2:
        raise LocalInferenceRuntimeUnavailable()
    return (
        numpy.frombuffer(frame, dtype=numpy.int16).astype(numpy.float32).reshape(1, samples)
        / 32768.0
    )


def _pcm16_bytes_to_signed_float_array(
    numpy: _NumpyModule,
    frame: bytes,
    samples: int,
) -> _NumpyArrayLike:
    if type(frame) is not bytes or type(samples) is not int or len(frame) != samples * 2:
        raise LocalInferenceRuntimeUnavailable()
    return numpy.frombuffer(frame, dtype=numpy.int16).astype(numpy.float32).reshape(1, samples)


def _select_mel_increment_frames(
    value: _NumpyArrayLike,
    skip_frames: int,
) -> _NumpyArrayLike:
    if type(skip_frames) is not int or skip_frames < 0:
        raise LocalInferenceRuntimeUnavailable()
    try:
        if skip_frames:
            return value[0, skip_frames:, :]
        return value[0, :, :]
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceRuntimeUnavailable() from None


def _select_embedding_features(value: object, *, embedding_dim: int) -> _NumpyArrayLike:
    if type(embedding_dim) is not int or embedding_dim < 1:
        raise LocalInferenceRuntimeUnavailable()
    try:
        features = cast(_NumpyArrayLike, value)[0, :]
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise LocalInferenceRuntimeUnavailable() from None
    _require_shape(features, (embedding_dim,))
    return features


def _wipe_runtime_values(values: object) -> None:
    if not isinstance(values, (list, tuple)):
        return
    for value in values:
        _wipe_runtime_value(value)


def _wipe_runtime_value(value: object) -> None:
    if type(value) in {list, tuple}:
        _wipe_runtime_values(value)
        return
    _wipe_array_like(value)


def _wipe_array_like(value: object) -> None:
    try:
        fill = getattr(value, "fill", None)
        if callable(fill):
            fill(0)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        return


def _wipe_bytearray(value: bytearray) -> None:
    if type(value) is not bytearray:
        return
    for index in range(len(value)):
        value[index] = 0


def _select_onnx_output(value: object, *, index: int) -> object:
    if type(index) is not int or index < 0:
        raise LocalInferenceRuntimeUnavailable()
    if type(value) not in {list, tuple}:
        raise LocalInferenceRuntimeUnavailable()
    values = cast(list[object] | tuple[object, ...], value)
    if len(values) <= index:
        raise LocalInferenceRuntimeUnavailable()
    return values[index]


def _require_silero_outputs(value: object) -> tuple[object, object]:
    if type(value) not in {list, tuple}:
        raise LocalInferenceRuntimeUnavailable()
    values = cast(list[object] | tuple[object, ...], value)
    if len(values) != 2:
        raise LocalInferenceRuntimeUnavailable()
    return values[0], values[1]


def _require_shape(value: object, expected: tuple[int, ...]) -> None:
    if getattr(value, "shape", None) != expected:
        raise LocalInferenceRuntimeUnavailable()


def _require_probability_at_index(value: object, *, index: int) -> float:
    if type(index) is not int or index < 0:
        raise LocalInferenceRuntimeUnavailable()
    if type(value) in {list, tuple}:
        values = cast(list[object] | tuple[object, ...], value)
        if len(values) <= index:
            raise LocalInferenceRuntimeUnavailable()
        return _require_probability(values[index])
    if index != 0:
        raise LocalInferenceRuntimeUnavailable()
    return _require_probability(value)


def _require_probability(value: object) -> float:
    while type(value) in {list, tuple}:
        items = cast(list[object] | tuple[object, ...], value)
        if len(items) != 1:
            raise LocalInferenceRuntimeUnavailable()
        value = items[0]
    item = getattr(value, "item", None)
    if callable(item):
        try:
            value = item()
        except BaseException:
            raise LocalInferenceRuntimeUnavailable() from None
    if isinstance(value, bool) or not isinstance(value, float):
        raise LocalInferenceRuntimeUnavailable()
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise LocalInferenceRuntimeUnavailable()
    return value


def _parse_signed_envelope(raw: bytes, *, domain: str) -> _SignedEnvelope:
    value = _parse_canonical_json(raw, max_bytes=max(_MAX_ACTIVE_CONFIG_BYTES, _MAX_MANIFEST_BYTES))
    envelope = _require_mapping(value)
    _require_exact_keys(envelope, ("body", "schema_version", "signature_b64"))
    if envelope["schema_version"] != domain:
        raise LocalInferenceBindingError()
    body = _require_mapping(envelope["body"])
    signature_b64 = envelope["signature_b64"]
    if type(signature_b64) is not str or not signature_b64:
        raise LocalInferenceBindingError()
    try:
        signature = base64.b64decode(signature_b64, validate=True)
    except (binascii.Error, ValueError):
        raise LocalInferenceBindingError() from None
    if len(signature) != 64:
        raise LocalInferenceBindingError()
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
    if type(public_key_bytes) is not bytes or len(public_key_bytes) != 32:
        raise LocalInferenceBindingError()
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        body_payload = _canonical_json_bytes(envelope.body)
        public_key.verify(envelope.signature, domain.encode("ascii") + b"\0" + body_payload)
    except (InvalidSignature, TypeError, ValueError):
        raise LocalInferenceBindingError() from None


def _parse_canonical_json(raw: bytes, *, max_bytes: int) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise LocalInferenceBindingError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LocalInferenceBindingError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise LocalInferenceBindingError()
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except LocalInferenceBindingError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise LocalInferenceBindingError() from None
    if _canonical_json_bytes(value) != raw:
        raise LocalInferenceBindingError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise LocalInferenceBindingError() from None


def _require_secure_directory(path: Path) -> None:
    try:
        metadata = os.lstat(path)
    except OSError:
        raise LocalInferenceBindingError() from None
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or stat.S_IMODE(metadata.st_mode) & 0o077
    ):
        raise LocalInferenceBindingError()


def _read_secure_relative_file(
    root: Path,
    relative: str,
    *,
    max_bytes: int,
    exact_size: int | None = None,
    expected_sha256: str | None = None,
) -> _SecureFileRead:
    relative_path = _require_relative_path(relative)
    path = root / relative_path
    _require_secure_ancestry(root, path.parent)
    descriptor = -1
    try:
        descriptor = os.open(path, os.O_RDONLY | _CLOEXEC | _NOFOLLOW)
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or stat.S_IMODE(before.st_mode) != 0o400
            or before.st_size < 1
            or before.st_size > max_bytes
            or (exact_size is not None and before.st_size != exact_size)
        ):
            raise LocalInferenceBindingError()
        data = _read_exact_fd(descriptor, before.st_size)
        after = os.fstat(descriptor)
        if (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise LocalInferenceBindingError()
        digest = hashlib.sha256(data).hexdigest()
        if expected_sha256 is not None and not hmac.compare_digest(digest, expected_sha256):
            raise LocalInferenceBindingError()
        return _SecureFileRead(
            path=path,
            device=before.st_dev,
            inode=before.st_ino,
            size=before.st_size,
            modified_ns=before.st_mtime_ns,
            changed_ns=before.st_ctime_ns,
            sha256=digest,
            data=data,
        )
    except LocalInferenceBindingError:
        raise
    except (OSError, PermissionError, ValueError):
        raise LocalInferenceBindingError() from None
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _read_exact_fd(descriptor: int, size: int) -> bytes:
    chunks: list[bytes] = []
    offset = 0
    while offset < size:
        chunk = os.pread(descriptor, min(1_048_576, size - offset), offset)
        if not chunk:
            raise LocalInferenceBindingError()
        chunks.append(chunk)
        offset += len(chunk)
    if offset != size:
        raise LocalInferenceBindingError()
    return b"".join(chunks)


def _require_secure_ancestry(root: Path, directory: Path) -> None:
    root = _absolute_lexical_path(root)
    directory = _absolute_lexical_path(directory)
    try:
        relative = directory.relative_to(root)
    except ValueError:
        raise LocalInferenceBindingError() from None
    _require_secure_directory(root)
    current = root
    if str(relative) == ".":
        return
    for part in relative.parts:
        current = current / part
        _require_secure_directory(current)


def _absolute_lexical_path(path: Path) -> Path:
    if not isinstance(path, Path) or not path.is_absolute():
        raise LocalInferenceBindingError()
    if any(part in {"", ".", ".."} for part in path.parts):
        raise LocalInferenceBindingError()
    return path


def _require_relative_path(value: object) -> Path:
    if type(value) is not str or not value or len(value) > 256:
        raise LocalInferenceBindingError()
    path = Path(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise LocalInferenceBindingError()
    return path


def _require_exact_relative_path(value: object, *, expected: str) -> str:
    path = _require_relative_path(value)
    if path.as_posix() != expected:
        raise LocalInferenceBindingError()
    return path.as_posix()


def _require_mapping(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise LocalInferenceBindingError()
    return cast(dict[str, object], value)


def _read_required_mapping(body: dict[str, object], key: str) -> dict[str, object]:
    return _require_mapping(_read_required(body, key))


def _read_required_sequence(body: dict[str, object], key: str) -> tuple[object, ...]:
    value = _read_required(body, key)
    if type(value) is not list:
        raise LocalInferenceBindingError()
    return tuple(value)


def _read_required_string(body: dict[str, object], key: str) -> str:
    value = _read_required(body, key)
    if type(value) is not str or not value or len(value) > 256:
        raise LocalInferenceBindingError()
    return value


def _read_required_digest(body: dict[str, object], key: str) -> str:
    value = _read_required_string(body, key)
    if _DIGEST.fullmatch(value) is None:
        raise LocalInferenceBindingError()
    return value


def _read_required_int(body: dict[str, object], key: str) -> int:
    value = _read_required(body, key)
    if type(value) is not int:
        raise LocalInferenceBindingError()
    return value


def _read_required_generation(body: dict[str, object], key: str) -> int:
    value = _read_required_int(body, key)
    if not 1 <= value <= _JCS_MAX_SAFE_INTEGER:
        raise LocalInferenceBindingError()
    return value


def _read_required(body: dict[str, object], key: str) -> object:
    if key not in body:
        raise LocalInferenceBindingError()
    return body[key]


def _require_exact_keys(body: dict[str, object], keys: tuple[str, ...]) -> None:
    if tuple(sorted(body)) != tuple(sorted(keys)) or set(body) != set(keys):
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
    method, reset = _capture_backend_methods(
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
        reset=reset,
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
    files: list[tuple[Path, int, int, int, int, int, str]] = []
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
        files.append(
            (
                path,
                metadata.st_dev,
                metadata.st_ino,
                item.size,
                metadata.st_mtime_ns,
                metadata.st_ctime_ns,
                item.sha256,
            )
        )
    return _LocalArtifactLease(tuple(files))


def _capture_backend_methods(
    backend: object,
    *,
    manifest: _LocalInferenceModelManifest,
    receipt: _LocalInferenceRuntimeReceipt,
    method_name: LocalInferenceScoreMethodName,
) -> tuple[Callable[[bytes], object], Callable[[], object]]:
    model_id = _require_model_id(_read_attr(backend, "model_id"))
    revision = _require_revision(_read_attr(backend, "revision"))
    calibration_report_sha256 = _require_digest(
        _read_attr(backend, "calibration_report_sha256"),
    )
    loaded_sha256 = _require_digest(_read_attr(backend, "loaded_sha256"))
    method = _read_attr(backend, method_name)
    reset = _read_attr(backend, "reset")
    if (
        model_id != manifest.model_id
        or revision != manifest.revision
        or calibration_report_sha256 != manifest.calibration_report_sha256
        or loaded_sha256 != receipt.loaded_sha256
        or not callable(method)
        or not callable(reset)
    ):
        raise LocalInferenceBindingError()
    _reject_external_surfaces(backend)
    return cast(Callable[[bytes], object], method), cast(Callable[[], object], reset)


def _new_verified_capability(
    *,
    lease: _LocalArtifactLease,
    model_id: str,
    revision: str,
    calibration_report_sha256: str,
    frame_bytes: int,
    frame_label: str,
    method: Callable[[bytes], object],
    reset: Callable[[], object],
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
    object.__setattr__(capability, "reset", reset)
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
    def _metadata_unchanged(self) -> bool:
        return self._capability._lease.metadata_unchanged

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
        if self._metadata_unchanged is not True:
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

    def reset(self) -> None:
        if self._metadata_unchanged is not True:
            raise LocalInferenceRuntimeUnavailable()
        failed = False
        try:
            self._capability.reset()
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            failed = True
        if failed:
            raise LocalInferenceRuntimeUnavailable()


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
    "LocalInferenceCapabilities",
    "LocalStopInferenceAdapter",
    "LocalVadInferenceAdapter",
    "LocalWakeInferenceAdapter",
    "VerifiedLocalInferenceCapability",
    "load_verified_local_inference_capabilities",
    "load_verified_local_inference_capability",
]
