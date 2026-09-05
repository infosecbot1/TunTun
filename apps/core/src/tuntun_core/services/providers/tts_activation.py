from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CloudRequestBoundTtsEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    is_current: bool
    evidence_age_seconds: int
    max_age_seconds: int
    provider: Literal["openai"]
    model: Literal["tts-1"]
    accounting_basis: Literal["request_bound_exact"]
    binary_response_has_usage: bool
    character_limit: int
    response_format: Literal["pcm"]
    pcm_evidence_kind: Literal["owner_retained_binary_capture"]
    pcm_sample_format: Literal["s16le"]
    pcm_sample_rate_hz: int
    pcm_channels: int
    pcm_interleaved: bool
    pcm_container: Literal["raw"]
    pcm_capture_sha256_b64: str


@dataclass(frozen=True, slots=True)
class CloudRequestBoundSttEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    is_current: bool
    evidence_age_seconds: int
    max_age_seconds: int
    provider: Literal["openai"]
    model: Literal["gpt-transcribe"]
    purpose: Literal["cloud_stt"]
    endpoint_path: Literal["/audio/transcriptions"]
    method: Literal["POST"]
    request_transport: Literal["multipart/form-data"]
    request_file_container: Literal["wav"]
    request_file_content_type: Literal["audio/wav"]
    request_file_name: Literal["turn.wav"]
    source_sample_format: Literal["s16le"]
    source_sample_rate_hz: int
    source_channels: int
    source_interleaved: bool
    source_channel_layout: Literal["mono"]
    max_audio_bytes: int
    max_audio_millis: int
    language_hints_parameter: Literal["languages"]
    language_hints_max_count: int
    chunking_strategy_parameter_sent: bool
    keywords_parameter_sent: bool
    known_speaker_names_parameter_sent: bool
    known_speaker_references_parameter_sent: bool
    language_parameter_sent: bool
    response_format: Literal["json"]
    stream_parameter_sent: bool
    include_parameter_sent: bool
    prompt_parameter_sent: bool
    timestamp_granularities_parameter_sent: bool
    response_usage_basis: Literal["duration"]
    response_max_bytes: int
    request_capture_sha256_b64: str
    response_capture_sha256_b64: str


@dataclass(frozen=True, slots=True)
class OfflineMacOSSayEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    schema_version: Literal["tuntun.offline-macos-say-tts-readiness.v1"]
    say_path: str
    afconvert_path: str
    owner_license_accepted: bool
    say_binary_sha256_b64: str
    afconvert_binary_sha256_b64: str
    fixed_binary_hashes_match: bool
    english_voice_id: str
    hindi_voice_id: str
    pcm_sample_format: Literal["s16le"]
    pcm_sample_rate_hz: int
    pcm_channels: int
    pcm_interleaved: bool
    pcm_container: Literal["raw"]
    bilingual_quality_passed: bool
    hinglish_quality_passed: bool
    no_network_observed: bool
    cold_restart_voice_presence_passed: bool
    p95_first_audio_ms: int
    p95_total_ms: int
    is_current: bool
    evidence_age_seconds: int
    max_age_seconds: int


class TtsActivationGate:
    def __init__(self, cloud_probe: Any, offline_probe: Any, readiness: Any) -> None:
        self._cloud_probe = cloud_probe
        self._offline_probe = offline_probe
        self._readiness = readiness

    async def require_family_voice(self) -> str:
        cloud = await self._cloud_probe.current_request_bound_receipt()
        if _cloud_ready(cloud):
            self._readiness.set_tts_mode("cloud_request_bound_exact")
            return "cloud_request_bound_exact"
        offline = await self._offline_probe.current_receipt()
        if _offline_ready(offline):
            self._readiness.set_tts_mode("offline_macos_say")
            return "offline_macos_say"
        self._readiness.withdraw("family_voice_unavailable")
        raise RuntimeError("family_voice_unavailable")


class SttActivationGate:
    def __init__(self, cloud_probe: Any, readiness: Any) -> None:
        self._cloud_probe = cloud_probe
        self._readiness = readiness

    async def require_cloud_transcription(self) -> str:
        cloud = await self._cloud_probe.current_request_bound_receipt()
        if _stt_cloud_ready(cloud):
            self._readiness.set_stt_mode("cloud_request_response_bound_exact")
            return "cloud_request_response_bound_exact"
        self._readiness.withdraw("cloud_stt_unavailable")
        raise RuntimeError("cloud_stt_unavailable")


def _cloud_ready(value: object) -> bool:
    return (
        type(value) is CloudRequestBoundTtsEvidence
        and value.provider == "openai"
        and value.model == "tts-1"
        and value.accounting_basis == "request_bound_exact"
        and value.binary_response_has_usage is False
        and type(value.character_limit) is int
        and value.character_limit == 4_096
        and value.response_format == "pcm"
        and value.pcm_evidence_kind == "owner_retained_binary_capture"
        and value.pcm_sample_format == "s16le"
        and type(value.pcm_sample_rate_hz) is int
        and value.pcm_sample_rate_hz == 24_000
        and type(value.pcm_channels) is int
        and value.pcm_channels == 1
        and value.pcm_interleaved is False
        and value.pcm_container == "raw"
        and _nonzero_sha256_b64(value.pcm_capture_sha256_b64)
        and _reviewed_provenance(value)
        and _current_fresh(value)
    )


def _stt_cloud_ready(value: object) -> bool:
    return (
        type(value) is CloudRequestBoundSttEvidence
        and _exact_text(value.provider, "openai")
        and _exact_text(value.model, "gpt-transcribe")
        and _exact_text(value.purpose, "cloud_stt")
        and _exact_text(value.endpoint_path, "/audio/transcriptions")
        and _exact_text(value.method, "POST")
        and _exact_text(value.request_transport, "multipart/form-data")
        and _exact_text(value.request_file_container, "wav")
        and _exact_text(value.request_file_content_type, "audio/wav")
        and _exact_text(value.request_file_name, "turn.wav")
        and _exact_text(value.source_sample_format, "s16le")
        and type(value.source_sample_rate_hz) is int
        and value.source_sample_rate_hz == 16_000
        and type(value.source_channels) is int
        and value.source_channels == 1
        and value.source_interleaved is False
        and _exact_text(value.source_channel_layout, "mono")
        and type(value.max_audio_bytes) is int
        and value.max_audio_bytes == 8_388_608
        and type(value.max_audio_millis) is int
        and value.max_audio_millis == 90_000
        and _exact_text(value.language_hints_parameter, "languages")
        and type(value.language_hints_max_count) is int
        and value.language_hints_max_count == 2
        and value.chunking_strategy_parameter_sent is False
        and value.keywords_parameter_sent is False
        and value.known_speaker_names_parameter_sent is False
        and value.known_speaker_references_parameter_sent is False
        and value.language_parameter_sent is False
        and _exact_text(value.response_format, "json")
        and value.stream_parameter_sent is False
        and value.include_parameter_sent is False
        and value.prompt_parameter_sent is False
        and value.timestamp_granularities_parameter_sent is False
        and _exact_text(value.response_usage_basis, "duration")
        and type(value.response_max_bytes) is int
        and value.response_max_bytes == 1_048_576
        and _nonzero_sha256_b64(value.request_capture_sha256_b64)
        and _nonzero_sha256_b64(value.response_capture_sha256_b64)
        and _reviewed_provenance(value)
        and _current_fresh(value)
    )


def _offline_ready(value: object) -> bool:
    if type(value) is not OfflineMacOSSayEvidence:
        return False
    return (
        value.schema_version == "tuntun.offline-macos-say-tts-readiness.v1"
        and _reviewed_provenance(value)
        and value.say_path == "/usr/bin/say"
        and value.afconvert_path == "/usr/bin/afconvert"
        and value.owner_license_accepted is True
        and _sha256_b64(value.say_binary_sha256_b64)
        and _sha256_b64(value.afconvert_binary_sha256_b64)
        and value.fixed_binary_hashes_match is True
        and _voice_id(value.english_voice_id)
        and _voice_id(value.hindi_voice_id)
        and value.english_voice_id != value.hindi_voice_id
        and value.pcm_sample_format == "s16le"
        and value.pcm_sample_rate_hz == 24_000
        and value.pcm_channels == 1
        and value.pcm_interleaved is True
        and value.pcm_container == "raw"
        and value.bilingual_quality_passed is True
        and value.hinglish_quality_passed is True
        and value.no_network_observed is True
        and value.cold_restart_voice_presence_passed is True
        and type(value.p95_first_audio_ms) is int
        and value.p95_first_audio_ms <= 1_000
        and type(value.p95_total_ms) is int
        and value.p95_total_ms <= 3_000
        and _current_fresh(value)
    )


def _exact_text(value: object, expected: str) -> bool:
    return type(value) is str and value == expected


def _reviewed_provenance(value: Any) -> bool:
    return (
        type(value.review_receipt_id) is UUID
        and value.review_receipt_id.int != 0
        and type(value.provenance_receipt_id) is UUID
        and value.provenance_receipt_id.int != 0
        and type(value.measured_at) is datetime
        and value.measured_at.tzinfo is not None
        and value.measured_at.utcoffset() is not None
    )


def _current_fresh(value: Any) -> bool:
    return (
        value.is_current is True
        and type(value.evidence_age_seconds) is int
        and type(value.max_age_seconds) is int
        and 0 <= value.evidence_age_seconds <= value.max_age_seconds <= 86_400
    )


def _sha256_b64(value: str) -> bool:
    if type(value) is not str:
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError:
        return False
    return len(decoded) == 32


def _nonzero_sha256_b64(value: str) -> bool:
    if type(value) is not str:
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError:
        return False
    return len(decoded) == 32 and decoded != b"\x00" * 32


def _voice_id(value: str) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 64
        and "\x00" not in value
        and "/" not in value
        and "\n" not in value
        and "\r" not in value
    )
