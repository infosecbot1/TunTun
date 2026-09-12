from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import stat
import struct
import zipfile
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tuntun_edge.audio import model_adapters
from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID, WAKE_FRAME_BYTES
from tuntun_edge.local_inference import atomic_exchange as atomic_exchange_module
from tuntun_edge.local_inference import bundle as bundle_module
from tuntun_edge.local_inference import materializer as materializer_module
from tuntun_edge.local_inference.atomic_exchange import AtomicExchangeUnavailable
from tuntun_edge.local_inference.bundle import (
    LocalInferenceBundleError,
    LocalInferenceRootReader,
    VerifiedLocalInferenceBundle,
    validate_signed_local_inference_root,
    verify_local_inference_bundle,
)
from tuntun_edge.local_inference.materializer import (
    DescriptorRootReader,
    LocalInferenceMaterializerError,
    MaterializationResult,
    RootPublisher,
    stage_verified_local_inference_root,
    validate_materialized_local_inference_root,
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


def _materializer_module_any() -> Any:
    return cast(Any, materializer_module)


def _materializer_attr(name: str) -> Any:
    return getattr(materializer_module, name)


def _last_journal_record(path: Path) -> dict[str, Any]:
    records = [json.loads(line) for line in path.read_text().splitlines() if line]
    assert records
    return cast(dict[str, Any], records[-1])


def _journal_records(path: Path) -> list[dict[str, Any]]:
    return [
        cast(dict[str, Any], json.loads(line)) for line in path.read_text().splitlines() if line
    ]


def _write_journal_records(path: Path, records: tuple[dict[str, Any], ...]) -> None:
    path.write_bytes(b"".join(_canonical_json_bytes(record) + b"\n" for record in records))
    path.chmod(0o600)


def _write_journal_clone(source_path: Path, destination_path: Path, journal_name: str) -> None:
    records = _journal_records(source_path)
    cloned: list[dict[str, Any]] = []
    for record in records:
        cloned_record = dict(record)
        cloned_record["journal_name"] = journal_name
        cloned.append(cloned_record)
    _write_journal_records(destination_path, tuple(cloned))


def _committed_clone_records_from_prepared(
    prepared: dict[str, Any],
    *,
    journal_name: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    prepared_clone = dict(prepared)
    prepared_clone["journal_name"] = journal_name
    committed = dict(prepared_clone)
    committed["state"] = "committed"
    committed["old_root_residue"] = False
    return prepared_clone, committed


def _sample_prepared_journal_record() -> dict[str, Any]:
    return {
        "schema_version": materializer_module.JOURNAL_SCHEMA_VERSION,
        "operation_kind": "first_install",
        "state": "prepared",
        "journal_name": ".local-inference-journal-7-token.json",
        "parent": {"dev": 1, "ino": 2, "mode": 0o700, "uid": os.geteuid()},
        "final_name": "local-inference",
        "stage_name": ".local-inference-stage-7-token",
        "stage": {
            "dev": 3,
            "ino": 4,
            "mode": 0o700,
            "uid": os.geteuid(),
            "generation": 7,
            "manifest_sha256": "a" * 64,
            "trust_key_sha256": "b" * 64,
        },
        "final_before": {
            "exists": False,
            "generation": None,
            "manifest_sha256": None,
            "trust_key_sha256": None,
        },
        "old_root_residue": False,
    }


def _sample_committed_journal_record(prepared: dict[str, Any]) -> dict[str, Any]:
    committed = dict(prepared)
    committed["state"] = "committed"
    committed["old_root_residue"] = False
    return committed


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


def _verified_bundle_for_stage(tmp_path: Path) -> VerifiedLocalInferenceBundle:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    return verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )


def _assert_materializer_rejected(operation: Callable[[], object]) -> None:
    with pytest.raises(LocalInferenceMaterializerError) as exc_info:
        operation()
    assert str(exc_info.value) == "local-inference-materializer-rejected"


@dataclass(slots=True)
class RecordingRootPublisher:
    calls: list[tuple[str, str, str]]

    def publish_new_root(self, parent_fd: int, stage_name: str, final_name: str) -> None:
        self.calls.append(("publish_new_root", stage_name, final_name))
        with suppress(FileNotFoundError):
            os.stat(final_name, dir_fd=parent_fd, follow_symlinks=False)
            raise FileExistsError(final_name)
        os.rename(stage_name, final_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)

    def exchange_roots(self, parent_fd: int, final_name: str, stage_name: str) -> None:
        self.calls.append(("exchange_roots", final_name, stage_name))
        temp_name = f".test-exchange-{os.getpid()}-{len(self.calls)}"
        os.rename(final_name, temp_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        os.rename(stage_name, final_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        os.rename(temp_name, stage_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)


@dataclass(slots=True)
class UnavailableRootPublisher:
    calls: list[tuple[str, str, str]]

    def publish_new_root(self, parent_fd: int, stage_name: str, final_name: str) -> None:
        del parent_fd
        self.calls.append(("publish_new_root", stage_name, final_name))
        raise AtomicExchangeUnavailable()

    def exchange_roots(self, parent_fd: int, final_name: str, stage_name: str) -> None:
        del parent_fd
        self.calls.append(("exchange_roots", final_name, stage_name))
        raise AtomicExchangeUnavailable()


@dataclass(slots=True)
class ReplacingRootPublisher:
    calls: list[tuple[str, str, str]]
    moved_stage: Path
    moved_final: Path | None = None

    def publish_new_root(self, parent_fd: int, stage_name: str, final_name: str) -> None:
        self.calls.append(("publish_new_root", stage_name, final_name))
        os.rename(stage_name, self.moved_stage, src_dir_fd=parent_fd)
        os.mkdir(final_name, 0o700, dir_fd=parent_fd)

    def exchange_roots(self, parent_fd: int, final_name: str, stage_name: str) -> None:
        self.calls.append(("exchange_roots", final_name, stage_name))
        os.rename(stage_name, self.moved_stage, src_dir_fd=parent_fd)
        assert self.moved_final is not None
        os.rename(final_name, self.moved_final, src_dir_fd=parent_fd)
        os.mkdir(final_name, 0o700, dir_fd=parent_fd)


class _FakeGovernedRuntime:
    __slots__ = (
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
        method_name: str,
        files: tuple[tuple[str, bytes], ...],
    ) -> None:
        del method_name, files
        self.model_id = model_id
        self.revision = revision
        self.calibration_report_sha256 = calibration_report_sha256
        self.loaded_sha256 = loaded_sha256
        self.runtime_download = False

    def infer_score(self, _frame: bytes) -> float:
        return 0.0

    def infer_voice_score(self, _frame: bytes) -> int:
        return 0

    def reset(self) -> None:
        return


def _materialize_local_inference_bundle_for_test(
    bundle_path: Path,
    *,
    install_root: Path,
    trust_key_sha256: str,
    expect_current_generation: int | None,
    publisher: RootPublisher | None,
    fault_injection: Callable[[str], None] | None = None,
) -> MaterializationResult:
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=trust_key_sha256,
    )
    return materializer_module.materialize_verified_local_inference_bundle(
        verified,
        install_root=install_root,
        expect_current_generation=expect_current_generation,
        publisher=publisher,
        fault_injection=fault_injection,
    )


def test_first_install_uses_descriptor_no_replace_publish(tmp_path: Path) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert result.generation == 7
    assert result.bundle.manifest_sha256 == expected.manifest_sha256
    assert publisher.calls[0][0] == "publish_new_root"
    assert publisher.calls[0][1].startswith(".local-inference-stage-7-")
    assert publisher.calls[0][2] == "local-inference"
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_update_uses_descriptor_exchange_and_loader_can_read_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )

    result = _materialize_local_inference_bundle_for_test(
        new_bundle_path,
        install_root=install_root,
        trust_key_sha256=new_expected.trust_key_sha256,
        expect_current_generation=6,
        publisher=update_publisher,
    )

    assert result.generation == 7
    assert result.old_root_residue is not None
    assert update_publisher.calls[0][0] == "exchange_roots"
    assert update_publisher.calls[0][1] == "local-inference"
    assert update_publisher.calls[0][2].startswith(".local-inference-stage-7-")
    validate_materialized_local_inference_root(install_root, expected=result.bundle)
    monkeypatch.setattr(model_adapters, "_FIXED_LOCAL_INFERENCE_ROOT", install_root)
    monkeypatch.setattr(
        model_adapters,
        "_load_governed_onnx_local_runtime",
        _FakeGovernedRuntime,
    )
    capabilities = model_adapters.load_verified_local_inference_capabilities()
    assert capabilities.state_generation == 7


def test_first_install_lost_response_reconciles_final_without_republishing(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_publish(point: str) -> None:
        if point == "after_first_install_publish_before_commit":
            raise OSError("simulated lost response")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_publish,
        )
    )
    assert install_root.is_dir()
    calls_after_crash = list(publisher.calls)

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert result.generation == 7
    assert result.old_root_residue is None
    assert publisher.calls == calls_after_crash
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_update_lost_response_reconciles_final_and_preserves_old_residue(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )

    def crash_after_exchange(point: str) -> None:
        if point == "after_update_exchange_before_commit":
            raise OSError("simulated lost response")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=update_publisher,
            fault_injection=crash_after_exchange,
        )
    )
    calls_after_crash = list(update_publisher.calls)

    result = _materialize_local_inference_bundle_for_test(
        new_bundle_path,
        install_root=install_root,
        trust_key_sha256=new_expected.trust_key_sha256,
        expect_current_generation=6,
        publisher=update_publisher,
    )

    assert result.generation == 7
    assert result.old_root_residue is not None
    assert result.old_root_residue.is_dir()
    assert update_publisher.calls == calls_after_crash
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_first_install_prepared_journal_recovery_retries_no_replace_publish(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_journal(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            raise OSError("simulated crash before publish")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_journal,
        )
    )
    assert publisher.calls == []
    assert not install_root.exists()

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert result.generation == 7
    assert publisher.calls[0][0] == "publish_new_root"
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_update_prepared_journal_recovery_retries_exchange_and_keeps_residue(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    old_result = _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )

    def crash_after_journal(point: str) -> None:
        if point == "after_update_exchange_journal_before_publish":
            raise OSError("simulated crash before exchange")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=update_publisher,
            fault_injection=crash_after_journal,
        )
    )
    assert update_publisher.calls == []
    validate_materialized_local_inference_root(install_root, expected=old_result.bundle)

    result = _materialize_local_inference_bundle_for_test(
        new_bundle_path,
        install_root=install_root,
        trust_key_sha256=new_expected.trust_key_sha256,
        expect_current_generation=6,
        publisher=update_publisher,
    )

    assert result.old_root_residue is not None
    assert result.old_root_residue.is_dir()
    assert update_publisher.calls[0][0] == "exchange_roots"
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_parent_drift_after_journal_fails_before_publish(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def make_parent_world_writable(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            tmp_path.chmod(0o777)

    try:
        _assert_materializer_rejected(
            lambda: _materialize_local_inference_bundle_for_test(
                bundle_path,
                install_root=install_root,
                trust_key_sha256=expected.trust_key_sha256,
                expect_current_generation=None,
                publisher=publisher,
                fault_injection=make_parent_world_writable,
            )
        )
    finally:
        tmp_path.chmod(0o700)
    assert publisher.calls == []
    assert not install_root.exists()


def test_first_install_rejects_final_replacement_at_native_call_boundary(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    moved_stage = tmp_path / "moved-stage"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = ReplacingRootPublisher(calls=[], moved_stage=moved_stage)

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
        )
    )

    assert publisher.calls[0][0] == "publish_new_root"
    assert moved_stage.is_dir()
    assert install_root.is_dir()
    assert sorted(path.name for path in install_root.iterdir()) == []


def test_update_rejects_final_replacement_at_native_call_boundary_without_deletion(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )
    moved_stage = tmp_path / "moved-new-stage"
    moved_final = tmp_path / "moved-old-final"
    update_publisher = ReplacingRootPublisher(
        calls=[],
        moved_stage=moved_stage,
        moved_final=moved_final,
    )

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=update_publisher,
        )
    )

    assert update_publisher.calls[0][0] == "exchange_roots"
    assert moved_stage.is_dir()
    assert moved_final.is_dir()
    assert install_root.is_dir()
    assert sorted(path.name for path in install_root.iterdir()) == []


def test_exchange_unavailable_rejects_before_modifying_existing_final(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    old_result = _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )
    unavailable = UnavailableRootPublisher(calls=[])

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=unavailable,
        )
    )

    assert unavailable.calls == [("exchange_roots", "local-inference", unavailable.calls[0][2])]
    validate_materialized_local_inference_root(install_root, expected=old_result.bundle)


def test_update_journal_records_parent_old_final_stage_and_pending_residue(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )

    result = _materialize_local_inference_bundle_for_test(
        new_bundle_path,
        install_root=install_root,
        trust_key_sha256=new_expected.trust_key_sha256,
        expect_current_generation=6,
        publisher=update_publisher,
    )
    journal = _last_journal_record(result.journal_path)

    assert journal["operation_kind"] == "update_exchange"
    assert journal["state"] == "committed"
    assert journal["old_root_residue"] is True
    for section in ("parent", "stage", "final_before"):
        for key in ("dev", "ino", "mode", "uid"):
            assert isinstance(journal[section][key], int)
    assert result.old_root_residue is not None
    assert result.old_root_residue.is_dir()


def test_materialization_failure_and_recovery_do_not_call_deletion_syscalls(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])
    deletion_calls: list[str] = []

    def forbidden_unlink(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        del dir_fd
        deletion_calls.append(f"unlink:{path!s}")
        raise AssertionError("unlink must not be called")

    def forbidden_rmdir(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        del dir_fd
        deletion_calls.append(f"rmdir:{path!s}")
        raise AssertionError("rmdir must not be called")

    def crash_after_journal(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            raise OSError("simulated crash before publish")

    monkeypatch.setattr(_materializer_module_any().os, "unlink", forbidden_unlink)
    monkeypatch.setattr(_materializer_module_any().os, "rmdir", forbidden_rmdir)

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_journal,
        )
    )
    _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert deletion_calls == []


def test_materialization_preserves_control_flow_faults(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def cancel_after_journal(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=cancel_after_journal,
        )


def test_atomic_exchange_rejects_non_component_operands_before_native_call() -> None:
    with pytest.raises(AtomicExchangeUnavailable):
        atomic_exchange_module.atomic_publish_new_root(10, "/absolute-stage", "final")
    with pytest.raises(AtomicExchangeUnavailable):
        atomic_exchange_module.atomic_exchange_roots(10, "final", "nested/stage")


def test_default_atomic_exchange_unavailable_fails_before_first_install_final_mutation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    def unavailable(_parent_fd: int, _stage_name: str, _final_name: str) -> None:
        raise AtomicExchangeUnavailable()

    monkeypatch.setattr(materializer_module, "atomic_publish_new_root", unavailable)

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=None,
        )
    )

    assert not install_root.exists()


def test_final_cas_drift_after_stage_validation_fails_before_exchange(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )
    moved_final = tmp_path / "moved-before-cas"

    def replace_final_before_locked_cas(point: str) -> None:
        if point == "after_stage_fsync_before_journal":
            install_root.replace(moved_final)
            install_root.mkdir(mode=0o700)

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=update_publisher,
            fault_injection=replace_final_before_locked_cas,
        )
    )

    assert update_publisher.calls == []
    assert moved_final.is_dir()
    assert install_root.is_dir()
    assert sorted(path.name for path in install_root.iterdir()) == []


def test_recovery_rejects_ambiguous_stage_identity_without_deletion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_journal(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            raise OSError("simulated crash before publish")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_journal,
        )
    )
    stage_roots = sorted(
        path for path in tmp_path.iterdir() if path.name.startswith(".local-inference-stage-")
    )
    assert len(stage_roots) == 1
    original_stage = stage_roots[0]
    moved_stage = tmp_path / "moved-ambiguous-stage"
    original_stage.replace(moved_stage)
    original_stage.mkdir(mode=0o700)
    deletion_calls: list[str] = []

    def forbidden_rmdir(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        del dir_fd
        deletion_calls.append(f"rmdir:{path!s}")
        raise AssertionError("rmdir must not be called")

    monkeypatch.setattr(_materializer_module_any().os, "rmdir", forbidden_rmdir)

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
        )
    )

    assert deletion_calls == []
    assert moved_stage.is_dir()
    assert original_stage.is_dir()
    assert not install_root.exists()


def test_locked_final_cas_binds_identity_and_signed_state_in_one_snapshot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    duplicate_dir = tmp_path / "duplicate-old"
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    first_publisher = RecordingRootPublisher(calls=[])
    update_publisher = RecordingRootPublisher(calls=[])
    old_result = _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=first_publisher,
    )
    stage_verified_local_inference_root(old_result.bundle, stage_root=duplicate_dir)
    moved_original = tmp_path / "moved-original-after-cas"
    read_locked_snapshot = _materializer_attr("_read_locked_installed_state_snapshot")
    calls = 0

    def swapping_locked_snapshot(parent: object) -> object:
        nonlocal calls
        snapshot = read_locked_snapshot(parent)
        calls += 1
        if calls == 3:
            install_root.replace(moved_original)
            duplicate_dir.replace(install_root)
        return snapshot

    monkeypatch.setattr(
        materializer_module,
        "_read_locked_installed_state_snapshot",
        swapping_locked_snapshot,
    )

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=update_publisher,
        )
    )

    assert update_publisher.calls == []
    assert moved_original.is_dir()
    assert install_root.is_dir()


def test_committed_journal_accumulation_is_bounded_without_deletion(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_bundle_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    old_result = _materialize_local_inference_bundle_for_test(
        old_bundle_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )
    for index in range(15):
        name = f".local-inference-journal-extra-{index}.json"
        path = tmp_path / name
        _write_journal_clone(old_result.journal_path, path, name)

    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16
    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_bundle_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=RecordingRootPublisher(calls=[]),
        )
    )
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16


def test_recovery_allows_exact_journal_cap_before_recovering_prepared_transaction(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_journal(point: str) -> None:
        if point == "after_first_install_journal_before_publish":
            raise OSError("simulated crash before publish")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_journal,
        )
    )
    journals = sorted(tmp_path.glob(".local-inference-journal-*.json"))
    assert len(journals) == 1
    prepared = cast(
        dict[str, Any],
        materializer_module._last_complete_journal_record(journals[0].read_bytes()),
    )
    for index in range(15):
        name = f".local-inference-journal-extra-{index}.json"
        _write_journal_records(
            tmp_path / name,
            _committed_clone_records_from_prepared(prepared, journal_name=name),
        )
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert result.generation == 7
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_lost_response_reconciliation_allows_exact_journal_cap(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )
    for index in range(15):
        name = f".local-inference-journal-extra-{index}.json"
        _write_journal_clone(result.journal_path, tmp_path / name, name)
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16

    reconciled = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )

    assert reconciled.generation == 7
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16


def test_valid_json_without_terminal_newline_is_not_a_complete_journal_append() -> None:
    prepared = _sample_prepared_journal_record()
    committed = _sample_committed_journal_record(prepared)
    data = _canonical_json_bytes(prepared) + b"\n" + _canonical_json_bytes(committed)

    assert materializer_module._last_complete_journal_record(data) == prepared


def test_corrupt_interior_journal_record_is_rejected() -> None:
    prepared = _sample_prepared_journal_record()
    committed = _sample_committed_journal_record(prepared)
    data = (
        _canonical_json_bytes(prepared) + b"\nnot-json\n" + _canonical_json_bytes(committed) + b"\n"
    )

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(data)


def test_journal_parser_rejects_more_than_prepared_and_committed_records() -> None:
    prepared = _sample_prepared_journal_record()
    committed = _sample_committed_journal_record(prepared)
    duplicate_committed = _sample_committed_journal_record(prepared)
    data = b"".join(
        _canonical_json_bytes(record) + b"\n"
        for record in (prepared, committed, duplicate_committed)
    )

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(data)


def test_journal_parser_rejects_committed_record_that_mutates_transaction_fields() -> None:
    prepared = _sample_prepared_journal_record()
    committed = {
        **prepared,
        "state": "committed",
        "stage_name": ".local-inference-stage-8-token",
    }
    data = _canonical_json_bytes(prepared) + b"\n" + _canonical_json_bytes(committed) + b"\n"

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(data)


def test_journal_parser_rejects_duplicate_top_level_state_key() -> None:
    prepared = _sample_prepared_journal_record()
    line = b'{"state":"committed",' + _canonical_json_bytes(prepared)[1:]

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(line + b"\n")


def test_journal_parser_rejects_duplicate_nested_identity_key() -> None:
    prepared = _sample_prepared_journal_record()
    line = _canonical_json_bytes(prepared).replace(
        b'"parent":{"dev":1,',
        b'"parent":{"dev":1,"dev":2,',
        1,
    )

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(line + b"\n")


def test_journal_parser_rejects_noncanonical_complete_record() -> None:
    prepared = _sample_prepared_journal_record()
    line = json.dumps(prepared, sort_keys=True).encode("utf-8")

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(line + b"\n")


def test_journal_parser_rejects_extra_or_missing_top_level_keys() -> None:
    prepared = _sample_prepared_journal_record()
    extra = {**prepared, "unexpected": "value"}
    missing = dict(prepared)
    del missing["stage_name"]

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(_canonical_json_bytes(extra) + b"\n")
    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(_canonical_json_bytes(missing) + b"\n")


def test_journal_parser_rejects_malformed_committed_nested_field() -> None:
    prepared = _sample_prepared_journal_record()
    committed = _sample_committed_journal_record(prepared)
    committed_stage = dict(cast(dict[str, Any], committed["stage"]))
    committed_stage["manifest_sha256"] = "not-a-digest"
    committed["stage"] = committed_stage
    data = _canonical_json_bytes(prepared) + b"\n" + _canonical_json_bytes(committed) + b"\n"

    with pytest.raises(LocalInferenceMaterializerError):
        materializer_module._last_complete_journal_record(data)


def test_recovery_repairs_partial_commit_tail_without_appending_interior_record(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_publish(point: str) -> None:
        if point == "after_first_install_publish_before_commit":
            raise OSError("simulated crash before commit append")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_publish,
        )
    )
    journals = sorted(tmp_path.glob(".local-inference-journal-*.json"))
    assert len(journals) == 1
    with journals[0].open("ab") as journal_file:
        journal_file.write(b'{"state":"committed"')

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert result.generation == 7
    assert (
        materializer_module._last_complete_journal_record(journals[0].read_bytes())["state"]
        == "prepared"
    )
    repair_journals = [
        path
        for path in tmp_path.glob(".local-inference-journal-repair-*.json")
        if path != journals[0]
    ]
    assert len(repair_journals) == 1
    assert (
        materializer_module._last_complete_journal_record(repair_journals[0].read_bytes())["state"]
        == "committed"
    )


def test_recovery_repairs_torn_commit_tail_and_stays_idempotent(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def crash_after_publish(point: str) -> None:
        if point == "after_first_install_publish_before_commit":
            raise OSError("simulated crash before commit append")

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            bundle_path,
            install_root=install_root,
            trust_key_sha256=expected.trust_key_sha256,
            expect_current_generation=None,
            publisher=publisher,
            fault_injection=crash_after_publish,
        )
    )
    journals = sorted(tmp_path.glob(".local-inference-journal-*.json"))
    assert len(journals) == 1
    prepared = materializer_module._last_complete_journal_record(journals[0].read_bytes())
    for index in range(14):
        name = f".local-inference-journal-extra-{index}.json"
        _write_journal_records(
            tmp_path / name,
            _committed_clone_records_from_prepared(
                cast(dict[str, Any], prepared), journal_name=name
            ),
        )
    with journals[0].open("ab") as journal_file:
        journal_file.write(b'{"state":"committed"')
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 15

    first_recovery = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )
    second_recovery = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
    )

    assert first_recovery.generation == 7
    assert second_recovery.generation == 7
    assert (
        materializer_module._last_complete_journal_record(journals[0].read_bytes())["state"]
        == "prepared"
    )
    repair_journals = [
        path
        for path in tmp_path.glob(".local-inference-journal-repair-*.json")
        if path != journals[0]
    ]
    assert len(repair_journals) == 1
    assert len(tuple(tmp_path.glob(".local-inference-journal-*.json"))) == 16
    assert (
        materializer_module._last_complete_journal_record(repair_journals[0].read_bytes())["state"]
        == "committed"
    )
    validate_materialized_local_inference_root(install_root, expected=first_recovery.bundle)


def test_journal_commit_transition_does_not_truncate_prepared_record(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    publisher = RecordingRootPublisher(calls=[])

    def disable_truncate_before_commit(point: str) -> None:
        if point == "after_first_install_publish_before_commit":
            monkeypatch.setattr(
                _materializer_module_any().os,
                "ftruncate",
                lambda _fd, _length: (_ for _ in ()).throw(
                    AssertionError("commit must be append-only")
                ),
            )

    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=publisher,
        fault_injection=disable_truncate_before_commit,
    )

    assert result.generation == 7
    validate_materialized_local_inference_root(install_root, expected=result.bundle)


def test_exact_stage_residue_cap_does_not_allow_one_more_transaction(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    old_dir = tmp_path / "old"
    old_dir.mkdir(mode=0o700)
    new_dir = tmp_path / "new"
    new_dir.mkdir(mode=0o700)
    old_path, old_expected = build_signed_local_inference_bundle(old_dir, generation=6)
    new_path, new_expected = build_signed_local_inference_bundle(new_dir, generation=7)
    _materialize_local_inference_bundle_for_test(
        old_path,
        install_root=install_root,
        trust_key_sha256=old_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )
    for index in range(16):
        (tmp_path / f".local-inference-stage-extra-{index}").mkdir(mode=0o700)

    assert len(tuple(tmp_path.glob(".local-inference-stage-*"))) == 16
    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new_path,
            install_root=install_root,
            trust_key_sha256=new_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=RecordingRootPublisher(calls=[]),
        )
    )
    assert len(tuple(tmp_path.glob(".local-inference-stage-*"))) == 16


def test_lost_response_reconciliation_allows_exact_stage_residue_cap(
    tmp_path: Path,
) -> None:
    install_root = tmp_path / "local-inference"
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    result = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )
    for index in range(16):
        (tmp_path / f".local-inference-stage-extra-{index}").mkdir(mode=0o700)
    assert len(tuple(tmp_path.glob(".local-inference-stage-*"))) == 16

    reconciled = _materialize_local_inference_bundle_for_test(
        bundle_path,
        install_root=install_root,
        trust_key_sha256=expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )

    assert reconciled.generation == result.generation
    assert len(tuple(tmp_path.glob(".local-inference-stage-*"))) == 16


def test_locked_cas_rejects_signed_state_from_transient_name_substitute(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_root = tmp_path / "local-inference"
    old5_dir = tmp_path / "old5"
    old5_dir.mkdir(mode=0o700)
    dup6_dir = tmp_path / "dup6"
    dup6_dir.mkdir(mode=0o700)
    new7_dir = tmp_path / "new7"
    new7_dir.mkdir(mode=0o700)
    old5_path, old5_expected = build_signed_local_inference_bundle(old5_dir, generation=5)
    dup6_path, dup6_expected = build_signed_local_inference_bundle(dup6_dir, generation=6)
    new7_path, new7_expected = build_signed_local_inference_bundle(new7_dir, generation=7)
    _materialize_local_inference_bundle_for_test(
        old5_path,
        install_root=install_root,
        trust_key_sha256=old5_expected.trust_key_sha256,
        expect_current_generation=None,
        publisher=RecordingRootPublisher(calls=[]),
    )
    duplicate_root = tmp_path / "duplicate-root-gen6"
    verified6 = verify_local_inference_bundle(
        dup6_path,
        expected_trust_key_sha256=dup6_expected.trust_key_sha256,
    )
    stage_verified_local_inference_root(verified6, stage_root=duplicate_root)
    real_validate = cast(
        Callable[[Any], Any],
        _materializer_attr("validate_signed_local_inference_root"),
    )
    moved_original = tmp_path / "moved-original-gen5"
    calls = 0

    def swapping_validate(reader: Any) -> Any:
        nonlocal calls
        root = getattr(reader, "_root", None)
        if root == install_root and calls < 3:
            calls += 1
            install_root.replace(moved_original)
            duplicate_root.replace(install_root)
            try:
                return real_validate(reader)
            finally:
                install_root.replace(duplicate_root)
                moved_original.replace(install_root)
        return real_validate(reader)

    publisher = RecordingRootPublisher(calls=[])
    monkeypatch.setattr(
        materializer_module,
        "validate_signed_local_inference_root",
        swapping_validate,
    )

    _assert_materializer_rejected(
        lambda: _materialize_local_inference_bundle_for_test(
            new7_path,
            install_root=install_root,
            trust_key_sha256=new7_expected.trust_key_sha256,
            expect_current_generation=6,
            publisher=publisher,
        )
    )
    assert publisher.calls == []


def test_stage_writer_creates_exact_loader_layout_with_private_modes(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    bundle = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    stage_root = tmp_path / "stage"

    paths = stage_verified_local_inference_root(bundle, stage_root=stage_root)
    validate_materialized_local_inference_root(stage_root, expected=bundle)

    assert paths.root == stage_root
    assert paths.active_config == stage_root / ACTIVE_CONFIG_RELATIVE_PATH
    assert paths.trust_key == stage_root / TRUST_KEY_RELATIVE_PATH
    assert paths.manifest == stage_root / MANIFEST_RELATIVE_PATH
    assert stat.S_IMODE(stage_root.stat(follow_symlinks=False).st_mode) == 0o700
    for relative in expected.relative_paths:
        path = stage_root / relative
        assert stat.S_IMODE(path.stat(follow_symlinks=False).st_mode) == 0o400
        assert path.stat(follow_symlinks=False).st_uid == os.geteuid()


def test_stage_writer_rejects_existing_stage_root(tmp_path: Path) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    stage_root.mkdir(mode=0o700)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )


def test_stage_writer_rejects_symlinked_stage_parent(tmp_path: Path) -> None:
    real_parent = tmp_path / "real"
    real_parent.mkdir(mode=0o700)
    symlink_parent = tmp_path / "link"
    symlink_parent.symlink_to(real_parent, target_is_directory=True)
    bundle = _verified_bundle_for_stage(tmp_path)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=symlink_parent / "stage")
    )


def test_stage_writer_rejects_group_or_world_writable_stage_parent(tmp_path: Path) -> None:
    unsafe_parent = tmp_path / "unsafe"
    unsafe_parent.mkdir(mode=0o700)
    bundle = _verified_bundle_for_stage(tmp_path)
    unsafe_parent.chmod(0o777)
    try:
        _assert_materializer_rejected(
            lambda: stage_verified_local_inference_root(
                bundle,
                stage_root=unsafe_parent / "stage",
            )
        )
    finally:
        unsafe_parent.chmod(0o700)


def test_stage_writer_accepts_root_owned_safe_ancestors_but_creates_euid_owned_loader_tree(
    tmp_path: Path,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"

    stage_verified_local_inference_root(bundle, stage_root=stage_root)

    assert (stage_root / ACTIVE_CONFIG_RELATIVE_PATH).stat(follow_symlinks=False).st_uid == (
        os.geteuid()
    )
    assert stage_root.stat(follow_symlinks=False).st_uid == os.geteuid()
    assert stat.S_IMODE(stage_root.stat(follow_symlinks=False).st_mode) == 0o700


def test_stage_writer_rejects_public_bundle_without_private_source_binding(tmp_path: Path) -> None:
    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    public_bundle = VerifiedLocalInferenceBundle(
        generation=verified.generation,
        manifest_sha256=verified.manifest_sha256,
        trust_key_sha256=verified.trust_key_sha256,
        files=verified.files,
        materialization_claims=verified.materialization_claims,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(public_bundle, stage_root=tmp_path / "stage")
    )


def test_stage_writer_revalidates_reopened_bundle_before_writing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    real_validate = _materializer_attr("validate_signed_local_inference_root")

    def mismatched_validate(reader: LocalInferenceRootReader) -> VerifiedLocalInferenceBundle:
        verified = real_validate(reader)
        return VerifiedLocalInferenceBundle(
            generation=verified.generation + 1,
            manifest_sha256=verified.manifest_sha256,
            trust_key_sha256=verified.trust_key_sha256,
            files=verified.files,
            materialization_claims=verified.materialization_claims,
        )

    monkeypatch.setattr(
        materializer_module,
        "validate_signed_local_inference_root",
        mismatched_validate,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )
    assert not (tmp_path / "stage").exists()


def test_stage_writer_rejects_replaced_source_before_writing(tmp_path: Path) -> None:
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

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(verified, stage_root=tmp_path / "stage")
    )
    assert not (tmp_path / "stage").exists()


def test_stage_writer_write_failure_leaves_no_final_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)

    def fail_write(_fd: int, _data: bytes) -> int:
        raise OSError("write failed with private detail")

    monkeypatch.setattr(_materializer_module_any().os, "write", fail_write)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )
    assert not (tmp_path / "stage" / ACTIVE_CONFIG_RELATIVE_PATH).exists()


def test_stage_writer_fsync_failure_leaves_temp_residue_in_private_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    real_fsync = os.fsync

    def fail_file_fsync(fd: int) -> None:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("fsync failed with private detail")
        real_fsync(fd)

    monkeypatch.setattr(_materializer_module_any().os, "fsync", fail_file_fsync)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )
    assert list(tmp_path.glob("**/.local-inference-file-*"))


def test_temp_cleanup_does_not_delete_replacement_swapped_at_unlink_syscall_entry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    temp_prefix = cast(str, _materializer_attr("TEMP_FILE_PREFIX"))
    replacement = b"replacement-temp-at-unlink-entry"
    moved_temp = tmp_path / "syscall-race-temp-original"
    swapped = False
    real_fsync = os.fsync
    real_open = os.open
    real_close = os.close
    real_write = os.write
    real_fchmod = os.fchmod
    real_rename = os.rename
    real_unlink = os.unlink

    def fail_file_fsync(fd: int) -> None:
        if stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("fsync failed with private detail")
        real_fsync(fd)

    def swap_then_unlink(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        nonlocal swapped
        if (
            not swapped
            and isinstance(path, str)
            and path.startswith(temp_prefix)
            and dir_fd is not None
        ):
            swapped = True
            real_rename(path, moved_temp, src_dir_fd=dir_fd)
            replacement_fd = real_open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | bundle_module.CLOEXEC,
                0o400,
                dir_fd=dir_fd,
            )
            try:
                assert real_write(replacement_fd, replacement) == len(replacement)
                real_fchmod(replacement_fd, 0o400)
            finally:
                real_close(replacement_fd)
            real_unlink(path, dir_fd=dir_fd)
            return
        real_unlink(path, dir_fd=dir_fd)

    monkeypatch.setattr(_materializer_module_any().os, "fsync", fail_file_fsync)
    monkeypatch.setattr(_materializer_module_any().os, "unlink", swap_then_unlink)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )
    temp_residue = list(tmp_path.glob("**/.local-inference-file-*"))
    if swapped:
        assert temp_residue
        assert temp_residue[0].read_bytes() == replacement
        assert moved_temp.is_file()
    else:
        assert temp_residue


def test_stage_writer_close_failure_preserves_primary_content_free_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)

    def fail_write(_fd: int, _data: bytes) -> int:
        raise OSError("primary private detail")

    def fail_close(_fd: int) -> None:
        raise OSError("close private detail")

    monkeypatch.setattr(_materializer_module_any().os, "write", fail_write)
    monkeypatch.setattr(_materializer_module_any().os, "close", fail_close)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )


def test_stage_writer_preserves_cancelled_error_and_cleans_stage_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)

    monkeypatch.setattr(
        _materializer_module_any().bundle_module,
        "_open_verified_bundle_source_reader",
        lambda _bundle: (_ for _ in ()).throw(asyncio.CancelledError),
    )

    with pytest.raises(asyncio.CancelledError):
        stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    assert not (tmp_path / "stage").exists()


def test_descriptor_root_reader_reopens_loader_files_with_no_follow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    stage_verified_local_inference_root(bundle, stage_root=stage_root)
    real_open = os.open
    descriptor_chains: dict[int, tuple[str, ...]] = {}
    opened_file_paths_without_follow: list[str] = []
    stage_chain = stage_root.parts[1:]

    def recording_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        fd = real_open(path, flags, mode, dir_fd=dir_fd)
        if isinstance(path, str):
            if dir_fd is None and path == "/":
                descriptor_chains[fd] = ()
            elif dir_fd in descriptor_chains:
                opened_chain = (*descriptor_chains[dir_fd], path)
                if flags & bundle_module.DIRECTORY:
                    descriptor_chains[fd] = opened_chain
                elif flags & bundle_module.NOFOLLOW and opened_chain[: len(stage_chain)] == (
                    stage_chain
                ):
                    opened_file_paths_without_follow.append(
                        "/".join(opened_chain[len(stage_chain) :])
                    )
        return fd

    monkeypatch.setattr(_materializer_module_any().os, "open", recording_open)

    validate_materialized_local_inference_root(stage_root, expected=bundle)

    assert Counter(opened_file_paths_without_follow) == Counter(
        file.relative_path for file in bundle.files
    )


def test_materialized_root_validation_rejects_symlink_swapped_file(tmp_path: Path) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    stage_verified_local_inference_root(bundle, stage_root=stage_root)
    active_path = stage_root / ACTIVE_CONFIG_RELATIVE_PATH
    active_path.unlink()
    active_path.symlink_to(stage_root / MANIFEST_RELATIVE_PATH)

    _assert_materializer_rejected(
        lambda: validate_materialized_local_inference_root(stage_root, expected=bundle)
    )


def test_materialized_root_validation_rejects_hardlinked_file(tmp_path: Path) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    stage_verified_local_inference_root(bundle, stage_root=stage_root)
    os.link(stage_root / ACTIVE_CONFIG_RELATIVE_PATH, tmp_path / "active-hardlink")

    _assert_materializer_rejected(
        lambda: validate_materialized_local_inference_root(stage_root, expected=bundle)
    )


def test_stage_writer_rejects_stage_parent_change_before_file_publication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)

    def drift_before_publish(_parent_fd: int, _name: str) -> None:
        (tmp_path / "stage").chmod(0o777)

    monkeypatch.setattr(
        materializer_module,
        "_before_file_publish_for_test",
        drift_before_publish,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )


def test_stage_writer_rejects_loader_directory_drift_between_file_publications(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    drifted = False

    def drift_after_publish(root: Path, relative_path: str) -> None:
        nonlocal drifted
        if not drifted and relative_path.startswith("models/"):
            drifted = True
            (root / "models").chmod(0o777)

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        drift_after_publish,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )


def test_descriptor_root_reader_rejects_directory_identity_change_during_inventory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    stage_verified_local_inference_root(bundle, stage_root=stage_root)
    real_stat = os.stat
    state_stats = 0

    def drifting_stat(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
        follow_symlinks: bool = True,
    ) -> os.stat_result:
        nonlocal state_stats
        metadata = real_stat(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        if (
            path == "state"
            and dir_fd is not None
            and follow_symlinks is False
            and stat.S_ISDIR(metadata.st_mode)
        ):
            state_stats += 1
            if state_stats >= 2:
                values = list(metadata)
                values[0] = metadata.st_mode | stat.S_IWGRP
                return os.stat_result(values)
        return metadata

    monkeypatch.setattr(_materializer_module_any().os, "stat", drifting_stat)

    _assert_materializer_rejected(lambda: DescriptorRootReader(stage_root).list_relative_paths())


def test_stage_writer_does_not_remove_substituted_stage_root_during_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    renamed_stage = tmp_path / "stage-original"
    substituted = False

    def substitute_stage_root(_parent_fd: int, _name: str) -> None:
        nonlocal substituted
        if substituted:
            return
        substituted = True
        stage_root.rename(renamed_stage)
        stage_root.mkdir(mode=0o700)
        (stage_root / "marker").write_bytes(b"do-not-remove")

    monkeypatch.setattr(
        materializer_module,
        "_before_file_publish_for_test",
        substitute_stage_root,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert (stage_root / "marker").read_bytes() == b"do-not-remove"


def test_stage_cleanup_leaves_stage_root_when_rmdir_cannot_be_atomic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    rmdir_calls: list[object] = []

    def fail_after_first_publish(_root: Path, _relative_path: str) -> None:
        raise OSError("primary private detail")

    def fail_if_rmdir_is_attempted(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        rmdir_calls.append(path)
        raise AssertionError("rmdir target cannot be proven atomically")

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )
    monkeypatch.setattr(_materializer_module_any().os, "rmdir", fail_if_rmdir_is_attempted)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert stage_root.is_dir()
    assert rmdir_calls == []


def test_stage_cleanup_does_not_delete_replaced_published_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_file = tmp_path / "published-original"
    replacement = b"replacement-published-file"
    target_relative = ""

    def replace_first_published_file(root: Path, relative_path: str) -> None:
        nonlocal target_relative
        if target_relative:
            return
        target_relative = relative_path
        published = root / relative_path
        published.rename(moved_file)
        published.write_bytes(replacement)
        published.chmod(0o400)
        raise OSError("primary private detail")

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        replace_first_published_file,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_relative
    assert (stage_root / target_relative).read_bytes() == replacement
    assert moved_file.is_file()


def test_stage_cleanup_does_not_delete_replaced_nested_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_directory = tmp_path / "published-directory-original"
    target_directory_relative = ""

    def replace_first_published_parent_directory(root: Path, relative_path: str) -> None:
        nonlocal target_directory_relative
        if target_directory_relative:
            return
        target_directory_relative = str(Path(relative_path).parent)
        published_parent = root / target_directory_relative
        published_parent.rename(moved_directory)
        published_parent.mkdir(mode=0o700)
        raise OSError("primary private detail")

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        replace_first_published_parent_directory,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_directory_relative
    assert (stage_root / target_directory_relative).is_dir()
    assert moved_directory.is_dir()


def test_stage_cleanup_leaves_normal_operation_owned_partial_tree_as_safe_residue(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"

    def fail_after_first_publish(_root: Path, _relative_path: str) -> None:
        raise OSError("primary private detail")

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert stage_root.exists()


def test_stage_cleanup_does_not_reach_pre_unlink_hook_when_deletion_is_not_atomic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_file = tmp_path / "cleanup-race-published-original"
    replacement = b"replacement-before-cleanup-unlink"
    target_relative = ""
    swapped = False

    def fail_after_first_publish(_root: Path, relative_path: str) -> None:
        nonlocal target_relative
        if not target_relative:
            target_relative = relative_path
        raise OSError("primary private detail")

    def replace_before_cleanup_unlink(root: Path, relative_path: str) -> None:
        nonlocal swapped
        if swapped or relative_path != target_relative:
            return
        swapped = True
        published = root / relative_path
        published.rename(moved_file)
        published.write_bytes(replacement)
        published.chmod(0o400)

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )
    monkeypatch.setattr(
        materializer_module,
        "_before_cleanup_file_unlink_for_test",
        replace_before_cleanup_unlink,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_relative
    assert not swapped
    assert (stage_root / target_relative).is_file()
    assert not moved_file.exists()


def test_stage_cleanup_does_not_reach_pre_rmdir_hook_when_deletion_is_not_atomic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_directory = tmp_path / "cleanup-race-directory-original"
    target_directory_relative = ""
    swapped = False

    def fail_after_first_publish(_root: Path, relative_path: str) -> None:
        nonlocal target_directory_relative
        if not target_directory_relative:
            target_directory_relative = str(Path(relative_path).parent)
        raise OSError("primary private detail")

    def replace_before_cleanup_rmdir(root: Path, relative_path: str) -> None:
        nonlocal swapped
        if swapped or relative_path != target_directory_relative:
            return
        swapped = True
        directory = root / relative_path
        directory.rename(moved_directory)
        directory.mkdir(mode=0o700)

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )
    monkeypatch.setattr(
        materializer_module,
        "_before_cleanup_directory_rmdir_for_test",
        replace_before_cleanup_rmdir,
        raising=False,
    )

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_directory_relative
    assert not swapped
    assert (stage_root / target_directory_relative).is_dir()
    assert not moved_directory.exists()


def test_stage_cleanup_does_not_delete_replacement_swapped_at_unlink_syscall_entry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_file = tmp_path / "syscall-race-published-original"
    replacement = b"replacement-at-unlink-entry"
    target_relative = ""
    swapped = False
    real_open = os.open
    real_close = os.close
    real_write = os.write
    real_fchmod = os.fchmod
    real_rename = os.rename
    real_unlink = os.unlink

    def fail_after_first_publish(_root: Path, relative_path: str) -> None:
        nonlocal target_relative
        if not target_relative:
            target_relative = relative_path
        raise OSError("primary private detail")

    def swap_then_unlink(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        nonlocal swapped
        if (
            not swapped
            and target_relative
            and dir_fd is not None
            and path == Path(target_relative).name
        ):
            swapped = True
            real_rename(path, moved_file, src_dir_fd=dir_fd)
            replacement_fd = real_open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | bundle_module.CLOEXEC,
                0o400,
                dir_fd=dir_fd,
            )
            try:
                assert real_write(replacement_fd, replacement) == len(replacement)
                real_fchmod(replacement_fd, 0o400)
            finally:
                real_close(replacement_fd)
            real_unlink(path, dir_fd=dir_fd)
            return
        real_unlink(path, dir_fd=dir_fd)

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )
    monkeypatch.setattr(_materializer_module_any().os, "unlink", swap_then_unlink)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_relative
    if swapped:
        assert (stage_root / target_relative).read_bytes() == replacement
        assert moved_file.is_file()
    else:
        assert (stage_root / target_relative).is_file()


def test_stage_cleanup_does_not_delete_replacement_swapped_at_rmdir_syscall_entry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    moved_directory = tmp_path / "syscall-race-directory-original"
    target_directory_relative = ""
    swapped = False
    real_rename = os.rename
    real_mkdir = os.mkdir
    real_rmdir = os.rmdir

    def fail_after_first_publish(_root: Path, relative_path: str) -> None:
        nonlocal target_directory_relative
        if not target_directory_relative:
            target_directory_relative = str(Path(relative_path).parent)
        raise OSError("primary private detail")

    def swap_then_rmdir(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        nonlocal swapped
        if (
            not swapped
            and target_directory_relative
            and dir_fd is not None
            and path == Path(target_directory_relative).name
        ):
            swapped = True
            real_rename(path, moved_directory, src_dir_fd=dir_fd)
            real_mkdir(path, 0o700, dir_fd=dir_fd)
            real_rmdir(path, dir_fd=dir_fd)
            return
        real_rmdir(path, dir_fd=dir_fd)

    monkeypatch.setattr(
        materializer_module,
        "_after_file_publish_for_test",
        fail_after_first_publish,
        raising=False,
    )
    monkeypatch.setattr(_materializer_module_any().os, "rmdir", swap_then_rmdir)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert target_directory_relative
    assert (stage_root / target_directory_relative).is_dir()
    if swapped:
        assert moved_directory.is_dir()


def test_stage_writer_rejects_standalone_close_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)

    def fail_close(_fd: int) -> None:
        raise OSError("standalone close private detail")

    monkeypatch.setattr(_materializer_module_any().os, "close", fail_close)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )


def test_write_stage_file_does_not_unlink_swapped_temp_name(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    model_file = next(file for file in bundle.files if file.relative_path.startswith("models/"))
    open_reader = _bundle_module_any()._open_verified_bundle_source_reader
    reader = open_reader(bundle)
    try:
        data = cast(
            bytes,
            reader.read_required_file(
                model_file.relative_path,
                max_bytes=bundle_module.MAX_MODEL_FILE_BYTES,
                exact_size=model_file.size,
            ),
        )
    finally:
        reader.close()
    opened = _materializer_attr("_create_stage_root")(tmp_path / "stage")
    write_stage_file = _materializer_attr("_write_stage_file")
    close_stage = _materializer_attr("_close_opened_stage")
    temp_prefix = cast(str, _materializer_attr("TEMP_FILE_PREFIX"))
    temp_name = ""
    moved_name = ""
    replacement = b"replacement-temp-content"

    def swap_temp_name(parent_fd: int, _leaf: str) -> None:
        nonlocal moved_name, temp_name
        temp_candidates = [name for name in os.listdir(parent_fd) if name.startswith(temp_prefix)]
        assert len(temp_candidates) == 1
        temp_name = temp_candidates[0]
        moved_name = f"{temp_name}.moved"
        os.rename(temp_name, moved_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        replacement_fd = os.open(
            temp_name,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | bundle_module.CLOEXEC | bundle_module.NOFOLLOW,
            0o400,
            dir_fd=parent_fd,
        )
        try:
            assert os.write(replacement_fd, replacement) == len(replacement)
            os.fchmod(replacement_fd, 0o400)
        finally:
            os.close(replacement_fd)
        raise OSError("primary private detail")

    monkeypatch.setattr(
        materializer_module,
        "_before_file_publish_for_test",
        swap_temp_name,
    )

    try:
        with pytest.raises(OSError, match="primary private detail"):
            write_stage_file(opened, model_file, data)
        temp_parent = tmp_path / "stage" / Path(model_file.relative_path).parent
        assert (temp_parent / temp_name).read_bytes() == replacement
        assert (temp_parent / moved_name).read_bytes() == data
    finally:
        close_stage(opened)


@pytest.mark.parametrize(
    "error_type",
    [asyncio.CancelledError, KeyboardInterrupt, SystemExit, GeneratorExit],
)
def test_close_opened_stage_propagates_cleanup_control_flow_after_all_close_attempts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error_type: type[BaseException],
) -> None:
    create_stage = _materializer_attr("_create_stage_root")
    close_stage = _materializer_attr("_close_opened_stage")
    opened = create_stage(tmp_path / "stage")
    expected_close_attempts = len(opened.parent_directories) + 1
    real_close = os.close
    close_attempts: list[int] = []

    def close_with_first_control_flow(fd: int) -> None:
        close_attempts.append(fd)
        real_close(fd)
        if len(close_attempts) == 1:
            raise error_type()

    monkeypatch.setattr(_materializer_module_any().os, "close", close_with_first_control_flow)

    with pytest.raises(error_type):
        close_stage(opened)
    assert len(close_attempts) == expected_close_attempts


@pytest.mark.parametrize(
    "error_type",
    [asyncio.CancelledError, KeyboardInterrupt, SystemExit, GeneratorExit],
)
def test_stage_writer_propagates_stage_close_control_flow_after_source_close(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error_type: type[BaseException],
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    real_open_reader = _bundle_module_any()._open_verified_bundle_source_reader
    real_close_stage = _materializer_attr("_close_opened_stage")
    close_attempts: list[str] = []

    class RecordingReader:
        def __init__(self, inner: Any) -> None:
            self._inner = inner

        def revalidate_source_binding(self) -> None:
            self._inner.revalidate_source_binding()

        def read_required_file(
            self,
            relative_path: str,
            *,
            max_bytes: int,
            exact_size: int | None = None,
        ) -> bytes:
            return cast(
                bytes,
                self._inner.read_required_file(
                    relative_path,
                    max_bytes=max_bytes,
                    exact_size=exact_size,
                ),
            )

        def list_relative_paths(self) -> frozenset[str]:
            return cast(frozenset[str], self._inner.list_relative_paths())

        def close(self) -> None:
            close_attempts.append("source")
            self._inner.close()

    def open_recording_reader(candidate: VerifiedLocalInferenceBundle) -> RecordingReader:
        return RecordingReader(real_open_reader(candidate))

    def close_stage_with_control_flow(opened: object) -> None:
        close_attempts.append("stage")
        real_close_stage(opened)
        raise error_type()

    monkeypatch.setattr(
        _materializer_module_any().bundle_module,
        "_open_verified_bundle_source_reader",
        open_recording_reader,
    )
    monkeypatch.setattr(
        materializer_module,
        "_close_opened_stage",
        close_stage_with_control_flow,
    )

    with pytest.raises(error_type):
        stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    assert close_attempts == ["stage", "source"]


def test_open_existing_loader_root_attempts_all_closes_when_cleanup_close_is_control_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stage_root = tmp_path / "stage"
    stage_root.mkdir(mode=0o700)
    open_existing_root = _materializer_attr("_open_existing_loader_root")
    real_open = os.open
    real_close = os.close
    real_snapshot_loader_directory = _materializer_attr("_snapshot_loader_directory")
    opened_fds: list[int] = []
    close_attempts: list[int] = []

    def recording_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        fd = real_open(path, flags, mode, dir_fd=dir_fd)
        opened_fds.append(fd)
        return fd

    def close_with_first_cancelled(fd: int) -> None:
        close_attempts.append(fd)
        real_close(fd)
        if len(close_attempts) == 1:
            raise asyncio.CancelledError()

    def fail_root_snapshot(
        fd: int,
        *,
        parent_fd: int | None = None,
        component: str | None = None,
    ) -> object:
        if component == stage_root.name:
            raise LocalInferenceMaterializerError()
        return real_snapshot_loader_directory(fd, parent_fd=parent_fd, component=component)

    monkeypatch.setattr(_materializer_module_any().os, "open", recording_open)
    monkeypatch.setattr(_materializer_module_any().os, "close", close_with_first_cancelled)
    monkeypatch.setattr(
        materializer_module,
        "_snapshot_loader_directory",
        fail_root_snapshot,
    )

    try:
        with pytest.raises(asyncio.CancelledError):
            open_existing_root(stage_root)
        assert close_attempts == list(reversed(opened_fds))
    finally:
        for fd in opened_fds:
            if fd not in close_attempts:
                with suppress(OSError):
                    real_close(fd)


def test_stage_writer_closes_source_reader_when_stage_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    real_open_reader = _bundle_module_any()._open_verified_bundle_source_reader
    close_attempts: list[str] = []

    class RecordingReader:
        def __init__(self, inner: Any) -> None:
            self._inner = inner

        def revalidate_source_binding(self) -> None:
            self._inner.revalidate_source_binding()

        def read_required_file(
            self,
            relative_path: str,
            *,
            max_bytes: int,
            exact_size: int | None = None,
        ) -> bytes:
            return cast(
                bytes,
                self._inner.read_required_file(
                    relative_path,
                    max_bytes=max_bytes,
                    exact_size=exact_size,
                ),
            )

        def list_relative_paths(self) -> frozenset[str]:
            return cast(frozenset[str], self._inner.list_relative_paths())

        def close(self) -> None:
            close_attempts.append("source")
            self._inner.close()

    def open_recording_reader(candidate: VerifiedLocalInferenceBundle) -> RecordingReader:
        return RecordingReader(real_open_reader(candidate))

    def fail_stage_close(_opened: object) -> None:
        close_attempts.append("stage")
        raise LocalInferenceMaterializerError()

    monkeypatch.setattr(
        _materializer_module_any().bundle_module,
        "_open_verified_bundle_source_reader",
        open_recording_reader,
    )
    monkeypatch.setattr(materializer_module, "_close_opened_stage", fail_stage_close)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=tmp_path / "stage")
    )
    assert close_attempts == ["stage", "source"]


def test_close_opened_stage_attempts_every_descriptor_when_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    create_stage = _materializer_attr("_create_stage_root")
    close_stage = _materializer_attr("_close_opened_stage")
    opened = create_stage(tmp_path / "stage")
    expected_close_attempts = len(opened.parent_directories) + 1
    close_attempts: list[int] = []

    def fail_close(fd: int) -> None:
        close_attempts.append(fd)
        raise OSError("close private detail")

    monkeypatch.setattr(_materializer_module_any().os, "close", fail_close)

    _assert_materializer_rejected(lambda: close_stage(opened))
    assert len(close_attempts) == expected_close_attempts


def test_write_stage_file_attempts_temp_and_directory_closes_when_temp_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    model_file = next(file for file in bundle.files if file.relative_path.startswith("models/"))
    open_reader = _bundle_module_any()._open_verified_bundle_source_reader
    reader = open_reader(bundle)
    try:
        data = reader.read_required_file(
            model_file.relative_path,
            max_bytes=bundle_module.MAX_MODEL_FILE_BYTES,
            exact_size=model_file.size,
        )
    finally:
        reader.close()
    opened = _materializer_attr("_create_stage_root")(tmp_path / "stage")
    write_stage_file = _materializer_attr("_write_stage_file")
    close_attempts: list[int] = []

    def fail_close(fd: int) -> None:
        close_attempts.append(fd)
        raise OSError("close private detail")

    monkeypatch.setattr(_materializer_module_any().os, "close", fail_close)

    _assert_materializer_rejected(lambda: write_stage_file(opened, model_file, data))
    assert len(close_attempts) >= 4


def test_stage_writer_leaves_stage_root_when_create_fails_after_mkdir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    real_snapshot = _materializer_attr("_snapshot_loader_directory")
    real_rename = os.rename
    real_mkdir = os.mkdir
    real_rmdir = os.rmdir
    moved_stage = tmp_path / "stage-original-at-rmdir-entry"
    rmdir_calls: list[object] = []

    def fail_stage_snapshot(
        fd: int,
        *,
        parent_fd: int | None = None,
        component: str | None = None,
    ) -> object:
        if component == "stage":
            raise LocalInferenceMaterializerError()
        return real_snapshot(fd, parent_fd=parent_fd, component=component)

    def swap_then_rmdir(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *,
        dir_fd: int | None = None,
    ) -> None:
        rmdir_calls.append(path)
        if path == "stage" and dir_fd is not None:
            real_rename(path, moved_stage, src_dir_fd=dir_fd)
            real_mkdir(path, 0o700, dir_fd=dir_fd)
            real_rmdir(path, dir_fd=dir_fd)
            return
        real_rmdir(path, dir_fd=dir_fd)

    monkeypatch.setattr(
        materializer_module,
        "_snapshot_loader_directory",
        fail_stage_snapshot,
    )
    monkeypatch.setattr(_materializer_module_any().os, "rmdir", swap_then_rmdir)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert stage_root.exists()
    assert rmdir_calls == []
    assert not moved_stage.exists()


def test_stage_writer_leaves_ambiguous_stage_name_when_open_fails_after_mkdir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _verified_bundle_for_stage(tmp_path)
    stage_root = tmp_path / "stage"
    renamed_stage = tmp_path / "stage-original"
    real_open = os.open
    raced = False

    def race_stage_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        nonlocal raced
        if path == "stage" and dir_fd is not None and flags & bundle_module.DIRECTORY and not raced:
            raced = True
            stage_root.rename(renamed_stage)
            stage_root.mkdir(mode=0o700)
            raise OSError("stage open private detail")
        return real_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(_materializer_module_any().os, "open", race_stage_open)

    _assert_materializer_rejected(
        lambda: stage_verified_local_inference_root(bundle, stage_root=stage_root)
    )
    assert stage_root.exists()
    assert renamed_stage.exists()
