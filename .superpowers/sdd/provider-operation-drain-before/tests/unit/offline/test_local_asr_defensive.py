from __future__ import annotations

import importlib
import importlib.metadata
import io
import json
import zipfile
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_core.offline import local_asr
from tuntun_core.offline.local_asr import (
    MAX_OFFLINE_ASR_AUDIO_BYTES,
    MAX_VOSK_ARCHIVE_MEMBERS,
    MAX_VOSK_EXTRACTED_BYTES,
    LocalAsrHypothesis,
    LocalAsrRecognizer,
    VoskZipLocalAsrDecoder,
    _cleanup,
    _copy_bounded,
    _extract_vosk_archive,
    _hypothesis_from_vosk_result,
    _load_vosk_runtime,
    _safe_zip_parts,
    _single_archive_file,
)

TURN_ID = UUID("00000000-0000-4000-8000-000000000201")


@dataclass(slots=True)
class _Archive:
    path: str
    fd: int


@dataclass(slots=True)
class _Model:
    files: tuple[object, ...]
    model_id: str = "vosk-small-en-us-0.15"

    def close(self) -> None:
        return None


class _Registry:
    def require_activated(self, model_id: str, purpose: str) -> _Model:
        del model_id, purpose
        return _Model(())


async def _chunks(*values: object) -> AsyncIterator[Any]:
    for value in values:
        yield value


@pytest.mark.parametrize("value", (None, b"text", 3, True))
def test_hypothesis_rejects_non_exact_text(value: object) -> None:
    with pytest.raises(TypeError, match="offline_asr_hypothesis_text_invalid"):
        LocalAsrHypothesis(value)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", (True, 0.5, -1, 1_000_001))
def test_hypothesis_rejects_invalid_confidence(value: object) -> None:
    with pytest.raises(ValueError, match="offline_asr_hypothesis_confidence_invalid"):
        LocalAsrHypothesis("stop", value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    (
        ({"minimum_confidence_micros": True}, "offline_asr_bounds_invalid"),
        ({"minimum_confidence_micros": -1}, "offline_asr_bounds_invalid"),
        ({"minimum_confidence_micros": 1_000_001}, "offline_asr_bounds_invalid"),
        ({"max_audio_bytes": True}, "offline_asr_bounds_invalid"),
        ({"max_audio_bytes": 1}, "offline_asr_bounds_invalid"),
        ({"max_audio_bytes": 3}, "offline_asr_bounds_invalid"),
        (
            {"max_audio_bytes": MAX_OFFLINE_ASR_AUDIO_BYTES + 2},
            "offline_asr_bounds_invalid",
        ),
    ),
)
def test_recognizer_rejects_invalid_bounds(
    kwargs: dict[str, object],
    expected: str,
) -> None:
    with pytest.raises(ValueError, match=expected):
        LocalAsrRecognizer(_Registry(), lambda model, audio: LocalAsrHypothesis("stop"), **kwargs)  # type: ignore[arg-type]


def test_recognizer_rejects_non_callable_decoder() -> None:
    with pytest.raises(TypeError, match="offline_asr_decoder_invalid"):
        LocalAsrRecognizer(_Registry(), object())  # type: ignore[arg-type]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("turn_id", "audio", "challenge", "expected"),
    (
        (str(TURN_ID), _chunks(b"\x00\x00"), None, "turn_id must be an exact UUID"),
        (TURN_ID, _chunks(b"\x00\x00"), object(), "consent_challenge must be"),
        (TURN_ID, [b"\x00\x00"], None, "offline_asr_audio_iterator_invalid"),
    ),
)
async def test_recognizer_rejects_invalid_call_boundary(
    turn_id: object,
    audio: object,
    challenge: object,
    expected: str,
) -> None:
    recognizer = LocalAsrRecognizer(
        _Registry(),
        lambda model, view: LocalAsrHypothesis("stop"),
    )

    with pytest.raises(TypeError, match=expected):
        await recognizer.recognize(turn_id, audio, challenge)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_recognizer_rejects_non_hypothesis_decoder_result_and_closes_audio() -> None:
    class Audio:
        closed = False

        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            if self.closed:
                raise StopAsyncIteration
            self.closed = True
            return b"\x00\x00"

        async def aclose(self) -> None:
            self.closed = True

    audio = Audio()
    recognizer = LocalAsrRecognizer(_Registry(), lambda model, view: object())  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="offline_asr_decoder_invalid"):
        await recognizer.recognize(TURN_ID, audio)

    assert audio.closed is True


@pytest.mark.asyncio
async def test_recognizer_enforces_configured_aggregate_audio_bound() -> None:
    recognizer = LocalAsrRecognizer(
        _Registry(),
        lambda model, view: LocalAsrHypothesis("stop"),
        max_audio_bytes=4,
    )

    with pytest.raises(ValueError, match="offline_asr_audio_too_large"):
        await recognizer.recognize(TURN_ID, _chunks(b"\x00\x00\x00\x00", b"\x00\x00"))


@pytest.mark.parametrize(
    "kwargs",
    (
        {"sample_rate_hz": True},
        {"sample_rate_hz": 7_999},
        {"sample_rate_hz": 48_001},
        {"max_archive_members": True},
        {"max_archive_members": 0},
        {"max_archive_members": MAX_VOSK_ARCHIVE_MEMBERS + 1},
        {"max_extracted_bytes": True},
        {"max_extracted_bytes": 0},
        {"max_extracted_bytes": MAX_VOSK_EXTRACTED_BYTES + 1},
    ),
)
def test_vosk_decoder_rejects_invalid_bounds(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="offline_asr_decoder_bounds_invalid"):
        VoskZipLocalAsrDecoder(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "audio",
    (
        b"\x00\x00",
        memoryview(bytearray(b"\x00\x00")),
    ),
)
def test_vosk_decoder_requires_exact_readonly_memoryview(audio: object) -> None:
    with pytest.raises(TypeError, match="offline_asr_decoder_audio_invalid"):
        VoskZipLocalAsrDecoder()(_Model(()), audio)  # type: ignore[arg-type]


def test_vosk_decoder_runs_retained_archive_through_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive_path = tmp_path / "model.zip"
    with zipfile.ZipFile(archive_path, "w") as model_zip:
        model_zip.writestr("model/conf/model.conf", "safe")

    calls: list[tuple[object, ...]] = []

    class Recognizer:
        def SetWords(self, enabled: bool) -> None:
            calls.append(("words", enabled))

        def AcceptWaveform(self, audio: bytes) -> bool:
            calls.append(("audio", audio))
            return True

        def FinalResult(self) -> str:
            return json.dumps(
                {
                    "text": "stop",
                    "result": [{"word": "stop", "conf": 0.9}],
                }
            )

    class Runtime:
        @staticmethod
        def Model(path: str) -> object:
            calls.append(("model", Path(path).name))
            return object()

        @staticmethod
        def KaldiRecognizer(model: object, sample_rate: float) -> Recognizer:
            calls.append(("recognizer", model, sample_rate))
            return Recognizer()

    monkeypatch.setattr(local_asr, "_load_vosk_runtime", lambda: Runtime())
    with archive_path.open("rb") as handle:
        model = _Model((_Archive("model.zip", handle.fileno()),))
        hypothesis = VoskZipLocalAsrDecoder()(model, memoryview(b"\x00\x01"))

    assert hypothesis == LocalAsrHypothesis("stop", confidence_micros=900_000)
    assert calls[0] == ("model", "model")
    assert calls[1][0] == "recognizer"
    assert calls[1][2] == 16_000.0
    assert calls[2:] == [("words", True), ("audio", b"\x00\x01")]


def test_vosk_decoder_supports_runtime_without_optional_set_words(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive_path = tmp_path / "model.zip"
    with zipfile.ZipFile(archive_path, "w") as model_zip:
        model_zip.writestr("config", "safe")

    class Recognizer:
        def AcceptWaveform(self, audio: bytes) -> bool:
            return bool(audio)

        def FinalResult(self) -> str:
            return '{"text":""}'

    runtime = SimpleNamespace(
        Model=lambda path: path,
        KaldiRecognizer=lambda model, rate: Recognizer(),
    )
    monkeypatch.setattr(local_asr, "_load_vosk_runtime", lambda: runtime)

    with archive_path.open("rb") as handle:
        result = VoskZipLocalAsrDecoder()(
            _Model((_Archive("model.zip", handle.fileno()),)),
            memoryview(b"\x00\x00"),
        )

    assert result == LocalAsrHypothesis("", confidence_micros=0)


def test_load_vosk_runtime_fails_closed_when_import_or_api_is_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")

    def fail_import(name: str) -> object:
        raise ImportError(name)

    monkeypatch.setattr(importlib, "import_module", fail_import)
    with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
        _load_vosk_runtime()

    for module in (
        SimpleNamespace(Model=object(), KaldiRecognizer=lambda: None),
        SimpleNamespace(Model=lambda: None, KaldiRecognizer=object()),
    ):
        monkeypatch.setattr(importlib, "import_module", lambda name, value=module: value)
        with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
            _load_vosk_runtime()


def test_load_vosk_runtime_applies_optional_quiet_logging(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")
    levels: list[int] = []
    module = SimpleNamespace(
        Model=lambda path: path,
        KaldiRecognizer=lambda model, rate: (model, rate),
        SetLogLevel=levels.append,
    )
    monkeypatch.setattr(importlib, "import_module", lambda name: module)

    assert _load_vosk_runtime() is module
    assert levels == [-1]


def test_load_vosk_runtime_accepts_runtime_without_optional_logging(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")
    module = SimpleNamespace(
        Model=lambda path: path,
        KaldiRecognizer=lambda model, rate: (model, rate),
    )
    monkeypatch.setattr(importlib, "import_module", lambda name: module)

    assert _load_vosk_runtime() is module


@pytest.mark.parametrize(
    "files",
    (
        None,
        [],
        (),
        (object(), object()),
        (SimpleNamespace(path=Path("model.zip"), fd=1),),
        (SimpleNamespace(path="model.bin", fd=1),),
        (SimpleNamespace(path="model.zip", fd=True),),
        (SimpleNamespace(path="model.zip", fd=-1),),
    ),
)
def test_single_archive_file_rejects_ambiguous_or_invalid_model_files(files: object) -> None:
    model = SimpleNamespace(files=files)

    with pytest.raises(RuntimeError, match="offline_asr_model_archive_required"):
        _single_archive_file(model)


def test_single_archive_file_accepts_one_open_zip_descriptor(tmp_path: Path) -> None:
    archive_path = tmp_path / "model.zip"
    archive_path.write_bytes(b"not-read-here")
    with archive_path.open("rb") as handle:
        archive = _Archive("model.zip", handle.fileno())
        assert _single_archive_file(_Model((archive,))) is archive


def _write_zip(path: Path, members: tuple[tuple[str, bytes], ...]) -> None:
    with zipfile.ZipFile(path, "w") as model_zip:
        for name, payload in members:
            model_zip.writestr(name, payload)


def test_extract_vosk_archive_returns_single_top_level_directory(tmp_path: Path) -> None:
    archive_path = tmp_path / "model.zip"
    _write_zip(
        archive_path,
        (
            ("model/conf/a", b"a"),
            ("model/graph/b", b"b"),
        ),
    )

    with archive_path.open("rb") as handle:
        root = _extract_vosk_archive(
            _Archive("model.zip", handle.fileno()),
            tmp_path / "out",
            max_members=2,
            max_extracted_bytes=2,
        )

    assert root == tmp_path / "out" / "model"
    assert (root / "conf" / "a").read_bytes() == b"a"
    assert (root / "graph" / "b").read_bytes() == b"b"


def test_extract_vosk_archive_returns_destination_for_multiple_roots_and_directories(
    tmp_path: Path,
) -> None:
    archive_path = tmp_path / "model.zip"
    _write_zip(
        archive_path,
        (
            ("empty/", b""),
            ("config", b"a"),
            ("graph/b", b"b"),
        ),
    )

    with archive_path.open("rb") as handle:
        root = _extract_vosk_archive(
            _Archive("model.zip", handle.fileno()),
            tmp_path / "out",
            max_members=3,
            max_extracted_bytes=2,
        )

    assert root == tmp_path / "out"
    assert (root / "config").read_bytes() == b"a"
    assert (root / "graph" / "b").read_bytes() == b"b"


def test_extract_vosk_archive_rejects_empty_bad_oversized_and_overfull_archives(
    tmp_path: Path,
) -> None:
    empty = tmp_path / "empty.zip"
    with zipfile.ZipFile(empty, "w"):
        pass
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"not-a-zip")
    two = tmp_path / "two.zip"
    _write_zip(two, (("a", b"a"), ("b", b"b")))

    cases = (
        (empty, 1, 10, "offline_asr_model_archive_invalid"),
        (bad, 1, 10, "offline_asr_model_archive_invalid"),
        (two, 1, 10, "offline_asr_model_archive_invalid"),
        (two, 2, 1, "offline_asr_model_archive_too_large"),
    )
    for index, (archive_path, max_members, max_bytes, expected) in enumerate(cases):
        with archive_path.open("rb") as handle, pytest.raises(RuntimeError, match=expected):
            _extract_vosk_archive(
                _Archive("model.zip", handle.fileno()),
                tmp_path / f"out-{index}",
                max_members=max_members,
                max_extracted_bytes=max_bytes,
            )


def test_extract_vosk_archive_rejects_traversal_and_short_copy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    traversal = tmp_path / "traversal.zip"
    _write_zip(traversal, (("../escape", b"secret"),))
    with (
        traversal.open("rb") as handle,
        pytest.raises(
            RuntimeError,
            match="offline_asr_model_archive_invalid",
        ),
    ):
        _extract_vosk_archive(
            _Archive("model.zip", handle.fileno()),
            tmp_path / "traversal-out",
            max_members=1,
            max_extracted_bytes=100,
        )
    assert not (tmp_path / "escape").exists()

    archive_path = tmp_path / "short.zip"
    _write_zip(archive_path, (("model/data", b"payload"),))
    monkeypatch.setattr(local_asr, "_copy_bounded", lambda source, sink, expected: expected - 1)
    with (
        archive_path.open("rb") as handle,
        pytest.raises(
            RuntimeError,
            match="offline_asr_model_archive_invalid",
        ),
    ):
        _extract_vosk_archive(
            _Archive("model.zip", handle.fileno()),
            tmp_path / "short-out",
            max_members=1,
            max_extracted_bytes=100,
        )


@pytest.mark.parametrize("name", ("", "/absolute", "../escape", "a/../b"))
def test_safe_zip_parts_rejects_unsafe_names(name: str) -> None:
    info = zipfile.ZipInfo(name)
    with pytest.raises(RuntimeError, match="offline_asr_model_archive_invalid"):
        _safe_zip_parts(info)


def test_safe_zip_parts_rejects_negative_size_and_skips_directory() -> None:
    negative = zipfile.ZipInfo("model/file")
    negative.file_size = -1
    with pytest.raises(RuntimeError, match="offline_asr_model_archive_invalid"):
        _safe_zip_parts(negative)

    assert _safe_zip_parts(zipfile.ZipInfo("model/")) is None
    assert _safe_zip_parts(zipfile.ZipInfo("model/file")) == ("model", "file")
    assert _safe_zip_parts(zipfile.ZipInfo("model/./file")) == ("model", "file")


class _Reader:
    def __init__(self, values: list[object]) -> None:
        self.values = values

    def read(self, length: int) -> Any:
        assert length == 1_048_576
        return self.values.pop(0)


def test_copy_bounded_copies_exact_bytes() -> None:
    sink = io.BytesIO()
    assert _copy_bounded(_Reader([b"ab", b"c", b""]), sink, 3) == 3
    assert sink.getvalue() == b"abc"


@pytest.mark.parametrize(
    ("chunks", "expected_size"),
    (([bytearray(b"a")], 1), ([b"ab"], 1)),
)
def test_copy_bounded_rejects_non_bytes_and_overread(
    chunks: list[object],
    expected_size: int,
) -> None:
    with pytest.raises(RuntimeError, match="offline_asr_model_archive_invalid"):
        _copy_bounded(_Reader(chunks), io.BytesIO(), expected_size)


@pytest.mark.parametrize(
    "value",
    (
        None,
        b"{}",
        "x" * 1_048_577,
        "not-json",
        "[]",
        '{"text": 1}',
    ),
)
def test_vosk_result_rejects_invalid_or_unbounded_documents(value: object) -> None:
    with pytest.raises(RuntimeError, match="offline_asr_result_invalid"):
        _hypothesis_from_vosk_result(value)


@pytest.mark.asyncio
async def test_cleanup_zeroizes_payload_releases_view_and_closes_in_reverse_order() -> None:
    events: list[str] = []

    class Model:
        model_id = "model"

        def __init__(self, name: str) -> None:
            self.name = name

        def close(self) -> None:
            events.append(self.name)

    class Audio:
        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

        async def aclose(self) -> None:
            events.append("audio")

    payload = bytearray(b"private")
    view = memoryview(payload).toreadonly()

    assert await _cleanup(Audio(), payload, view, (Model("first"), Model("second"))) is None
    assert payload == bytearray()
    assert events == ["second", "first", "audio"]


@pytest.mark.asyncio
async def test_cleanup_reports_first_close_failure_and_still_closes_remaining_resources() -> None:
    events: list[str] = []

    class Model:
        model_id = "model"

        def __init__(self, name: str, failure: BaseException | None = None) -> None:
            self.name = name
            self.failure = failure

        def close(self) -> None:
            events.append(self.name)
            if self.failure is not None:
                raise self.failure

    class Audio:
        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

        async def aclose(self) -> None:
            events.append("audio")
            raise RuntimeError("audio-close")

    first_failure = RuntimeError("model-close")
    failure = await _cleanup(
        Audio(),
        bytearray(b"private"),
        None,
        (Model("first"), Model("second", first_failure)),
    )

    assert isinstance(failure, RuntimeError)
    assert str(failure) == "offline_asr_cleanup_failed"
    assert failure.__cause__ is first_failure
    assert events == ["second", "first", "audio"]


@pytest.mark.asyncio
async def test_cleanup_preserves_first_error_across_later_failures() -> None:
    events: list[str] = []

    class Model:
        model_id = "model"

        def __init__(self, name: str) -> None:
            self.name = name

        def close(self) -> None:
            events.append(self.name)
            raise RuntimeError(self.name)

    class Audio:
        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

    failure = await _cleanup(
        Audio(),
        bytearray(),
        None,
        (Model("first"), Model("second")),
    )

    assert isinstance(failure, RuntimeError)
    assert isinstance(failure.__cause__, RuntimeError)
    assert str(failure.__cause__) == "second"
    assert events == ["second", "first"]


@pytest.mark.asyncio
async def test_cleanup_reports_view_release_failure() -> None:
    release_failure = RuntimeError("release")

    class View:
        def release(self) -> None:
            raise release_failure

    class Audio:
        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

    failure = await _cleanup(Audio(), bytearray(), View(), ())  # type: ignore[arg-type]

    assert isinstance(failure, RuntimeError)
    assert failure.__cause__ is release_failure


@pytest.mark.asyncio
async def test_cleanup_reports_zeroization_failure() -> None:
    zeroization_failure = RuntimeError("zeroize")

    class Payload(bytearray):
        def __setitem__(self, key: object, value: object) -> None:
            raise zeroization_failure

    class Audio:
        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            raise StopAsyncIteration

    failure = await _cleanup(Audio(), Payload(b"private"), None, ())

    assert isinstance(failure, RuntimeError)
    assert failure.__cause__ is zeroization_failure


@pytest.mark.asyncio
async def test_recognizer_preserves_primary_error_when_audio_cleanup_also_fails() -> None:
    class Audio:
        yielded = False

        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            if self.yielded:
                raise StopAsyncIteration
            self.yielded = True
            return b"\x00\x00"

        async def aclose(self) -> None:
            raise RuntimeError("cleanup")

    primary = RuntimeError("decode")

    def fail_decode(model: object, audio: memoryview) -> LocalAsrHypothesis:
        raise primary

    with pytest.raises(RuntimeError, match="decode") as raised:
        await LocalAsrRecognizer(_Registry(), fail_decode).recognize(TURN_ID, Audio())

    assert raised.value is primary
    assert "offline_asr_cleanup_failed" in getattr(primary, "__notes__", ())


@pytest.mark.asyncio
async def test_recognizer_surfaces_cleanup_failure_after_successful_decode() -> None:
    class Audio:
        yielded = False

        def __aiter__(self) -> Audio:
            return self

        async def __anext__(self) -> bytes:
            if self.yielded:
                raise StopAsyncIteration
            self.yielded = True
            return b"\x00\x00"

        async def aclose(self) -> None:
            raise RuntimeError("cleanup")

    with pytest.raises(RuntimeError, match="offline_asr_cleanup_failed") as raised:
        await LocalAsrRecognizer(
            _Registry(),
            lambda model, audio: LocalAsrHypothesis("stop"),
        ).recognize(TURN_ID, Audio())

    assert isinstance(raised.value.__cause__, RuntimeError)
    assert str(raised.value.__cause__) == "cleanup"
