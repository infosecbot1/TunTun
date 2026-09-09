from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal, Protocol, cast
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
OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE = "tuntun.provider.openai.identity.anchor"
OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT = "highest-generation-v1"

_OPENAI_PROVIDER = "openai"
_SCHEMA_ANCHOR = "tuntun.openai-runtime-provider-identity-anchor.v1"
_SCHEMA_RECEIPT = "tuntun.openai-runtime-provider-identity.v1"
_SCHEMA_REGISTRATION = "tuntun.openai-runtime-keychain-registration.v1"
_MAX_ANCHOR_BYTES = 8_192
_MAX_RECEIPT_BYTES = 16_384
_MAX_REGISTRATION_BYTES = 8_192
_MAX_VALIDITY = timedelta(days=90)
_HEX_SHA256 = r"^[0-9a-f]{64}$"
_HEX_SHA256_RE = re.compile(_HEX_SHA256)
_OPENAI_SECRET_SERVICE, _OPENAI_SECRET_ACCOUNT = SECRET_IDS["openai"]


class _AnchorCreateSecretProvider(Protocol):
    def get(self, service: str, account: str) -> bytes: ...

    def exists(self, service: str, account: str) -> bool: ...

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool: ...


class _AnchorReplaceSecretProvider(Protocol):
    def get(self, service: str, account: str) -> bytes: ...

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool: ...


class _OpenAIMonotonicAnchorV1(ContractModel):
    schema_version: Literal["tuntun.openai-runtime-provider-identity-anchor.v1"]
    provider: Literal["openai"]
    highest_accepted_generation: Annotated[int, Field(ge=1)]
    project_id_commitment_sha256: str = Field(pattern=_HEX_SHA256)
    credential_keychain_service: Literal["tuntun.provider.openai"]
    credential_keychain_account: Literal["api-v1"]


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
            anchor = _read_anchor(self._provider)
            _require_anchor_matches_receipt(anchor, receipt)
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


def promote_openai_runtime_provider_identity_anchor_for_commissioning(
    receipt_path: Path,
    provider: SecretProvider,
    *,
    allow_attended_commissioning: Literal[True],
    now: Callable[[], datetime] | None = None,
) -> None:
    if allow_attended_commissioning is not True:
        raise TypeError("openai_runtime_identity_commissioning_attestation_required")
    mutation_provider = _require_anchor_replace_provider(provider)
    if now is not None and not callable(now):
        raise TypeError("runtime identity clock required")
    current_time = datetime.now(UTC) if now is None else now()
    try:
        receipt = _read_receipt(Path(receipt_path), _trusted_now(current_time))
        candidate = _anchor_for_receipt(receipt)
        current = _read_anchor(provider)
        _require_anchor_allows_commissioning_transition(current, candidate)
        registration = _read_registration(provider)
        _require_registration_matches_receipt(registration, receipt)
        if current.highest_accepted_generation == candidate.highest_accepted_generation:
            _require_anchors_equal(current, candidate)
            return
        if not mutation_provider.replace_if_current(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            canonical_bytes(current),
            canonical_bytes(candidate),
        ):
            _require_anchors_equal(_read_anchor(provider), candidate)
            return
        _require_anchors_equal(_read_anchor(provider), candidate)
    except PermissionError:
        raise
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def initialize_openai_runtime_provider_identity_anchor_for_commissioning(
    receipt_path: Path,
    provider: SecretProvider,
    *,
    allow_attended_commissioning: Literal[True],
    now: Callable[[], datetime] | None = None,
) -> None:
    if allow_attended_commissioning is not True:
        raise TypeError("openai_runtime_identity_commissioning_attestation_required")
    mutation_provider = _require_anchor_create_provider(provider)
    if now is not None and not callable(now):
        raise TypeError("runtime identity clock required")
    current_time = datetime.now(UTC) if now is None else now()
    try:
        if mutation_provider.exists(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ):
            raise PermissionError("runtime_provider_identity_unavailable")
        receipt = _read_receipt(Path(receipt_path), _trusted_now(current_time))
        candidate = _anchor_for_receipt(receipt)
        registration = _read_registration(provider)
        _require_registration_matches_receipt(registration, receipt)
        if not mutation_provider.create_if_absent(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            canonical_bytes(candidate),
        ):
            _require_anchors_equal(_read_anchor(provider), candidate)
            return
        _require_anchors_equal(_read_anchor(provider), candidate)
    except PermissionError:
        raise
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def production_openai_runtime_provider_identities(
    paths: ApplicationPaths,
) -> FixedPathKeychainRuntimeProviderIdentityReader:
    if type(paths) is not ApplicationPaths:
        raise TypeError("runtime identity application paths required")
    paths.revalidate()
    return FixedPathKeychainRuntimeProviderIdentityReader(
        paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
        MacOSKeychainSecretProvider(),
    )


def _trusted_now(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("runtime_provider_identity_unavailable")
    return value.astimezone(UTC)


def _require_anchor_create_provider(provider: SecretProvider) -> _AnchorCreateSecretProvider:
    for method_name in ("get", "exists", "create_if_absent"):
        if not callable(getattr(provider, method_name, None)):
            raise TypeError("runtime identity keychain provider required")
    return cast(_AnchorCreateSecretProvider, provider)


def _require_anchor_replace_provider(provider: SecretProvider) -> _AnchorReplaceSecretProvider:
    for method_name in ("get", "replace_if_current"):
        if not callable(getattr(provider, method_name, None)):
            raise TypeError("runtime identity keychain provider required")
    return cast(_AnchorReplaceSecretProvider, provider)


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


def _read_anchor(provider: SecretProvider) -> _OpenAIMonotonicAnchorV1:
    try:
        anchor = parse_contract_json(
            _OpenAIMonotonicAnchorV1,
            provider.get(
                OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            ),
            max_bytes=_MAX_ANCHOR_BYTES,
            require_canonical=True,
        )
        if (
            anchor.schema_version != _SCHEMA_ANCHOR
            or anchor.provider != _OPENAI_PROVIDER
            or anchor.credential_keychain_service != _OPENAI_SECRET_SERVICE
            or anchor.credential_keychain_account != _OPENAI_SECRET_ACCOUNT
            or _HEX_SHA256_RE.fullmatch(anchor.project_id_commitment_sha256) is None
        ):
            raise ValueError
        return anchor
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


def _require_anchor_matches_receipt(
    anchor: _OpenAIMonotonicAnchorV1,
    receipt: _OpenAIRuntimeProviderIdentityReceiptV1,
) -> None:
    if (
        receipt.generation != anchor.highest_accepted_generation
        or anchor.credential_keychain_service != receipt.credential_keychain_service
        or anchor.credential_keychain_account != receipt.credential_keychain_account
        or not hmac.compare_digest(
            anchor.project_id_commitment_sha256,
            receipt.project_id_commitment_sha256,
        )
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _require_anchor_allows_commissioning_transition(
    current: _OpenAIMonotonicAnchorV1,
    candidate: _OpenAIMonotonicAnchorV1,
) -> None:
    if (
        candidate.highest_accepted_generation < current.highest_accepted_generation
        or current.credential_keychain_service != candidate.credential_keychain_service
        or current.credential_keychain_account != candidate.credential_keychain_account
        or not hmac.compare_digest(
            current.project_id_commitment_sha256,
            candidate.project_id_commitment_sha256,
        )
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _require_anchors_equal(
    actual: _OpenAIMonotonicAnchorV1,
    expected: _OpenAIMonotonicAnchorV1,
) -> None:
    if (
        actual.highest_accepted_generation != expected.highest_accepted_generation
        or actual.credential_keychain_service != expected.credential_keychain_service
        or actual.credential_keychain_account != expected.credential_keychain_account
        or not hmac.compare_digest(
            actual.project_id_commitment_sha256,
            expected.project_id_commitment_sha256,
        )
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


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


def _anchor_for_receipt(
    receipt: _OpenAIRuntimeProviderIdentityReceiptV1,
) -> _OpenAIMonotonicAnchorV1:
    return _OpenAIMonotonicAnchorV1.model_validate(
        {
            "schema_version": _SCHEMA_ANCHOR,
            "provider": _OPENAI_PROVIDER,
            "highest_accepted_generation": receipt.generation,
            "project_id_commitment_sha256": receipt.project_id_commitment_sha256,
            "credential_keychain_service": receipt.credential_keychain_service,
            "credential_keychain_account": receipt.credential_keychain_account,
        },
        strict=True,
    )

__all__ = (
    "OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT",
    "OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE",
    "OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH",
    "OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT",
    "OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE",
    "FixedPathKeychainRuntimeProviderIdentityReader",
    "initialize_openai_runtime_provider_identity_anchor_for_commissioning",
    "promote_openai_runtime_provider_identity_anchor_for_commissioning",
    "production_openai_runtime_provider_identities",
)
