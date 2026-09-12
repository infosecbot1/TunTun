from __future__ import annotations

import ast
import asyncio
import base64
import hashlib
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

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
    load_verified_local_inference_capabilities,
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
FIXTURE_RUNTIME_NAME = "tuntun.fixture-local-score-runtime.v1"
FIXTURE_RUNTIME_VERSION = "1.0.0"
FIXTURE_RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
    b"tuntun.fixture-local-score-runtime.v1\0"
    b"tuntun_edge.audio.model_adapters\0"
    b"_load_fixture_local_score_runtime\0"
    b"1.0.0",
).hexdigest()
GOVERNED_ONNX_RUNTIME_NAME = "tuntun.governed-onnx-local-runtime.v1"
GOVERNED_ONNX_RUNTIME_VERSION = "onnxruntime==1.23.2"
GOVERNED_NUMPY_RUNTIME_VERSION = "numpy==2.4.0"
GOVERNED_ONNX_RUNTIME_FACTORY = "_load_governed_onnx_local_runtime"
GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
    b"tuntun.governed-onnx-local-runtime.v1\0"
    b"tuntun_edge.audio.model_adapters\0"
    b"_load_governed_onnx_local_runtime\0"
    b"onnxruntime==1.23.2\0"
    b"numpy==2.4.0\0"
    b"schema=tuntun.openwakeword-onnx-pipeline.v1:raw-context=480:"
    b"melspec=1760-to-8x32:mel-window=76x32:embedding-input=1x76x32x1\0"
    b"schema=tuntun.silero-vad-onnx-stateful.v1:resettable",
).hexdigest()
OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES = b"governed-onnx-wake-melspectrogram-model"
OPENWAKEWORD_WAKE_EMBEDDING_BYTES = b"governed-onnx-wake-embedding-model"
OPENWAKEWORD_WAKE_CLASSIFIER_BYTES = b"governed-onnx-wake-classifier-model"
OPENWAKEWORD_STOP_MELSPECTROGRAM_BYTES = b"governed-onnx-stop-melspectrogram-model"
OPENWAKEWORD_STOP_EMBEDDING_BYTES = b"governed-onnx-stop-embedding-model"
OPENWAKEWORD_STOP_CLASSIFIER_BYTES = b"governed-onnx-stop-classifier-model"
SILERO_VAD_MODEL_BYTES = b"governed-onnx-silero-vad-model"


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


@dataclass(frozen=True, slots=True)
class _ProductionInstall:
    root: Path
    private_key: Ed25519PrivateKey
    active_config: Path
    manifest: Path
    trust_key: Path
    model_files: dict[str, Path]
    recorder: _FakeOnnxRecorder


@dataclass(slots=True)
class _FakeOnnxCall:
    model_bytes: bytes
    output_names: object
    inputs: dict[str, object]


@dataclass(slots=True)
class _FakeOnnxRecorder:
    calls: list[_FakeOnnxCall] = field(default_factory=list)
    vad_output_states: list[object] = field(default_factory=list)
    vad_audio_inputs: list[object] = field(default_factory=list)
    vad_probability_outputs: list[object] = field(default_factory=list)
    mel_outputs: list[object] = field(default_factory=list)
    embedding_outputs: list[object] = field(default_factory=list)
    classifier_outputs: list[object] = field(default_factory=list)
    classifier_failures_remaining: int = 0
    vad_control_flow_error: BaseException | None = None


@dataclass(slots=True)
class _WakeBackend:
    scores: list[object]
    model_id: str = HELLO_WAKE_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256
    frames: list[bytes] = field(default_factory=list)
    resets: int = 0

    def infer_score(self, frame: bytes) -> float:
        self.frames.append(frame)
        return cast(float, self.scores.pop(0))

    def reset(self) -> None:
        self.resets += 1


@dataclass(slots=True)
class _VadBackend:
    scores: list[object]
    model_id: str = VAD_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256
    frames: list[bytes] = field(default_factory=list)
    resets: int = 0

    def infer_voice_score(self, frame: bytes) -> int:
        self.frames.append(frame)
        return cast(int, self.scores.pop(0))

    def reset(self) -> None:
        self.resets += 1


@dataclass(slots=True)
class _PrivateWakeBackend:
    model_id: str = HELLO_WAKE_MODEL_ID
    revision: str = REVISION
    calibration_report_sha256: str = CALIBRATION_SHA256
    loaded_sha256: str = LOADED_SHA256

    def infer_score(self, frame: bytes) -> float:
        del frame
        raise RuntimeError("private child voice sentinel")

    def reset(self) -> None:
        return None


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

    def reset(self) -> None:
        return None


class _AlwaysVerifiedLease:
    @property
    def all_files_verified(self) -> bool:
        return True

    @property
    def metadata_unchanged(self) -> bool:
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


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _signed_envelope(
    private_key: Ed25519PrivateKey,
    *,
    domain: str,
    body: dict[str, object],
) -> dict[str, object]:
    payload = _canonical_json_bytes(body)
    signature = private_key.sign(domain.encode("ascii") + b"\0" + payload)
    return {
        "body": body,
        "schema_version": domain,
        "signature_b64": base64.b64encode(signature).decode("ascii"),
    }


def _write_owner_file(path: Path, data: bytes, *, mode: int = 0o400) -> None:
    path.write_bytes(data)
    path.chmod(mode)


def _secure_dir(path: Path, *, mode: int = 0o500) -> None:
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(mode)


def _fixture_model_bytes(*, score: float | None = None, voice_score: int | None = None) -> bytes:
    body: dict[str, object] = {}
    if score is not None:
        body["score"] = score
    if voice_score is not None:
        body["voice_score"] = voice_score
    return _canonical_json_bytes(body)


def _onnx_calibration_bytes(*, method_name: str, frame_bytes: int) -> bytes:
    return _canonical_json_bytes(
        {
            "frame_bytes": frame_bytes,
            "input_name": "pcm",
            "method_name": method_name,
            "output_kind": "probability_float32",
            "output_name": "probability",
            "schema_version": "tuntun.local-onnx-score-calibration.v1",
        }
    )


def _openwakeword_calibration_bytes() -> bytes:
    return _canonical_json_bytes(
        {
            "classifier_model": {
                "feature_frames": 16,
                "input_name": "input",
                "output_index": 0,
                "path": "model.onnx",
                "positive_output_index": 0,
            },
            "embedding_model": {
                "embedding_dim": 96,
                "input_shape": [1, 76, 32, 1],
                "input_name": "input_1",
                "output_index": 0,
                "path": "embedding_model.onnx",
            },
            "initial_zero_prediction_frames": 5,
            "melspectrogram_model": {
                "input_name": "input",
                "mel_increment_frames": 8,
                "mel_bins": 32,
                "mel_frames": 76,
                "mel_transform_add": 2.0,
                "mel_transform_divide": 10.0,
                "output_index": 0,
                "pcm_input_samples": 1760,
                "path": "melspectrogram.onnx",
            },
            "method_name": "infer_score",
            "output_kind": "probability_float32",
            "pcm_frame_bytes": WAKE_FRAME_BYTES,
            "pcm_frame_samples": WAKE_FRAME_BYTES // 2,
            "raw_context_samples": 480,
            "sample_rate_hz": 16_000,
            "schema_version": "tuntun.openwakeword-onnx-pipeline.v1",
        }
    )


def _silero_vad_calibration_bytes(
    *,
    mutation: str | None = None,
) -> bytes:
    model: dict[str, object] = {
        "input_name": "input",
        "output_name": "output",
        "path": "model.onnx",
        "sample_rate_input_name": "sr",
        "state_input_name": "state",
        "state_output_name": "stateN",
    }
    body: dict[str, object] = {
        "context_samples": 64,
        "method_name": "infer_voice_score",
        "model": model,
        "output_kind": "probability_float32",
        "pcm_window_bytes": VAD_FRAME_BYTES,
        "pcm_window_samples": VAD_FRAME_BYTES // 2,
        "sample_rate_hz": 16_000,
        "schema_version": "tuntun.silero-vad-onnx-stateful.v1",
        "state_shape": [2, 1, 128],
    }
    if mutation == "missing_state_input_name":
        del model["state_input_name"]
    elif mutation == "wrong_window_samples":
        body["pcm_window_samples"] = 320
        body["pcm_window_bytes"] = 640
    elif mutation == "wrong_context_samples":
        body["context_samples"] = 32
    elif mutation == "wrong_state_shape":
        body["state_shape"] = [2, 1, 64]
    elif mutation == "wrong_sample_rate":
        body["sample_rate_hz"] = 8_000
    return _canonical_json_bytes(body)


def _production_model_entry(
    *,
    model_id: str,
    revision: str,
    purpose: str,
    method_name: str,
    frame_bytes: int,
    frame_label: str,
    artifacts: tuple[tuple[str, bytes], ...],
    calibration_bytes: bytes,
) -> dict[str, object]:
    return {
        "calibration_report_sha256": _sha256_bytes(calibration_bytes),
        "files": [
            {
                "path": path,
                "sha256": _sha256_bytes(data),
                "size": len(data),
            }
            for path, data in (*artifacts, (CALIBRATION_REPORT_PATH, calibration_bytes))
        ],
        "frame_bytes": frame_bytes,
        "frame_label": frame_label,
        "loaded_sha256": _sha256_bytes(
            b"".join(
                data for _path, data in (*artifacts, (CALIBRATION_REPORT_PATH, calibration_bytes))
            )
        ),
        "method_name": method_name,
        "model_id": model_id,
        "purpose": purpose,
        "revision": revision,
    }


def _install_production_local_inference(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    generation: int = 7,
    runtime_name: str = GOVERNED_ONNX_RUNTIME_NAME,
    runtime_version: str = GOVERNED_ONNX_RUNTIME_VERSION,
    runtime_inventory_sha256: str = GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    runtime_factory: str = GOVERNED_ONNX_RUNTIME_FACTORY,
    runtime_import_module: str = "tuntun_edge.audio.model_adapters",
    model_file_name: str = "model.onnx",
    use_fixture_constant_score_payloads: bool = False,
    legacy_single_raw_pcm_contract: bool = False,
    vad_calibration_mutation: str | None = None,
    vad_runtime_state_shape: tuple[int, int, int] = (2, 1, 128),
    classifier_failures_remaining: int = 0,
) -> _ProductionInstall:
    recorder = _install_fake_onnx_modules(
        monkeypatch,
        vad_runtime_state_shape=vad_runtime_state_shape,
    )
    recorder.classifier_failures_remaining = classifier_failures_remaining
    root = tmp_path / "fixed-local-inference"
    _secure_dir(root, mode=0o700)
    for child in ("trust", "state", "manifests", "models"):
        _secure_dir(root / child, mode=0o700)

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=Encoding.Raw,
        format=PublicFormat.Raw,
    )
    trust_key = root / "trust" / "local-inference-ed25519.pub"
    _write_owner_file(trust_key, public_key)

    model_files: dict[str, Path] = {}
    entries: list[dict[str, object]] = []
    model_specs: tuple[
        tuple[
            str,
            str,
            str,
            int,
            str,
            tuple[tuple[str, bytes], ...],
            bytes,
        ],
        ...,
    ]
    if legacy_single_raw_pcm_contract or use_fixture_constant_score_payloads:
        model_specs = (
            (
                HELLO_WAKE_MODEL_ID,
                "wake",
                "infer_score",
                WAKE_FRAME_BYTES,
                "wake-frame-contract",
                (
                    (
                        model_file_name,
                        (
                            _fixture_model_bytes(score=0.9)
                            if use_fixture_constant_score_payloads
                            else b"governed-onnx-wake-model"
                        ),
                    ),
                ),
                _onnx_calibration_bytes(method_name="infer_score", frame_bytes=WAKE_FRAME_BYTES),
            ),
            (
                STOP_KEYWORD_MODEL_ID,
                "stop",
                "infer_score",
                WAKE_FRAME_BYTES,
                "stop-frame-contract",
                (
                    (
                        model_file_name,
                        (
                            _fixture_model_bytes(score=0.95)
                            if use_fixture_constant_score_payloads
                            else b"governed-onnx-stop-model"
                        ),
                    ),
                ),
                _onnx_calibration_bytes(method_name="infer_score", frame_bytes=WAKE_FRAME_BYTES),
            ),
            (
                VAD_MODEL_ID,
                "vad",
                "infer_voice_score",
                VAD_FRAME_BYTES,
                "vad-frame-contract",
                (
                    (
                        model_file_name,
                        (
                            _fixture_model_bytes(voice_score=900_000)
                            if use_fixture_constant_score_payloads
                            else b"governed-onnx-vad-model"
                        ),
                    ),
                ),
                _onnx_calibration_bytes(
                    method_name="infer_voice_score", frame_bytes=VAD_FRAME_BYTES
                ),
            ),
        )
    else:
        model_specs = (
            (
                HELLO_WAKE_MODEL_ID,
                "wake",
                "infer_score",
                WAKE_FRAME_BYTES,
                "wake-frame-contract",
                (
                    ("melspectrogram.onnx", OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES),
                    ("embedding_model.onnx", OPENWAKEWORD_WAKE_EMBEDDING_BYTES),
                    ("model.onnx", OPENWAKEWORD_WAKE_CLASSIFIER_BYTES),
                ),
                _openwakeword_calibration_bytes(),
            ),
            (
                STOP_KEYWORD_MODEL_ID,
                "stop",
                "infer_score",
                WAKE_FRAME_BYTES,
                "stop-frame-contract",
                (
                    ("melspectrogram.onnx", OPENWAKEWORD_STOP_MELSPECTROGRAM_BYTES),
                    ("embedding_model.onnx", OPENWAKEWORD_STOP_EMBEDDING_BYTES),
                    ("model.onnx", OPENWAKEWORD_STOP_CLASSIFIER_BYTES),
                ),
                _openwakeword_calibration_bytes(),
            ),
            (
                VAD_MODEL_ID,
                "vad",
                "infer_voice_score",
                VAD_FRAME_BYTES,
                "vad-frame-contract",
                (("model.onnx", SILERO_VAD_MODEL_BYTES),),
                _silero_vad_calibration_bytes(mutation=vad_calibration_mutation),
            ),
        )

    for (
        model_id,
        purpose,
        method_name,
        frame_bytes,
        frame_label,
        artifacts,
        calibration,
    ) in model_specs:
        model_dir = root / "models" / model_id
        _secure_dir(model_dir, mode=0o700)
        revision_dir = model_dir / REVISION
        _secure_dir(revision_dir, mode=0o700)
        calibration_path = revision_dir / CALIBRATION_REPORT_PATH
        for artifact_path, artifact_bytes in artifacts:
            _write_owner_file(revision_dir / artifact_path, artifact_bytes)
        _write_owner_file(calibration_path, calibration)
        model_files[model_id] = revision_dir / artifacts[-1][0]
        entries.append(
            _production_model_entry(
                model_id=model_id,
                revision=REVISION,
                purpose=purpose,
                method_name=method_name,
                frame_bytes=frame_bytes,
                frame_label=frame_label,
                artifacts=artifacts,
                calibration_bytes=calibration,
            )
        )

    manifest_body: dict[str, object] = {
        "generation": generation,
        "models": entries,
        "runtime": {
            "factory": runtime_factory,
            "import_module": runtime_import_module,
            "inventory_sha256": runtime_inventory_sha256,
            "name": runtime_name,
            "runtime_download": False,
            "version": runtime_version,
        },
    }
    manifest = root / "manifests" / "local-inference-manifest.json"
    manifest_bytes = _canonical_json_bytes(
        _signed_envelope(
            private_key,
            domain="tuntun.local-inference-manifest.v1",
            body=manifest_body,
        )
    )
    _write_owner_file(manifest, manifest_bytes)

    active_body: dict[str, object] = {
        "generation": generation,
        "manifest_path": "manifests/local-inference-manifest.json",
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "trust_key_path": "trust/local-inference-ed25519.pub",
        "trust_key_sha256": _sha256_bytes(public_key),
    }
    active_config = root / "state" / "active-local-inference.json"
    active_bytes = _canonical_json_bytes(
        _signed_envelope(
            private_key,
            domain="tuntun.local-inference-active.v1",
            body=active_body,
        )
    )
    _write_owner_file(active_config, active_bytes)

    monkeypatch.setattr(model_adapters, "_FIXED_LOCAL_INFERENCE_ROOT", root)
    return _ProductionInstall(
        root,
        private_key,
        active_config,
        manifest,
        trust_key,
        model_files,
        recorder,
    )


def _install_fake_onnx_modules(
    monkeypatch: pytest.MonkeyPatch,
    *,
    vad_runtime_state_shape: tuple[int, int, int] = (2, 1, 128),
) -> _FakeOnnxRecorder:
    recorder = _FakeOnnxRecorder()

    class FakeArray:
        def __init__(
            self,
            frame: bytes = b"",
            *,
            label: str = "",
            shape: tuple[int, ...] | None = None,
            value: object = None,
        ) -> None:
            self.frame = frame
            self.label = label
            self.shape = shape
            self.value = value
            self.assigned_indices: list[int] = []
            self.assigned_values: list[FakeArray] = []
            self.views: list[FakeArray] = []
            self.divisors: list[float] = []
            self.addends: list[float] = []
            self.wiped = False

        def astype(self, _dtype: object) -> FakeArray:
            self.label = "signed-float"
            return self

        def __add__(self, addend: float) -> FakeArray:
            clone = self._clone()
            clone.addends.append(addend)
            return clone

        def __truediv__(self, scale: float) -> FakeArray:
            clone = self._clone()
            clone.divisors.append(scale)
            return clone

        def item(self) -> object:
            return self.value

        def _clone(self) -> FakeArray:
            clone = FakeArray(
                frame=self.frame,
                label=self.label,
                shape=self.shape,
                value=self.value,
            )
            clone.assigned_indices = [*self.assigned_indices]
            clone.assigned_values = [*self.assigned_values]
            clone.views = [*self.views]
            clone.divisors = [*self.divisors]
            clone.addends = [*self.addends]
            return clone

        def fill(self, value: object) -> None:
            assert value == 0
            self.wiped = True
            for view in self.views:
                view.wiped = True

        def __getitem__(self, key: object) -> FakeArray:
            assert isinstance(key, tuple)
            sliced_shape: tuple[int, ...]
            if self.shape == (1, 8, 32):
                assert len(key) == 3
                assert key[0] == 0
                assert isinstance(key[1], slice)
                start = 0 if key[1].start is None else key[1].start
                assert key[1].stop is None
                assert key[2] == slice(None, None, None)
                sliced_shape = (8 - start, 32)
            elif self.shape == (1, 96):
                assert len(key) == 2
                assert key[0] == 0
                assert key[1] == slice(None, None, None)
                sliced_shape = (96,)
            else:
                raise AssertionError(f"unexpected getitem shape {self.shape!r}")
            sliced = FakeArray(
                frame=self.frame, label=self.label, shape=sliced_shape, value=self.value
            )
            sliced.divisors = [*self.divisors]
            sliced.addends = [*self.addends]
            self.views.append(sliced)
            return sliced

        def __setitem__(self, key: object, value: object) -> None:
            assert isinstance(value, FakeArray)
            assert isinstance(key, tuple)
            if self.shape == (1, 76, 32, 1):
                assert value.shape is not None
                assert 1 <= value.shape[0] <= 8
                assert value.shape[1] == 32
                assert value.divisors == [10.0]
                assert value.addends == [2.0]
                assert len(key) == 4
                assert key[0] == 0
                assert isinstance(key[1], slice)
                assert key[2] == slice(None, None, None)
                assert key[3] == 0
                assert key[1].start is not None
                self.assigned_indices.append(key[1].start)
                self.assigned_values.append(value)
                return
            if self.shape == (1, 16, 96):
                assert value.shape == (96,)
                assert len(key) == 3
                assert key[0] == 0
                assert isinstance(key[1], int)
                assert key[2] == slice(None, None, None)
                self.assigned_indices.append(key[1])
                self.assigned_values.append(value)
                return
            raise AssertionError(f"unexpected assignment shape {self.shape!r}")

        def reshape(self, rows: int, columns: int) -> FakeArray:
            self.shape = (rows, columns)
            return self

    class FakeNumpy:
        __version__ = "2.4.0"
        int16 = object()
        int64 = object()
        float32 = object()

        @staticmethod
        def frombuffer(frame: bytes, *, dtype: object) -> FakeArray:
            assert dtype is FakeNumpy.int16
            return FakeArray(frame)

        @staticmethod
        def zeros(shape: tuple[int, ...], *, dtype: object) -> FakeArray:
            assert dtype is FakeNumpy.float32
            return FakeArray(label="zeros", shape=shape)

        @staticmethod
        def ones(shape: tuple[int, ...], *, dtype: object) -> FakeArray:
            assert dtype is FakeNumpy.float32
            return FakeArray(label="ones", shape=shape)

        @staticmethod
        def array(value: object, *, dtype: object) -> FakeArray:
            assert dtype is FakeNumpy.int64
            return FakeArray(label="scalar", shape=(), value=value)

    class FakeSessionOptions:
        def __init__(self) -> None:
            self.enable_mem_pattern = True
            self.enable_cpu_mem_arena = True
            self.intra_op_num_threads = 0
            self.inter_op_num_threads = 0
            self.execution_mode = None

    class FakeInferenceSession:
        def __init__(
            self,
            model_bytes: bytes,
            *,
            sess_options: object,
            providers: list[str],
        ) -> None:
            assert type(model_bytes) is bytes
            assert type(sess_options) is FakeSessionOptions
            assert sess_options.intra_op_num_threads == 1
            assert sess_options.inter_op_num_threads == 1
            assert sess_options.execution_mode == "ORT_SEQUENTIAL"
            assert providers == ["CPUExecutionProvider"]
            self.model_bytes = model_bytes

        def run(self, output_names: object, inputs: dict[str, object]) -> object:
            recorder.calls.append(_FakeOnnxCall(self.model_bytes, output_names, inputs))
            if b"melspectrogram" in self.model_bytes:
                assert set(inputs) == {"input"}
                array = inputs["input"]
                assert isinstance(array, FakeArray)
                assert array.shape == (1, 1760)
                assert array.label == "signed-float"
                assert 32768.0 not in array.divisors
                mel = FakeArray(label="mel", shape=(1, 8, 32))
                recorder.mel_outputs.append(mel)
                return [mel]
            if b"embedding" in self.model_bytes:
                assert set(inputs) == {"input_1"}
                mel_window = inputs["input_1"]
                assert isinstance(mel_window, FakeArray)
                assert mel_window.shape == (1, 76, 32, 1)
                assert mel_window.label == "ones"
                embedding = FakeArray(label="embedding", shape=(1, 96))
                recorder.embedding_outputs.append(embedding)
                return [embedding]
            if self.model_bytes == OPENWAKEWORD_WAKE_CLASSIFIER_BYTES:
                assert set(inputs) == {"input"}
                history = inputs["input"]
                assert isinstance(history, FakeArray)
                assert history.shape == (1, 16, 96)
                if recorder.classifier_failures_remaining:
                    recorder.classifier_failures_remaining -= 1
                    classifier_output = FakeArray(label="classifier-output", shape=(), value=2.0)
                    recorder.classifier_outputs.append(classifier_output)
                    return [classifier_output]
                classifier_output = FakeArray(label="classifier-output", shape=(), value=0.9)
                recorder.classifier_outputs.append(classifier_output)
                return [classifier_output]
            if self.model_bytes == OPENWAKEWORD_STOP_CLASSIFIER_BYTES:
                assert set(inputs) == {"input"}
                history = inputs["input"]
                assert isinstance(history, FakeArray)
                assert history.shape == (1, 16, 96)
                classifier_output = FakeArray(label="classifier-output", shape=(), value=0.95)
                recorder.classifier_outputs.append(classifier_output)
                return [classifier_output]
            if self.model_bytes == SILERO_VAD_MODEL_BYTES:
                assert set(inputs) == {"input", "state", "sr"}
                audio = inputs["input"]
                state = inputs["state"]
                sample_rate = inputs["sr"]
                assert isinstance(audio, FakeArray)
                assert audio.shape == (1, 576)
                recorder.vad_audio_inputs.append(audio)
                if recorder.vad_control_flow_error is not None:
                    raise recorder.vad_control_flow_error
                assert isinstance(state, FakeArray)
                assert isinstance(sample_rate, FakeArray)
                assert sample_rate.value == 16_000
                next_state = FakeArray(label="next-state", shape=vad_runtime_state_shape)
                probability = FakeArray(label="vad-probability", shape=(), value=0.9)
                recorder.vad_output_states.append(next_state)
                recorder.vad_probability_outputs.append(probability)
                return [probability, next_state]
            raise AssertionError("unexpected model bytes")

    class FakeOnnxRuntime:
        __version__ = "1.23.2"
        SessionOptions = FakeSessionOptions
        InferenceSession = FakeInferenceSession

        class ExecutionMode:
            ORT_SEQUENTIAL = "ORT_SEQUENTIAL"

    monkeypatch.setitem(sys.modules, "numpy", FakeNumpy())
    monkeypatch.setitem(sys.modules, "onnxruntime", FakeOnnxRuntime())
    return recorder


def _rewrite_active_generation(install: _ProductionInstall, generation: int) -> None:
    manifest_bytes = install.manifest.read_bytes()
    public_key = install.trust_key.read_bytes()
    body: dict[str, object] = {
        "generation": generation,
        "manifest_path": "manifests/local-inference-manifest.json",
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "trust_key_path": "trust/local-inference-ed25519.pub",
        "trust_key_sha256": _sha256_bytes(public_key),
    }
    install.active_config.chmod(0o600)
    _write_owner_file(
        install.active_config,
        _canonical_json_bytes(
            _signed_envelope(
                install.private_key,
                domain="tuntun.local-inference-active.v1",
                body=body,
            )
        ),
    )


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
    object.__setattr__(capability, "reset", lambda: None)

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


def test_public_loader_accepts_openwakeword_pipeline_and_silero_stateful_profiles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)

    wake = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )
    stop = LocalStopInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=STOP_KEYWORD_MODEL_ID,
            purpose="stop",
        )
    )
    capabilities = load_verified_local_inference_capabilities()
    vad = LocalVadInferenceAdapter(
        capabilities.vad,
        expected_model_id=capabilities.vad.model_id,
    )

    assert [wake.infer_score(WAKE_FRAME) for _ in range(6)] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert [stop.infer_score(WAKE_FRAME) for _ in range(6)] == [
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.95,
    ]
    assert vad.infer_voice_score(VAD_FRAME) == 900_000
    assert vad.infer_voice_score(VAD_FRAME) == 900_000
    assert capabilities.state_generation == 7
    assert capabilities.wake.model_id == HELLO_WAKE_MODEL_ID
    assert capabilities.stop.model_id == STOP_KEYWORD_MODEL_ID

    calls = install.recorder.calls
    assert [call.model_bytes for call in calls[:3]] == [
        OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES,
        OPENWAKEWORD_WAKE_EMBEDDING_BYTES,
        OPENWAKEWORD_WAKE_CLASSIFIER_BYTES,
    ]
    wake_melspec_inputs = [
        call.inputs["input"]
        for call in calls
        if call.model_bytes == OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES
    ]
    assert [getattr(pcm, "shape", None) for pcm in wake_melspec_inputs] == [(1, 1760)] * 6
    assert all(32768.0 not in getattr(pcm, "divisors", []) for pcm in wake_melspec_inputs)
    assert [getattr(pcm, "label", None) for pcm in wake_melspec_inputs] == ["signed-float"] * 6
    wake_embedding_inputs = [
        call.inputs["input_1"]
        for call in calls
        if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
    ]
    assert [getattr(window, "shape", None) for window in wake_embedding_inputs] == [
        (1, 76, 32, 1)
    ] * 6
    assert [getattr(window, "label", None) for window in wake_embedding_inputs] == ["ones"] * 6
    assert [getattr(window, "assigned_indices", None) for window in wake_embedding_inputs] == [
        [68],
        [60, 68],
        [52, 60, 68],
        [44, 52, 60, 68],
        [36, 44, 52, 60, 68],
        [28, 36, 44, 52, 60, 68],
    ]
    wake_classifier_inputs = [
        call.inputs["input"]
        for call in calls
        if call.model_bytes == OPENWAKEWORD_WAKE_CLASSIFIER_BYTES
    ]
    assert [getattr(history, "shape", None) for history in wake_classifier_inputs] == [
        (1, 16, 96),
        (1, 16, 96),
        (1, 16, 96),
        (1, 16, 96),
        (1, 16, 96),
        (1, 16, 96),
    ]
    assert [getattr(history, "assigned_indices", None) for history in wake_classifier_inputs] == [
        [15],
        [14, 15],
        [13, 14, 15],
        [12, 13, 14, 15],
        [11, 12, 13, 14, 15],
        [10, 11, 12, 13, 14, 15],
    ]
    assert [
        [getattr(value, "shape", None) for value in getattr(history, "assigned_values", [])]
        for history in wake_classifier_inputs
    ] == [
        [(96,)],
        [(96,), (96,)],
        [(96,), (96,), (96,)],
        [(96,), (96,), (96,), (96,)],
        [(96,), (96,), (96,), (96,), (96,)],
        [(96,), (96,), (96,), (96,), (96,), (96,)],
    ]
    assert [call.model_bytes for call in calls[18:21]] == [
        OPENWAKEWORD_STOP_MELSPECTROGRAM_BYTES,
        OPENWAKEWORD_STOP_EMBEDDING_BYTES,
        OPENWAKEWORD_STOP_CLASSIFIER_BYTES,
    ]
    vad_calls = [call for call in calls if call.model_bytes == SILERO_VAD_MODEL_BYTES]
    assert len(vad_calls) == 2
    assert set(vad_calls[0].inputs) == {"input", "state", "sr"}
    assert set(vad_calls[1].inputs) == {"input", "state", "sr"}
    assert vad_calls[1].inputs["state"] is install.recorder.vad_output_states[0]


def test_openwakeword_melspec_input_preserves_signed_pcm_amplitudes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    wake = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )
    negative_frame = (-1_234).to_bytes(2, "little", signed=True) + b"\x00" * (WAKE_FRAME_BYTES - 2)

    assert wake.infer_score(negative_frame) == 0.0

    melspec_input = next(
        call.inputs["input"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES
    )
    assert getattr(melspec_input, "label", None) == "signed-float"
    assert getattr(melspec_input, "frame", b"")[:960] == b"\x00" * 960
    assert (
        int.from_bytes(getattr(melspec_input, "frame", b"")[960:962], "little", signed=True)
        == -1_234
    )


def test_openwakeword_success_wipes_evicted_rolling_mel_and_feature_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    wake = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )

    for _ in range(11):
        wake.infer_score(WAKE_FRAME)

    first_mel_increment = cast(
        Any,
        next(
            call.inputs["input_1"]
            for call in install.recorder.calls
            if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
        ),
    ).assigned_values[0]
    assert first_mel_increment.wiped is True

    for _ in range(6):
        wake.infer_score(WAKE_FRAME)

    assert cast(Any, install.recorder.embedding_outputs[0]).wiped is True


def test_local_adapters_reset_wipes_openwakeword_and_silero_runtime_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    capabilities = load_verified_local_inference_capabilities()
    wake = LocalWakeInferenceAdapter(capabilities.wake)
    vad = LocalVadInferenceAdapter(capabilities.vad, expected_model_id=capabilities.vad.model_id)

    assert wake.infer_score(WAKE_FRAME) == 0.0
    wake_embedding = next(
        call.inputs["input_1"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
    )
    wake_feature = next(
        call.inputs["input"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_CLASSIFIER_BYTES
    )
    wake.reset()

    assert getattr(wake_embedding, "wiped", None) is True
    assert getattr(wake_feature, "wiped", None) is True

    assert vad.infer_voice_score(VAD_FRAME) == 900_000
    first_state = install.recorder.vad_output_states[0]
    assert cast(Any, install.recorder.vad_audio_inputs[0]).wiped is True
    assert cast(Any, install.recorder.vad_probability_outputs[0]).wiped is True
    vad.reset()
    assert getattr(first_state, "wiped", None) is True
    assert vad.infer_voice_score(VAD_FRAME) == 900_000
    vad_calls = [
        call for call in install.recorder.calls if call.model_bytes == SILERO_VAD_MODEL_BYTES
    ]
    assert vad_calls[-1].inputs["state"] is not first_state


def test_openwakeword_failure_resets_transactional_state_and_retry_starts_clean(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(
        tmp_path,
        monkeypatch,
        classifier_failures_remaining=1,
    )
    wake = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )

    with pytest.raises(
        LocalInferenceRuntimeUnavailable,
        match="^local-inference-runtime-unavailable$",
    ) as raised:
        wake.infer_score(WAKE_FRAME)

    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None
    failed_embedding_input = next(
        call.inputs["input_1"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
    )
    failed_classifier_input = next(
        call.inputs["input"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_CLASSIFIER_BYTES
    )
    assert getattr(failed_embedding_input, "wiped", None) is True
    assert cast(Any, install.recorder.mel_outputs[0]).wiped is True
    assert cast(Any, failed_embedding_input).assigned_values[0].wiped is True
    assert cast(Any, install.recorder.embedding_outputs[0]).wiped is True
    assert getattr(failed_classifier_input, "wiped", None) is True
    assert cast(Any, install.recorder.classifier_outputs[0]).wiped is True

    assert wake.infer_score(WAKE_FRAME) == 0.0
    classifier_inputs = [
        call.inputs["input"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_CLASSIFIER_BYTES
    ]
    assert getattr(classifier_inputs[-1], "assigned_indices", None) == [15]


def test_silero_control_flow_resets_state_context_and_wipes_transient_input(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    vad = LocalVadInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=VAD_MODEL_ID,
            purpose="vad",
        ),
        expected_model_id=VAD_MODEL_ID,
    )
    first_frame = b"\x7f" * VAD_FRAME_BYTES

    assert vad.infer_voice_score(first_frame) == 900_000
    first_state = install.recorder.vad_output_states[0]
    install.recorder.vad_control_flow_error = asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        vad.infer_voice_score(b"\x02" * VAD_FRAME_BYTES)

    assert getattr(first_state, "wiped", None) is True
    assert cast(Any, install.recorder.vad_audio_inputs[-1]).wiped is True

    install.recorder.vad_control_flow_error = None
    assert vad.infer_voice_score(VAD_FRAME) == 900_000
    retry_audio = cast(Any, install.recorder.vad_audio_inputs[-1])
    assert retry_audio.frame[:128] == b"\x00" * 128
    vad_calls = [
        call for call in install.recorder.calls if call.model_bytes == SILERO_VAD_MODEL_BYTES
    ]
    assert vad_calls[-1].inputs["state"] is not first_state


def test_openwakeword_failure_after_committed_state_resets_old_and_candidate_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    wake = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )

    assert wake.infer_score(WAKE_FRAME) == 0.0
    first_mel_increment = cast(
        Any,
        next(
            call.inputs["input_1"]
            for call in install.recorder.calls
            if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
        ),
    ).assigned_values[0]
    first_embedding = install.recorder.embedding_outputs[0]
    install.recorder.classifier_failures_remaining = 1

    with pytest.raises(LocalInferenceRuntimeUnavailable):
        wake.infer_score(WAKE_FRAME)

    failed_embedding_input = [
        call.inputs["input_1"]
        for call in install.recorder.calls
        if call.model_bytes == OPENWAKEWORD_WAKE_EMBEDDING_BYTES
    ][-1]
    failed_mel_increment = cast(Any, failed_embedding_input).assigned_values[-1]
    assert failed_mel_increment is not first_mel_increment
    assert first_mel_increment.wiped is True
    assert cast(Any, first_embedding).wiped is True
    assert failed_mel_increment.wiped is True


def test_openwakeword_profile_rejects_single_raw_pcm_model_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_production_local_inference(
        tmp_path,
        monkeypatch,
        legacy_single_raw_pcm_contract=True,
    )

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "missing_state_input_name",
        "wrong_window_samples",
        "wrong_context_samples",
        "wrong_state_shape",
        "wrong_sample_rate",
    ),
)
def test_silero_profile_rejects_missing_state_or_wrong_window_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    _install_production_local_inference(
        tmp_path,
        monkeypatch,
        vad_calibration_mutation=mutation,
    )

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=VAD_MODEL_ID,
            purpose="vad",
        )


def test_silero_profile_rejects_wrong_runtime_state_output_shape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_production_local_inference(
        tmp_path,
        monkeypatch,
        vad_runtime_state_shape=(2, 1, 64),
    )
    vad = LocalVadInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=VAD_MODEL_ID,
            purpose="vad",
        ),
        expected_model_id=VAD_MODEL_ID,
    )

    with pytest.raises(
        LocalInferenceRuntimeUnavailable,
        match="^local-inference-runtime-unavailable$",
    ) as raised:
        vad.infer_voice_score(VAD_FRAME)
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None


def test_silero_state_is_instance_local_between_independent_capabilities(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    first = LocalVadInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=VAD_MODEL_ID,
            purpose="vad",
        ),
        expected_model_id=VAD_MODEL_ID,
    )
    second = LocalVadInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=VAD_MODEL_ID,
            purpose="vad",
        ),
        expected_model_id=VAD_MODEL_ID,
    )

    assert first.infer_voice_score(VAD_FRAME) == 900_000
    assert first.infer_voice_score(VAD_FRAME) == 900_000
    assert second.infer_voice_score(VAD_FRAME) == 900_000

    vad_calls = [
        call for call in install.recorder.calls if call.model_bytes == SILERO_VAD_MODEL_BYTES
    ]
    assert vad_calls[1].inputs["state"] is install.recorder.vad_output_states[0]
    assert vad_calls[2].inputs["state"] is not install.recorder.vad_output_states[1]


def test_public_loader_rejects_fixture_constant_score_runtime_in_production(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_production_local_inference(
        tmp_path,
        monkeypatch,
        runtime_name=FIXTURE_RUNTIME_NAME,
        runtime_version=FIXTURE_RUNTIME_VERSION,
        runtime_inventory_sha256=FIXTURE_RUNTIME_INVENTORY_SHA256,
        runtime_factory="_load_fixture_local_score_runtime",
        model_file_name="model.json",
        use_fixture_constant_score_payloads=True,
    )

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


def test_public_loader_rejects_manifest_symlink_without_following_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    target = install.root / "manifests" / "attacker.json"
    target.write_bytes(install.manifest.read_bytes())
    target.chmod(0o400)
    install.manifest.chmod(0o600)
    install.manifest.unlink()
    install.manifest.symlink_to(target)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


def test_public_loader_rejects_noncanonical_or_duplicate_active_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    install.active_config.chmod(0o600)
    install.active_config.write_text(
        '{"schema_version":"tuntun.local-inference-active.v1",'
        '"schema_version":"tuntun.local-inference-active.v1"}',
        encoding="utf-8",
    )
    install.active_config.chmod(0o400)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


@pytest.mark.parametrize(
    ("runtime_name", "runtime_version", "inventory_sha256"),
    (
        ("attacker-runtime", GOVERNED_ONNX_RUNTIME_VERSION, GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256),
        (GOVERNED_ONNX_RUNTIME_NAME, "9.9.9", GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256),
        (GOVERNED_ONNX_RUNTIME_NAME, GOVERNED_ONNX_RUNTIME_VERSION, OTHER_SHA256),
    ),
)
def test_public_loader_rejects_wrong_runtime_binding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    runtime_name: str,
    runtime_version: str,
    inventory_sha256: str,
) -> None:
    _install_production_local_inference(
        tmp_path,
        monkeypatch,
        runtime_name=runtime_name,
        runtime_version=runtime_version,
        runtime_inventory_sha256=inventory_sha256,
    )

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


def test_public_loader_revalidates_generation_after_loading_artifacts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    adapter_module = cast(Any, model_adapters)
    original_open = cast(Callable[..., int], adapter_module.os.open)
    active_opens = 0

    def racing_open(path: os.PathLike[str] | str, flags: int, *args: Any) -> int:
        nonlocal active_opens
        if Path(path) == install.active_config:
            active_opens += 1
            if active_opens == 2:
                _rewrite_active_generation(install, generation=8)
        return original_open(path, flags, *args)

    monkeypatch.setattr(adapter_module.os, "open", racing_open)

    with pytest.raises(LocalInferenceBindingError, match="^local-inference-binding-rejected$"):
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )


def test_public_loader_lease_rejects_model_mutation_after_successful_load(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    adapter = LocalWakeInferenceAdapter(
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )
    )

    install.model_files[HELLO_WAKE_MODEL_ID].chmod(0o600)
    install.model_files[HELLO_WAKE_MODEL_ID].write_bytes(_fixture_model_bytes(score=0.1))
    install.model_files[HELLO_WAKE_MODEL_ID].chmod(0o400)

    with pytest.raises(
        LocalInferenceRuntimeUnavailable,
        match="^local-inference-runtime-unavailable$",
    ):
        adapter.infer_score(WAKE_FRAME)


def test_public_loader_sanitizes_private_runtime_parse_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install = _install_production_local_inference(tmp_path, monkeypatch)
    model_path = install.model_files[HELLO_WAKE_MODEL_ID]
    model_path.chmod(0o600)
    private_payload = b'{"score":"private child voice sentinel"}'
    model_path.write_bytes(private_payload)
    model_path.chmod(0o400)

    with pytest.raises(
        LocalInferenceBindingError,
        match="^local-inference-binding-rejected$",
    ) as raised:
        load_verified_local_inference_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            purpose="wake",
        )

    rendered = f"{raised.value!s} {raised.value!r}"
    assert "private" not in rendered
    assert "child voice" not in rendered
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None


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


def test_local_adapter_per_frame_checks_metadata_without_rehashing_artifacts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    capability, _backend, _installed = _wake_capability(
        tmp_path,
        _WakeBackend([0.9, 0.8]),
    )
    wake_adapter = LocalWakeInferenceAdapter(capability)
    adapter_module = cast(Any, model_adapters)
    rehashes = 0

    def forbidden_rehash(*args: object, **kwargs: object) -> None:
        del args, kwargs
        nonlocal rehashes
        rehashes += 1
        raise AssertionError("per-frame inference rehashed signed model artifacts")

    monkeypatch.setattr(adapter_module, "_hash_exact_fd", forbidden_rehash)

    assert wake_adapter.infer_score(WAKE_FRAME) == 0.9
    assert wake_adapter.infer_score(WAKE_FRAME) == 0.8
    assert rehashes == 0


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
