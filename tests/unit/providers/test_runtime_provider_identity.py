from __future__ import annotations

import hashlib
import inspect
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.keychain.provider import SECRET_IDS
from tuntun_core.adapters.openai import runtime_identity as runtime_identity_module
from tuntun_core.adapters.openai.client import build_openai_client_from_runtime_identity
from tuntun_core.adapters.openai.runtime_identity import (
    OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
    OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
    OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
    _FixedPathKeychainRuntimeProviderIdentityReader,
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony,
    initialize_openai_runtime_provider_identity_anchor_for_commissioning,
    production_openai_runtime_provider_identities,
    promote_openai_runtime_provider_identity_anchor_for_commissioning,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
PROJECT_COMMITMENT = "a" * 64
OTHER_PROJECT_COMMITMENT = "b" * 64
API_SECRET = b"sk-proj-task6-synthetic-key"
RAW_PROJECT_SENTINEL = "proj_sensitive_runtime_project"
LEGACY_FILESYSTEM_ANCHOR_RELATIVE_PATH = Path(
    "providers/openai/runtime-provider-identity-anchor.json"
)


class CountingSecretProvider:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], bytes] = {}
        self.gets: list[tuple[str, str]] = []
        self.sets: list[tuple[str, str]] = []
        self.creates: list[tuple[str, str]] = []
        self.replacements: list[tuple[str, str]] = []
        self.deletes: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.gets.append((service, account))
        try:
            return self.values[(service, account)]
        except KeyError:
            raise RuntimeError("missing secret") from None

    def set(self, service: str, account: str, value: bytes) -> None:
        self.sets.append((service, account))
        self.values[(service, account)] = value

    def delete(self, service: str, account: str) -> None:
        self.deletes.append((service, account))
        self.values.pop((service, account), None)

    def exists(self, service: str, account: str) -> bool:
        return (service, account) in self.values

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        self.creates.append((service, account))
        if (service, account) in self.values:
            return False
        self.values[(service, account)] = value
        return True

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        self.replacements.append((service, account))
        if self.values.get((service, account)) != expected:
            return False
        self.values[(service, account)] = value
        return True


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
    registration: dict[str, object] | None = None, /, **overrides: object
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


def _anchor(**overrides: object) -> dict[str, object]:
    service, account = SECRET_IDS["openai"]
    value: dict[str, object] = {
        "schema_version": "tuntun.openai-runtime-provider-identity-anchor.v1",
        "provider": "openai",
        "highest_accepted_generation": 7,
        "project_id_commitment_sha256": PROJECT_COMMITMENT,
        "credential_keychain_service": service,
        "credential_keychain_account": account,
    }
    value.update(overrides)
    return value


def _sha256_json(value: dict[str, object]) -> str:
    from hashlib import sha256

    return sha256(canonical_mapping_bytes(value)).hexdigest()


def _private_identity_path(
    tmp_path: Path,
    relative_path: Path,
    value: dict[str, object] | bytes,
) -> Path:
    root = tmp_path / "private-state"
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    path = root / relative_path
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    path.parent.chmod(0o700)
    raw = canonical_mapping_bytes(value) if isinstance(value, dict) else value
    path.write_bytes(raw)
    path.chmod(0o600)
    return path


def _private_receipt_path(
    tmp_path: Path,
    receipt: dict[str, object] | bytes,
    *,
    write_legacy_filesystem_anchor: bool = False,
) -> Path:
    path = _private_identity_path(
        tmp_path,
        OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
        receipt,
    )
    if isinstance(receipt, dict) and write_legacy_filesystem_anchor:
        _private_anchor_path(
            tmp_path,
            _anchor(
                highest_accepted_generation=receipt["generation"],
                project_id_commitment_sha256=receipt["project_id_commitment_sha256"],
                credential_keychain_service=receipt["credential_keychain_service"],
                credential_keychain_account=receipt["credential_keychain_account"],
            ),
        )
    return path


def _private_anchor_path(tmp_path: Path, anchor: dict[str, object] | bytes) -> Path:
    return _private_identity_path(tmp_path, LEGACY_FILESYSTEM_ANCHOR_RELATIVE_PATH, anchor)


def _keychain(
    registration: dict[str, object] | None = None,
    *,
    anchor: dict[str, object] | bytes | None = None,
    include_anchor: bool = True,
) -> CountingSecretProvider:
    keychain = CountingSecretProvider()
    registration = _registration() if registration is None else registration
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    if include_anchor:
        anchor = _anchor() if anchor is None else anchor
        keychain.set(
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            canonical_mapping_bytes(anchor) if isinstance(anchor, dict) else anchor,
        )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    return keychain


class FailingAnchorWriteSecretProvider(CountingSecretProvider):
    def __init__(self) -> None:
        super().__init__()
        self.fail_anchor_write = False

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        self.replacements.append((service, account))
        if (
            self.fail_anchor_write
            and service == OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE
            and account == OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT
        ):
            raise RuntimeError("secret write failed")
        if self.values.get((service, account)) != expected:
            return False
        self.values[(service, account)] = value
        return True


class RacingAnchorCreateSecretProvider(CountingSecretProvider):
    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        self.creates.append((service, account))
        if (
            service == OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE
            and account == OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT
        ):
            self.values[(service, account)] = canonical_mapping_bytes(
                _anchor(highest_accepted_generation=9)
            )
            return False
        self.values[(service, account)] = value
        return True


class RacingAnchorPromoteSecretProvider(CountingSecretProvider):
    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        self.replacements.append((service, account))
        if (
            service == OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE
            and account == OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT
        ):
            self.values[(service, account)] = canonical_mapping_bytes(
                _anchor(highest_accepted_generation=9)
            )
            return False
        if self.values.get((service, account)) != expected:
            return False
        self.values[(service, account)] = value
        return True


class MismatchedAnchorReadbackSecretProvider(CountingSecretProvider):
    def __init__(self) -> None:
        super().__init__()
        self.mismatch_anchor_readback = False

    def get(self, service: str, account: str) -> bytes:
        if (
            self.mismatch_anchor_readback
            and service == OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE
            and account == OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT
        ):
            self.gets.append((service, account))
            return canonical_mapping_bytes(_anchor(highest_accepted_generation=1))
        return super().get(service, account)


class FailingRegistrationReplaceSecretProvider(CountingSecretProvider):
    def __init__(self) -> None:
        super().__init__()
        self.fail_next_registration_replace = False

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        replaced = super().replace_if_current(service, account, expected, value)
        if (
            replaced
            and self.fail_next_registration_replace
            and service == OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE
            and account == OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT
        ):
            self.fail_next_registration_replace = False
            raise RuntimeError("secret write verification failed")
        return replaced


class CrashAfterDurableIdentityStep(BaseException):
    pass


class CrashAfterKeychainReplaceSecretProvider(CountingSecretProvider):
    def __init__(self, service: str, account: str) -> None:
        super().__init__()
        self.crash_service = service
        self.crash_account = account
        self.crashed = False

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        replaced = super().replace_if_current(service, account, expected, value)
        if (
            replaced
            and not self.crashed
            and service == self.crash_service
            and account == self.crash_account
        ):
            self.crashed = True
            raise CrashAfterDurableIdentityStep
        return replaced


def _reader(
    path: Path,
    keychain: CountingSecretProvider,
    *,
    now: datetime = NOW,
) -> _FixedPathKeychainRuntimeProviderIdentityReader:
    return _FixedPathKeychainRuntimeProviderIdentityReader(
        path,
        keychain,
        now=lambda: now,
    )


def _project_commitment(project_id: str) -> str:
    return hashlib.sha256(project_id.encode("ascii")).hexdigest()


def _renewed_runtime_identity_artifacts(
    receipt_id: UUID,
    generation: int,
    *,
    project_id: str = RAW_PROJECT_SENTINEL,
) -> tuple[bytes, bytes, bytes]:
    project_commitment = _project_commitment(project_id)
    registration = _registration(
        receipt_id=str(receipt_id),
        generation=generation,
        project_id_commitment_sha256=project_commitment,
    )
    receipt = _receipt(
        registration,
        issued_at=utc_storage(NOW + timedelta(days=29)),
        expires_at=utc_storage(NOW + timedelta(days=60)),
    )
    anchor = _anchor(
        highest_accepted_generation=generation,
        project_id_commitment_sha256=project_commitment,
    )
    return (
        canonical_mapping_bytes(registration),
        canonical_mapping_bytes(receipt),
        canonical_mapping_bytes(anchor),
    )


def test_owner_attended_commissioning_publishes_canonical_identity_material_without_raw_ids(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.creates.clear()
    project_commitment = hashlib.sha256(RAW_PROJECT_SENTINEL.encode("ascii")).hexdigest()

    identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )

    assert identity == RuntimeProviderIdentity(
        project_id_commitment_sha256=project_commitment,
        credential_kind="project_service_account",
        admin_key_present=False,
        credential_keychain_service=service,
        credential_keychain_account=account,
    )
    registration = _registration(
        receipt_id=str(UUID(int=31)),
        generation=1,
        project_id_commitment_sha256=project_commitment,
    )
    receipt = _receipt(
        registration,
        issued_at=utc_storage(NOW - timedelta(minutes=1)),
        expires_at=utc_storage(NOW + timedelta(days=30)),
    )
    registration_raw = canonical_mapping_bytes(registration)
    receipt_raw = canonical_mapping_bytes(receipt)
    anchor_raw = canonical_mapping_bytes(
        _anchor(
            highest_accepted_generation=1,
            project_id_commitment_sha256=project_commitment,
        )
    )
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == registration_raw
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == anchor_raw
    assert receipt_path.read_bytes() == receipt_raw
    assert _reader(receipt_path, keychain).require_current("openai") == identity
    for raw in (RAW_PROJECT_SENTINEL.encode("ascii"), API_SECRET):
        assert raw not in registration_raw
        assert raw not in receipt_raw
        assert raw not in anchor_raw
    assert keychain.gets.count((service, account)) == 1


def test_owner_attended_commissioning_renews_same_project_by_one_generation(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    project_commitment = _project_commitment(RAW_PROJECT_SENTINEL)

    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    renewed_now = NOW + timedelta(days=29, minutes=1)
    renewed_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: renewed_now,
    )

    renewed_registration = _registration(
        receipt_id=str(UUID(int=32)),
        generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    renewed_receipt = _receipt(
        renewed_registration,
        issued_at=utc_storage(NOW + timedelta(days=29)),
        expires_at=utc_storage(NOW + timedelta(days=60)),
    )
    renewed_anchor = _anchor(
        highest_accepted_generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    assert renewed_identity == _reader(receipt_path, keychain, now=renewed_now).require_current(
        "openai"
    )
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == canonical_mapping_bytes(renewed_registration)
    assert receipt_path.read_bytes() == canonical_mapping_bytes(renewed_receipt)
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == canonical_mapping_bytes(renewed_anchor)


def test_runtime_identity_renewal_failure_restores_previous_current_identity(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = FailingRegistrationReplaceSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    original_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_registration = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    original_receipt = receipt_path.read_bytes()
    keychain.fail_next_registration_replace = True

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == original_registration
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    assert receipt_path.read_bytes() == original_receipt
    assert _reader(receipt_path, keychain).require_current("openai") == original_identity


def test_runtime_identity_renewal_rejects_stale_rollback_generation(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    current_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(days=29, minutes=1),
    )
    original_registration = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    original_receipt = receipt_path.read_bytes()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=33),
            generation=1,
            issued_at=NOW + timedelta(days=30),
            expires_at=NOW + timedelta(days=61),
            expected_current_generation=2,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=30, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == original_registration
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    assert receipt_path.read_bytes() == original_receipt
    assert _reader(
        receipt_path,
        keychain,
        now=NOW + timedelta(days=30, minutes=1),
    ).require_current("openai") == current_identity


def test_runtime_identity_renewal_rejects_project_rebind_preserving_current_identity(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    current_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_registration = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    original_receipt = receipt_path.read_bytes()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id="proj_other_runtime_project",
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == original_registration
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    assert receipt_path.read_bytes() == original_receipt
    assert _reader(receipt_path, keychain).require_current("openai") == current_identity


def test_runtime_identity_renewal_retry_resumes_after_registration_crash(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CrashAfterKeychainReplaceSecretProvider(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    renewed_registration, renewed_receipt, renewed_anchor = _renewed_runtime_identity_artifacts(
        UUID(int=32),
        2,
    )

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration
    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(receipt_path, keychain).require_current("openai")

    renewed_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(days=29, minutes=1),
    )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration
    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor
    assert _reader(
        receipt_path,
        keychain,
        now=NOW + timedelta(days=29, minutes=1),
    ).require_current("openai") == renewed_identity


def test_runtime_identity_renewal_retry_resumes_registration_crash_after_old_receipt_expires(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CrashAfterKeychainReplaceSecretProvider(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    project_commitment = _project_commitment(RAW_PROJECT_SENTINEL)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(minutes=2),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    renewed_registration = _registration(
        receipt_id=str(UUID(int=32)),
        generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    renewed_receipt = _receipt(
        renewed_registration,
        issued_at=utc_storage(NOW),
        expires_at=utc_storage(NOW + timedelta(days=60)),
    )
    renewed_anchor = _anchor(
        highest_accepted_generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    renewed_registration_raw = canonical_mapping_bytes(renewed_registration)
    renewed_receipt_raw = canonical_mapping_bytes(renewed_receipt)
    renewed_anchor_raw = canonical_mapping_bytes(renewed_anchor)

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW,
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration_raw
    assert receipt_path.read_bytes() == renewed_receipt_raw
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(
            receipt_path,
            keychain,
            now=NOW + timedelta(minutes=3),
        ).require_current("openai")
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=33),
            generation=2,
            issued_at=NOW,
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(minutes=3),
        )

    renewed_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW,
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(minutes=3),
    )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration_raw
    assert receipt_path.read_bytes() == renewed_receipt_raw
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor_raw
    assert _reader(
        receipt_path,
        keychain,
        now=NOW + timedelta(minutes=3),
    ).require_current("openai") == renewed_identity


def test_runtime_identity_renewal_retry_rejects_changed_receipt_window_after_candidate_crash(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CrashAfterKeychainReplaceSecretProvider(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    project_commitment = _project_commitment(RAW_PROJECT_SENTINEL)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(minutes=2),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    renewed_registration = _registration(
        receipt_id=str(UUID(int=32)),
        generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    renewed_receipt = _receipt(
        renewed_registration,
        issued_at=utc_storage(NOW),
        expires_at=utc_storage(NOW + timedelta(days=60)),
    )
    renewed_anchor = _anchor(
        highest_accepted_generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    renewed_registration_raw = canonical_mapping_bytes(renewed_registration)
    renewed_receipt_raw = canonical_mapping_bytes(renewed_receipt)
    renewed_anchor_raw = canonical_mapping_bytes(renewed_anchor)

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW,
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(minutes=1),
        )

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(seconds=1),
            expires_at=NOW + timedelta(days=60, seconds=1),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(minutes=3),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration_raw
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor

    renewed_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW,
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(minutes=3),
    )

    assert receipt_path.read_bytes() == renewed_receipt_raw
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor_raw
    assert _reader(
        receipt_path,
        keychain,
        now=NOW + timedelta(minutes=3),
    ).require_current("openai") == renewed_identity


def test_runtime_identity_renewal_rejects_unbound_registration_only_candidate(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    project_commitment = _project_commitment(RAW_PROJECT_SENTINEL)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(minutes=2),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_receipt = receipt_path.read_bytes()
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    unbound_registration = _registration(
        receipt_id=str(UUID(int=32)),
        generation=2,
        project_id_commitment_sha256=project_commitment,
    )
    unbound_registration_raw = canonical_mapping_bytes(unbound_registration)
    keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] = unbound_registration_raw

    for issued_at, expires_at in (
        (NOW + timedelta(seconds=1), NOW + timedelta(days=60, seconds=1)),
        (NOW, NOW + timedelta(days=60)),
    ):
        with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
            commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
                receipt_path,
                keychain,
                observed_project_id=RAW_PROJECT_SENTINEL,
                receipt_id=UUID(int=32),
                generation=2,
                issued_at=issued_at,
                expires_at=expires_at,
                expected_current_generation=1,
                allow_attended_commissioning=True,
                now=lambda: NOW + timedelta(minutes=3),
            )
        assert keychain.values[
            (
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
            )
        ] == unbound_registration_raw
        assert receipt_path.read_bytes() == original_receipt
        assert keychain.values[
            (
                OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            )
        ] == original_anchor

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(
            receipt_path,
            keychain,
            now=NOW + timedelta(minutes=3),
        ).require_current("openai")


def test_runtime_identity_renewal_retry_resumes_after_receipt_crash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_registration = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    renewed_registration, renewed_receipt, renewed_anchor = _renewed_runtime_identity_artifacts(
        UUID(int=32),
        2,
    )
    runtime_os = cast(Any, runtime_identity_module).os
    real_replace = runtime_os.replace
    crashed = False

    def crash_after_receipt_replace(src: str, dst: str, *args: Any, **kwargs: Any) -> None:
        nonlocal crashed
        real_replace(src, dst, *args, **kwargs)
        if not crashed and dst == receipt_path.name:
            crashed = True
            raise CrashAfterDurableIdentityStep

    monkeypatch.setattr(runtime_os, "replace", crash_after_receipt_replace)

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == original_registration
    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(receipt_path, keychain).require_current("openai")

    monkeypatch.setattr(runtime_os, "replace", real_replace)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(days=29, minutes=1),
    )

    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor


def test_runtime_identity_renewal_retry_replays_after_anchor_crash(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CrashAfterKeychainReplaceSecretProvider(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    renewed_registration, renewed_receipt, renewed_anchor = _renewed_runtime_identity_artifacts(
        UUID(int=32),
        2,
    )

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == renewed_registration
    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor

    renewed_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(days=29, minutes=1),
    )

    assert _reader(
        receipt_path,
        keychain,
        now=NOW + timedelta(days=29, minutes=1),
    ).require_current("openai") == renewed_identity


def test_runtime_identity_renewal_rejects_conflicting_same_generation_candidate(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CrashAfterKeychainReplaceSecretProvider(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    expected_registration, renewed_receipt, renewed_anchor = (
        _renewed_runtime_identity_artifacts(UUID(int=32), 2)
    )

    with pytest.raises(CrashAfterDurableIdentityStep):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=33),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == expected_registration
    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor

    commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=32),
        generation=2,
        issued_at=NOW + timedelta(days=29),
        expires_at=NOW + timedelta(days=60),
        expected_current_generation=1,
        allow_attended_commissioning=True,
        now=lambda: NOW + timedelta(days=29, minutes=1),
    )

    assert receipt_path.read_bytes() == renewed_receipt
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == renewed_anchor


def test_runtime_identity_renewal_rejects_zero_byte_receipt_write_and_restores(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    current_identity = commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
        receipt_path,
        keychain,
        observed_project_id=RAW_PROJECT_SENTINEL,
        receipt_id=UUID(int=31),
        generation=1,
        issued_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(days=30),
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )
    original_registration = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    original_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    original_receipt = receipt_path.read_bytes()
    runtime_os = cast(Any, runtime_identity_module).os
    real_write = runtime_os.write
    returned_zero = False

    def zero_once(fd: int, data: Any) -> int:
        nonlocal returned_zero
        if not returned_zero:
            returned_zero = True
            return 0
        return int(real_write(fd, data))

    monkeypatch.setattr(runtime_os, "write", zero_once)

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=32),
            generation=2,
            issued_at=NOW + timedelta(days=29),
            expires_at=NOW + timedelta(days=60),
            expected_current_generation=1,
            allow_attended_commissioning=True,
            now=lambda: NOW + timedelta(days=29, minutes=1),
        )

    assert returned_zero
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ] == original_registration
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == original_anchor
    assert receipt_path.read_bytes() == original_receipt
    assert _reader(receipt_path, keychain).require_current("openai") == current_identity


def test_runtime_identity_commissioning_requires_attended_flag_before_secret_or_write(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    keychain.gets.clear()
    keychain.sets.clear()

    with pytest.raises(
        TypeError,
        match="openai_runtime_identity_commissioning_attestation_required",
    ):
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=31),
            generation=1,
            issued_at=NOW - timedelta(minutes=1),
            expires_at=NOW + timedelta(days=30),
            allow_attended_commissioning=cast(Any, False),
            now=lambda: NOW,
        )

    assert keychain.gets == []
    assert keychain.sets == []
    assert not receipt_path.exists()


def test_runtime_identity_commissioning_rejects_non_project_key_content_free(
    tmp_path: Path,
) -> None:
    receipt_path = tmp_path / "private-state" / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    keychain = CountingSecretProvider()
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, b"sk-admin-sensitive-secret")
    keychain.gets.clear()
    keychain.sets.clear()

    with pytest.raises(
        PermissionError,
        match="runtime_provider_identity_unavailable",
    ) as captured:
        commission_openai_runtime_provider_identity_for_owner_attended_ceremony(
            receipt_path,
            keychain,
            observed_project_id=RAW_PROJECT_SENTINEL,
            receipt_id=UUID(int=31),
            generation=1,
            issued_at=NOW - timedelta(minutes=1),
            expires_at=NOW + timedelta(days=30),
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert captured.value.__cause__ is None
    assert "sensitive-secret" not in str(captured.value)
    assert keychain.gets == [(service, account)]
    assert keychain.sets == []
    assert not receipt_path.exists()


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
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        )
    ]
    public_surface = repr(identity) + str(identity)
    assert RAW_PROJECT_SENTINEL not in public_surface
    assert API_SECRET.decode("ascii") not in public_surface


def test_runtime_identity_reader_has_no_raw_or_ambient_construction_inputs() -> None:
    signature = inspect.signature(_FixedPathKeychainRuntimeProviderIdentityReader)
    assert not {
        "api_key",
        "project_id",
        "environ",
        "headers",
        "request",
        "http",
    } & set(signature.parameters)


def test_production_runtime_identity_helper_exposes_no_arbitrary_reader_inputs() -> None:
    signature = inspect.signature(production_openai_runtime_provider_identities)

    assert tuple(signature.parameters) == ()
    assert "FixedPathKeychainRuntimeProviderIdentityReader" not in vars(
        runtime_identity_module
    )
    assert "FixedPathKeychainRuntimeProviderIdentityReader" not in runtime_identity_module.__all__


@pytest.mark.asyncio
async def test_matched_old_receipt_and_registration_rejected_by_newer_anchor_before_api_secret(
    tmp_path: Path,
) -> None:
    old_registration = _registration(receipt_id=str(UUID(int=7)), generation=7)
    receipt_path = _private_receipt_path(
        tmp_path,
        _receipt(old_registration),
        write_legacy_filesystem_anchor=True,
    )
    keychain = _keychain(
        old_registration,
        anchor=_anchor(highest_accepted_generation=8),
    )
    client = None

    try:
        with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
            client = build_openai_client_from_runtime_identity(
                keychain,
                _reader(receipt_path, keychain),
            )
    finally:
        if client is not None:
            await client.close()

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]


def test_newer_valid_identity_requires_commissioned_keychain_anchor_without_promotion(
    tmp_path: Path,
) -> None:
    registration = _registration(receipt_id=str(UUID(int=8)), generation=8)
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration, anchor=_anchor(highest_accepted_generation=7))
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()
    old_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(receipt_path, keychain).require_current("openai")
    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.sets == []
    assert keychain.replacements == []
    assert (
        keychain.values[
            (
                OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            )
        ]
        == old_anchor
    )
    assert not hasattr(runtime_identity_module, "OPENAI_RUNTIME_IDENTITY_ANCHOR_RELATIVE_PATH")


def test_attended_commissioning_promotes_keychain_anchor_after_registration_validation(
    tmp_path: Path,
) -> None:
    registration = _registration(receipt_id=str(UUID(int=8)), generation=8)
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration, anchor=_anchor(highest_accepted_generation=7))
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()

    promote_openai_runtime_provider_identity_anchor_for_commissioning(
        receipt_path,
        keychain,
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
    ]
    assert keychain.sets == []
    assert keychain.replacements == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == canonical_mapping_bytes(_anchor(highest_accepted_generation=8))


def test_attended_initial_commissioning_creates_absent_keychain_anchor_with_readback(
    tmp_path: Path,
) -> None:
    registration = _registration()
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration, include_anchor=False)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.creates.clear()

    initialize_openai_runtime_provider_identity_anchor_for_commissioning(
        receipt_path,
        keychain,
        allow_attended_commissioning=True,
        now=lambda: NOW,
    )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
    ]
    assert keychain.sets == []
    assert keychain.creates == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == canonical_mapping_bytes(_anchor())


def test_attended_initial_commissioning_rejects_duplicate_anchor_before_registration_or_write(
    tmp_path: Path,
) -> None:
    registration = _registration()
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(registration)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.creates.clear()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        initialize_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == []
    assert keychain.sets == []
    assert keychain.creates == []
    assert keychain.deletes == []


def test_attended_initial_commissioning_preserves_racing_anchor_without_api_secret_read(
    tmp_path: Path,
) -> None:
    registration = _registration()
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = RacingAnchorCreateSecretProvider()
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.creates.clear()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        initialize_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.sets == []
    assert keychain.creates == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == canonical_mapping_bytes(_anchor(highest_accepted_generation=9))


def test_attended_initial_commissioning_rejects_keychain_readback_mismatch(
    tmp_path: Path,
) -> None:
    registration = _registration()
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = MismatchedAnchorReadbackSecretProvider()
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.creates.clear()
    keychain.mismatch_anchor_readback = True

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        initialize_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
    ]
    assert keychain.sets == []
    assert keychain.creates == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []


def test_attended_commissioning_rejects_stale_receipt_before_registration_or_write(
    tmp_path: Path,
) -> None:
    old_registration = _registration(receipt_id=str(UUID(int=7)), generation=7)
    receipt_path = _private_receipt_path(
        tmp_path,
        _receipt(old_registration),
        write_legacy_filesystem_anchor=True,
    )
    keychain = _keychain(old_registration, anchor=_anchor(highest_accepted_generation=8))
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        promote_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.sets == []
    assert keychain.replacements == []
    assert keychain.deletes == []


def test_attended_commissioning_rejects_project_rebind_without_rebind_ceremony(
    tmp_path: Path,
) -> None:
    registration = _registration(
        receipt_id=str(UUID(int=8)),
        generation=8,
        project_id_commitment_sha256=OTHER_PROJECT_COMMITMENT,
    )
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = _keychain(
        registration,
        anchor=_anchor(highest_accepted_generation=7),
    )
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        promote_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.sets == []
    assert keychain.replacements == []
    assert keychain.deletes == []


def test_attended_commissioning_preserves_racing_newer_anchor_without_api_secret_read(
    tmp_path: Path,
) -> None:
    registration = _registration(receipt_id=str(UUID(int=8)), generation=8)
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = RacingAnchorPromoteSecretProvider()
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        canonical_mapping_bytes(_anchor(highest_accepted_generation=7)),
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        promote_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
    ]
    assert keychain.sets == []
    assert keychain.replacements == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == canonical_mapping_bytes(_anchor(highest_accepted_generation=9))


def test_attended_commissioning_write_failure_preserves_old_anchor_without_api_secret_read(
    tmp_path: Path,
) -> None:
    registration = _registration(receipt_id=str(UUID(int=8)), generation=8)
    receipt_path = _private_receipt_path(tmp_path, _receipt(registration))
    keychain = FailingAnchorWriteSecretProvider()
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
        OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        canonical_mapping_bytes(registration),
    )
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        canonical_mapping_bytes(_anchor(highest_accepted_generation=7)),
    )
    service, account = SECRET_IDS["openai"]
    keychain.set(service, account, API_SECRET)
    old_anchor = keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    keychain.gets.clear()
    keychain.sets.clear()
    keychain.replacements.clear()
    keychain.fail_anchor_write = True

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        promote_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=True,
            now=lambda: NOW,
        )

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
        (
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
            OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
        ),
    ]
    assert keychain.sets == []
    assert keychain.replacements == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]
    assert keychain.deletes == []
    assert keychain.values[
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ] == old_anchor


def test_attended_commissioning_requires_explicit_attestation(tmp_path: Path) -> None:
    receipt_path = _private_receipt_path(tmp_path, _receipt())
    keychain = _keychain()

    with pytest.raises(TypeError, match="commissioning_attestation_required"):
        promote_openai_runtime_provider_identity_anchor_for_commissioning(
            receipt_path,
            keychain,
            allow_attended_commissioning=cast(Any, False),
            now=lambda: NOW,
        )

    assert keychain.gets == []


def test_missing_or_malformed_keychain_anchor_fails_before_registration_or_api_secret(
    tmp_path: Path,
) -> None:
    receipt_path = _private_receipt_path(tmp_path, _receipt())
    keychain = _keychain(include_anchor=False)

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(receipt_path, keychain).require_current("openai")

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]

    keychain.gets.clear()
    keychain.set(
        OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
        OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        b'{"provider":"openai"}',
    )
    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(receipt_path, keychain).require_current("openai")

    assert keychain.gets == [
        (
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        )
    ]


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
    ("mutation", "expected_gets"),
    (
        (
            {"project_id_commitment_sha256": OTHER_PROJECT_COMMITMENT},
            [
                (
                    OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                    OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
                )
            ],
        ),
        (
            {"keychain_registration_sha256": "c" * 64},
            [
                (
                    OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                    OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
                ),
                (
                    OPENAI_RUNTIME_IDENTITY_REGISTRATION_SERVICE,
                    OPENAI_RUNTIME_IDENTITY_REGISTRATION_ACCOUNT,
                ),
            ],
        ),
    ),
)
def test_receipt_anchor_or_registration_mismatch_never_reads_api_secret(
    tmp_path: Path,
    mutation: dict[str, object],
    expected_gets: list[tuple[str, str]],
) -> None:
    path = _private_receipt_path(tmp_path, _receipt(**mutation))
    keychain = _keychain()

    with pytest.raises(PermissionError, match="runtime_provider_identity_unavailable"):
        _reader(path, keychain).require_current("openai")

    assert keychain.gets == expected_gets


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
            OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
            OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
        ),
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
                OPENAI_RUNTIME_IDENTITY_ANCHOR_SERVICE,
                OPENAI_RUNTIME_IDENTITY_ANCHOR_ACCOUNT,
            ),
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
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    app_paths = ApplicationPaths.create(tmp_path / "Tuntun")
    monkeypatch.setattr(
        cast(Any, runtime_identity_module).ApplicationPaths,
        "create",
        classmethod(lambda cls: app_paths),
    )
    monkeypatch.setattr(
        runtime_identity_module,
        "MacOSKeychainSecretProvider",
        CountingSecretProvider,
    )

    reader = production_openai_runtime_provider_identities()

    assert type(reader) is _FixedPathKeychainRuntimeProviderIdentityReader
    assert reader.receipt_path == app_paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH
    assert type(reader._provider) is CountingSecretProvider


def test_production_helper_rejects_injected_application_paths(tmp_path: Path) -> None:
    app_paths = ApplicationPaths.create(tmp_path / "Tuntun")

    with pytest.raises(TypeError):
        production_openai_runtime_provider_identities(  # type: ignore[call-arg]
            app_paths,
        )


def test_production_helper_rejects_injected_secret_provider() -> None:
    with pytest.raises(TypeError):
        production_openai_runtime_provider_identities(  # type: ignore[call-arg]
            provider=_keychain(),
        )


def test_production_helper_rejects_injected_clock() -> None:
    with pytest.raises(TypeError):
        production_openai_runtime_provider_identities(  # type: ignore[call-arg]
            now=lambda: NOW,
        )
