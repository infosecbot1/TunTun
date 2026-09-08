from __future__ import annotations

import inspect
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.keychain.provider import SECRET_IDS
from tuntun_core.adapters.openai.client import build_openai_client_from_runtime_identity
from tuntun_core.adapters.openai.runtime_identity import (
    OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
    FixedPathKeychainRuntimeProviderIdentityReader,
    production_openai_runtime_provider_identities,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
PROJECT_COMMITMENT = "a" * 64
OTHER_PROJECT_COMMITMENT = "b" * 64
API_SECRET = b"sk-proj-task6-synthetic-key"
RAW_PROJECT_SENTINEL = "proj_sensitive_runtime_project"


class CountingSecretProvider:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], bytes] = {}
        self.gets: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.gets.append((service, account))
        try:
            return self.values[(service, account)]
        except KeyError:
            raise RuntimeError("missing secret") from None

    def set(self, service: str, account: str, value: bytes) -> None:
        self.values[(service, account)] = value

    def delete(self, service: str, account: str) -> None:
        self.values.pop((service, account), None)

    def exists(self, service: str, account: str) -> bool:
        return (service, account) in self.values


def _registration(**overrides: object) -> dict[str, object]:
    service, account = SECRET_IDS["openai"]
    value: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-keychain-registration.v1",
        "provider": "openai",
        "receipt_id": str(UUID(int=1)),
        "generation": 7,
        "project_id_commitment_sha256": PROJECT_COMMITMENT,
        "credential_kind": "project_service_account",
        "admin_key_present": False,
        "credential_keychain_service": service,
        "credential_keychain_account": account,
    }
    value.update(overrides)
    return value


def _receipt(
    registration: dict[str, object] | None = None, **overrides: object
) -> dict[str, object]:
    registration = _registration() if registration is None else registration
    service, account = SECRET_IDS["openai"]
    value: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-provider-identity.v1",
        "provider": "openai",
        "receipt_id": str(registration["receipt_id"]),
        "generation": registration["generation"],
        "issued_at": utc_storage(NOW - timedelta(minutes=1)),
        "expires_at": utc_storage(NOW + timedelta(days=30)),
        "project_id_commitment_sha256": registration["project_id_commitment_sha256"],
        "credential_kind": registration["credential_kind"],
        "admin_key_present": registration["admin_key_present"],
        "credential_keychain_service": service,
        "credential_keychain_account": account,
        "keychain_registration_sha256": _sha256_json(registration),
    }
    value.update(overrides)
    return value


def _sha256_json(value: dict[str, object]) -> str:
    from hashlib import sha256

    return sha256(canonical_mapping_bytes(value)).hexdigest()


def _private_receipt_path(tmp_path: Path, receipt: dict[str, object] | bytes) -> Path:
    root = tmp_path / "private-state"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    path = root / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    path.parent.mkdir(parents=True, mode=0o700)
    path.parent.chmod(0o700)
    raw = canonical_mapping_bytes(receipt) if isinstance(receipt, dict) else receipt
    path.write_bytes(raw)
    path.chmod(0o600)
    return path


def _keychain(registration: dict[str, object] | None = None) -> CountingSecretProvider:
    keychain = CountingSecretProvider()
    registration = _registration() if registration is None else registration
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    return keychain


def _reader(
    path: Path,
    keychain: CountingSecretProvider,
    *,
    now: datetime = NOW,
) -> FixedPathKeychainRuntimeProviderIdentityReader:
    return FixedPathKeychainRuntimeProviderIdentityReader(
        path,
        keychain,
        now=lambda: now,
    )


def test_fixed_path_keychain_reader_returns_sanitized_openai_identity(tmp_path: Path) -> None:
    registration = _registration()
    path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration)

    identity = _reader(path, keychain).require_current("openai")

    assert identity == RuntimeProviderIdentity(
        project_id_commitment_sha256=PROJECT_COMMITMENT,
        credential_kind="project_service_account",
        admin_key_present=False,
        credential_keychain_service="tuntun.provider.openai",
        credential_keychain_account="api-v1",
    )
    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    public_surface = repr(identity) + str(identity)
    assert RAW_PROJECT_SENTINEL not in public_surface
    assert API_SECRET.decode("ascii") not in public_surface


def test_runtime_identity_reader_has_no_raw_or_ambient_construction_inputs() -> None:
    signature = inspect.signature(FixedPathKeychainRuntimeProviderIdentityReader)
    assert not {
        "api_key",
        "project_id",
        "environ",
        "headers",
        "request",
        "http",
    } & set(signature.parameters)


@pytest.mark.parametrize(
    "mutation",
    (
        {"provider": "qwen"},
        {"credential_kind": "project_admin"},
        {"credential_kind": "organization_admin"},
        {"admin_key_present": True},
        {"credential_keychain_service": "tuntun.provider.openai.admin"},
        {"credential_keychain_account": "admin-v1"},
        {"raw_project_id": RAW_PROJECT_SENTINEL},
    ),
)
def test_tampered_foreign_or_admin_receipt_fails_before_keychain_read(
    tmp_path: Path,
    mutation: dict[str, object],
) -> None:
    path = _private_receipt_path(tmp_path, _receipt(**mutation))
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable") as captured:
        _reader(path, keychain).require_current("openai")

    assert captured.value.__cause__ is None
    assert keychain.gets == []
    assert RAW_PROJECT_SENTINEL not in str(captured.value)


@pytest.mark.parametrize(
    "mutation",
    (
        {"project_id_commitment_sha256": OTHER_PROJECT_COMMITMENT},
        {"keychain_registration_sha256": "c" * 64},
    ),
)
def test_receipt_registration_mismatch_reads_registration_but_not_api_secret(
    tmp_path: Path,
    mutation: dict[str, object],
) -> None:
    path = _private_receipt_path(tmp_path, _receipt(**mutation))
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]


@pytest.mark.parametrize(
    "mutation",
    (
        {"receipt_id": str(UUID(int=2))},
        {"generation": 8},
        {"project_id_commitment_sha256": OTHER_PROJECT_COMMITMENT},
        {"credential_kind": "project_admin"},
        {"admin_key_present": True},
        {"credential_keychain_account": "api-v2"},
        {"unexpected": True},
    ),
)
def test_stale_replayed_or_mismatched_keychain_registration_fails_closed(
    tmp_path: Path,
    mutation: dict[str, object],
) -> None:
    receipt_registration = _registration()
    path = _private_receipt_path(tmp_path, _receipt(receipt_registration))
    keychain_registration = deepcopy(receipt_registration)
    keychain_registration.update(mutation)
    keychain = _keychain(keychain_registration)

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]


@pytest.mark.parametrize(
    ("issued_at", "expires_at"),
    (
        (NOW - timedelta(minutes=1), NOW),
        (NOW + timedelta(microseconds=1), NOW + timedelta(days=1)),
        (NOW - timedelta(minutes=1), NOW + timedelta(days=90, microseconds=1)),
    ),
)
def test_expired_future_or_overlong_receipts_fail_without_keychain_read(
    tmp_path: Path,
    issued_at: datetime,
    expires_at: datetime,
) -> None:
    path = _private_receipt_path(
        tmp_path,
        _receipt(
            issued_at=utc_storage(issued_at),
            expires_at=utc_storage(expires_at),
        ),
    )
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")

    assert keychain.gets == []


@pytest.mark.parametrize(
    "raw",
    (
        b'{"schema_version":"tuntun.openai-runtime-provider-identity.v1"}',
        b'{"provider":"openai","provider":"qwen"}',
        b'["openai"]',
        b"{not-json",
    ),
)
def test_malformed_or_noncanonical_receipt_fails_without_keychain_read(
    tmp_path: Path,
    raw: bytes,
) -> None:
    path = _private_receipt_path(tmp_path, raw)
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")

    assert keychain.gets == []


def test_unsafe_receipt_file_mode_or_symlink_fails_before_keychain_read(tmp_path: Path) -> None:
    path = _private_receipt_path(tmp_path, _receipt())
    path.chmod(0o644)
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")
    assert keychain.gets == []

    unsafe_link = path.parent / "runtime-provider-identity-link.json"
    unsafe_link.symlink_to(path)
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(unsafe_link, keychain).require_current("openai")
    assert keychain.gets == []


@pytest.mark.asyncio
async def test_openai_client_runtime_identity_reads_api_secret_only_after_receipt(
    tmp_path: Path,
) -> None:
    registration = _registration()
    path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration)

    client = build_openai_client_from_runtime_identity(keychain, _reader(path, keychain))
    try:
        assert client.api_key == API_SECRET.decode("ascii")
        assert keychain.gets == [
            (
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
            ),
            ("tuntun.provider.openai", "api-v1"),
        ]
    finally:
        await client.close()


def test_openai_client_runtime_identity_rejects_ambient_env_before_any_secret_read(
    tmp_path: Path,
) -> None:
    path = _private_receipt_path(tmp_path, _receipt())
    keychain = _keychain()

    with pytest.raises(PermissionError, match="openai_runtime_environment_unsafe"):
        build_openai_client_from_runtime_identity(
            keychain,
            _reader(path, keychain),
            environ={"OPENAI_API_KEY": "sk-proj-ambient"},
        )

    assert keychain.gets == []


def test_openai_client_runtime_identity_failure_is_content_free(tmp_path: Path) -> None:
    registration = _registration(project_id_commitment_sha256=OTHER_PROJECT_COMMITMENT)
    path = _private_receipt_path(tmp_path, _receipt())
    keychain = _keychain(registration)

    with pytest.raises(PermissionError) as captured:
        build_openai_client_from_runtime_identity(keychain, _reader(path, keychain))

    assert "runtime_provider_identity_unavailable" in str(captured.value)
    assert RAW_PROJECT_SENTINEL not in str(captured.value)
    assert API_SECRET.decode("ascii") not in str(captured.value)


def test_production_helper_uses_application_paths_fixed_receipt_and_keychain(
    tmp_path: Path,
) -> None:
    app_paths = ApplicationPaths.create(tmp_path / "Tuntun")
    keychain = _keychain()
    reader = production_openai_runtime_provider_identities(
        app_paths,
        provider=keychain,
        now=lambda: NOW,
    )

    assert type(reader) is FixedPathKeychainRuntimeProviderIdentityReader
    assert reader.receipt_path == app_paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
