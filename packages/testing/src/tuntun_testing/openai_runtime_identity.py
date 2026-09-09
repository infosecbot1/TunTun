from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar, cast
from uuid import UUID

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.keychain.provider import (
    SECRET_IDS,
    InMemorySecretProvider,
    SecretId,
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)
from tuntun_core.adapters.openai.runtime_identity import (
    OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
    OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
    OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
    _FixedPathKeychainRuntimeProviderIdentityReader,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.services.storage_time import utc_storage

TEST_OPENAI_PROJECT_COMMITMENT = "a" * 64
TEST_OPENAI_API_SECRET = b"sk-proj-test-runtime-identity"
TEST_QWEN_API_SECRET = b"sk-qwen-test-runtime-identity"
TEST_RUNTIME_IDENTITY_NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


class TestProductionMacOSKeychainSecretProvider:
    _values: ClassVar[dict[SecretId, bytes]] = {}

    def get(self, service: str, account: str) -> bytes:
        key = validate_secret_identifier(service, account)
        try:
            return self._values[key]
        except KeyError:
            raise RuntimeError("missing secret") from None

    def set(self, service: str, account: str, value: bytes) -> None:
        key = validate_secret_identifier(service, account)
        self._values[key] = validate_secret_value(value)

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        key = validate_secret_identifier(service, account)
        if key in self._values:
            return False
        self._values[key] = validate_secret_value(value)
        return True

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        key = validate_secret_identifier(service, account)
        if self._values.get(key) != validate_secret_value(expected):
            return False
        self._values[key] = validate_secret_value(value)
        return True

    def delete(self, service: str, account: str) -> None:
        key = validate_secret_identifier(service, account)
        self._values.pop(key, None)

    def exists(self, service: str, account: str) -> bool:
        key = validate_secret_identifier(service, account)
        return key in self._values

    def __repr__(self) -> str:
        return f"TestProductionMacOSKeychainSecretProvider(entries={len(self._values)})"


@dataclass(frozen=True, slots=True)
class TestOpenAIRuntimeIdentity:
    reader: _FixedPathKeychainRuntimeProviderIdentityReader
    keychain: SecretProvider
    receipt_path: Path


def install_test_openai_runtime_identity(
    application_paths: ApplicationPaths,
    *,
    secret_provider: SecretProvider | None = None,
    now: datetime = TEST_RUNTIME_IDENTITY_NOW,
    generation: int = 7,
    project_id_commitment_sha256: str = TEST_OPENAI_PROJECT_COMMITMENT,
) -> TestOpenAIRuntimeIdentity:
    if type(application_paths) is not ApplicationPaths:
        raise TypeError("test application paths required")
    application_paths.revalidate()
    keychain: SecretProvider = (
        InMemorySecretProvider() if secret_provider is None else secret_provider
    )
    service, account = SECRET_IDS["openai"]
    registration: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-keychain-registration.v1",
        "provider": "openai",
        "receipt_id": str(UUID(int=generation)),
        "generation": generation,
        "project_id_commitment_sha256": project_id_commitment_sha256,
        "credential_kind": "project_service_account",
        "admin_key_present": False,
        "credential_keychain_service": service,
        "credential_keychain_account": account,
    }
    receipt: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-provider-identity.v1",
        "provider": "openai",
        "receipt_id": registration["receipt_id"],
        "generation": generation,
        "issued_at": utc_storage(now - timedelta(minutes=1)),
        "expires_at": utc_storage(now + timedelta(days=30)),
        "project_id_commitment_sha256": project_id_commitment_sha256,
        "credential_kind": "project_service_account",
        "admin_key_present": False,
        "credential_keychain_service": service,
        "credential_keychain_account": account,
        "keychain_registration_sha256": hashlib.sha256(
            canonical_mapping_bytes(registration)
        ).hexdigest(),
    }
    anchor: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-provider-identity-anchor.v1",
        "provider": "openai",
        "highest_accepted_generation": generation,
        "project_id_commitment_sha256": project_id_commitment_sha256,
        "credential_keychain_service": service,
        "credential_keychain_account": account,
    }
    receipt_path = application_paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    receipt_path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    receipt_path.parent.chmod(0o700)
    receipt_path.write_bytes(canonical_mapping_bytes(receipt))
    receipt_path.chmod(0o600)
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        canonical_mapping_bytes(anchor),
    )
    keychain.set(*SECRET_IDS["openai"], TEST_OPENAI_API_SECRET)
    keychain.set(*SECRET_IDS["qwen"], TEST_QWEN_API_SECRET)
    return TestOpenAIRuntimeIdentity(
        reader=_FixedPathKeychainRuntimeProviderIdentityReader(
            receipt_path,
            keychain,
            now=lambda: now,
        ),
        keychain=keychain,
        receipt_path=receipt_path,
    )


def _seed_required_keychain_secrets(provider: TestProductionMacOSKeychainSecretProvider) -> None:
    for index, name in enumerate(("database", "audit", "backup", "records"), start=1):
        provider.set(*SECRET_IDS[name], bytes([index]) * 32)


@contextmanager
def installed_test_production_openai_runtime_identity(
    container_module: Any,
    application_paths: ApplicationPaths,
    *,
    now: datetime = TEST_RUNTIME_IDENTITY_NOW,
    generation: int = 7,
    project_id_commitment_sha256: str = TEST_OPENAI_PROJECT_COMMITMENT,
) -> Iterator[TestOpenAIRuntimeIdentity]:
    from tuntun_core.adapters.openai import runtime_identity as runtime_identity_module

    if type(application_paths) is not ApplicationPaths:
        raise TypeError("test application paths required")
    application_paths.revalidate()
    TestProductionMacOSKeychainSecretProvider._values = {}
    keychain = TestProductionMacOSKeychainSecretProvider()
    _seed_required_keychain_secrets(keychain)
    identity = install_test_openai_runtime_identity(
        application_paths,
        secret_provider=keychain,
        now=now,
        generation=generation,
        project_id_commitment_sha256=project_id_commitment_sha256,
    )
    runtime_identity_module_any = cast(Any, runtime_identity_module)
    application_paths_class = container_module.ApplicationPaths
    original_create_descriptor = application_paths_class.__dict__["create"]
    original_create = application_paths_class.create
    original_container_keychain = container_module.MacOSKeychainSecretProvider
    original_runtime_keychain = runtime_identity_module_any.MacOSKeychainSecretProvider

    def create(cls: type[ApplicationPaths], base: Path | None = None) -> ApplicationPaths:
        del cls
        if base is None:
            return application_paths
        return cast(ApplicationPaths, original_create(base))

    application_paths_class.create = classmethod(create)
    container_module.MacOSKeychainSecretProvider = TestProductionMacOSKeychainSecretProvider
    runtime_identity_module_any.MacOSKeychainSecretProvider = (
        TestProductionMacOSKeychainSecretProvider
    )
    try:
        yield identity
    finally:
        application_paths_class.create = original_create_descriptor
        container_module.MacOSKeychainSecretProvider = original_container_keychain
        runtime_identity_module_any.MacOSKeychainSecretProvider = original_runtime_keychain
