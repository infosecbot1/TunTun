from __future__ import annotations

import ast
import base64
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tuntun_edge.audio import model_adapters
from tuntun_edge.audio.model_adapters import (
    CALIBRATION_REPORT_PATH,
    RUNTIME_RECEIPT_DOMAIN,
    LocalInferenceBindingError,
    LocalInferenceRuntimeUnavailable,
    LocalStopInferenceAdapter,
    LocalVadInferenceAdapter,
    LocalWakeInferenceAdapter,
    VerifiedLocalInferenceCapability,
    _load_test_verified_local_inference_capability,
    _LocalInferenceModelFile,
    _LocalInferenceModelManifest,
    _LocalInferenceRuntimeReceipt,
    _PinnedLocalInferenceReceiptVerifier,
    _runtime_receipt_signing_payload,
    load_verified_local_inference_capability,
)
from tuntun_edge.audio.vad import (
    VAD_FRAME_BYTES,
    GovernedVadInference,
    VadResult,
    VoiceActivityDetector,
)
from tuntun_edge.audio.wakeword import (
    HELLO_WAKE_MODEL_ID,
    STOP_KEYWORD_MODEL_ID,
    WAKE_FRAME_BYTES,
    GovernedWakeInference,
    StopDetector,
    WakeDetector,
)

REVISION = "a" * 64
MODEL_BYTES = b"phase1-local-wake-model-fixture"
CALIBRATION_BYTES = b'{"threshold":0.8,"calibration":"phase1-fixture"}'
MODEL_SHA256 = hashlib.sha256(MODEL_BYTES).hexdigest()
CALIBRATION_SHA256 = hashlib.sha256(CALIBRATION_BYTES).hexdigest()
LOADED_SHA256 = hashlib.sha256(MODEL_BYTES + CALIBRATION_BYTES).hexdigest()
OTHER_SHA256 = "e" * 64
VAD_MODEL_ID = "vad-local-v1"
WAKE_FRAME = b"\x00" * WAKE_FRAME_BYTES
VAD_FRAME = b"\x00" * VAD_FRAME_BYTES


@dataclass(frozen=True, slots=True)
class _InstalledLocalModel:
    manifest: _LocalInferenceModelManifest
    model_root: Path
    model_file: Path
    calibration_file: Path


@dataclass(frozen=True, slots=True)
class _ReceiptAuthority:
    private_key: Ed25519PrivateKey
    verifier: _PinnedLocalInferenceReceiptVerifier


@dataclass(slots=True)
class _WakeBackend:
    scores: list[object]
    model_id: str = HELLO_WAKE_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256
    frames: list[bytes] = field(default_factory=list)

    def infer_score(self, frame: bytes) -> float:
        self.frames.append(frame)
        return cast(float, self.scores.pop(0))


@dataclass(slots=True)
class _VadBackend:
    scores: list[object]
    model_id: str = VAD_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256
    frames: list[bytes] = field(default_factory=list)

    def infer_voice_score(self, frame: bytes) -> int:
        self.frames.append(frame)
        return cast(int, self.scores.pop(0))


@dataclass(slots=True)
class _PrivateWakeBackend:
    model_id: str = HELLO_WAKE_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256

    def infer_score(self, frame: bytes) -> float:
        del frame
        raise RuntimeError("private child voice sentinel")


@dataclass(slots=True)
class _ControlFlowWakeBackend:
    error: BaseException
    model_id: str = HELLO_WAKE_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256

    def infer_score(self, frame: bytes) -> float:
        del frame
        raise self.error


class _AlwaysVerifiedLease:
    @property
    def all_files_verified(self) -> bool:
        return True


def _repo_root() -> Path:
    return Path(__file__).parents[3]


def _authority(now: int = 1_800_000_000) -> _ReceiptAuthority:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=Encoding.Raw,
        format=PublicFormat.Raw,
    )
    return _ReceiptAuthority(
        private_key,
        _PinnedLocalInferenceReceiptVerifier(
            public_key_bytes=public_key,
            key_generation=1,
            clock=lambda: now,
        ),
    )


def _install_local_model(
    tmp_path: Path, model_id: str = HELLO_WAKE_MODEL_ID
) -> _InstalledLocalModel:
    model_root = tmp_path / "models"
    revision_dir = model_root / model_id / REVISION
    revision_dir.mkdir(parents=True, mode=0o700)
    model_file = revision_dir / "model.onnx"
    calibration_file = revision_dir / CALIBRATION_REPORT_PATH
    model_file.write_bytes(MODEL_BYTES)
    calibration_file.write_bytes(CALIBRATION_BYTES)
    model_file.chmod(0o400)
    calibration_file.chmod(0o400)
    revision_dir.chmod(0o500)
    manifest = _LocalInferenceModelManifest(
        model_id=model_id,
        revision=REVISION,
        runtime_download=False,
        calibration_report_sha256=CALIBRATION_SHA256,
        files=(
            _LocalInferenceModelFile("model.onnx", len(MODEL_BYTES), MODEL_SHA256),
            _LocalInferenceModelFile(
                CALIBRATION_REPORT_PATH,
                len(CALIBRATION_BYTES),
                CALIBRATION_SHA256,
            ),
        ),
    )
    return _InstalledLocalModel(manifest, model_root, model_file, calibration_file)


def _signed_receipt(
    authority: _ReceiptAuthority,
    manifest: _LocalInferenceModelManifest,
    *,
    model_id: str | None = None,
    files: tuple[_LocalInferenceModelFile, ...] | None = None,
    expires_at: int = 1_900_000_000,
    loaded_sha256: str = LOADED_SHA256,
    sign_with_other_key: bool = False,
) -> _LocalInferenceRuntimeReceipt:
    unsigned = _LocalInferenceRuntimeReceipt(
        RUNTIME_RECEIPT_DOMAIN,
        1,
        expires_at,
        model_id or manifest.model_id,
        manifest.revision,
        files or manifest.files,
        loaded_sha256,
        "A" * 88,
    )
    signer = Ed25519PrivateKey.generate() if sign_with_other_key else authority.private_key
    signature = signer.sign(_runtime_receipt_signing_payload(unsigned))
    return _LocalInferenceRuntimeReceipt(
        unsigned.signature_domain,
        unsigned.key_generation,
        unsigned.expires_at,
        unsigned.model_id,
        unsigned.revision,
        unsigned.files,
        unsigned.loaded_sha256,
        base64.b64encode(signature).decode("ascii"),
    )


def _wake_capability(
    tmp_path: Path,
    backend: object | None = None,
    *,
    model_id: str = HELLO_WAKE_MODEL_ID,
    method_name: str = "infer_score",
    frame_bytes: int = WAKE_FRAME_BYTES,
    frame_label: str = "wake-frame-contract",
    receipt: _LocalInferenceRuntimeReceipt | None = None,
) -> tuple[object, object, _InstalledLocalModel]:
    installed = _install_local_model(tmp_path, model_id)
    authority = _authority()
    bound_backend = backend
    if bound_backend is None:
        bound_backend = _WakeBackend([0.9], model_id=model_id)
    capability = _load_test_verified_local_inference_capability(
        installed.manifest,
        model_root=installed.model_root,
        runtime_receipt=receipt or _signed_receipt(authority, installed.manifest),
        receipt_verifier=authority.verifier,
        backend=bound_backend,
        expected_model_id=model_id,
        method_name=method_name,  # type: ignore[arg-type]
        frame_bytes=frame_bytes,
        frame_label=frame_label,
    )
    return capability, bound_backend, installed


@pytest.mark.parametrize(
    "path",
    ("apps/edge/src/tuntun_edge/audio/model_adapters.py",),
)
def test_local_inference_adapter_paths_parse_as_python_3_11_and_import(path: str) -> None:
    source = (_repo_root() / path).read_text(encoding="utf-8")

    ast.parse(source, filename=path, feature_version=(3, 11))
    assert model_adapters.LocalInferenceScoreMethodName is not None


def test_edge_adapter_module_does_not_import_core() -> None:
    source = (_repo_root() / "apps/edge/src/tuntun_edge/audio/model_adapters.py").read_text(
        encoding="utf-8",
    )
    tree = ast.parse(source, filename="model_adapters.py")
    imports = tuple(
        name
        for node in ast.walk(tree)
        for name in (
            tuple(alias.name for alias in node.names)
            if isinstance(node, ast.Import)
            else (node.module or "",)
            if isinstance(node, ast.ImportFrom)
            else ()
        )
    )

    assert not any(name == "tuntun_core" or name.startswith("tuntun_core.") for name in imports)


def test_no_forgeable_test_issuer_or_contract_seal_is_exposed() -> None:
    assert not hasattr(model_adapters, "_issue_test_verified_local_inference_capability")
    assert not hasattr(model_adapters, "_seal_verified_local_inference_capability")
    assert not hasattr(model_adapters, "PinnedLocalInferenceReceiptVerifier")
    assert "_PinnedLocalInferenceReceiptVerifier" not in model_adapters.__all__
    assert "_LocalInferenceModelManifest" not in model_adapters.__all__


def test_direct_capability_construction_is_rejected() -> None:
    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        VerifiedLocalInferenceCapability()


def test_public_adapters_reject_object_new_forged_capability() -> None:
    def infer_score(frame: bytes) -> float:
        del frame
        return 0.9

    capability = object.__new__(VerifiedLocalInferenceCapability)
    object.__setattr__(capability, "_lease", _AlwaysVerifiedLease())
    object.__setattr__(capability, "model_id", HELLO_WAKE_MODEL_ID)
    object.__setattr__(capability, "revision", REVISION)
    object.__setattr__(capability, "calibration_report_sha256", CALIBRATION_SHA256)
    object.__setattr__(capability, "frame_bytes", WAKE_FRAME_BYTES)
    object.__setattr__(capability, "frame_label", "wake-frame-contract")
    object.__setattr__(capability, "method", infer_score)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        LocalWakeInferenceAdapter(capability)


def test_public_production_loader_rejects_caller_generated_key_manifest_and_backend(
    tmp_path: Path,
) -> None:
    installed = _install_local_model(tmp_path, HELLO_WAKE_MODEL_ID)
    authority = _authority()

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            installed.manifest,
            model_root=installed.model_root,
            runtime_receipt=_signed_receipt(authority, installed.manifest),
            receipt_verifier=authority.verifier,
            backend=_WakeBackend([0.9]),
            expected_model_id=HELLO_WAKE_MODEL_ID,
            method_name="infer_score",
            frame_bytes=WAKE_FRAME_BYTES,
            frame_label="wake-frame-contract",
        )


def test_signed_edge_local_receipt_constructs_wake_adapter_and_drives_detector(
    tmp_path: Path,
) -> None:
    capability, backend, _installed = _wake_capability(tmp_path, _WakeBackend([0.9, 0.9]))
    wake_adapter = LocalWakeInferenceAdapter(capability)
    wake_detector = WakeDetector(cast(GovernedWakeInference, wake_adapter), threshold=0.8)

    assert wake_detector.process(WAKE_FRAME) is False
    assert wake_detector.process(WAKE_FRAME) is True
    assert cast(_WakeBackend, backend).frames == [WAKE_FRAME, WAKE_FRAME]
    assert wake_adapter.model_id == HELLO_WAKE_MODEL_ID
    assert wake_adapter.activated is True
    assert wake_adapter.runtime_download is False
    assert wake_adapter.calibration_report_sha256 == CALIBRATION_SHA256


def test_phase1_stop_and_vad_adapters_bind_exact_model_and_frame_contracts(
    tmp_path: Path,
) -> None:
    stop_capability, stop_backend, _installed = _wake_capability(
        tmp_path / "stop",
        _WakeBackend([0.9], model_id=STOP_KEYWORD_MODEL_ID),
        model_id=STOP_KEYWORD_MODEL_ID,
        frame_label="stop-frame-contract",
    )
    stop_adapter = LocalStopInferenceAdapter(stop_capability)

    assert (
        StopDetector(cast(GovernedWakeInference, stop_adapter), threshold=0.8).process(
            WAKE_FRAME,
        )
        is True
    )
    assert cast(_WakeBackend, stop_backend).frames == [WAKE_FRAME]

    installed = _install_local_model(tmp_path / "vad", VAD_MODEL_ID)
    authority = _authority()
    vad_backend = _VadBackend([900_000], model_id=VAD_MODEL_ID)
    vad_capability = _load_test_verified_local_inference_capability(
        installed.manifest,
        model_root=installed.model_root,
        runtime_receipt=_signed_receipt(authority, installed.manifest),
        receipt_verifier=authority.verifier,
        backend=vad_backend,
        expected_model_id=VAD_MODEL_ID,
        method_name="infer_voice_score",
        frame_bytes=VAD_FRAME_BYTES,
        frame_label="vad-frame-contract",
    )
    vad_adapter = LocalVadInferenceAdapter(vad_capability, expected_model_id=VAD_MODEL_ID)
    vad_detector = VoiceActivityDetector(
        cast(GovernedVadInference, vad_adapter),
        threshold=500_000,
        start_frames=1,
    )

    assert vad_detector.process(VAD_FRAME) == VadResult(is_voice=True, started=True, ended=False)
    assert vad_backend.frames == [VAD_FRAME]


@pytest.mark.parametrize(
    "mutation",
    (
        "wrong_model",
        "missing_file",
        "extra_file",
        "wrong_file_hash",
        "bad_signature",
        "expired_receipt",
    ),
)
def test_private_test_seam_rejects_unverified_or_mismatched_runtime_receipts(
    tmp_path: Path,
    mutation: str,
) -> None:
    installed = _install_local_model(tmp_path, HELLO_WAKE_MODEL_ID)
    authority = _authority()
    files = installed.manifest.files
    receipt_model_id: str | None = None
    receipt_files: tuple[_LocalInferenceModelFile, ...] | None = None
    expires_at = 1_900_000_000
    sign_with_other_key = False
    if mutation == "wrong_model":
        receipt_model_id = STOP_KEYWORD_MODEL_ID
    elif mutation == "missing_file":
        receipt_files = files[:1]
    elif mutation == "extra_file":
        receipt_files = files + (_LocalInferenceModelFile("extra.onnx", 1, OTHER_SHA256),)
    elif mutation == "wrong_file_hash":
        receipt_files = (
            _LocalInferenceModelFile("model.onnx", len(MODEL_BYTES), OTHER_SHA256),
            files[1],
        )
    elif mutation == "bad_signature":
        sign_with_other_key = True
    elif mutation == "expired_receipt":
        expires_at = 1
    receipt = _signed_receipt(
        authority,
        installed.manifest,
        model_id=receipt_model_id,
        files=receipt_files,
        expires_at=expires_at,
        sign_with_other_key=sign_with_other_key,
    )

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        _load_test_verified_local_inference_capability(
            installed.manifest,
            model_root=installed.model_root,
            runtime_receipt=receipt,
            receipt_verifier=authority.verifier,
            backend=_WakeBackend([0.9]),
            expected_model_id=HELLO_WAKE_MODEL_ID,
            method_name="infer_score",
            frame_bytes=WAKE_FRAME_BYTES,
            frame_label="wake-frame-contract",
        )


def test_private_test_seam_rejects_backend_not_bound_to_verified_receipt(
    tmp_path: Path,
) -> None:
    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        _wake_capability(tmp_path, _WakeBackend([0.9], loaded_sha256=OTHER_SHA256))


def test_private_test_seam_rejects_mutated_local_artifact(tmp_path: Path) -> None:
    installed = _install_local_model(tmp_path, HELLO_WAKE_MODEL_ID)
    authority = _authority()
    installed.model_file.chmod(0o600)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        _load_test_verified_local_inference_capability(
            installed.manifest,
            model_root=installed.model_root,
            runtime_receipt=_signed_receipt(authority, installed.manifest),
            receipt_verifier=authority.verifier,
            backend=_WakeBackend([0.9]),
            expected_model_id=HELLO_WAKE_MODEL_ID,
            method_name="infer_score",
            frame_bytes=WAKE_FRAME_BYTES,
            frame_label="wake-frame-contract",
        )


def test_public_adapters_reject_sealed_capabilities_with_wrong_frame_contract(
    tmp_path: Path,
) -> None:
    capability, _backend, _installed = _wake_capability(tmp_path, frame_bytes=VAD_FRAME_BYTES)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        LocalWakeInferenceAdapter(capability)


def test_local_adapter_sanitizes_backend_failures_without_private_leakage(
    tmp_path: Path,
) -> None:
    capability, _backend, _installed = _wake_capability(tmp_path, _PrivateWakeBackend())
    adapter = LocalWakeInferenceAdapter(capability)

    with pytest.raises(
        LocalInferenceRuntimeUnavailable,
        match="^local-inference-runtime-unavailable$",
    ) as raised:
        adapter.infer_score(WAKE_FRAME)

    rendered = f"{raised.value!s} {raised.value!r}"
    assert "private" not in rendered
    assert "sentinel" not in rendered
    assert "child voice" not in rendered
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None


@pytest.mark.parametrize(
    "error",
    (
        KeyboardInterrupt(),
        SystemExit(),
        GeneratorExit(),
    ),
)
def test_local_adapter_preserves_control_flow_exceptions(
    tmp_path: Path,
    error: BaseException,
) -> None:
    capability, _backend, _installed = _wake_capability(
        tmp_path,
        _ControlFlowWakeBackend(error),
    )
    adapter = LocalWakeInferenceAdapter(capability)

    with pytest.raises(type(error)):
        adapter.infer_score(WAKE_FRAME)


def test_local_adapters_enforce_fixed_frame_contracts_before_backend_calls(
    tmp_path: Path,
) -> None:
    capability, backend, _installed = _wake_capability(tmp_path, _WakeBackend([0.9]))
    wake_adapter = LocalWakeInferenceAdapter(capability)

    with pytest.raises(ValueError, match="wake-frame-contract"):
        wake_adapter.infer_score(WAKE_FRAME[:-2])
    assert cast(_WakeBackend, backend).frames == []


def test_local_adapter_fails_closed_after_artifact_lease_closes(tmp_path: Path) -> None:
    capability, backend, installed = _wake_capability(tmp_path, _WakeBackend([0.9]))
    adapter = LocalWakeInferenceAdapter(capability)

    installed.model_file.chmod(0o600)

    with pytest.raises(
        LocalInferenceRuntimeUnavailable,
        match="^local-inference-runtime-unavailable$",
    ):
        adapter.infer_score(WAKE_FRAME)
    assert cast(_WakeBackend, backend).frames == []
