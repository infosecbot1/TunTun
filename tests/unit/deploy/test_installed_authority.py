from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
    SignedTrustedHostAuthorityRecord,
    TrustedHostAuthorityRecord,
)
from tuntun_core.deploy.host_approval import (
    AUTHORITY_RELATIVE_PATH,
    MacOSTargetKeySampler,
    production_installed_approval,
)


class MemoryKeychain:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], bytes] = {}

    def exists(self, service: str, account: str) -> bool:
        return (service, account) in self.values

    def get(self, service: str, account: str) -> bytes:
        try:
            return self.values[(service, account)]
        except KeyError as error:
            raise RuntimeError("missing secret") from error

    def set(self, service: str, account: str, value: bytes) -> None:
        self.values[(service, account)] = value


def test_keychain_local_presence_signer_creates_reopens_and_signs_p256_key() -> None:
    from tuntun_core.deploy.installed_authority import (
        TARGET_KEY_ID,
        TARGET_KEY_PRIVATE_SERVICE,
        TARGET_KEY_PUBLIC_SERVICE,
        MacOSLocalPresenceSigner,
        ensure_local_presence_target_key,
    )

    keychain = MemoryKeychain()

    public_der = ensure_local_presence_target_key(keychain)
    assert keychain.exists(TARGET_KEY_PRIVATE_SERVICE, TARGET_KEY_ID)
    assert keychain.exists(TARGET_KEY_PUBLIC_SERVICE, TARGET_KEY_ID)
    assert ensure_local_presence_target_key(keychain) == public_der

    sample = MacOSTargetKeySampler(MacOSLocalPresenceSigner(keychain)).sample(b"c" * 32)

    assert sample.public_key_der == public_der
    assert sample.proof_verified is True


def test_local_presence_signer_fails_without_creating_unenrolled_target_key() -> None:
    from tuntun_core.deploy.installed_authority import TARGET_KEY_ID, MacOSLocalPresenceSigner

    keychain = MemoryKeychain()

    with pytest.raises(RuntimeError, match="trusted target key unavailable"):
        MacOSLocalPresenceSigner(keychain).public_key_der(TARGET_KEY_ID)

    assert keychain.values == {}


def test_production_installed_authority_container_round_trips_signed_authority(
    tmp_path: Path,
) -> None:
    from tuntun_core.deploy.installed_authority import (
        OWNER_PIN_ACCOUNT,
        OWNER_PIN_SERVICE,
        ensure_local_presence_target_key,
        production_installed_authority_container,
        publish_commissioning_trust_pin,
    )

    keychain = MemoryKeychain()
    target_public_der = ensure_local_presence_target_key(keychain)
    owner_private = Ed25519PrivateKey.generate()
    owner_public_raw = owner_private.public_key().public_bytes_raw()
    publish_commissioning_trust_pin(
        keychain,
        owner_public_key_raw=owner_public_raw,
        owner_key_id="owner:authority:v7",
        authority_generation=7,
        opaque_target_id="target:approved01",
    )
    assert keychain.exists(OWNER_PIN_SERVICE, OWNER_PIN_ACCOUNT)
    _write_signed_authority(tmp_path, owner_private, target_public_der)

    approval = production_installed_approval(
        mode="verify-installed",
        home=tmp_path,
        container=production_installed_authority_container(tmp_path, provider=keychain),
    )

    assert approval.target_id == "target:approved01"
    assert approval.approval_commitment_sha256 == "a" * 64
    assert approval.source_policy_sha256 == "b" * 64


def test_publish_installed_authority_material_writes_distinct_record_and_owner_pin(
    tmp_path: Path,
) -> None:
    from tuntun_core.deploy.installed_authority import (
        OWNER_PIN_ACCOUNT,
        OWNER_PIN_SERVICE,
        ensure_local_presence_target_key,
        production_installed_authority_container,
        publish_installed_authority_material,
    )

    keychain = MemoryKeychain()
    target_public_der = ensure_local_presence_target_key(keychain)
    owner_private = Ed25519PrivateKey.generate()
    owner_public_raw = owner_private.public_key().public_bytes_raw()
    authority_raw = _signed_authority_bytes(owner_private, target_public_der)

    publish_installed_authority_material(
        tmp_path,
        authority_raw,
        provider=keychain,
        owner_public_key_raw=owner_public_raw,
        owner_key_id="owner:authority:v7",
        authority_generation=7,
        opaque_target_id="target:approved01",
        expected_approval_commitment_sha256="a" * 64,
        expected_source_policy_sha256="b" * 64,
        expected_execution_closure=_execution_closure(),
    )

    assert (tmp_path / AUTHORITY_RELATIVE_PATH).read_bytes() == authority_raw
    assert keychain.exists(OWNER_PIN_SERVICE, OWNER_PIN_ACCOUNT)
    approval = production_installed_approval(
        mode="verify-installed",
        home=tmp_path,
        container=production_installed_authority_container(tmp_path, provider=keychain),
    )
    assert approval.target_id == "target:approved01"


def _write_signed_authority(
    home: Path,
    owner_private: Ed25519PrivateKey,
    target_public_der: bytes,
) -> None:
    authority_raw = _signed_authority_bytes(owner_private, target_public_der)
    path = home / AUTHORITY_RELATIVE_PATH
    path.parent.mkdir(parents=True, mode=0o700)
    path.write_bytes(authority_raw)
    path.chmod(0o600)


def _signed_authority_bytes(
    owner_private: Ed25519PrivateKey,
    target_public_der: bytes,
) -> bytes:
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    record = TrustedHostAuthorityRecord(
        schema_version="1.0",
        purpose="phase1.household-core.preflight.v1",
        authority_generation=7,
        target_id="target:approved01",
        approval_commitment_sha256="a" * 64,
        target_public_key_sha256=sha256(target_public_der).hexdigest(),
        valid_from=now - timedelta(minutes=1),
        valid_until=now + timedelta(days=30),
        source_policy_sha256="b" * 64,
        execution_closure=_execution_closure(),
    )
    envelope = SignedTrustedHostAuthorityRecord(
        record=record,
        owner_key_id="owner:authority:v7",
        signature_b64=base64.b64encode(
            owner_private.sign(b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(record))
        ).decode("ascii"),
    )
    return canonical_bytes(envelope)


def _execution_closure() -> DarwinTrustedExecutionClosure:
    return DarwinTrustedExecutionClosure(
        platform_id="darwin-arm64",
        system_executable_sha256=DarwinTrustedSystemExecutableDigests(
            uname="c" * 64,
            id="c" * 64,
            fdesetup="c" * 64,
            security="c" * 64,
            route="c" * 64,
            ipconfig="c" * 64,
            stat="c" * 64,
            plutil="c" * 64,
            lsof="c" * 64,
        ),
        python_sha256="c" * 64,
        runtime_manifest_sha256="d" * 64,
        preflight_runtime_tar_sha256="e" * 64,
        native_spawn_bridge_sha256="f" * 64,
    )
