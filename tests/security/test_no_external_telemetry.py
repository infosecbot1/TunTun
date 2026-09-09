from __future__ import annotations

import httpx
import pytest
from tuntun_core.adapters.openai.client import build_openai_client_from_test_secret_provider


class RecordingSecretProvider:
    def get(self, service: str, account: str) -> bytes:
        assert (service, account) == ("tuntun.provider.openai", "api-v1")
        return b"sk-proj-test-synthetic"

    def set(self, service: str, account: str, value: bytes) -> None:
        raise AssertionError((service, account, value))

    def delete(self, service: str, account: str) -> None:
        raise AssertionError((service, account))

    def exists(self, service: str, account: str) -> bool:
        raise AssertionError((service, account))


@pytest.mark.asyncio
async def test_openai_client_disables_sdk_retries_redirects_hooks_and_long_timeouts() -> None:
    client = build_openai_client_from_test_secret_provider(
        RecordingSecretProvider(),
        allow_test_secret_provider=True,
    )

    try:
        assert client.max_retries == 0
        assert isinstance(client.timeout, httpx.Timeout)
        assert client.timeout.connect == 30.0
        assert client.timeout.read == 30.0
        assert client.timeout.write == 30.0
        assert client.timeout.pool == 30.0
        assert client._client.follow_redirects is False
        assert client._client.event_hooks == {"request": [], "response": []}
        assert client._client.trust_env is False
        assert client._client.timeout == client.timeout
    finally:
        await client.close()
