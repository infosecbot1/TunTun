from __future__ import annotations

import asyncio
import importlib.metadata
import tempfile
import weakref
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import BinaryIO

import pytest
from tuntun_core.offline import local_asr
from tuntun_core.offline.local_asr import (
    OFFLINE_ASR_MODEL_IDS,
    OFFLINE_ASR_PURPOSE,
    LocalAsrRecognizer,
    VoskZipLocalAsrDecoder,
)


class _Lease:
    def __init__(self, model_id: str, handle: BinaryIO, harness: _Harness) -> None:
        self.model_id = model_id
        self.handle = handle
        self.files = (SimpleNamespace(path="model.zip", fd=handle.fileno()),)
        self.harness = harness

    def close(self) -> None:
        self.harness.events.append(("close", self.model_id))
        self.handle.close()
        if self.model_id in self.harness.close_failures:
            raise RuntimeError("private-close-detail")


class _NativeModel:
    pass


class _NativeRecognizer:
    def SetWords(self, enabled: bool) -> None:
        raise AssertionError("inspection must not set words")

    def AcceptWaveform(self, audio: bytes) -> bool:
        raise AssertionError("inspection must not accept audio")

    def FinalResult(self) -> str:
        raise AssertionError("inspection must not finalize audio")


class _Harness:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.events: list[tuple[object, ...]] = []
        self.leases: list[_Lease] = []
        self.paths: list[Path] = []
        self.native_refs: list[weakref.ReferenceType[object]] = []
        self.close_failures: set[str] = set()
        self.activation_failure: str | None = None
        self.constructor_failure: tuple[str, int] | None = None
        self.primary: BaseException = RuntimeError("synthetic initialization failure")
        self.model_count = 0
        self.recognizer_count = 0

    def require_activated(self, model_id: str, purpose: str) -> _Lease:
        self.events.append(("acquire", model_id, purpose))
        if model_id == self.activation_failure:
            raise self.primary
        path = self.root / f"{model_id}.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("model/conf/model.conf", "synthetic")
        lease = _Lease(model_id, path.open("rb"), self)
        self.leases.append(lease)
        return lease

    def Model(self, path: str) -> _NativeModel:
        self.model_count += 1
        self.events.append(("model", self.model_count))
        self.paths.append(Path(path))
        assert (Path(path) / "conf/model.conf").read_text() == "synthetic"
        assert all(not lease.handle.closed for lease in self.leases)
        if self.constructor_failure == ("model", self.model_count):
            raise self.primary
        model = _NativeModel()
        self.native_refs.append(weakref.ref(model))
        return model

    def KaldiRecognizer(self, model: object, rate: float) -> _NativeRecognizer:
        self.recognizer_count += 1
        self.events.append(("recognizer", self.recognizer_count, rate))
        assert isinstance(model, _NativeModel)
        if self.constructor_failure == ("recognizer", self.recognizer_count):
            raise self.primary
        recognizer = _NativeRecognizer()
        self.native_refs.append(weakref.ref(recognizer))
        return recognizer

    def inspect(self) -> bool:
        return LocalAsrRecognizer(
            self, VoskZipLocalAsrDecoder(sample_rate_hz=22_050)
        ).inspect_readiness()

    def assert_closed(self) -> None:
        assert all(lease.handle.closed for lease in self.leases)
        assert not any(path.exists() for path in self.paths)
        assert [event for event in self.events if event[0] == "close"] == [
            ("close", lease.model_id) for lease in reversed(self.leases)
        ]


@pytest.fixture
def harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Harness]:
    value = _Harness(tmp_path)
    monkeypatch.setattr(local_asr, "_load_vosk_runtime", lambda: value)
    yield value
    for lease in value.leases:
        lease.handle.close()


def test_custom_decoder_has_no_initialization_evidence() -> None:
    class Registry:
        def require_activated(self, model_id, purpose):
            raise AssertionError("unsupported decoder must not activate")

    def decode(model, audio):
        raise AssertionError("readiness must not decode")

    assert LocalAsrRecognizer(Registry(), decode).inspect_readiness() is False


def test_decoder_subclass_cannot_claim_initialization_evidence(harness: _Harness) -> None:
    class CustomDecoder(VoskZipLocalAsrDecoder):
        def verify_initialization(self, model) -> None:
            raise AssertionError("custom initializer must not run")

    assert LocalAsrRecognizer(harness, CustomDecoder()).inspect_readiness() is False
    assert harness.events == []


@pytest.mark.asyncio
async def test_direct_inspection_rejects_running_loop_before_activation(harness: _Harness) -> None:
    with pytest.raises(RuntimeError, match="offline_asr_inspection_requires_worker"):
        harness.inspect()
    assert harness.events == []


def test_inspection_acquires_both_then_initializes_without_audio(
    harness: _Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbid_recognize(*args, **kwargs):
        raise AssertionError("inspection must not recognize")

    monkeypatch.setattr(LocalAsrRecognizer, "recognize", forbid_recognize)
    assert harness.inspect() is True
    assert harness.events == [
        *(("acquire", model_id, OFFLINE_ASR_PURPOSE) for model_id in OFFLINE_ASR_MODEL_IDS),
        ("model", 1),
        ("recognizer", 1, 22_050.0),
        ("model", 2),
        ("recognizer", 2, 22_050.0),
        *(("close", model_id) for model_id in reversed(OFFLINE_ASR_MODEL_IDS)),
    ]
    harness.assert_closed()
    assert all(reference() is None for reference in harness.native_refs)


@pytest.mark.parametrize("model_id", OFFLINE_ASR_MODEL_IDS)
def test_acquisition_failure_closes_only_acquired_leases(harness: _Harness, model_id: str) -> None:
    harness.activation_failure = model_id
    with pytest.raises(RuntimeError) as caught:
        harness.inspect()
    assert caught.value is harness.primary
    assert harness.model_count == 0
    harness.assert_closed()


@pytest.mark.parametrize("constructor", ("model", "recognizer"))
@pytest.mark.parametrize("index", (1, 2))
def test_native_constructor_failure_cleans_temporary_files_and_both_leases(
    harness: _Harness, constructor: str, index: int
) -> None:
    harness.constructor_failure = (constructor, index)
    with pytest.raises(RuntimeError) as caught:
        harness.inspect()
    assert caught.value is harness.primary
    harness.assert_closed()


def test_all_reverse_closes_are_attempted_and_readiness_fails(harness: _Harness) -> None:
    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
    with pytest.raises(RuntimeError, match="offline_asr_cleanup_failed"):
        harness.inspect()
    harness.assert_closed()


def test_primary_initialization_error_survives_lease_cleanup_failures(harness: _Harness) -> None:
    harness.constructor_failure = ("model", 2)
    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
    with pytest.raises(RuntimeError) as caught:
        harness.inspect()
    assert caught.value is harness.primary
    assert "offline_asr_cleanup_failed" in caught.value.__notes__
    harness.assert_closed()


def test_cancellation_remains_primary_and_all_lease_closes_are_attempted(harness: _Harness) -> None:
    harness.primary = asyncio.CancelledError()
    harness.constructor_failure = ("recognizer", 2)
    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
    with pytest.raises(asyncio.CancelledError) as caught:
        harness.inspect()
    assert caught.value is harness.primary
    assert "offline_asr_cleanup_failed" in caught.value.__notes__
    harness.assert_closed()


@pytest.mark.parametrize("primary_failure", (False, True))
def test_temporary_cleanup_failure_fails_closed_without_replacing_primary(
    harness: _Harness, monkeypatch: pytest.MonkeyPatch, primary_failure: bool
) -> None:
    original_cleanup = tempfile.TemporaryDirectory.cleanup

    def fail_cleanup(directory) -> None:
        original_cleanup(directory)
        raise OSError("private-temp-detail")

    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", fail_cleanup)
    if primary_failure:
        harness.constructor_failure = ("model", 1)
    with pytest.raises(RuntimeError) as caught:
        harness.inspect()
    if primary_failure:
        assert caught.value is harness.primary
        assert "offline_asr_cleanup_failed" in caught.value.__notes__
    else:
        assert str(caught.value) == "offline_asr_cleanup_failed"
    harness.assert_closed()


def test_initializer_releases_owned_native_references_before_temp_cleanup(
    harness: _Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_cleanup = tempfile.TemporaryDirectory.cleanup
    cleanup_count = 0

    def check_cleanup(directory) -> None:
        nonlocal cleanup_count
        cleanup_count += 1
        assert all(reference() is None for reference in harness.native_refs)
        original_cleanup(directory)

    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", check_cleanup)
    assert harness.inspect() is True
    assert cleanup_count == 2


@pytest.mark.parametrize("version", ("0.3.43", "0.3.45", "0.3.44+local", None))
def test_shared_runtime_loader_rejects_wrong_or_missing_distribution_before_import(
    monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    def distribution_version(name: str) -> str:
        assert name == "vosk"
        if version is None:
            raise importlib.metadata.PackageNotFoundError(name)
        return version

    imports: list[str] = []

    def record_import(name: str):
        imports.append(name)
        return SimpleNamespace(Model=lambda path: None, KaldiRecognizer=lambda model, rate: None)

    monkeypatch.setattr(importlib.metadata, "version", distribution_version)
    monkeypatch.setattr(importlib, "import_module", record_import)
    with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
        local_asr._load_vosk_runtime()
    assert imports == []


def test_audio_decode_releases_owned_native_references_before_temp_cleanup(
    harness: _Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[object] = []
    monkeypatch.setattr(_NativeRecognizer, "SetWords", lambda self, enabled: events.append(enabled))
    monkeypatch.setattr(
        _NativeRecognizer, "AcceptWaveform", lambda self, audio: events.append(audio)
    )
    monkeypatch.setattr(_NativeRecognizer, "FinalResult", lambda self: '{"text":""}')
    original_cleanup = tempfile.TemporaryDirectory.cleanup

    def check_cleanup(directory) -> None:
        assert all(reference() is None for reference in harness.native_refs)
        original_cleanup(directory)

    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", check_cleanup)
    lease = harness.require_activated(OFFLINE_ASR_MODEL_IDS[0], OFFLINE_ASR_PURPOSE)
    result = VoskZipLocalAsrDecoder()(lease, memoryview(b"\x00\x01"))
    assert result.confidence_micros == 0
    assert events == [True, b"\x00\x01"]
