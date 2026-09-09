from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Literal, cast

import httpx
from tuntun_core.adapters.keychain.provider import SECRET_IDS, SecretProvider, validate_secret_value
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    RuntimeProviderIdentityReader,
)

from openai import AsyncOpenAI

_OPENAI_BASE_URL = "https://api.openai.com/v1"
_OPENAI_CLIENT_TIMEOUT = httpx.Timeout(timeout=30.0)
_BLOCKED_OPENAI_ENVIRONMENT = frozenset(
    {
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
    }
)


__all__ = (
    "build_openai_client_from_runtime_identity",
    "build_openai_client_from_test_secret_provider",
    "qualify_openai_runtime_environment",
)


def qualify_openai_runtime_environment(
    environ: Mapping[str, str] | None = None,
) -> None:
    source = os.environ if environ is None else environ
    for name, value in source.items():
        if name in _BLOCKED_OPENAI_ENVIRONMENT and value:
            raise PermissionError("openai_runtime_environment_unsafe")


def _validate_project_api_key(value: object) -> str:
    if type(value) is not str:
        raise PermissionError("openai_project_credential_required")
    if (
        not value.startswith("sk-proj-")
        or value != value.strip()
        or any(ord(character) < 0x21 or ord(character) > 0x7E for character in value)
    ):
        raise PermissionError("openai_project_credential_required")
    return value


def _decode_project_api_key(raw: bytes) -> str:
    try:
        return _validate_project_api_key(validate_secret_value(raw).decode("ascii"))
    except Exception:
        raise PermissionError("openai_project_credential_required") from None


def _require_secret_provider(value: object) -> SecretProvider:
    for method_name in ("get", "set", "delete", "exists"):
        if not callable(getattr(value, method_name, None)):
            raise TypeError("openai_secret_provider_required")
    return cast(SecretProvider, value)


def build_openai_client_from_test_secret_provider(
    secrets: SecretProvider,
    environ: Mapping[str, str] | None = None,
    *,
    allow_test_secret_provider: Literal[True],
) -> AsyncOpenAI:
    if allow_test_secret_provider is not True:
        raise TypeError("openai_test_secret_provider_attestation_required")
    qualify_openai_runtime_environment(environ)
    secret_provider = _require_secret_provider(secrets)
    service, account = SECRET_IDS["openai"]
    return _build_openai_client(_decode_project_api_key(secret_provider.get(service, account)))


def build_openai_client_from_runtime_identity(
    secrets: SecretProvider,
    runtime_identities: RuntimeProviderIdentityReader,
    environ: Mapping[str, str] | None = None,
) -> AsyncOpenAI:
    qualify_openai_runtime_environment(environ)
    secret_provider = _require_secret_provider(secrets)
    if not callable(getattr(runtime_identities, "require_current", None)):
        raise TypeError("openai_runtime_identity_reader_required")
    try:
        identity = runtime_identities.require_current("openai")
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    if (
        type(identity) is not RuntimeProviderIdentity
        or identity.credential_kind != "project_service_account"
        or identity.admin_key_present is not False
        or identity.credential_keychain_service != SECRET_IDS["openai"][0]
        or identity.credential_keychain_account != SECRET_IDS["openai"][1]
    ):
        raise PermissionError("runtime_provider_identity_unavailable")
    return _build_openai_client(
        _decode_project_api_key(
            secret_provider.get(
                identity.credential_keychain_service,
                identity.credential_keychain_account,
            )
        )
    )


def _build_openai_client(api_key: str) -> AsyncOpenAI:
    transport = httpx.AsyncHTTPTransport(
        retries=0,
        limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
    )
    http_client = httpx.AsyncClient(
        transport=transport,
        timeout=_OPENAI_CLIENT_TIMEOUT,
        follow_redirects=False,
        event_hooks={"request": [], "response": []},
        trust_env=False,
    )
    return AsyncOpenAI(
        api_key=api_key,
        base_url=_OPENAI_BASE_URL,
        max_retries=0,
        timeout=_OPENAI_CLIENT_TIMEOUT,
        http_client=http_client,
    )
