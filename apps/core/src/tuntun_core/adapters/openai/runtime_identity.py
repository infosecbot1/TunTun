from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator
from tuntun_contracts.base import (
    ContractModel,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.keychain.provider import SECRET_IDS, SecretProvider
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.deploy.host_approval import read_owner_only_nofollow_bounded
from tuntun_core.services.providers.review import RuntimeProviderIdentity

OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH = Path(
    "providers/openai/runtime-provider-identity.json"
)
OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE = "tuntun.provider.openai.identity"
OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT = "registration-v1"

_OPENAI_PROVIDER = "openai"
_SCHEMA_RECEIPT = "tuntun.openai-runtime-provider-identity.v1"
_SCHEMA_REGISTRATION = "tuntun.openai-runtime-keychain-registration.v1"
_MAX_RECEIPT_BYTES = 16_384
_MAX_REGISTRATION_BYTES = 8_192
_MAX_VALIDITY = timedelta(days=90)
_HEX_SHA256 = r"^[0-9a-f]{64}$"
_HEX_SHA256_RE = re.compile(_HEX_SHA256)
_OPENAI_SECRET_SERVICE, _OPENAI_SECRET_ACCOUNT = SECRET_IDS["openai"]


class _OpenAIKeychainRegistrationV1(ContractModel):
    schema_version: Literal["tuntun.openai-runtime-keychain-registration.v1"]
    provider: Literal["openai"]
    receipt_id: UUID
    generation: Annotated[int, Field(ge=1)]
    project_id_commitment_sha256: str = Field(pattern=_HEX_SHA256)
    credential_kind: Literal["project_service_account"]
    admin_key_present: Literal[False]
    credential_keychain_service: Literal["tuntun.provider.openai"]
    credential_keychain_account: Literal["api-v1"]


class _OpenAIRuntimeProviderIdentityReceiptV1(ContractModel):
    schema_version: Literal["tuntun.openai-runtime-provider-identity.v1"]
    provider: Literal["openai"]
    receipt_id: UUID
    generation: Annotated[int, Field(ge=1)]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    project_id_commitment_sha256: str = Field(pattern=_HEX_SHA256)
    credential_kind: Literal["project_service_account"]
    admin_key_present: Literal[False]
    credential_keychain_service: Literal["tuntun.provider.openai"]
    credential_keychain_account: Literal["api-v1"]
    keychain_registration_sha256: str = Field(pattern=_HEX_SHA256)

    @model_validator(mode="after")
    def validity_window_is_bounded(self) -> _OpenAIRuntimeProviderIdentityReceiptV1:
        issued_at = self.issued_at.astimezone(UTC)
        expires_at = self.expires_at.astimezone(UTC)
        if expires_at <= issued_at or expires_at - issued_at > _MAX_VALIDITY:
            raise ValueError("runtime identity receipt validity invalid")
        return self


class FixedPathKeychainRuntimeProviderIdentityReader:
    """Read the fixed OpenAI runtime account registration without exposing secrets."""

    __slots__ = ("_now", "_provider", "_receipt_path")
    _now: Callable[[], datetime]
    _provider: SecretProvider
    _receipt_path: Path

    def __init__(
        self,
        receipt_path: Path,
        provider: SecretProvider,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if not callable(getattr(provider, "get", None)):
            raise TypeError("runtime identity keychain provider required")
        if now is not None and not callable(now):
            raise TypeError("runtime identity clock required")
        self._receipt_path = Path(receipt_path)
        self._provider = provider
        self._now = (lambda: datetime.now(UTC)) if now is None else now

    @property
    def receipt_path(self) -> Path:
        return self._receipt_path

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        if type(provider) is not str or provider != _OPENAI_PROVIDER:
            raise PermissionError("runtime_provider_identity_unavailable")
        try:
            receipt = _read_receipt(self._receipt_path, _trusted_now(self._now()))
            registration = _read_registration(self._provider)
            _require_registration_matches_receipt(registration, receipt)
        except PermissionError:
            raise
        except Exception:
            raise PermissionError("runtime_provider_identity_unavailable") from None
        return RuntimeProviderIdentity(
            project_id_commitment_sha256=receipt.project_id_commitment_sha256,
            credential_kind=receipt.credential_kind,
            admin_key_present=receipt.admin_key_present,
            credential_keychain_service=receipt.credential_keychain_service,
            credential_keychain_account=receipt.credential_keychain_account,
        )

    def __repr__(self) -> str:
        return "FixedPathKeychainRuntimeProviderIdentityReader()"


def production_openai_runtime_provider_identities(
    paths: ApplicationPaths,
    *,
    provider: SecretProvider | None = None,
    now: Callable[[], datetime] | None = None,
) -> FixedPathKeychainRuntimeProviderIdentityReader:
    if type(paths) is not ApplicationPaths:
        raise TypeError("runtime identity application paths required")
    paths.revalidate()
    keychain = MacOSKeychainSecretProvider() if provider is None else provider
    return FixedPathKeychainRuntimeProviderIdentityReader(
        paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
        keychain,
        now=now,
    )


def _trusted_now(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("runtime_provider_identity_unavailable")
    return value.astimezone(UTC)


def _read_receipt(path: Path, now: datetime) -> _OpenAIRuntimeProviderIdentityReceiptV1:
    try:
        receipt = parse_contract_json(
            _OpenAIRuntimeProviderIdentityReceiptV1,
            read_owner_only_nofollow_bounded(path, _MAX_RECEIPT_BYTES),
            max_bytes=_MAX_RECEIPT_BYTES,
            require_canonical=True,
        )
        if (
            receipt.schema_version != _SCHEMA_RECEIPT
            or receipt.provider != _OPENAI_PROVIDER
            or now < receipt.issued_at.astimezone(UTC)
            or now >= receipt.expires_at.astimezone(UTC)
            or receipt.credential_kind != "project_service_account"
            or receipt.admin_key_present is not False
            or receipt.credential_keychain_service != _OPENAI_SECRET_SERVICE
            or receipt.credential_keychain_account != _OPENAI_SECRET_ACCOUNT
            or _HEX_SHA256_RE.fullmatch(receipt.project_id_commitment_sha256) is None
            or _HEX_SHA256_RE.fullmatch(receipt.keychain_registration_sha256) is None
        ):
            raise ValueError
        return receipt
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _read_registration(provider: SecretProvider) -> _OpenAIKeychainRegistrationV1:
    try:
        registration = parse_contract_json(
            _OpenAIKeychainRegistrationV1,
            provider.get(
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
            ),
            max_bytes=_MAX_REGISTRATION_BYTES,
            require_canonical=True,
        )
        if (
            registration.schema_version != _SCHEMA_REGISTRATION
            or registration.provider != _OPENAI_PROVIDER
            or registration.credential_kind != "project_service_account"
            or registration.admin_key_present is not False
            or registration.credential_keychain_service != _OPENAI_SECRET_SERVICE
            or registration.credential_keychain_account != _OPENAI_SECRET_ACCOUNT
            or _HEX_SHA256_RE.fullmatch(registration.project_id_commitment_sha256) is None
        ):
            raise ValueError
        return registration
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _require_registration_matches_receipt(
    registration: _OpenAIKeychainRegistrationV1,
    receipt: _OpenAIRuntimeProviderIdentityReceiptV1,
) -> None:
    if (
        registration.receipt_id != receipt.receipt_id
        or registration.generation != receipt.generation
        or not hmac.compare_digest(
            registration.project_id_commitment_sha256,
            receipt.project_id_commitment_sha256,
        )
        or registration.credential_kind != receipt.credential_kind
        or registration.admin_key_present is not receipt.admin_key_present
        or registration.credential_keychain_service != receipt.credential_keychain_service
        or registration.credential_keychain_account != receipt.credential_keychain_account
        or not hmac.compare_digest(
            hashlib.sha256(canonical_bytes(registration)).hexdigest(),
            receipt.keychain_registration_sha256,
        )
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


__all__ = (
    "OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH",
    "OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT",
    "OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE",
    "FixedPathKeychainRuntimeProviderIdentityReader",
    "production_openai_runtime_provider_identities",
)
