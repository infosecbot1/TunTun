from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext, RiskTier
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupRecoveryRecipientCommand,
    BackupService,
    OneTimePrivateRecoveryKeyView,
    SecretProviderBackupKeyProvider,
    SecretProviderProfileExportKeyProvider,
    age_public_key_to_recipient,
    backup_create_parameters,
    backup_recovery_key_create_parameters,
    recipient_to_age_public_key,
    recovery_private_key_to_identity,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    RecoveryKeyBundle,
)
from tuntun_core.services.identity.runtime import (
    Task1IdentityKeyBundle,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.policy.action_registry import ActionRegistry

NOW = datetime(2026, 9, 5, 11, 0, tzinfo=UTC)
PARAMETER_ROOT = b"B" * 32
PARAMETER_KEY_ID = "backup-params-v1"
SQLCIPHER_DB_KEY = bytes(range(1, 33))
AUDIT_HMAC_KEY = bytes(range(34, 66))
RECORD_ROOT_KEY = bytes(range(67, 99))
ARCHIVE_DATA_KEY = bytes(range(100, 132))
LOCAL_SLOT_KEY = bytes(range(133, 165))


class _PresenceVerifier:
    def __init__(self) -> None:
        self.calls: list[tuple[object, str, str, bool, int]] = []

    async def verify_and_consume(
        self,
        presence_receipt: object,
        *,
        binding: ActionBinding,
        purpose: str,
        physical_non_ssh: bool,
        max_age_seconds: int,
    ) -> None:
        if presence_receipt != "signed-local-presence":
            raise PermissionError("local_presence_required")
        self.calls.append(
            (presence_receipt, binding.action_name, purpose, physical_non_ssh, max_age_seconds)
        )


class _RecipientRepository:
    def __init__(self) -> None:
        self.public_records: dict[str, bytes] = {}

    async def store_public_recovery_recipient(
        self,
        *,
        recipient_key_id: str,
        public_key: bytes,
    ) -> str:
        self.public_records[recipient_key_id] = public_key
        return recipient_key_id

    async def active_recipients(self):
        raise AssertionError("create_recovery_recipient must not enumerate recipients")


class _Database:
    def __init__(self, snapshot: Path) -> None:
        self.snapshot = snapshot
        self.reads = 0

    async def verified_online_backup_after_checkpoint(self) -> Path:
        self.reads += 1
        return self.snapshot


class _KeyProvider:
    def __init__(self) -> None:
        self.reads = 0
        self._stored = b"local-slot:" + b"L" * 32

    async def required_recovery_bundle_without_provider_tls_passkey_private(
        self,
    ) -> BackupKeyBundle:
        self.reads += 1
        bundle = RecoveryKeyBundle.single(
            sqlcipher_db_key=SQLCIPHER_DB_KEY,
            audit_hmac_key=AUDIT_HMAC_KEY,
            record_encryption_root=RECORD_ROOT_KEY,
            archive_data_key=ARCHIVE_DATA_KEY,
        )
        return BackupKeyBundle(
            local_slot_key=LOCAL_SLOT_KEY,
            archive_key=ARCHIVE_DATA_KEY,
            recovery_bundle=bundle,
        )

    def debug_secret_storage(self) -> bytes:
        return self._stored


class _Catalog:
    async def begin_create(self, command: BackupCreateCommand) -> None:
        del command
        raise AssertionError("substitution must fail before catalog journaling")


class _NoopSwitcher:
    async def atomic_restore(self, backup_id: object, verified: object) -> object:
        del backup_id, verified
        raise AssertionError("this test must not activate a backup restore")


def _commit(parameters: dict[str, object]):
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


def _binding(
    *,
    action_name: str,
    resource_id: UUID | None,
    actor_id: UUID,
    parameters: dict[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=uuid4(),
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type="backup",
        resource_id=resource_id,
        parameter_commitment=_commit(parameters),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _auth(binding: ActionBinding) -> AuthContext:
    assert binding.subject_id is not None
    return AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _recovery_command(recipient_key_id: str) -> BackupRecoveryRecipientCommand:
    actor_id = uuid4()
    binding = _binding(
        action_name="backup.recovery_key.create",
        resource_id=None,
        actor_id=actor_id,
        parameters=backup_recovery_key_create_parameters(recipient_key_id=recipient_key_id),
    )
    return BackupRecoveryRecipientCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        recipient_key_id=recipient_key_id,
        binding=binding,
    )


def _create_command(tmp_path: Path, *, recipient_key_id: str) -> BackupCreateCommand:
    actor_id = uuid4()
    backup_id = uuid4()
    binding = _binding(
        action_name="backup.create",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=backup_create_parameters(
            backup_id=backup_id,
            recipient_key_id=recipient_key_id,
        ),
    )
    return BackupCreateCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        recipient_key_id=recipient_key_id,
        destination=tmp_path / "backup.ttbk",
        binding=binding,
    )


def _service(tmp_path: Path) -> tuple[BackupService, _Database, _KeyProvider]:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)
    keys = _KeyProvider()
    return (
        BackupService(
            database=_Database(snapshot),
            keys=keys,
            recipients=_RecipientRepository(),
            catalog=_Catalog(),
            presence=_PresenceVerifier(),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=ActionParameterBindingVerifier(
                PARAMETER_ROOT,
                key_id=PARAMETER_KEY_ID,
            ),
            switcher=_NoopSwitcher(),
        ),
        _Database(snapshot),
        keys,
    )


@pytest.mark.asyncio
async def test_private_recovery_key_is_returned_once_and_never_stored(tmp_path: Path) -> None:
    recipients = _RecipientRepository()
    presence = _PresenceVerifier()
    keys = _KeyProvider()
    service = BackupService(
        database=_Database(tmp_path / "unused.sqlcipher"),
        keys=keys,
        recipients=recipients,
        catalog=_Catalog(),
        presence=presence,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        switcher=_NoopSwitcher(),
    )
    command = _recovery_command("owner-recovery-v1")

    view = await service.create_recovery_recipient(
        command,
        _auth(command.binding),
        "signed-local-presence",
    )

    assert type(view) is OneTimePrivateRecoveryKeyView
    assert view.private_key.startswith("AGE-SECRET-KEY-")
    assert view.private_key == view.private_key.upper()
    assert view.recipient_id == "owner-recovery-v1"
    assert recipients.public_records == {"owner-recovery-v1": view.public_key}
    assert await service.read_private_key_again(view.recipient_id) is None
    assert view.private_key.encode("ascii") not in service.keychain_dump()
    assert keys.reads == 0
    assert presence.calls == [
        (
            "signed-local-presence",
            "backup.recovery_key.create",
            "backup_recovery_key_create",
            True,
            60,
        )
    ]


@pytest.mark.asyncio
async def test_recovery_keys_use_age_x25519_bech32_and_round_trip_identity(
    tmp_path: Path,
) -> None:
    recipients = _RecipientRepository()
    private_key = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    service = BackupService(
        database=_Database(tmp_path / "unused.sqlcipher"),
        keys=_KeyProvider(),
        recipients=recipients,
        catalog=_Catalog(),
        presence=_PresenceVerifier(),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        recovery_private_key_source=lambda: private_key,
        switcher=_NoopSwitcher(),
    )
    command = _recovery_command("owner-recovery-v1")

    view = await service.create_recovery_recipient(
        command,
        _auth(command.binding),
        "signed-local-presence",
    )

    assert view.private_key.startswith("AGE-SECRET-KEY-1")
    recipient = recipient_to_age_public_key(view.public_key)
    assert recipient.startswith("age1")
    assert age_public_key_to_recipient(recipient) == view.public_key
    identity = recovery_private_key_to_identity(
        recipient_id=view.recipient_id,
        key_id=view.recipient_id,
        private_key=view.private_key,
    )
    assert identity.x25519_private_key is not None
    assert identity.x25519_private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    ) == bytes(range(32))
    with pytest.raises(PermissionError, match="recovery_private_key_invalid"):
        recovery_private_key_to_identity(
            recipient_id=view.recipient_id,
            key_id=view.recipient_id,
            private_key=view.private_key[:-1] + "Q",
        )


class _SpySecretProvider(InMemorySecretProvider):
    def __init__(self) -> None:
        super().__init__()
        self.reads: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.reads.append((service, account))
        return super().get(service, account)


def _task1_material(seed: int, key_id: str) -> Task1IdentityKeyMaterial:
    return Task1IdentityKeyMaterial(
        root_key=bytes((seed + index) % 256 for index in range(32)),
        key_id=key_id,
    )


@pytest.mark.asyncio
async def test_secret_provider_backup_keys_include_recovery_bundle_and_exclude_prohibited_ids() -> (
    None
):
    provider = _SpySecretProvider()
    provider.set(*SECRET_IDS["database"], SQLCIPHER_DB_KEY)
    provider.set(*SECRET_IDS["audit"], AUDIT_HMAC_KEY)
    provider.set(*SECRET_IDS["backup"], LOCAL_SLOT_KEY)
    provider.set(*SECRET_IDS["records"], RECORD_ROOT_KEY)
    prohibited = {
        SECRET_IDS["openai"]: b"provider-api-secret",
        SECRET_IDS["qwen"]: b"provider-qwen-secret",
        SECRET_IDS["edge_ca"]: b"tls-private-key",
        ("tuntun.credentials.passkey", "private-v1"): b"passkey-private-key",
        ("tuntun.credentials.recovery-code", "private-v1"): b"recovery-code-private-key",
    }
    for secret_id, value in prohibited.items():
        provider.set(*secret_id, value)
    identity_keys = Task1IdentityKeyBundle(
        profile=_task1_material(10, "profile-key-v1"),
        receipt=_task1_material(50, "receipt-key-v1"),
        action_parameters=_task1_material(90, "action-parameters-key-v1"),
        audit_chain=_task1_material(130, "audit-chain-key-v1"),
        audit_payload=_task1_material(170, "audit-payload-key-v1"),
    )
    key_provider = SecretProviderBackupKeyProvider(
        provider,
        identity_keys,
        archive_key_source=lambda: ARCHIVE_DATA_KEY,
    )

    bundle = await key_provider.required_recovery_bundle_without_provider_tls_passkey_private()

    recovery = bundle.recovery_bundle
    assert recovery is not None
    assert bundle.local_slot_key == LOCAL_SLOT_KEY
    assert bundle.archive_key == ARCHIVE_DATA_KEY
    assert recovery.sqlcipher_db_key.root_key == SQLCIPHER_DB_KEY
    assert {item.key_id for item in recovery.audit_hmac_keys} == {
        "hmac-v1",
        "receipt-key-v1",
        "action-parameters-key-v1",
        "audit-chain-key-v1",
        "audit-payload-key-v1",
    }
    assert {item.key_id for item in recovery.record_encryption_roots} == {
        "root-v1",
        "profile-key-v1",
    }
    assert recovery.archive_data_key.root_key == ARCHIVE_DATA_KEY
    assert not any(secret_id in provider.reads for secret_id in prohibited)


@pytest.mark.asyncio
async def test_profile_export_key_provider_uses_data_only_archive_key_without_system_roots() -> (
    None
):
    provider = _SpySecretProvider()
    provider.set(*SECRET_IDS["database"], SQLCIPHER_DB_KEY)
    provider.set(*SECRET_IDS["audit"], AUDIT_HMAC_KEY)
    provider.set(*SECRET_IDS["backup"], LOCAL_SLOT_KEY)
    provider.set(*SECRET_IDS["records"], RECORD_ROOT_KEY)
    prohibited = {
        SECRET_IDS["openai"]: b"provider-api-secret",
        SECRET_IDS["qwen"]: b"provider-qwen-secret",
        SECRET_IDS["edge_ca"]: b"tls-private-key",
        ("tuntun.credentials.passkey", "private-v1"): b"passkey-private-key",
        ("tuntun.credentials.recovery-code", "private-v1"): b"recovery-code-private-key",
    }
    for secret_id, value in prohibited.items():
        provider.set(*secret_id, value)
    key_provider = SecretProviderProfileExportKeyProvider(
        provider,
        archive_key_source=lambda: ARCHIVE_DATA_KEY,
    )

    bundle = await key_provider.required_profile_export_data_key_bundle()

    assert bundle.local_slot_key == LOCAL_SLOT_KEY
    assert bundle.archive_key == ARCHIVE_DATA_KEY
    assert bundle.recovery_bundle is None
    assert provider.reads == [SECRET_IDS["backup"]]


def test_recovery_key_creation_is_a_registered_high_risk_action() -> None:
    rule = ActionRegistry.default().get("backup.recovery_key.create")

    assert rule is not None
    assert rule.risk is RiskTier.HIGH
    assert rule.assurance is AssuranceLevel.PASSKEY_VERIFIED


@pytest.mark.asyncio
async def test_backup_operation_substitution_fails_before_snapshot_or_key_read(
    tmp_path: Path,
) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)
    database = _Database(snapshot)
    keys = _KeyProvider()
    service = BackupService(
        database=database,
        keys=keys,
        recipients=_RecipientRepository(),
        catalog=_Catalog(),
        presence=_PresenceVerifier(),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        switcher=_NoopSwitcher(),
    )
    valid = _create_command(tmp_path, recipient_key_id="owner-recovery-v1")
    substituted = replace(valid, backup_id=uuid4())

    with pytest.raises(PermissionError, match="action_binding_mismatch"):
        await service.create(substituted, _auth(valid.binding))

    assert database.reads == 0
    assert keys.reads == 0
