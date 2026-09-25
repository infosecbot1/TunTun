from __future__ import annotations

import asyncio
import contextlib
import importlib
import importlib.metadata
import json
import os
import tempfile
import zipfile
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path, PurePosixPath
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
from tuntun_core.offline.grammar import parse_offline

OFFLINE_ASR_MODEL_IDS = ("vosk-small-en-us-0.15", "vosk-small-hi-0.22")
OFFLINE_ASR_PURPOSE = "offline_command"
MAX_OFFLINE_ASR_AUDIO_BYTES = 8_388_608
MAX_OFFLINE_ASR_CHUNK_BYTES = 65_536
MIN_OFFLINE_ASR_CONFIDENCE_MICROS = 500_000
VOSK_SAMPLE_RATE_HZ = 16_000
MAX_VOSK_ARCHIVE_MEMBERS = 20_000
MAX_VOSK_EXTRACTED_BYTES = 1_500_000_000


class ActivatedModelPort(Protocol):
    model_id: str

    def close(self) -> None: ...


class ModelRegistryPort(Protocol):
    def require_activated(self, model_id: str, purpose: str) -> ActivatedModelPort: ...


class LocalAsrDecoder(Protocol):
    def __call__(self, model: ActivatedModelPort, audio: memoryview) -> LocalAsrHypothesis: ...


class _ArchiveFile(Protocol):
    path: str
    fd: int


class _VoskRecognizer(Protocol):
    def AcceptWaveform(self, audio: bytes) -> bool: ...

    def FinalResult(self) -> str: ...

    def SetWords(self, enabled: bool) -> None: ...


class _VoskRuntime(Protocol):
    Model: Callable[[str], object]
    KaldiRecognizer: Callable[[object, float], _VoskRecognizer]


class _BinaryReader(Protocol):
    def read(self, length: int) -> bytes: ...


class _BinaryWriter(Protocol):
    def write(self, payload: bytes) -> object: ...


@dataclass(frozen=True, slots=True)
class LocalAsrHypothesis:
    text: str = field(repr=False)
    confidence_micros: int = 1_000_000

    def __post_init__(self) -> None:
        if type(self.text) is not str:
            raise TypeError("offline_asr_hypothesis_text_invalid")
        if type(self.confidence_micros) is not int or not 0 <= self.confidence_micros <= 1_000_000:
            raise ValueError("offline_asr_hypothesis_confidence_invalid")


class LocalAsrRecognizer:
    __slots__ = ("_decode", "_max_audio_bytes", "_minimum_confidence_micros", "_registry")

    def __init__(
        self,
        registry: ModelRegistryPort,
        decode: LocalAsrDecoder,
        *,
        minimum_confidence_micros: int = MIN_OFFLINE_ASR_CONFIDENCE_MICROS,
        max_audio_bytes: int = MAX_OFFLINE_ASR_AUDIO_BYTES,
    ) -> None:
        if not callable(decode):
            raise TypeError("offline_asr_decoder_invalid")
        if (
            type(minimum_confidence_micros) is not int
            or not 0 <= minimum_confidence_micros <= 1_000_000
            or type(max_audio_bytes) is not int
            or not 2 <= max_audio_bytes <= MAX_OFFLINE_ASR_AUDIO_BYTES
            or max_audio_bytes % 2 != 0
        ):
            raise ValueError("offline_asr_bounds_invalid")
        self._registry = registry
        self._decode = decode
        self._minimum_confidence_micros = minimum_confidence_micros
        self._max_audio_bytes = max_audio_bytes

    def inspect_readiness(self) -> bool:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("offline_asr_inspection_requires_worker")
        if type(self._decode) is not VoskZipLocalAsrDecoder:
            return False
        activated: list[ActivatedModelPort] = []
        primary_error: BaseException | None = None
        try:
            for model_id in OFFLINE_ASR_MODEL_IDS:
                activated.append(self._registry.require_activated(model_id, OFFLINE_ASR_PURPOSE))
            for model in activated:
                self._decode.verify_initialization(model)
        except BaseException as error:
            primary_error = error
            raise
        finally:
            cleanup_error: BaseException | None = None
            for model in reversed(activated):
                try:
                    model.close()
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
            if cleanup_error is not None:
                if primary_error is not None:
                    primary_error.add_note("offline_asr_cleanup_failed")
                else:
                    raise RuntimeError("offline_asr_cleanup_failed") from cleanup_error
        return True

    async def recognize(
        self,
        turn_id: UUID,
        audio: AsyncIterator[bytes],
        consent_challenge: ConsentChallenge | None = None,
    ) -> OfflineMatch:
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if consent_challenge is not None and type(consent_challenge) is not ConsentChallenge:
            raise TypeError("consent_challenge must be an exact ConsentChallenge")
        if not hasattr(audio, "__aiter__"):
            raise TypeError("offline_asr_audio_iterator_invalid")
        activated: list[ActivatedModelPort] = []
        payload = bytearray()
        view: memoryview | None = None
        primary_error: BaseException | None = None
        try:
            await self._read_pcm16(audio, payload)
            for model_id in OFFLINE_ASR_MODEL_IDS:
                activated.append(self._registry.require_activated(model_id, OFFLINE_ASR_PURPOSE))
            view = memoryview(payload).toreadonly()
            matches = tuple(self._match(model, view, consent_challenge) for model in activated)
            return _select_match(matches)
        except BaseException as error:
            primary_error = error
            raise
        finally:
            cleanup_error = await _cleanup(audio, payload, view, tuple(activated))
            if cleanup_error is not None:
                if primary_error is not None:
                    primary_error.add_note("offline_asr_cleanup_failed")
                else:
                    raise cleanup_error

    async def _read_pcm16(self, audio: AsyncIterator[bytes], payload: bytearray) -> None:
        async for chunk in audio:
            if type(chunk) is not bytes or not chunk or len(chunk) > MAX_OFFLINE_ASR_CHUNK_BYTES:
                raise ValueError("offline_asr_audio_chunk_invalid")
            if len(chunk) > self._max_audio_bytes - len(payload):
                raise ValueError("offline_asr_audio_too_large")
            payload.extend(chunk)
        if not payload or len(payload) % 2 != 0:
            raise ValueError("offline_asr_audio_pcm16_invalid")

    def _match(
        self,
        model: ActivatedModelPort,
        audio: memoryview,
        consent_challenge: ConsentChallenge | None,
    ) -> OfflineMatch:
        hypothesis = self._decode(model, audio)
        if type(hypothesis) is not LocalAsrHypothesis:
            raise TypeError("offline_asr_decoder_invalid")
        if hypothesis.confidence_micros < self._minimum_confidence_micros:
            return _no_match()
        return parse_offline(hypothesis.text, consent_challenge)


class VoskZipLocalAsrDecoder:
    def __init__(
        self,
        *,
        sample_rate_hz: int = VOSK_SAMPLE_RATE_HZ,
        max_archive_members: int = MAX_VOSK_ARCHIVE_MEMBERS,
        max_extracted_bytes: int = MAX_VOSK_EXTRACTED_BYTES,
    ) -> None:
        if (
            type(sample_rate_hz) is not int
            or not 8_000 <= sample_rate_hz <= 48_000
            or type(max_archive_members) is not int
            or not 1 <= max_archive_members <= MAX_VOSK_ARCHIVE_MEMBERS
            or type(max_extracted_bytes) is not int
            or not 1 <= max_extracted_bytes <= MAX_VOSK_EXTRACTED_BYTES
        ):
            raise ValueError("offline_asr_decoder_bounds_invalid")
        self._sample_rate_hz = sample_rate_hz
        self._max_archive_members = max_archive_members
        self._max_extracted_bytes = max_extracted_bytes

    def __call__(self, model: ActivatedModelPort, audio: memoryview) -> LocalAsrHypothesis:
        if type(audio) is not memoryview or audio.readonly is not True:
            raise TypeError("offline_asr_decoder_audio_invalid")
        with self._initialized_recognizer(model) as recognizer:
            set_words = None
            try:
                set_words = getattr(recognizer, "SetWords", None)
                if callable(set_words):
                    set_words(True)
                recognizer.AcceptWaveform(audio.tobytes())
                raw_result = recognizer.FinalResult()
            finally:
                # A bound SetWords method also owns a reference to the native recognizer.
                del set_words
                del recognizer
        return _hypothesis_from_vosk_result(raw_result)

    def verify_initialization(self, model: ActivatedModelPort) -> None:
        with self._initialized_recognizer(model):
            pass

    @contextlib.contextmanager
    def _initialized_recognizer(self, model: ActivatedModelPort) -> Iterator[_VoskRecognizer]:
        archive = _single_archive_file(model)
        vosk = _load_vosk_runtime()
        directory = tempfile.TemporaryDirectory(
            prefix="tuntun-vosk-",
            ignore_cleanup_errors=False,
        )
        vosk_model: object | None = None
        recognizer: _VoskRecognizer | None = None
        primary_error: BaseException | None = None
        try:
            model_path = _extract_vosk_archive(
                archive,
                Path(directory.name),
                max_members=self._max_archive_members,
                max_extracted_bytes=self._max_extracted_bytes,
            )
            vosk_model = vosk.Model(str(model_path))
            recognizer = vosk.KaldiRecognizer(vosk_model, float(self._sample_rate_hz))
            yield recognizer
        except BaseException as error:
            primary_error = error
            raise
        finally:
            # Release adapter-owned native references before removing extracted files.
            recognizer = None
            vosk_model = None
            try:
                directory.cleanup()
            except BaseException as error:
                if primary_error is not None:
                    primary_error.add_note("offline_asr_cleanup_failed")
                else:
                    raise RuntimeError("offline_asr_cleanup_failed") from error


def _select_match(matches: tuple[OfflineMatch, ...]) -> OfflineMatch:
    accepted = tuple(match for match in matches if match.intent != "no_match")
    if not accepted:
        return _no_match()
    first = accepted[0]
    if any(item != first for item in accepted[1:]):
        return _no_match()
    return first


def _no_match() -> OfflineMatch:
    return OfflineMatch(intent="no_match", confidence_micros=0)


def _load_vosk_runtime() -> _VoskRuntime:
    try:
        if importlib.metadata.version("vosk") != "0.3.44":
            raise RuntimeError("offline_asr_runtime_unavailable")
        vosk = importlib.import_module("vosk")
    except Exception as error:
        raise RuntimeError("offline_asr_runtime_unavailable") from error
    if not callable(getattr(vosk, "Model", None)) or not callable(
        getattr(vosk, "KaldiRecognizer", None)
    ):
        raise RuntimeError("offline_asr_runtime_unavailable")
    set_log_level = getattr(vosk, "SetLogLevel", None)
    if callable(set_log_level):
        set_log_level(-1)
    return cast(_VoskRuntime, vosk)


def _single_archive_file(model: ActivatedModelPort) -> _ArchiveFile:
    files = getattr(model, "files", None)
    if type(files) is not tuple or len(files) != 1:
        raise RuntimeError("offline_asr_model_archive_required")
    archive = files[0]
    path = getattr(archive, "path", None)
    if type(path) is not str or Path(path).suffix != ".zip":
        raise RuntimeError("offline_asr_model_archive_required")
    descriptor = getattr(archive, "fd", None)
    if type(descriptor) is not int or descriptor < 0:
        raise RuntimeError("offline_asr_model_archive_required")
    return cast(_ArchiveFile, archive)


def _extract_vosk_archive(
    archive: _ArchiveFile,
    destination: Path,
    *,
    max_members: int,
    max_extracted_bytes: int,
) -> Path:
    descriptor = archive.fd
    with os.fdopen(os.dup(descriptor), "rb") as handle:
        try:
            with zipfile.ZipFile(handle) as model_zip:
                infos = tuple(model_zip.infolist())
                if not infos or len(infos) > max_members:
                    raise RuntimeError("offline_asr_model_archive_invalid")
                top_levels: set[str] = set()
                remaining_bytes = max_extracted_bytes
                for info in infos:
                    parts = _safe_zip_parts(info)
                    if parts is None:
                        continue
                    top_levels.add(parts[0])
                    remaining_bytes -= info.file_size
                    if remaining_bytes < 0:
                        raise RuntimeError("offline_asr_model_archive_too_large")
                    target = destination.joinpath(*parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with model_zip.open(info) as source, target.open("wb") as sink:
                        copied = _copy_bounded(source, sink, info.file_size)
                    if copied != info.file_size:
                        raise RuntimeError("offline_asr_model_archive_invalid")
        except zipfile.BadZipFile as error:
            raise RuntimeError("offline_asr_model_archive_invalid") from error
    if len(top_levels) == 1:
        root = destination / next(iter(top_levels))
        if root.is_dir():
            return root
    return destination


def _safe_zip_parts(info: zipfile.ZipInfo) -> tuple[str, ...] | None:
    path = PurePosixPath(info.filename)
    parts = path.parts
    if (
        path.is_absolute()
        or not parts
        or any(part in {"", ".", ".."} for part in parts)
        or any("\x00" in part for part in parts)
        or info.file_size < 0
    ):
        raise RuntimeError("offline_asr_model_archive_invalid")
    if info.is_dir():
        return None
    return tuple(parts)


def _copy_bounded(source: _BinaryReader, sink: _BinaryWriter, expected_size: int) -> int:
    copied = 0
    while True:
        chunk = source.read(1_048_576)
        if not chunk:
            return copied
        if type(chunk) is not bytes:
            raise RuntimeError("offline_asr_model_archive_invalid")
        copied += len(chunk)
        if copied > expected_size:
            raise RuntimeError("offline_asr_model_archive_invalid")
        sink.write(chunk)


def _hypothesis_from_vosk_result(raw_result: object) -> LocalAsrHypothesis:
    if type(raw_result) is not str or len(raw_result) > 1_048_576:
        raise RuntimeError("offline_asr_result_invalid")
    try:
        result = json.loads(raw_result)
    except json.JSONDecodeError as error:
        raise RuntimeError("offline_asr_result_invalid") from error
    if not isinstance(result, dict):
        raise RuntimeError("offline_asr_result_invalid")
    text = result.get("text", "")
    if type(text) is not str:
        raise RuntimeError("offline_asr_result_invalid")
    confidences = _word_confidences(result.get("result"), text)
    confidence = int(sum(confidences) * 1_000_000 / len(confidences)) if confidences else 0
    return LocalAsrHypothesis(text=text, confidence_micros=confidence)


def _word_confidences(value: object, text: str) -> tuple[float, ...]:
    expected_words = tuple(text.split())
    if not expected_words or type(value) is not list or len(value) != len(expected_words):
        return ()
    words: list[str] = []
    confidences: list[float] = []
    for item in value:
        if type(item) is not dict:
            return ()
        word = item.get("word")
        raw = item.get("conf")
        if type(word) is not str or not word or type(raw) not in {int, float}:
            return ()
        confidence = float(cast(int | float, raw))
        if not isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            return ()
        words.append(word)
        confidences.append(confidence)
    if tuple(words) != expected_words:
        return ()
    return tuple(confidences)


async def _cleanup(
    audio: AsyncIterator[bytes],
    payload: bytearray,
    view: memoryview | None,
    activated: tuple[ActivatedModelPort, ...],
) -> RuntimeError | None:
    first_error: BaseException | None = None
    try:
        if view is not None:
            view.release()
    except BaseException as error:
        if first_error is None:
            first_error = error
    try:
        if payload:
            for index in range(len(payload)):
                payload[index] = 0
            with contextlib.suppress(BufferError):
                payload.clear()
    except BaseException as error:
        first_error = error
    for model in reversed(activated):
        try:
            model.close()
        except BaseException as error:
            if first_error is None:
                first_error = error
    close_audio = getattr(audio, "aclose", None)
    if callable(close_audio):
        try:
            await close_audio()
        except BaseException as error:
            if first_error is None:
                first_error = error
    if first_error is None:
        return None
    failure = RuntimeError("offline_asr_cleanup_failed")
    failure.__cause__ = first_error
    return failure


__all__ = (
    "MAX_OFFLINE_ASR_AUDIO_BYTES",
    "MAX_OFFLINE_ASR_CHUNK_BYTES",
    "MAX_VOSK_ARCHIVE_MEMBERS",
    "MAX_VOSK_EXTRACTED_BYTES",
    "MIN_OFFLINE_ASR_CONFIDENCE_MICROS",
    "OFFLINE_ASR_MODEL_IDS",
    "OFFLINE_ASR_PURPOSE",
    "VOSK_SAMPLE_RATE_HZ",
    "ActivatedModelPort",
    "LocalAsrDecoder",
    "LocalAsrHypothesis",
    "LocalAsrRecognizer",
    "ModelRegistryPort",
    "VoskZipLocalAsrDecoder",
)
