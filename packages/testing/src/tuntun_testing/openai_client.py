from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, cast

from openai import AsyncOpenAI
from tuntun_core.adapters.keychain.provider import SECRET_IDS, SecretProvider, validate_secret_value
from tuntun_core.adapters.openai.client import (
    _build_openai_client,
    qualify_openai_runtime_environment,
)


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


__all__ = ("build_openai_client_from_test_secret_provider",)
