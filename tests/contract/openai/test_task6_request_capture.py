from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from tuntun_contracts.provider import SanitizedProviderMessage
from tuntun_contracts.speech import AudioFormat
from tuntun_core.adapters.openai import client as client_module
from tuntun_core.adapters.openai import transcribe as transcribe_module
from tuntun_core.adapters.openai import tts as tts_module
from tuntun_core.adapters.openai.errors import translate_openai_error
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.reasoning_wire import build_openai_reasoning_wire_request
from tuntun_testing.openai_client import build_openai_client_from_test_secret_provider


class RecordingSecretProvider:
    def __init__(self, value: bytes) -> None:
        self.value = value
        self.reads: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.reads.append((service, account))
        return self.value

    def set(self, service: str, account: str, value: bytes) -> None:
        raise AssertionError((service, account, value))

    def delete(self, service: str, account: str) -> None:
        raise AssertionError((service, account))

    def exists(self, service: str, account: str) -> bool:
        raise AssertionError((service, account))


SYNTHETIC_PROJECT_API_KEY = "sk-" + "proj-task6-synthetic-key"
SYNTHETIC_ERROR_PROJECT_API_KEY = "sk-" + "proj-sensitive-error-sentinel"


class ForgedOpenAIProjectCredential:
    api_key = SYNTHETIC_PROJECT_API_KEY
    service = "tuntun.provider.openai"
    account = "api-v1"
    evidence = "dedicated_keychain_slot"


@pytest.mark.asyncio
async def test_openai_client_loads_only_dedicated_injected_keychain_secret() -> None:
    secrets = RecordingSecretProvider(SYNTHETIC_PROJECT_API_KEY.encode("ascii"))
    build_from_secrets = build_openai_client_from_test_secret_provider

    client = build_from_secrets(secrets, allow_test_secret_provider=True)

    try:
        assert secrets.reads == [("tuntun.provider.openai", "api-v1")]
        assert client.api_key == SYNTHETIC_PROJECT_API_KEY
        assert str(client.base_url) == "https://api.openai.com/v1/"
        assert client.max_retries == 0
        assert client._client.follow_redirects is False
        assert client._client.trust_env is False
        assert client._client.event_hooks == {"request": [], "response": []}
    finally:
        await client.close()


def test_openai_client_exposes_no_public_raw_credential_construction_surface() -> None:
    assert "OpenAIProjectCredential" not in vars(client_module)
    assert "build_openai_client" not in vars(client_module)
    assert "build_openai_client_from_secret_provider" not in vars(client_module)
    assert "build_openai_client_from_test_secret_provider" not in vars(client_module)


@pytest.mark.parametrize(
    "forgery",
    (
        SYNTHETIC_PROJECT_API_KEY,
        ForgedOpenAIProjectCredential(),
    ),
)
def test_openai_client_rejects_raw_key_or_forged_credential_shape_without_keychain_port(
    forgery: object,
) -> None:
    with pytest.raises(TypeError, match="openai_secret_provider_required"):
        build_openai_client_from_test_secret_provider(  # type: ignore[arg-type]
            forgery,
            allow_test_secret_provider=True,
        )


def test_openai_client_rejects_raw_api_key_without_keychain_evidence() -> None:
    assert "build_openai_client" not in vars(client_module)


def test_openai_client_rejects_project_key_without_dedicated_keychain_slot_evidence() -> None:
    assert "OpenAIProjectCredential" not in vars(client_module)


@pytest.mark.asyncio
async def test_openai_client_configures_bounded_sdk_and_httpx_timeouts() -> None:
    client = build_openai_client_from_test_secret_provider(
        RecordingSecretProvider(SYNTHETIC_PROJECT_API_KEY.encode("ascii")),
        allow_test_secret_provider=True,
    )

    try:
        assert isinstance(client.timeout, httpx.Timeout)
        assert isinstance(client._client.timeout, httpx.Timeout)
        assert _timeout_values(client.timeout) == {
            "connect": 30.0,
            "read": 30.0,
            "write": 30.0,
            "pool": 30.0,
        }
        assert _timeout_values(client._client.timeout) == _timeout_values(client.timeout)
    finally:
        await client.close()


@pytest.mark.parametrize(
    "name",
    (
        "OPENAI_API_KEY",
        "OPENAI_ADMIN_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_ORG_ID",
        "OPENAI_PROJECT_ID",
        "OPENAI_WEBHOOK_SECRET",
        "OPENAI_CUSTOM_HEADERS",
        "OPENAI_API_TYPE",
        "OPENAI_API_VERSION",
        "OPENAI_LOG",
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_AD_TOKEN",
        "AZURE_OPENAI_ENDPOINT",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ),
)
def test_openai_runtime_rejects_ambient_credentials_hosts_proxies_and_logging(name: str) -> None:
    qualify = client_module.qualify_openai_runtime_environment

    with pytest.raises(PermissionError, match="openai_runtime_environment_unsafe"):
        qualify({name: "present"})


def test_openai_runtime_rejects_ambient_configuration_before_keychain_read() -> None:
    secrets = RecordingSecretProvider(SYNTHETIC_PROJECT_API_KEY.encode("ascii"))
    build_from_secrets = build_openai_client_from_test_secret_provider

    with pytest.raises(PermissionError, match="openai_runtime_environment_unsafe"):
        build_from_secrets(
            secrets,
            environ={"OPENAI_CUSTOM_HEADERS": "X-Trace: leak"},
            allow_test_secret_provider=True,
        )

    assert secrets.reads == []


def test_openai_client_rejects_non_project_scoped_synthetic_key_without_leaking_it() -> None:
    sentinel = "sk-admin-sensitive-sentinel"
    build_from_secrets = build_openai_client_from_test_secret_provider

    with pytest.raises(PermissionError) as captured:
        build_from_secrets(
            RecordingSecretProvider(sentinel.encode("ascii")),
            allow_test_secret_provider=True,
        )

    assert "openai_project_credential_required" in str(captured.value)
    assert sentinel not in str(captured.value)


def test_reasoning_wire_serializes_store_false_no_tools_and_standard_tier() -> None:
    payload, body = build_openai_reasoning_wire_request(
        model="gpt-5.6-sol",
        messages=(SanitizedProviderMessage(role="user", content="Say okay"),),
        allowed_tools=(),
        max_output_tokens=128,
        store=False,
        output_schema=AssistantTurn.model_json_schema(),
    )

    assert payload == json.loads(body)
    assert payload["store"] is False
    assert payload["tools"] == []
    assert payload["tool_choice"] == "none"
    assert payload["service_tier"] == "default"
    assert not (
        {
            "background",
            "conversation",
            "previous_response_id",
            "prompt_cache_key",
            "include",
            "metadata",
        }
        & set(payload)
    )


def test_openai_transcriber_requires_activation_gate_at_construction() -> None:
    with pytest.raises(TypeError):
        transcribe_module.OpenAITranscriber(  # type: ignore[call-arg]
            object(),
            object(),
            b"o" * 32,
            object(),
        )
    with pytest.raises(TypeError, match="openai_stt_activation_gate_required"):
        transcribe_module.OpenAITranscriber(
            object(),
            object(),
            b"o" * 32,
            object(),
            SimpleNamespace(require_cloud_transcription=None),
            provider_circuit_breaker=object(),  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_transcribe_request_captures_timeout_filename_and_content_type(
    stt_accounting_case: Any,
) -> None:
    case = await stt_accounting_case()

    await case.invoke()

    sent = case.sent_parameters
    assert sent["model"] == "gpt-transcribe"
    assert sent["languages"] == ["en", "hi"]
    assert sent["response_format"] == "json"
    assert sent["timeout"] == 30.0
    file_value = sent["file"]
    assert type(file_value) is tuple
    assert file_value[0] == "turn.wav"
    assert file_value[2] == "audio/wav"
    assert "prompt" not in sent
    assert "timestamp_granularities" not in sent
    assert "stream" not in sent


@pytest.mark.asyncio
async def test_tts_request_captures_timeout_and_minimal_pcm_shape(
    tts_accounting_case: Any,
) -> None:
    case = await tts_accounting_case()

    _ = [chunk async for chunk in case.adapter.synthesize(case.request)]

    assert case.sent_body == {
        "model": "tts-1",
        "voice": "alloy",
        "input": "Hello नमस्ते",
        "response_format": "pcm",
        "timeout": 30.0,
    }


def test_tts_request_requires_source_format_proof_before_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: list[AudioFormat] = []

    def reject_source_format(value: AudioFormat) -> AudioFormat:
        observed.append(value)
        raise RuntimeError("openai_tts_source_format_unproved")

    monkeypatch.setattr(tts_module, "require_openai_tts_source_format", reject_source_format)

    with pytest.raises(RuntimeError, match="openai_tts_source_format_unproved"):
        tts_module.OpenAITTS(
            object(),
            object(),
            b"o" * 32,
            object(),
            source_format=tts_module.OPENAI_TTS_SOURCE_FORMAT,
            activation_gate=SimpleNamespace(require_family_voice=lambda: None),
        )

    assert observed == [tts_module.OPENAI_TTS_SOURCE_FORMAT]


def test_openai_tts_requires_explicit_source_format_at_construction() -> None:
    with pytest.raises(TypeError):
        tts_module.OpenAITTS(  # type: ignore[call-arg]
            object(), object(), b"o" * 32, object()
        )


def test_openai_tts_rejects_pcm_format_drift_at_construction_before_network() -> None:
    drift = AudioFormat(
        sample_format="s16le",
        sample_rate_hz=24_000,
        channels=1,
        interleaved=True,
        channel_layout="mono",
    )

    with pytest.raises(RuntimeError, match="openai_tts_source_format_unproved"):
        tts_module.OpenAITTS(
            object(),
            object(),
            b"o" * 32,
            object(),
            source_format=drift,
            activation_gate=SimpleNamespace(require_family_voice=lambda: None),
        )


def test_openai_tts_requires_explicit_cloud_activation_gate() -> None:
    with pytest.raises(TypeError, match="openai_tts_activation_gate_required"):
        tts_module.OpenAITTS(
            object(),
            object(),
            b"o" * 32,
            object(),
            source_format=tts_module.OPENAI_TTS_SOURCE_FORMAT,
            activation_gate=object(),
        )


@pytest.mark.asyncio
async def test_openai_tts_rejects_offline_fallback_before_network(
    tts_accounting_case: Any,
) -> None:
    class OfflineFallbackGate:
        async def require_family_voice(self) -> str:
            return "offline_macos_say"

    case = await tts_accounting_case(activation_gate=OfflineFallbackGate())

    with pytest.raises(PermissionError, match="^openai_tts_activation_required$"):
        await __collect(case.adapter.synthesize(case.request))

    assert case.gateway.route is None
    assert case.sent_body == {}


@pytest.mark.parametrize(
    "drift",
    (
        AudioFormat(
            sample_format="float32_le",
            sample_rate_hz=24_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=16_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=24_000,
            channels=2,
            interleaved=False,
            channel_layout="stereo",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=24_000,
            channels=1,
            interleaved=True,
            channel_layout="mono",
        ),
    ),
)
def test_openai_tts_source_format_rejects_any_raw_pcm_drift(drift: AudioFormat) -> None:
    require = tts_module.require_openai_tts_source_format

    with pytest.raises(RuntimeError, match="openai_tts_source_format_unproved"):
        require(drift)


def test_openai_tts_source_format_accepts_only_the_task3_exact_format() -> None:
    require = tts_module.require_openai_tts_source_format
    source_format = tts_module.OPENAI_TTS_SOURCE_FORMAT

    assert require(source_format) == AudioFormat(
        sample_format="s16le",
        sample_rate_hz=24_000,
        channels=1,
        interleaved=False,
        channel_layout="mono",
    )


def test_translated_openai_error_is_content_free() -> None:
    sentinel = SYNTHETIC_ERROR_PROJECT_API_KEY
    translated = translate_openai_error(
        httpx.ConnectError(f"failed with {sentinel} and transcript text"),
        after_claim=True,
    )

    assert str(translated) == "openai_transport"
    assert translated.disposition == "unknown"
    assert sentinel not in str(translated)
    assert "transcript" not in str(translated)


class BlockingStreamingRaw:
    def __init__(self, *, mode: str) -> None:
        self.mode = mode
        self.headers = {"x-request-id": f"req_{mode}_cancel"}
        self.request_id = self.headers["x-request-id"]
        self.entered = asyncio.Event()
        self.after_first_chunk = asyncio.Event()
        self.closed = asyncio.Event()
        self.exit_type: type[BaseException] | None = None

    async def __aenter__(self) -> BlockingStreamingRaw:
        self.entered.set()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: Any,
    ) -> bool:
        del exc, tb
        self.exit_type = exc_type
        self.closed.set()
        return False

    async def iter_bytes(self, *args: object, **kwargs: object) -> AsyncIterator[bytes]:
        del args, kwargs
        self.after_first_chunk.set()
        yield b"\x01\x00"
        await asyncio.Event().wait()


@pytest.mark.asyncio
async def test_transcribe_cancellation_closes_stream_and_propagates_cancelled_error(
    stt_accounting_case: Any,
) -> None:
    case = await stt_accounting_case()
    raw = BlockingStreamingRaw(mode="stt")
    case.client.raw = raw
    task = asyncio.create_task(case.invoke())
    await asyncio.wait_for(raw.after_first_chunk.wait(), timeout=1.0)

    await __cancel_and_assert_done(task)
    assert raw.closed.is_set()
    assert raw.exit_type is asyncio.CancelledError


@pytest.mark.asyncio
async def test_tts_cancellation_closes_stream_and_propagates_cancelled_error(
    tts_accounting_case: Any,
) -> None:
    case = await tts_accounting_case()
    raw = BlockingStreamingRaw(mode="tts")
    case.client.raw = raw
    task = asyncio.create_task(
        __collect(case.adapter.synthesize(case.request)),
    )
    await asyncio.wait_for(raw.after_first_chunk.wait(), timeout=1.0)

    await __cancel_and_assert_done(task)
    assert raw.closed.is_set()
    assert raw.exit_type is asyncio.CancelledError


async def __collect(stream: AsyncIterator[object]) -> tuple[object, ...]:
    return tuple([item async for item in stream])


async def __cancel_and_assert_done(task: asyncio.Task[object]) -> None:
    task.cancel()
    done, pending = await asyncio.wait({task}, timeout=1.0)
    assert done == {task}
    assert pending == set()
    with pytest.raises(asyncio.CancelledError):
        task.result()


def _timeout_values(timeout: httpx.Timeout) -> dict[str, float | None]:
    return {
        "connect": timeout.connect,
        "read": timeout.read,
        "write": timeout.write,
        "pool": timeout.pool,
    }
