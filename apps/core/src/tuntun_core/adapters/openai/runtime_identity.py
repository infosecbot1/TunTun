from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import stat
from collections.abc import Callable
from contextlib import suppress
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
from tuntun_core.adapters.keychain.provider import (
    SECRET_IDS,
    SecretProvider,
    validate_secret_value,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.config.secure_paths import (
    _require_no_unsafe_acl,
    absolute_lexical_path,
    ensure_private_directory,
    open_trusted_directory,
)
from tuntun_core.deploy.host_approval import read_owner_only_nofollow_bounded
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    RuntimeProviderIdentityReader,
)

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


class _KeychainReadSecretProvider(Protocol):
    def get(self, service: str, account: str) -> bytes: ...


class _IdentityCommissioningSecretProvider(Protocol):
    def get(self, service: str, account: str) -> bytes: ...

    def exists(self, service: str, account: str) -> bool: ...

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool: ...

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


class _FixedPathKeychainRuntimeProviderIdentityReader:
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
        return "_FixedPathKeychainRuntimeProviderIdentityReader()"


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
        raise PermissionError("runtime_provider_identity_unavailable") from None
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


def commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
    receipt_path: Path,
    provider: SecretProvider,
    *,
    observed_project_id: str,
    receipt_id: UUID,
    generation: int,
    issued_at: datetime,
    expires_at: datetime,
    expected_current_generation: int | None = None,
    allow_attended_commissioning: Literal[True],
    now: Callable[[], datetime] | None = None,
) -> RuntimeProviderIdentity:
    """Publish the provider-free OpenAI runtime identity receipt and keychain anchor."""
    if allow_attended_commissioning is not True:
        raise TypeError("openai_runtime_identity_commissioning_attestation_required")
    mutation_provider = _require_identity_commissioning_provider(provider)
    if now is not None and not callable(now):
        raise TypeError("runtime identity clock required")
    current_time = datetime.now(UTC) if now is None else now()
    try:
        normalized_now = _trusted_now(current_time)
        _require_project_api_secret(
            mutation_provider.get(_OPENAI_SECRET_SERVICE, _OPENAI_SECRET_ACCOUNT)
        )
        project_commitment = _commit_openai_project_id(observed_project_id)
        issued_at_utc = _trusted_now(issued_at)
        expires_at_utc = _trusted_now(expires_at)
        if normalized_now < issued_at_utc or normalized_now >= expires_at_utc:
            raise PermissionError("runtime_provider_identity_unavailable")
        registration = _OpenAIKeychainRegistrationV1.model_validate(
            {
                "schema_version": _SCHEMA_REGISTRATION,
                "provider": _OPENAI_PROVIDER,
                "receipt_id": receipt_id,
                "generation": generation,
                "project_id_commitment_sha256": project_commitment,
                "credential_kind": "project_service_account",
                "admin_key_present": False,
                "credential_keychain_service": _OPENAI_SECRET_SERVICE,
                "credential_keychain_account": _OPENAI_SECRET_ACCOUNT,
            },
            strict=True,
        )
        registration_raw = canonical_bytes(registration)
        receipt = _OpenAIRuntimeProviderIdentityReceiptV1.model_validate(
            {
                "schema_version": _SCHEMA_RECEIPT,
                "provider": _OPENAI_PROVIDER,
                "receipt_id": receipt_id,
                "generation": generation,
                "issued_at": issued_at_utc,
                "expires_at": expires_at_utc,
                "project_id_commitment_sha256": project_commitment,
                "credential_kind": "project_service_account",
                "admin_key_present": False,
                "credential_keychain_service": _OPENAI_SECRET_SERVICE,
                "credential_keychain_account": _OPENAI_SECRET_ACCOUNT,
                "keychain_registration_sha256": hashlib.sha256(
                    registration_raw
                ).hexdigest(),
            },
            strict=True,
        )
        receipt_raw = canonical_bytes(receipt)
        candidate = _anchor_for_receipt(receipt)
        if mutation_provider.exists(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ):
            _renew_or_replay_openai_runtime_identity(
                Path(receipt_path),
                mutation_provider,
                registration,
                registration_raw,
                receipt,
                receipt_raw,
                candidate,
                expected_current_generation,
                normalized_now,
            )
        else:
            if expected_current_generation is not None:
                raise PermissionError("runtime_provider_identity_unavailable")
            _require_registration_absent_or_equal(mutation_provider, registration_raw)
            _require_identity_receipt_absent_or_equal(Path(receipt_path), receipt_raw)
            _require_anchor_absent_or_equal(mutation_provider, candidate)
            _publish_registration_if_absent(mutation_provider, registration_raw)
            _write_owner_only_identity_receipt(Path(receipt_path), receipt_raw)
        if mutation_provider.exists(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ):
            _require_anchors_equal(_read_anchor(provider), candidate)
        else:
            initialize_openai_runtime_provider_identity_anchor_for_commissioning(
                Path(receipt_path),
                provider,
                allow_attended_commissioning=True,
                now=lambda: normalized_now,
            )
        return _FixedPathKeychainRuntimeProviderIdentityReader(
            receipt_path,
            provider,
            now=lambda: normalized_now,
        ).require_current(_OPENAI_PROVIDER)
    except PermissionError:
        raise
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def production_openai_runtime_provider_identities() -> RuntimeProviderIdentityReader:
    paths = ApplicationPaths.create()
    paths.revalidate()
    return _FixedPathKeychainRuntimeProviderIdentityReader(
        paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
        MacOSKeychainSecretProvider(),
    )


def _trusted_now(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("runtime_provider_identity_unavailable")
    return value.astimezone(UTC)


def _commit_openai_project_id(observed_project_id: str) -> str:
    if (
        type(observed_project_id) is not str
        or re.fullmatch(r"^proj_[A-Za-z0-9_-]{1,123}$", observed_project_id) is None
    ):
        raise PermissionError("runtime_provider_identity_unavailable")
    return hashlib.sha256(observed_project_id.encode("ascii")).hexdigest()


def _require_project_api_secret(raw: bytes) -> None:
    try:
        value = validate_secret_value(raw).decode("ascii")
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    if (
        not value.startswith("sk-proj-")
        or value != value.strip()
        or any(ord(character) < 0x21 or ord(character) > 0x7E for character in value)
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _require_identity_commissioning_provider(
    provider: SecretProvider,
) -> _IdentityCommissioningSecretProvider:
    for method_name in ("get", "exists", "create_if_absent", "replace_if_current"):
        if not callable(getattr(provider, method_name, None)):
            raise TypeError("runtime identity keychain provider required")
    return cast(_IdentityCommissioningSecretProvider, provider)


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


def _publish_registration_if_absent(
    provider: _IdentityCommissioningSecretProvider,
    raw: bytes,
) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_REGISTRATION_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    _require_registration_absent_or_equal(provider, raw)
    if not provider.create_if_absent(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        raw,
    ):
        _require_keychain_bytes_equal(
            provider.get(
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
            ),
            raw,
        )
        return
    _require_keychain_bytes_equal(
        provider.get(
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        raw,
    )


def _require_registration_absent_or_equal(
    provider: _IdentityCommissioningSecretProvider,
    raw: bytes,
) -> None:
    if provider.exists(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    ):
        _require_keychain_bytes_equal(
            provider.get(
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
            ),
            raw,
        )


def _require_identity_receipt_absent_or_equal(path: Path, raw: bytes) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_RECEIPT_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    target = absolute_lexical_path(path)
    if not target.parent.exists():
        return
    try:
        existing = read_owner_only_nofollow_bounded(target, _MAX_RECEIPT_BYTES)
    except FileNotFoundError:
        return
    except PermissionError:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    except OSError:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    _require_keychain_bytes_equal(existing, raw)


def _require_anchor_absent_or_equal(
    provider: _IdentityCommissioningSecretProvider,
    expected: _OpenAIMonotonicAnchorV1,
) -> None:
    if provider.exists(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
    ):
        _require_anchors_equal(_read_anchor(provider), expected)


def _require_keychain_bytes_equal(actual: bytes, expected: bytes) -> None:
    if (
        type(actual) is not bytes
        or type(expected) is not bytes
        or not hmac.compare_digest(actual, expected)
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _write_owner_only_identity_receipt(path: Path, raw: bytes) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_RECEIPT_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    target = absolute_lexical_path(path)
    try:
        ensure_private_directory(target.parent)
        try:
            existing = read_owner_only_nofollow_bounded(target, _MAX_RECEIPT_BYTES)
        except FileNotFoundError:
            existing = None
        if existing is not None:
            if not hmac.compare_digest(existing, raw):
                raise PermissionError("runtime_provider_identity_unavailable")
            return

        temp_name = f".{target.name}.{secrets.token_hex(8)}.tmp"
        with open_trusted_directory(target.parent) as parent:
            parent.revalidate()
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(temp_name, flags, 0o600, dir_fd=parent.fd)
            try:
                written = 0
                view = memoryview(raw)
                while written < len(raw):
                    chunk_size = os.write(fd, view[written:])
                    if chunk_size == 0:
                        raise OSError("short identity receipt write")
                    written += chunk_size
                os.fsync(fd)
            except BaseException:
                try:
                    os.close(fd)
                finally:
                    with suppress(OSError):
                        os.unlink(temp_name, dir_fd=parent.fd)
                raise
            else:
                os.close(fd)
            os.replace(temp_name, target.name, src_dir_fd=parent.fd, dst_dir_fd=parent.fd)
            os.fsync(parent.fd)
            parent.revalidate()
            _require_keychain_bytes_equal(
                _read_owner_only_nofollow_bounded_at(
                    parent.fd,
                    target.name,
                    _MAX_RECEIPT_BYTES,
                ),
                raw,
            )
    except PermissionError:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    except OSError:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _renew_or_replay_openai_runtime_identity(
    path: Path,
    provider: _IdentityCommissioningSecretProvider,
    registration: _OpenAIKeychainRegistrationV1,
    registration_raw: bytes,
    receipt: _OpenAIRuntimeProviderIdentityReceiptV1,
    receipt_raw: bytes,
    candidate: _OpenAIMonotonicAnchorV1,
    expected_current_generation: int | None,
    now: datetime,
) -> None:
    current_anchor_raw = _read_anchor_raw(provider)
    current_anchor = _parse_anchor_raw(current_anchor_raw)
    candidate_anchor_raw = canonical_bytes(candidate)
    _require_anchor_allows_commissioning_transition(current_anchor, candidate)
    if current_anchor.highest_accepted_generation == candidate.highest_accepted_generation:
        _require_idempotent_expected_generation(
            expected_current_generation,
            current_anchor.highest_accepted_generation,
        )
        _require_keychain_bytes_equal(_read_registration_raw(provider), registration_raw)
        _require_keychain_bytes_equal(_read_identity_receipt_raw(path), receipt_raw)
        return
    _require_expected_current_generation(
        expected_current_generation,
        current_anchor.highest_accepted_generation,
    )
    if candidate.highest_accepted_generation != current_anchor.highest_accepted_generation + 1:
        raise PermissionError("runtime_provider_identity_unavailable")

    current_registration_raw = _read_registration_raw(provider)
    registration_is_candidate = hmac.compare_digest(current_registration_raw, registration_raw)
    current_registration: _OpenAIKeychainRegistrationV1 | None = None
    if not registration_is_candidate:
        current_registration = _parse_registration_raw(current_registration_raw)
        _require_registration_matches_anchor(current_registration, current_anchor)
    current_receipt_raw = _read_identity_receipt_raw(path)
    receipt_is_candidate = hmac.compare_digest(current_receipt_raw, receipt_raw)
    if registration_is_candidate and not receipt_is_candidate:
        raise PermissionError("runtime_provider_identity_unavailable")
    current_receipt: _OpenAIRuntimeProviderIdentityReceiptV1 | None = None
    if not receipt_is_candidate:
        current_receipt = _parse_recoverable_receipt_raw(current_receipt_raw, now)
        _require_anchor_matches_receipt(current_anchor, current_receipt)
    if current_registration is not None and current_receipt is not None:
        _require_registration_matches_receipt(current_registration, current_receipt)
    _require_registration_matches_receipt(registration, receipt)

    try:
        if not receipt_is_candidate:
            _replace_owner_only_identity_receipt_if_current(path, current_receipt_raw, receipt_raw)
        if not registration_is_candidate:
            _replace_registration_if_current(provider, current_registration_raw, registration_raw)
        _replace_anchor_if_current(provider, current_anchor_raw, candidate_anchor_raw)
        _require_keychain_bytes_equal(_read_registration_raw(provider), registration_raw)
        _require_keychain_bytes_equal(_read_identity_receipt_raw(path), receipt_raw)
        _require_anchors_equal(_read_anchor(provider), candidate)
    except Exception:
        _restore_openai_runtime_identity_after_failed_renewal(
            path,
            provider,
            current_registration_raw,
            current_receipt_raw,
            current_anchor_raw,
            registration_raw,
            receipt_raw,
            candidate_anchor_raw,
        )
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _require_expected_current_generation(
    expected_current_generation: int | None,
    current_generation: int,
) -> None:
    if (
        type(expected_current_generation) is not int
        or type(current_generation) is not int
        or expected_current_generation != current_generation
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _require_idempotent_expected_generation(
    expected_current_generation: int | None,
    current_generation: int,
) -> None:
    if expected_current_generation is None:
        return
    if (
        type(expected_current_generation) is not int
        or type(current_generation) is not int
        or expected_current_generation not in {current_generation, current_generation - 1}
    ):
        raise PermissionError("runtime_provider_identity_unavailable")


def _restore_openai_runtime_identity_after_failed_renewal(
    path: Path,
    provider: _IdentityCommissioningSecretProvider,
    current_registration_raw: bytes,
    current_receipt_raw: bytes,
    current_anchor_raw: bytes,
    registration_raw: bytes,
    receipt_raw: bytes,
    candidate_anchor_raw: bytes,
) -> None:
    with suppress(Exception):
        _replace_anchor_if_current(provider, candidate_anchor_raw, current_anchor_raw)
    with suppress(Exception):
        _replace_owner_only_identity_receipt_if_current(path, receipt_raw, current_receipt_raw)
    with suppress(Exception):
        _replace_registration_if_current(provider, registration_raw, current_registration_raw)


def _replace_registration_if_current(
    provider: _IdentityCommissioningSecretProvider,
    expected: bytes,
    raw: bytes,
) -> None:
    _replace_keychain_bytes_if_current(
        provider,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        expected,
        raw,
        _MAX_REGISTRATION_BYTES,
    )


def _replace_anchor_if_current(
    provider: _IdentityCommissioningSecretProvider,
    expected: bytes,
    raw: bytes,
) -> None:
    _replace_keychain_bytes_if_current(
        provider,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        expected,
        raw,
        _MAX_ANCHOR_BYTES,
    )


def _replace_keychain_bytes_if_current(
    provider: _IdentityCommissioningSecretProvider,
    service: str,
    account: str,
    expected: bytes,
    raw: bytes,
    max_bytes: int,
) -> None:
    if (
        type(expected) is not bytes
        or type(raw) is not bytes
        or not 1 <= len(expected) <= max_bytes
        or not 1 <= len(raw) <= max_bytes
    ):
        raise PermissionError("runtime_provider_identity_unavailable")
    if provider.replace_if_current(service, account, expected, raw):
        _require_keychain_bytes_equal(provider.get(service, account), raw)
        return
    _require_keychain_bytes_equal(provider.get(service, account), raw)


def _replace_owner_only_identity_receipt_if_current(
    path: Path,
    expected: bytes,
    raw: bytes,
) -> None:
    if (
        type(expected) is not bytes
        or type(raw) is not bytes
        or not 1 <= len(expected) <= _MAX_RECEIPT_BYTES
        or not 1 <= len(raw) <= _MAX_RECEIPT_BYTES
    ):
        raise PermissionError("runtime_provider_identity_unavailable")
    target = absolute_lexical_path(path)
    try:
        ensure_private_directory(target.parent)
        try:
            existing = read_owner_only_nofollow_bounded(target, _MAX_RECEIPT_BYTES)
        except FileNotFoundError:
            raise PermissionError("runtime_provider_identity_unavailable") from None
        if hmac.compare_digest(existing, raw):
            return
        if not hmac.compare_digest(existing, expected):
            raise PermissionError("runtime_provider_identity_unavailable")
        temp_name = f".{target.name}.{secrets.token_hex(8)}.tmp"
        with open_trusted_directory(target.parent) as parent:
            parent.revalidate()
            current = _read_owner_only_nofollow_bounded_at(
                parent.fd,
                target.name,
                _MAX_RECEIPT_BYTES,
            )
            if hmac.compare_digest(current, raw):
                return
            if not hmac.compare_digest(current, expected):
                raise PermissionError("runtime_provider_identity_unavailable")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(temp_name, flags, 0o600, dir_fd=parent.fd)
            try:
                written = 0
                view = memoryview(raw)
                while written < len(raw):
                    chunk_size = os.write(fd, view[written:])
                    if chunk_size == 0:
                        raise OSError("short identity receipt write")
                    written += chunk_size
                os.fsync(fd)
            except BaseException:
                try:
                    os.close(fd)
                finally:
                    with suppress(OSError):
                        os.unlink(temp_name, dir_fd=parent.fd)
                raise
            else:
                os.close(fd)
            os.replace(temp_name, target.name, src_dir_fd=parent.fd, dst_dir_fd=parent.fd)
            os.fsync(parent.fd)
            parent.revalidate()
            _require_keychain_bytes_equal(
                _read_owner_only_nofollow_bounded_at(
                    parent.fd,
                    target.name,
                    _MAX_RECEIPT_BYTES,
                ),
                raw,
            )
    except PermissionError:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    except OSError:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _read_owner_only_nofollow_bounded_at(parent_fd: int, name: str, max_bytes: int) -> bytes:
    try:
        fd = os.open(
            name,
            os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=parent_fd,
        )
        try:
            before = os.fstat(fd)
            named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
            if (
                not stat.S_ISREG(before.st_mode)
                or not stat.S_ISREG(named.st_mode)
                or (before.st_dev, before.st_ino) != (named.st_dev, named.st_ino)
                or before.st_nlink != 1
                or before.st_uid != os.geteuid()
                or stat.S_IMODE(before.st_mode) != 0o600
                or before.st_size > max_bytes
            ):
                raise PermissionError("runtime_provider_identity_unavailable")
            _require_no_unsafe_acl(fd, "runtime_provider_identity_unavailable")
            raw = _read_fd_exact(fd, before.st_size, max_bytes)
            after = os.fstat(fd)
            named_after = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
            if (
                _stable_file_identity(before) != _stable_file_identity(after)
                or _stable_file_identity(after) != _stable_file_identity(named_after)
            ):
                raise PermissionError("runtime_provider_identity_unavailable")
            return raw
        finally:
            os.close(fd)
    except PermissionError:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    except OSError:
        raise PermissionError("runtime_provider_identity_unavailable") from None


def _read_fd_exact(fd: int, expected_size: int, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while total < expected_size:
        chunk = os.read(fd, min(65_536, expected_size - total))
        if not chunk:
            raise PermissionError("runtime_provider_identity_unavailable")
        chunks.append(chunk)
        total += len(chunk)
        if total > max_bytes:
            raise PermissionError("runtime_provider_identity_unavailable")
    if os.read(fd, 1):
        raise PermissionError("runtime_provider_identity_unavailable")
    return b"".join(chunks)


def _stable_file_identity(row: os.stat_result) -> tuple[int, int, int, int, int]:
    return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)


def _read_identity_receipt_raw(path: Path) -> bytes:
    try:
        raw = read_owner_only_nofollow_bounded(
            absolute_lexical_path(path),
            _MAX_RECEIPT_BYTES,
        )
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_RECEIPT_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    return raw


def _read_receipt(path: Path, now: datetime) -> _OpenAIRuntimeProviderIdentityReceiptV1:
    return _parse_receipt_raw(_read_identity_receipt_raw(path), now)


def _parse_receipt_raw(
    raw: bytes,
    now: datetime,
) -> _OpenAIRuntimeProviderIdentityReceiptV1:
    receipt = _parse_receipt_structural_raw(raw)
    if now < receipt.issued_at.astimezone(UTC) or now >= receipt.expires_at.astimezone(UTC):
        raise PermissionError("runtime_provider_identity_unavailable")
    return receipt


def _parse_recoverable_receipt_raw(
    raw: bytes,
    now: datetime,
) -> _OpenAIRuntimeProviderIdentityReceiptV1:
    receipt = _parse_receipt_structural_raw(raw)
    if now < receipt.issued_at.astimezone(UTC):
        raise PermissionError("runtime_provider_identity_unavailable")
    return receipt


def _parse_receipt_structural_raw(raw: bytes) -> _OpenAIRuntimeProviderIdentityReceiptV1:
    try:
        receipt = parse_contract_json(
            _OpenAIRuntimeProviderIdentityReceiptV1,
            raw,
            max_bytes=_MAX_RECEIPT_BYTES,
            require_canonical=True,
        )
        if (
            receipt.schema_version != _SCHEMA_RECEIPT
            or receipt.provider != _OPENAI_PROVIDER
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


def _read_anchor_raw(provider: _KeychainReadSecretProvider) -> bytes:
    try:
        raw = provider.get(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_ANCHOR_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    return raw


def _read_anchor(provider: _KeychainReadSecretProvider) -> _OpenAIMonotonicAnchorV1:
    return _parse_anchor_raw(_read_anchor_raw(provider))


def _parse_anchor_raw(raw: bytes) -> _OpenAIMonotonicAnchorV1:
    try:
        anchor = parse_contract_json(
            _OpenAIMonotonicAnchorV1,
            raw,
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


def _read_registration_raw(provider: _KeychainReadSecretProvider) -> bytes:
    try:
        raw = provider.get(
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    except Exception:
        raise PermissionError("runtime_provider_identity_unavailable") from None
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_REGISTRATION_BYTES:
        raise PermissionError("runtime_provider_identity_unavailable")
    return raw


def _read_registration(
    provider: _KeychainReadSecretProvider,
) -> _OpenAIKeychainRegistrationV1:
    return _parse_registration_raw(_read_registration_raw(provider))


def _parse_registration_raw(raw: bytes) -> _OpenAIKeychainRegistrationV1:
    try:
        registration = parse_contract_json(
            _OpenAIKeychainRegistrationV1,
            raw,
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


def _require_registration_matches_anchor(
    registration: _OpenAIKeychainRegistrationV1,
    anchor: _OpenAIMonotonicAnchorV1,
) -> None:
    if (
        registration.generation != anchor.highest_accepted_generation
        or registration.credential_keychain_service != anchor.credential_keychain_service
        or registration.credential_keychain_account != anchor.credential_keychain_account
        or not hmac.compare_digest(
            registration.project_id_commitment_sha256,
            anchor.project_id_commitment_sha256,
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
    "commission_openai_runtime_provider_identity_for_owner_attended_ceremony",
    "initialize_openai_runtime_provider_identity_anchor_for_commissioning",
    "promote_openai_runtime_provider_identity_anchor_for_commissioning",
    "production_openai_runtime_provider_identities",
)
