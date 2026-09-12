from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import stat
import struct
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID, WAKE_FRAME_BYTES
from tuntun_edge.local_inference import bundle as bundle_module
from tuntun_edge.local_inference.bundle import (
    LocalInferenceBundleError,
    LocalInferenceRootReader,
    VerifiedLocalInferenceBundle,
    validate_signed_local_inference_root,
    verify_local_inference_bundle,
)

REVISION = "a" * 64
LOCAL_VAD_MODEL_ID = "vad-local-v1"
CALIBRATION_REPORT_PATH = "calibration-report.json"
ACTIVE_CONFIG_RELATIVE_PATH = "state/active-local-inference.json"
TRUST_KEY_RELATIVE_PATH = "trust/local-inference-ed25519.pub"
MANIFEST_RELATIVE_PATH = "manifests/local-inference-manifest.json"
LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN = "tuntun.local-inference-active.v1"
LOCAL_INFERENCE_MANIFEST_DOMAIN = "tuntun.local-inference-manifest.v1"
GOVERNED_ONNX_RUNTIME_NAME = "tuntun.governed-onnx-local-runtime.v1"
GOVERNED_ONNX_RUNTIME_VERSION = "onnxruntime==1.23.2"
GOVERNED_ONNX_RUNTIME_MODULE = "tuntun_edge.audio.model_adapters"
GOVERNED_ONNX_RUNTIME_FACTORY = "_load_governed_onnx_local_runtime"

OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES = b"governed-onnx-wake-melspectrogram-model"
OPENWAKEWORD_WAKE_EMBEDDING_BYTES = b"governed-onnx-wake-embedding-model"
OPENWAKEWORD_WAKE_CLASSIFIER_BYTES = b"governed-onnx-wake-classifier-model"
OPENWAKEWORD_STOP_MELSPECTROGRAM_BYTES = b"governed-onnx-stop-melspectrogram-model"
OPENWAKEWORD_STOP_EMBEDDING_BYTES = b"governed-onnx-stop-embedding-model"
OPENWAKEWORD_STOP_CLASSIFIER_BYTES = b"governed-onnx-stop-classifier-model"
SILERO_VAD_MODEL_BYTES = b"governed-onnx-silero-vad-model"


@dataclass(frozen=True, slots=True)
class SignedLocalInferenceBundleFixture:
    manifest_sha256: str
    relative_paths: list[str]
    trust_key_sha256: str


class DictRootReader:
    def __init__(self, members: dict[str, bytes]) -> None:
        self._members = members

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes:
        data = self._members[relative_path]
        if len(data) > max_bytes:
            raise AssertionError("test fixture exceeded max_bytes")
        if exact_size is not None and len(data) != exact_size:
            raise AssertionError("test fixture exact_size mismatch")
        return data

    def list_relative_paths(self) -> frozenset[str]:
        return frozenset(self._members)


def _accepts_local_inference_root_reader(
    reader: LocalInferenceRootReader,
) -> LocalInferenceRootReader:
    return reader


def _bundle_module_any() -> Any:
    return cast(Any, bundle_module)


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _signed_envelope(
    private_key: Ed25519PrivateKey,
    *,
    domain: str,
    body: dict[str, object],
    signing_domain: str | None = None,
) -> bytes:
    payload = _canonical_json_bytes(body)
    signature_domain = domain if signing_domain is None else signing_domain
    signature = private_key.sign(signature_domain.encode("ascii") + b"\0" + payload)
    return _canonical_json_bytes(
        {
            "body": body,
            "schema_version": domain,
            "signature_b64": base64.b64encode(signature).decode("ascii"),
        }
    )


def _governed_onnx_runtime_inventory_sha256() -> str:
    return hashlib.sha256(
        b"tuntun.governed-onnx-local-runtime.v1\0"
        b"tuntun_edge.audio.model_adapters\0"
        b"_load_governed_onnx_local_runtime\0"
        b"onnxruntime==1.23.2\0"
        b"numpy==2.4.0\0"
        b"schema=tuntun.openwakeword-onnx-pipeline.v1:raw-context=480:"
        b"melspec=1760-to-8x32:mel-window=76x32:embedding-input=1x76x32x1\0"
        b"schema=tuntun.silero-vad-onnx-stateful.v1:resettable",
    ).hexdigest()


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
                "input_name": "input_1",
                "input_shape": [1, 76, 32, 1],
                "output_index": 0,
                "path": "embedding_model.onnx",
            },
            "initial_zero_prediction_frames": 5,
            "melspectrogram_model": {
                "input_name": "input",
                "mel_bins": 32,
                "mel_frames": 76,
                "mel_increment_frames": 8,
                "mel_transform_add": 2.0,
                "mel_transform_divide": 10.0,
                "output_index": 0,
                "path": "melspectrogram.onnx",
                "pcm_input_samples": 1760,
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


def _silero_vad_calibration_bytes() -> bytes:
    return _canonical_json_bytes(
        {
            "context_samples": 64,
            "method_name": "infer_voice_score",
            "model": {
                "input_name": "input",
                "output_name": "output",
                "path": "model.onnx",
                "sample_rate_input_name": "sr",
                "state_input_name": "state",
                "state_output_name": "stateN",
            },
            "output_kind": "probability_float32",
            "pcm_window_bytes": VAD_FRAME_BYTES,
            "pcm_window_samples": VAD_FRAME_BYTES // 2,
            "sample_rate_hz": 16_000,
            "schema_version": "tuntun.silero-vad-onnx-stateful.v1",
            "state_shape": [2, 1, 128],
        }
    )


def _model_manifest_entry(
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
    files = (*artifacts, (CALIBRATION_REPORT_PATH, calibration_bytes))
    return {
        "calibration_report_sha256": _sha256_bytes(calibration_bytes),
        "files": [
            {"path": path, "sha256": _sha256_bytes(data), "size": len(data)} for path, data in files
        ],
        "frame_bytes": frame_bytes,
        "frame_label": frame_label,
        "loaded_sha256": _sha256_bytes(b"".join(data for _path, data in files)),
        "method_name": method_name,
        "model_id": model_id,
        "purpose": purpose,
        "revision": revision,
    }


def build_signed_local_inference_bundle(
    tmp_path: Path,
    *,
    generation: int,
    active_mutator: Callable[[dict[str, object]], None] | None = None,
    manifest_mutator: Callable[[dict[str, object]], None] | None = None,
    members_mutator: Callable[[dict[str, bytes]], None] | None = None,
    manifest_signing_domain: str | None = None,
    manifest_private_key: Ed25519PrivateKey | None = None,
) -> tuple[Path, SignedLocalInferenceBundleFixture]:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=Encoding.Raw,
        format=PublicFormat.Raw,
    )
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
            LOCAL_VAD_MODEL_ID,
            "vad",
            "infer_voice_score",
            VAD_FRAME_BYTES,
            "vad-frame-contract",
            (("model.onnx", SILERO_VAD_MODEL_BYTES),),
            _silero_vad_calibration_bytes(),
        ),
    )
    model_entries = [
        _model_manifest_entry(
            model_id=model_id,
            revision=REVISION,
            purpose=purpose,
            method_name=method_name,
            frame_bytes=frame_bytes,
            frame_label=frame_label,
            artifacts=artifacts,
            calibration_bytes=calibration,
        )
        for (
            model_id,
            purpose,
            method_name,
            frame_bytes,
            frame_label,
            artifacts,
            calibration,
        ) in model_specs
    ]
    manifest_body: dict[str, object] = {
        "generation": generation,
        "models": model_entries,
        "runtime": {
            "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
            "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
            "inventory_sha256": _governed_onnx_runtime_inventory_sha256(),
            "name": GOVERNED_ONNX_RUNTIME_NAME,
            "runtime_download": False,
            "version": GOVERNED_ONNX_RUNTIME_VERSION,
        },
    }
    if manifest_mutator is not None:
        manifest_mutator(manifest_body)
    manifest_bytes = _signed_envelope(
        private_key if manifest_private_key is None else manifest_private_key,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=manifest_body,
        signing_domain=manifest_signing_domain,
    )
    active_body: dict[str, object] = {
        "generation": generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256_bytes(public_key),
    }
    if active_mutator is not None:
        active_mutator(active_body)
    active_config_bytes = _signed_envelope(
        private_key,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
    )

    members: dict[str, bytes] = {
        ACTIVE_CONFIG_RELATIVE_PATH: active_config_bytes,
        TRUST_KEY_RELATIVE_PATH: public_key,
        MANIFEST_RELATIVE_PATH: manifest_bytes,
    }
    for (
        model_id,
        _purpose,
        _method_name,
        _frame_bytes,
        _frame_label,
        artifacts,
        calibration,
    ) in model_specs:
        for path, data in (*artifacts, (CALIBRATION_REPORT_PATH, calibration)):
            members[f"models/{model_id}/{REVISION}/{path}"] = data

    if members_mutator is not None:
        members_mutator(members)

    bundle_path = tmp_path / "local-inference-bundle.zip"
    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative_path, data in members.items():
            info = zipfile.ZipInfo(relative_path)
            info.external_attr = (stat.S_IFREG | 0o400) << 16
            archive.writestr(info, data)
    return (
        bundle_path,
        SignedLocalInferenceBundleFixture(
            manifest_sha256=_sha256_bytes(manifest_bytes),
            relative_paths=sorted(members),
            trust_key_sha256=_sha256_bytes(public_key),
        ),
    )


def test_verify_bundle_accepts_signed_fixed_layout(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )

    assert verified.generation == 7
    assert verified.manifest_sha256 == expected.manifest_sha256
    assert verified.trust_key_sha256 == expected.trust_key_sha256
    assert sorted(file.relative_path for file in verified.files) == expected.relative_paths
    assert verified.materialization_claims == {
        "network": "not_used",
        "runtime_loaded": "not_run",
        "model_quality_claim": "not_made",
    }


def test_verified_bundle_carries_descriptor_bound_source_metadata(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    source = verified._require_source_binding()

    assert source.source_path == bundle_path
    assert source.leaf.size == bundle_path.stat(follow_symlinks=False).st_size
    assert sorted(member.relative_path for member in source.members) == expected.relative_paths
    assert sorted(member.sha256 for member in source.members) == sorted(
        file.sha256 for file in verified.files
    )


def test_verified_source_reopen_rejects_path_replacement_after_verification(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    replacement_dir = tmp_path / "replacement"
    replacement_dir.mkdir(mode=0o700)
    replacement_path, _replacement = build_signed_local_inference_bundle(
        replacement_dir,
        generation=8,
    )
    replacement_path.replace(bundle_path)

    with pytest.raises(LocalInferenceBundleError) as exc_info:
        bundle_module._open_verified_bundle_source_reader(verified)

    assert str(exc_info.value) == "local-inference-materializer-rejected"


def test_verified_source_reopen_rejects_in_place_source_mutation_and_closes_descriptors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    with bundle_path.open("r+b") as bundle_file:
        first_byte = bundle_file.read(1)
        bundle_file.seek(0)
        bundle_file.write(b"\0" if first_byte != b"\0" else b"\1")
    real_close = os.close
    closed: list[int] = []

    def recording_close(fd: int) -> None:
        closed.append(fd)
        real_close(fd)

    monkeypatch.setattr(_bundle_module_any().os, "close", recording_close)

    with pytest.raises(LocalInferenceBundleError) as exc_info:
        bundle_module._open_verified_bundle_source_reader(verified)

    assert str(exc_info.value) == "local-inference-materializer-rejected"
    assert closed


def test_validate_signed_root_preserves_cancelled_error() -> None:
    class CancellingRootReader:
        def read_required_file(
            self,
            relative_path: str,
            *,
            max_bytes: int,
            exact_size: int | None = None,
        ) -> bytes:
            del relative_path, max_bytes, exact_size
            raise asyncio.CancelledError

        def list_relative_paths(self) -> frozenset[str]:
            return frozenset()

    with pytest.raises(asyncio.CancelledError):
        validate_signed_local_inference_root(
            _accepts_local_inference_root_reader(CancellingRootReader())
        )


def test_verify_bundle_preserves_cancelled_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    monkeypatch.setattr(
        bundle_module,
        "_open_bundle_via_descriptors",
        lambda _bundle_path: (_ for _ in ()).throw(asyncio.CancelledError),
    )

    with pytest.raises(asyncio.CancelledError):
        verify_local_inference_bundle(
            bundle_path,
            expected_trust_key_sha256=expected.trust_key_sha256,
        )


def test_open_verified_source_reader_preserves_cancelled_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    monkeypatch.setattr(
        bundle_module,
        "_open_bundle_via_descriptors",
        lambda _source_path: (_ for _ in ()).throw(asyncio.CancelledError),
    )

    with pytest.raises(asyncio.CancelledError):
        bundle_module._open_verified_bundle_source_reader(verified)


def _assert_bundle_rejected(bundle_path: Path, expected_trust_key_sha256: str) -> None:
    with pytest.raises(LocalInferenceBundleError) as exc_info:
        verify_local_inference_bundle(
            bundle_path,
            expected_trust_key_sha256=expected_trust_key_sha256,
        )
    assert str(exc_info.value) == "local-inference-materializer-rejected"


def _assert_root_rejected(reader: LocalInferenceRootReader) -> None:
    with pytest.raises(LocalInferenceBundleError) as exc_info:
        validate_signed_local_inference_root(reader)
    assert str(exc_info.value) == "local-inference-materializer-rejected"


def _zip_members(bundle_path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(bundle_path, "r") as archive:
        return {info.filename: archive.read(info) for info in archive.infolist()}


def _replace_zip_member(bundle_path: Path, relative_path: str, data: bytes) -> None:
    replacements = {relative_path: data}
    _rewrite_zip(bundle_path, lambda members: members.update(replacements))


def _rewrite_zip(
    bundle_path: Path,
    mutator: Callable[[dict[str, bytes]], None],
) -> None:
    with zipfile.ZipFile(bundle_path, "r") as archive:
        members = {info.filename: archive.read(info) for info in archive.infolist()}
    mutator(members)
    rewrite_path = bundle_path.with_name(f"{bundle_path.stem}-rewrite.zip")
    with zipfile.ZipFile(rewrite_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative_path, data in members.items():
            archive.writestr(relative_path, data)
    rewrite_path.replace(bundle_path)


def _patch_first_local_header_u32(bundle_path: Path, offset: int, value: int) -> None:
    data = bytearray(bundle_path.read_bytes())
    local = data.find(b"PK\x03\x04")
    assert local >= 0
    data[local + offset : local + offset + 4] = struct.pack("<L", value)
    bundle_path.write_bytes(data)


def _patch_first_central_header_u32(bundle_path: Path, offset: int, value: int) -> None:
    data = bytearray(bundle_path.read_bytes())
    central = data.find(b"PK\x01\x02")
    assert central >= 0
    data[central + offset : central + offset + 4] = struct.pack("<L", value)
    bundle_path.write_bytes(data)


def _eocd_central_directory_size(bundle_path: Path) -> int:
    data = bundle_path.read_bytes()
    eocd = data.rfind(b"PK\x05\x06")
    assert eocd >= 0
    return int(struct.unpack("<L", data[eocd + 12 : eocd + 16])[0])


def _patch_zip_flags(bundle_path: Path, mask: int) -> None:
    data = bytearray(bundle_path.read_bytes())
    cursor = 0
    while True:
        local = data.find(b"PK\x03\x04", cursor)
        if local < 0:
            break
        flags = struct.unpack("<H", data[local + 6 : local + 8])[0]
        data[local + 6 : local + 8] = struct.pack("<H", flags | mask)
        cursor = local + 4
    cursor = 0
    while True:
        central = data.find(b"PK\x01\x02", cursor)
        if central < 0:
            break
        flags = struct.unpack("<H", data[central + 8 : central + 10])[0]
        data[central + 8 : central + 10] = struct.pack("<H", flags | mask)
        cursor = central + 4
    bundle_path.write_bytes(data)


def _patch_zip_compression(bundle_path: Path, compression_method: int) -> None:
    data = bytearray(bundle_path.read_bytes())
    local = data.find(b"PK\x03\x04")
    central = data.find(b"PK\x01\x02")
    assert local >= 0 and central >= 0
    data[local + 8 : local + 10] = struct.pack("<H", compression_method)
    data[central + 10 : central + 12] = struct.pack("<H", compression_method)
    bundle_path.write_bytes(data)


def _models(manifest_body: dict[str, object]) -> list[dict[str, object]]:
    models = manifest_body["models"]
    assert isinstance(models, list)
    return [model for model in models if isinstance(model, dict)]


def _files(model: dict[str, object]) -> list[dict[str, object]]:
    files = model["files"]
    assert isinstance(files, list)
    return [file for file in files if isinstance(file, dict)]


def _set_model_loaded_sha256(model: dict[str, object], ordered_data: list[bytes]) -> None:
    model["loaded_sha256"] = _sha256_bytes(b"".join(ordered_data))


def test_verify_bundle_rejects_relative_bundle_path(tmp_path: Path) -> None:
    _bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    _assert_bundle_rejected(Path("local-inference-bundle.zip"), expected.trust_key_sha256)


def test_verify_bundle_rejects_symlinked_parent(tmp_path: Path) -> None:
    real_parent = tmp_path / "real"
    real_parent.mkdir(mode=0o700)
    bundle_path, expected = build_signed_local_inference_bundle(real_parent, generation=7)
    symlink_parent = tmp_path / "link"
    symlink_parent.symlink_to(real_parent, target_is_directory=True)

    _assert_bundle_rejected(symlink_parent / bundle_path.name, expected.trust_key_sha256)


def test_verify_bundle_rejects_group_or_world_writable_parent(tmp_path: Path) -> None:
    unsafe_parent = tmp_path / "unsafe"
    unsafe_parent.mkdir(mode=0o700)
    bundle_path, expected = build_signed_local_inference_bundle(unsafe_parent, generation=7)
    unsafe_parent.chmod(0o777)
    try:
        _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)
    finally:
        unsafe_parent.chmod(0o700)


def test_verify_bundle_rejects_parent_mode_change_between_open_and_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    real_fstat = os.fstat
    calls_by_fd: dict[int, int] = {}

    def unstable_fstat(fd: int) -> os.stat_result:
        metadata = real_fstat(fd)
        if stat.S_ISDIR(metadata.st_mode):
            calls_by_fd[fd] = calls_by_fd.get(fd, 0) + 1
            if calls_by_fd[fd] >= 2:
                values = list(metadata)
                values[0] = metadata.st_mode | stat.S_IWGRP
                return os.stat_result(values)
        return metadata

    monkeypatch.setattr(_bundle_module_any().os, "fstat", unstable_fstat)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_parent_component_replacement_after_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    real_stat = os.stat

    def unstable_component_stat(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
        follow_symlinks: bool = True,
    ) -> os.stat_result:
        metadata = real_stat(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        if dir_fd is not None and follow_symlinks is False and stat.S_ISDIR(metadata.st_mode):
            values = list(metadata)
            values[0] = metadata.st_mode | stat.S_IWGRP
            return os.stat_result(values)
        return metadata

    monkeypatch.setattr(_bundle_module_any().os, "stat", unstable_component_stat)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_symlinked_bundle_leaf(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    symlink_path = tmp_path / "bundle-link.zip"
    symlink_path.symlink_to(bundle_path)

    _assert_bundle_rejected(symlink_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_duplicate_zip_member(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    with zipfile.ZipFile(bundle_path, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(ACTIVE_CONFIG_RELATIVE_PATH, b"duplicate")

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_does_not_use_whole_archive_accumulator(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    def fail_whole_archive_read(*_args: object, **_kwargs: object) -> bytes:
        raise AssertionError("whole archive accumulator used")

    class ForbiddenBytesIO:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            raise AssertionError("BytesIO archive accumulator used")

    monkeypatch.setattr(
        bundle_module,
        "_read_exact_fd",
        fail_whole_archive_read,
        raising=False,
    )
    if hasattr(_bundle_module_any(), "io"):
        monkeypatch.setattr(_bundle_module_any().io, "BytesIO", ForbiddenBytesIO)

    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )

    assert verified.generation == 7


def test_open_verified_bundle_source_reader_has_explicit_close_lifetime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    real_close = os.close
    closed: list[int] = []

    def recording_close(fd: int) -> None:
        closed.append(fd)
        real_close(fd)

    monkeypatch.setattr(_bundle_module_any().os, "close", recording_close)
    reader = bundle_module._open_verified_bundle_source_reader(verified)
    assert hasattr(reader, "close")
    reader.revalidate_source_binding()
    assert reader.read_required_file(
        ACTIVE_CONFIG_RELATIVE_PATH,
        max_bytes=8_192,
    )
    reader.revalidate_source_binding()

    closed.clear()
    reader.close()

    assert closed
    with pytest.raises(LocalInferenceBundleError):
        reader.revalidate_source_binding()
    with pytest.raises(LocalInferenceBundleError):
        reader.read_required_file(
            ACTIVE_CONFIG_RELATIVE_PATH,
            max_bytes=8_192,
        )


@pytest.mark.parametrize(
    "relative_path",
    [
        "/absolute-member",
        "models/../escape",
    ],
)
def test_verify_bundle_rejects_hostile_zip_member_paths(
    tmp_path: Path,
    relative_path: str,
) -> None:
    def add_hostile_member(members: dict[str, bytes]) -> None:
        members[relative_path] = b"hostile"

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        members_mutator=add_hostile_member,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_zip_symlink_external_attributes(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    symlink_info = zipfile.ZipInfo("models/symlink")
    symlink_info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(bundle_path, "a") as archive:
        archive.writestr(symlink_info, b"target")

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_absent_zip_external_file_type_bits(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    _patch_first_central_header_u32(bundle_path, offset=38, value=0o400 << 16)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


@pytest.mark.parametrize("flag", [0x1, 0x40, 0x2000])
def test_verify_bundle_rejects_encrypted_zip_entry(tmp_path: Path, flag: int) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    _patch_zip_flags(bundle_path, flag)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_zip_entry_count_over_bound(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    with zipfile.ZipFile(bundle_path, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        for index in range(260):
            archive.writestr(f"extras/zero-{index}.txt", b"0")

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_central_directory_size_over_bound(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    central_directory_size = _eocd_central_directory_size(bundle_path)

    monkeypatch.setattr(
        bundle_module,
        "MAX_ZIP_CENTRAL_DIRECTORY_BYTES",
        central_directory_size,
    )
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    assert verified.generation == 7

    monkeypatch.setattr(
        bundle_module,
        "MAX_ZIP_CENTRAL_DIRECTORY_BYTES",
        central_directory_size - 1,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_unsupported_compression_method(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    _patch_zip_compression(bundle_path, 12)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_local_and_central_size_mismatch(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    _patch_first_local_header_u32(bundle_path, offset=22, value=1)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_local_and_central_crc_mismatch(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    _patch_first_local_header_u32(bundle_path, offset=14, value=0)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


@pytest.mark.parametrize(
    ("patcher", "offset"),
    [
        (_patch_first_central_header_u32, 20),
        (_patch_first_central_header_u32, 24),
    ],
)
def test_verify_bundle_rejects_zip_size_overflow(
    tmp_path: Path,
    patcher: Callable[[Path, int, int], None],
    offset: int,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    patcher(bundle_path, offset, 0xFFFFFFFF)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_entry_streaming_more_bytes_than_declared(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    real_open = zipfile.ZipFile.open

    class OversizedStream:
        def __init__(self, size: int) -> None:
            self._payload = b"x" * (size + 1)
            self._read = False

        def __enter__(self) -> OversizedStream:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self, _size: int = -1) -> bytes:
            if self._read:
                return b""
            self._read = True
            return self._payload

    def open_with_oversized_stream(
        self: zipfile.ZipFile,
        name: object,
        mode: str = "r",
        pwd: bytes | None = None,
        *,
        force_zip64: bool = False,
    ) -> object:
        del pwd, force_zip64
        if isinstance(name, zipfile.ZipInfo) and name.filename == ACTIVE_CONFIG_RELATIVE_PATH:
            return OversizedStream(name.file_size)
        return real_open(self, cast(str | zipfile.ZipInfo, name), mode)

    monkeypatch.setattr(_bundle_module_any().zipfile.ZipFile, "open", open_with_oversized_stream)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_extra_zip_member(tmp_path: Path) -> None:
    def add_extra_member(members: dict[str, bytes]) -> None:
        members["extras/unlisted.txt"] = b"not signed"

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        members_mutator=add_extra_member,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_shared_signed_root_validator_rejects_extra_inventory(tmp_path: Path) -> None:
    bundle_path, _expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    members = _zip_members(bundle_path)
    members["extras/unlisted.txt"] = b"not signed"
    reader = _accepts_local_inference_root_reader(DictRootReader(members))

    _assert_root_rejected(reader)


@pytest.mark.parametrize("failure", ["root_snapshot", "leaf_snapshot", "zip_open", "revalidate"])
def test_verify_bundle_closes_descriptors_on_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    real_close = os.close
    closed: list[int] = []

    def recording_close(fd: int) -> None:
        closed.append(fd)
        real_close(fd)

    monkeypatch.setattr(_bundle_module_any().os, "close", recording_close)
    if failure == "root_snapshot":
        real_fstat = os.fstat
        calls = 0

        def failing_first_fstat(fd: int) -> os.stat_result:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError("root snapshot failed")
            return real_fstat(fd)

        monkeypatch.setattr(_bundle_module_any().os, "fstat", failing_first_fstat)
    elif failure == "leaf_snapshot":
        monkeypatch.setattr(
            bundle_module,
            "_snapshot_bundle_leaf",
            lambda _fd: (_ for _ in ()).throw(LocalInferenceBundleError()),
        )
    elif failure == "zip_open":
        monkeypatch.setattr(
            bundle_module,
            "_open_descriptor_zip_reader",
            lambda _opened: (_ for _ in ()).throw(LocalInferenceBundleError()),
        )
    else:
        monkeypatch.setattr(
            bundle_module,
            "_revalidate_opened_bundle",
            lambda _opened: (_ for _ in ()).throw(LocalInferenceBundleError()),
        )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)
    assert closed


def test_verified_bundle_materialization_claims_are_immutable(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )

    with pytest.raises(TypeError):
        cast(dict[str, str], verified.materialization_claims)["network"] = "used"


def test_verified_bundle_public_constructor_cannot_inject_source_binding() -> None:
    with pytest.raises(TypeError):
        _bundle_module_any().VerifiedLocalInferenceBundle(
            generation=1,
            manifest_sha256="0" * 64,
            trust_key_sha256="1" * 64,
            files=(),
            materialization_claims={},
            _source=object(),
        )

    bundle = VerifiedLocalInferenceBundle(
        generation=1,
        manifest_sha256="0" * 64,
        trust_key_sha256="1" * 64,
        files=(),
        materialization_claims={},
    )
    with pytest.raises(LocalInferenceBundleError):
        bundle_module._open_verified_bundle_source_reader(bundle)


def test_verify_bundle_rejects_missing_active_config(tmp_path: Path) -> None:
    def remove_active_config(members: dict[str, bytes]) -> None:
        members.pop(ACTIVE_CONFIG_RELATIVE_PATH)

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        members_mutator=remove_active_config,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_noncanonical_active_json(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    with zipfile.ZipFile(bundle_path, "r") as archive:
        active = json.loads(archive.read(ACTIVE_CONFIG_RELATIVE_PATH))
    _replace_zip_member(
        bundle_path,
        ACTIVE_CONFIG_RELATIVE_PATH,
        json.dumps(active, indent=2, sort_keys=True).encode("utf-8"),
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_duplicate_active_json_key(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    duplicate_key_active = (
        b'{"body":{"generation":7,"generation":7},'
        b'"schema_version":"tuntun.local-inference-active.v1","signature_b64":"AA=="}'
    )
    _replace_zip_member(bundle_path, ACTIVE_CONFIG_RELATIVE_PATH, duplicate_key_active)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_manifest_digest_mismatch(tmp_path: Path) -> None:
    def mutate_active(active_body: dict[str, object]) -> None:
        active_body["manifest_sha256"] = "e" * 64

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        active_mutator=mutate_active,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_trust_key_digest_mismatch(tmp_path: Path) -> None:
    def mutate_active(active_body: dict[str, object]) -> None:
        active_body["trust_key_sha256"] = "e" * 64

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        active_mutator=mutate_active,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_wrong_signature_domain(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_signing_domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_wrong_signature(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_private_key=Ed25519PrivateKey.generate(),
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_runtime_download_true(tmp_path: Path) -> None:
    def mutate_manifest(manifest_body: dict[str, object]) -> None:
        runtime = manifest_body["runtime"]
        assert isinstance(runtime, dict)
        runtime["runtime_download"] = True

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_mutator=mutate_manifest,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


@pytest.mark.parametrize("field", ["size", "sha256"])
def test_verify_bundle_rejects_model_file_size_or_hash_mismatch(
    tmp_path: Path,
    field: str,
) -> None:
    def mutate_manifest(manifest_body: dict[str, object]) -> None:
        first_file = _files(_models(manifest_body)[0])[0]
        first_file[field] = 1 if field == "size" else "e" * 64

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_mutator=mutate_manifest,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_total_model_bytes_over_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    monkeypatch.setattr(bundle_module, "MAX_TOTAL_MODEL_BYTES", 10)

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_profile_referencing_artifact_absent_from_manifest(
    tmp_path: Path,
) -> None:
    mutated_calibration = _canonical_json_bytes(
        {
            **json.loads(_openwakeword_calibration_bytes()),
            "melspectrogram_model": {
                **json.loads(_openwakeword_calibration_bytes())["melspectrogram_model"],
                "path": "missing.onnx",
            },
        }
    )
    wake_artifacts = [
        ("melspectrogram.onnx", OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES),
        ("embedding_model.onnx", OPENWAKEWORD_WAKE_EMBEDDING_BYTES),
        ("model.onnx", OPENWAKEWORD_WAKE_CLASSIFIER_BYTES),
        (CALIBRATION_REPORT_PATH, mutated_calibration),
    ]

    def mutate_manifest(manifest_body: dict[str, object]) -> None:
        wake = _models(manifest_body)[0]
        wake["calibration_report_sha256"] = _sha256_bytes(mutated_calibration)
        for file_entry in _files(wake):
            if file_entry["path"] == CALIBRATION_REPORT_PATH:
                file_entry["sha256"] = _sha256_bytes(mutated_calibration)
                file_entry["size"] = len(mutated_calibration)
        _set_model_loaded_sha256(wake, [data for _path, data in wake_artifacts])

    def mutate_members(members: dict[str, bytes]) -> None:
        members[f"models/{HELLO_WAKE_MODEL_ID}/{REVISION}/{CALIBRATION_REPORT_PATH}"] = (
            mutated_calibration
        )

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_mutator=mutate_manifest,
        members_mutator=mutate_members,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_manifest_extra_onnx_artifact_not_permitted_by_profile(
    tmp_path: Path,
) -> None:
    extra_artifact = ("extra.onnx", b"extra governed bytes")
    ordered_wake_data = [
        OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES,
        OPENWAKEWORD_WAKE_EMBEDDING_BYTES,
        OPENWAKEWORD_WAKE_CLASSIFIER_BYTES,
        _openwakeword_calibration_bytes(),
        extra_artifact[1],
    ]

    def mutate_manifest(manifest_body: dict[str, object]) -> None:
        wake = _models(manifest_body)[0]
        _files(wake).append(
            {
                "path": extra_artifact[0],
                "sha256": _sha256_bytes(extra_artifact[1]),
                "size": len(extra_artifact[1]),
            }
        )
        _set_model_loaded_sha256(wake, ordered_wake_data)

    def mutate_members(members: dict[str, bytes]) -> None:
        members[f"models/{HELLO_WAKE_MODEL_ID}/{REVISION}/{extra_artifact[0]}"] = extra_artifact[1]

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_mutator=mutate_manifest,
        members_mutator=mutate_members,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)


def test_verify_bundle_rejects_alphabetical_loaded_sha256_when_manifest_order_differs(
    tmp_path: Path,
) -> None:
    wake_data_by_path = {
        CALIBRATION_REPORT_PATH: _openwakeword_calibration_bytes(),
        "embedding_model.onnx": OPENWAKEWORD_WAKE_EMBEDDING_BYTES,
        "melspectrogram.onnx": OPENWAKEWORD_WAKE_MELSPECTROGRAM_BYTES,
        "model.onnx": OPENWAKEWORD_WAKE_CLASSIFIER_BYTES,
    }

    def mutate_manifest(manifest_body: dict[str, object]) -> None:
        wake = _models(manifest_body)[0]
        sorted_paths = sorted(str(file_entry["path"]) for file_entry in _files(wake))
        wake["loaded_sha256"] = _sha256_bytes(
            b"".join(wake_data_by_path[str(path)] for path in sorted_paths)
        )

    bundle_path, expected = build_signed_local_inference_bundle(
        tmp_path,
        generation=7,
        manifest_mutator=mutate_manifest,
    )

    _assert_bundle_rejected(bundle_path, expected.trust_key_sha256)
