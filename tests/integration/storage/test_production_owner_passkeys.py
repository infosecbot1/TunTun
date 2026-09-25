from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import cbor2
import pytest
import pytest_asyncio
import rfc8785
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AdminSessionPrincipal, AssuranceLevel
from tuntun_core.adapters.sqlcipher.approval_action_history import (
    SqlActionApprovalClosureWriter,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    task1_revocation_accounting_repository_facades,
)
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    ownership_row_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    _insert_webauthn_credential,
    owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.auth_dtos import (
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    CredentialStatusView,
    LoopbackOrLanSessionView,
    OneTimeRecoveryCodesView,
    OwnerCredentialCapability,
    PasskeyAssertionApi,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
    PasskeyRegistrationApi,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
    PinChallengeRequest,
    PinSetRequest,
    PreparedMutationConfirmationRequest,
)
from tuntun_core.api.dtos import BoundMutationRequest, StepUpGrantView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.deploy.ownership_store import OwnershipStore, fence_installation
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.auth.local import (
    ActionAuthoritySubjectRevocationHandler,
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
)
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import (
    close_owner_custody,
    new_owner_custody,
    observe_owner_engine,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
)
from tests.identity_support import (
    build_test_budget_guard,
    task1_test_identity_keys,
)
from tests.integration.storage.test_installation_ownership import fixture_intent

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.owner_lockout_support",)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_RP_ID = "localhost"
_ORIGIN = "http://localhost:8787"
_CHANGED_RP_ID = "tuntun.home.arpa"
_CHANGED_ORIGIN = "https://tuntun.home.arpa:8443"
_CREDENTIAL_ID = bytes(range(1, 33))
_BINDING_ROOT = bytes(range(32))
_BINDING_KEY_ID = "test-passkey-binding"
_AUTH_CHALLENGE_ID = UUID("00000000-0000-4000-8000-000000009413")
_REGISTRATION_CREDENTIAL_ID = UUID("00000000-0000-4000-8000-000000009480")
_REGISTRATION_CEREMONY_ID = UUID("00000000-0000-4000-8000-000000009481")


class _Clock:
    def now(self) -> datetime:
        return _NOW

    def monotonic(self) -> float:
        return _NOW.timestamp()


class _MutableClock:
    def __init__(self, now: datetime = _NOW) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def monotonic(self) -> float:
        return self.current.timestamp()

    def advance(self, delta: timedelta) -> None:
        self.current += delta


def _action_closure_writer() -> SqlActionApprovalClosureWriter:
    commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    return SqlActionApprovalClosureWriter(
        evidence=ApprovalEvidenceRepository(commitments=commitments),
        commitments=commitments,
    )


def _revocation_state(tx: Any) -> dict[str, tuple[tuple[object, ...], ...]]:
    orders = {
        "webauthn_credentials": "id",
        "webauthn_challenges": "id",
        "webauthn_session_authorities": "admin_session_id,credential_id",
        "loopback_session_proofs": "token_sha256",
        "auth_credentials": "id",
        "authentication_challenges": "id",
        "authentication_grants": "id",
        "admin_sessions": "id",
        "action_proposals": "id",
        "action_approval_request_evidence": "request_id",
        "action_approval_event_evidence": "request_id,record_kind",
    }
    return {
        table: tuple(
            tuple(row)
            for row in tx.exec_driver_sql(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
        )
        for table, order in orders.items()
    }


async def _accepted_revocation_state(factory):
    async with owner_original(factory) as uow:
        try:
            state = await uow.run_sync(_revocation_state)
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return state


def _local_auth(
    factory: AsyncUnitOfWorkFactory, clock: _Clock | _MutableClock | None = None
) -> LocalAuthenticationService:
    return LocalAuthenticationService(
        cast(Any, factory),
        clock or _Clock(),
        ActionBindingVerifier(),
        ActionParameterBindingVerifier(b"a" * 32, key_id="test-action-commitment"),
        secret_root=b"s" * 32,
        secret_key_id="test-local-auth-secret",
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )


def _owner_service(
    factory: AsyncUnitOfWorkFactory,
    local_authentication: LocalAuthenticationService | None,
    clock: _Clock | _MutableClock | None = None,
) -> ProductionOwnerPasskeyAuthService:
    return ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=clock or _Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=local_authentication,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )


def _uuid(value: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-{value:012d}")


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64url(value: str) -> bytes:
    padding = "=" * ((4 - (len(value) % 4)) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _json_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _user_handle(household_id: UUID, subject_id: UUID) -> bytes:
    payload = f"{household_id}:{subject_id}:1:1".encode("ascii")
    return hashlib.sha256(payload).digest()[:32]


def _cose_p256_public_key(private_key: ec.EllipticCurvePrivateKey) -> bytes:
    numbers = private_key.public_key().public_numbers()
    return cbor2.dumps(
        {
            1: 2,
            3: -7,
            -1: 1,
            -2: numbers.x.to_bytes(32, "big"),
            -3: numbers.y.to_bytes(32, "big"),
        }
    )


def _proof_public_key_b64(private_key: ec.EllipticCurvePrivateKey) -> str:
    numbers = private_key.public_key().public_numbers()
    jwk = json.dumps(
        {
            "crv": "P-256",
            "kty": "EC",
            "x": _b64url(numbers.x.to_bytes(32, "big")),
            "y": _b64url(numbers.y.to_bytes(32, "big")),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return _b64(jwk)


def _seed_owner_and_passkey(
    engine: sa.Engine,
    private_key: ec.EllipticCurvePrivateKey,
    *,
    custody=None,
) -> tuple[UUID, UUID]:
    household_id = _uuid(9401)
    subject_id = _uuid(9402)
    now_text = utc_storage(_NOW)
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(household_id), b"service-passkey-household", "Asia/Singapore", now_text),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"service-passkey-owner",
                b"[]",
                now_text,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(subject_id), now_text),
        )
        connection.exec_driver_sql(
            "INSERT INTO owner_admin_recovery_epochs "
            "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1)",
            (str(household_id), str(subject_id)),
        )
        connection.exec_driver_sql(
            "INSERT INTO webauthn_credentials "
            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
            "device_type,backed_up,created_at,last_used_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
            (
                str(_uuid(9403)),
                str(household_id),
                str(subject_id),
                "owner_admin",
                _CREDENTIAL_ID,
                hashlib.sha256(_CREDENTIAL_ID).digest(),
                _cose_p256_public_key(private_key),
                _user_handle(household_id, subject_id),
                0,
                '["internal"]',
                _RP_ID,
                _ORIGIN,
                1,
                1,
                1,
                "00000000-0000-0000-0000-000000000000",
                "none",
                "single_device",
                0,
                now_text,
            ),
        )
    return household_id, subject_id


def _principal(household_id: UUID, subject_id: UUID) -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=_uuid(9410),
        household_id=household_id,
        subject_id=subject_id,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


def _credential_binding(
    principal: AdminSessionPrincipal,
    *,
    idempotency_key: UUID,
    action_name: str = "credential.passkey.add",
    resource_id: UUID | None = None,
    session_id: UUID | None = None,
    capability: str = "owner_admin",
    ceremony_id: UUID = _REGISTRATION_CEREMONY_ID,
    committed_credential_id: UUID | None = None,
) -> ActionBinding:
    if action_name == "credential.passkey.add":
        resource_id = _REGISTRATION_CREDENTIAL_ID if resource_id is None else resource_id
        parameter_commitment = commit_private(
            _BINDING_ROOT,
            _BINDING_KEY_ID,
            "action.parameters",
            rfc8785.dumps(
                {
                    "capability": capability,
                    "ceremony_id": str(ceremony_id),
                    "credential_id": str(
                        resource_id if committed_credential_id is None else committed_credential_id
                    ),
                }
            ),
        )
    else:
        parameter_commitment = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-credential-commitment",
            value_b64=_b64(b"c" * 32),
        )
    return ActionBinding(
        household_id=principal.household_id,
        proposal_id=_uuid(9411),
        turn_id=_uuid(9412),
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_type="credential",
        resource_id=resource_id,
        parameter_commitment=parameter_commitment,
        policy_version="phase1-owner-admin",
        session_id=principal.admin_session_id if session_id is None else session_id,
        subject_id=principal.subject_id,
    )


def _prepared_action_binding(
    principal: AdminSessionPrincipal,
    *,
    session_id: UUID,
    idempotency_key: UUID,
) -> ActionBinding:
    return ActionBinding(
        household_id=principal.household_id,
        proposal_id=_uuid(9461),
        turn_id=_uuid(9462),
        idempotency_key=idempotency_key,
        action_name="backup.restore",
        resource_type="backup",
        resource_id=_uuid(9463),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-action-commitment",
            value_b64=_b64(b"p" * 32),
        ),
        policy_version="phase1-owner-admin",
        session_id=session_id,
        subject_id=principal.subject_id,
    )


def _binding_hmac(binding: ActionBinding) -> bytes:
    return hmac.new(
        _BINDING_ROOT,
        b"auth.binding\0" + canonical_bytes(binding),
        hashlib.sha256,
    ).digest()


def _seed_admin_session_and_grant(
    engine: sa.Engine,
    principal: AdminSessionPrincipal,
    binding: ActionBinding,
    *,
    grant_id: UUID,
    consumed: bool = False,
    expired: bool = False,
    challenge_id: UUID = _AUTH_CHALLENGE_ID,
    custody=None,
) -> None:
    now_text = utc_storage(_NOW)
    expires_at = _NOW - timedelta(seconds=1) if expired else _NOW + timedelta(seconds=120)
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
            (
                str(challenge_id),
                str(principal.household_id),
                str(principal.subject_id),
                canonical_bytes(binding),
                _BINDING_KEY_ID,
                _binding_hmac(binding),
                "passkey_verified",
                "passkey",
                "verified",
                now_text,
                utc_storage(expires_at),
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(grant_id),
                str(challenge_id),
                str(principal.household_id),
                str(principal.subject_id),
                canonical_bytes(binding),
                _BINDING_KEY_ID,
                _binding_hmac(binding),
                "passkey_verified",
                "passkey",
                1,
                now_text,
                utc_storage(expires_at),
                now_text if consumed else None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(principal.admin_session_id),
                str(principal.household_id),
                str(principal.subject_id),
                None,
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
                principal.access_mode,
                now_text,
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )


def _seed_admin_session(
    engine: sa.Engine, principal: AdminSessionPrincipal, *, custody=None
) -> None:
    now_text = utc_storage(_NOW)
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(principal.admin_session_id),
                str(principal.household_id),
                str(principal.subject_id),
                None,
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
                principal.access_mode,
                now_text,
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )


def _seed_webauthn_session_authority(
    engine: sa.Engine,
    principal: AdminSessionPrincipal,
    *,
    custody=None,
) -> None:
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT INTO webauthn_session_authorities "
            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
            (str(principal.admin_session_id), str(_uuid(9403)), utc_storage(_NOW)),
        )


async def test_owner_passkey_factory_identity_binding_is_exact(migrated_database: Any) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine, owner_auth_repository_facades())
    foreign = AsyncUnitOfWorkFactory(migrated_database.engine, owner_auth_repository_facades())
    try:
        service = _owner_service(factory, None)
        service.require_uow_factory(factory)
        for other in (foreign, lambda: factory(), object()):
            with pytest.raises(TypeError, match="^owner_privacy_factory_mismatch$"):
                service.require_uow_factory(other)
    finally:
        await foreign.aclose()
        await factory.aclose()


async def test_owner_mutation_authority_uses_caller_uow_and_leaves_rollback_available(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    principal = _principal(household_id, subject_id)
    context = OwnerRequestContext(principal=principal)
    _seed_admin_session(migrated_database.engine, principal)
    _seed_webauthn_session_authority(migrated_database.engine, principal)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    try:
        async with factory() as uow:
            current = await service.require_current_in_uow(uow, context, _NOW)
            await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                        (utc_storage(_NOW), str(principal.admin_session_id)),
                    ).rowcount
                )
            )
            await uow.rollback()

        assert current is context
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT revoked_at FROM admin_sessions WHERE id=?",
                    (str(principal.admin_session_id),),
                ).scalar_one()
                is None
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "mutation",
    (
        "owner_epoch",
        "profile_epoch",
        "session_epoch",
        "credential_revoked",
        "credential_rp",
        "credential_origin",
    ),
)
async def test_owner_mutation_authority_fails_closed_when_backing_authority_is_stale(
    migrated_database: Any,
    mutation: str,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    principal = _principal(household_id, subject_id)
    context = OwnerRequestContext(principal=principal)
    _seed_admin_session(migrated_database.engine, principal)
    _seed_webauthn_session_authority(migrated_database.engine, principal)
    statements = {
        "owner_epoch": (
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(household_id),),
        ),
        "profile_epoch": (
            "UPDATE subjects SET version=2 WHERE id=?",
            (str(subject_id),),
        ),
        "session_epoch": (
            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
            (str(principal.admin_session_id),),
        ),
        "credential_revoked": (
            "UPDATE webauthn_credentials SET revoked_at=? WHERE id=?",
            (utc_storage(_NOW), str(_uuid(9403))),
        ),
        "credential_rp": (
            "UPDATE webauthn_credentials SET rp_id=? WHERE id=?",
            (_CHANGED_RP_ID, str(_uuid(9403))),
        ),
        "credential_origin": (
            "UPDATE webauthn_credentials SET origin=? WHERE id=?",
            (_CHANGED_ORIGIN, str(_uuid(9403))),
        ),
    }
    with migrated_database.engine.begin() as connection:
        statement, parameters = statements[mutation]
        connection.exec_driver_sql(statement, parameters)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError):
                await service.require_current_in_uow(uow, context, _NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


async def test_owner_mutation_authority_rejects_context_substitution(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    principal = _principal(household_id, subject_id)
    _seed_admin_session(migrated_database.engine, principal)
    _seed_webauthn_session_authority(migrated_database.engine, principal)
    substituted = cast(
        AdminSessionPrincipal,
        principal.model_copy(update={"admin_session_id": _uuid(9499)}),
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError):
                await service.require_current_in_uow(
                    uow,
                    OwnerRequestContext(principal=substituted),
                    _NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


class _OwnerRequestContextSubclass(OwnerRequestContext):
    pass


@pytest.mark.parametrize(
    "now",
    (
        datetime(2026, 9, 5, 12, 0),
        datetime(2026, 9, 5, 20, 0, tzinfo=timezone(timedelta(hours=8))),
    ),
)
async def test_owner_mutation_authority_requires_exact_context_and_utc_time(
    now: datetime,
) -> None:
    service = _owner_service(cast(Any, lambda: None), None)
    principal = _principal(_uuid(9401), _uuid(9402))
    with pytest.raises(TypeError, match="owner request context must be exact"):
        await service.require_current_in_uow(
            object(),
            _OwnerRequestContextSubclass(principal=principal),
            _NOW,
        )
    with pytest.raises(TypeError, match="owner authority time must be an aware UTC datetime"):
        await service.require_current_in_uow(
            object(),
            OwnerRequestContext(principal=principal),
            now,
        )


class _SubstitutingAdminSessions:
    def __init__(self, current: AdminSessionPrincipal) -> None:
        self.current = current

    async def require_principal_in_uow(
        self,
        principal: AdminSessionPrincipal,
        now: datetime,
    ) -> AdminSessionPrincipal:
        return self.current


class _SubstitutingUow:
    def __init__(self, current: AdminSessionPrincipal) -> None:
        self.admin_sessions = _SubstitutingAdminSessions(current)

    async def run_sync(self, operation: object) -> None:
        raise AssertionError("credential authority must not run after principal substitution")


async def test_owner_mutation_authority_rejects_repository_current_substitution() -> None:
    service = _owner_service(cast(Any, lambda: None), None)
    principal = _principal(_uuid(9401), _uuid(9402))
    substituted = cast(
        AdminSessionPrincipal,
        principal.model_copy(update={"session_version": 2}),
    )
    with pytest.raises(PermissionError, match="owner_mutation_authority_mismatch"):
        await service.require_current_in_uow(
            _SubstitutingUow(substituted),
            OwnerRequestContext(principal=principal),
            _NOW,
        )


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs(
    lockout_case: Any,
) -> None:
    from tests import owner_lockout_support as lockout_support
    from tests.integration.storage import test_owner_approval_evidence_producers as approval_support

    case = lockout_case

    async def exercise() -> None:
        assert case.phase == "guest_identity_services_only_inputs"
        assert case.custody["factory"] is case.factory
        assert case.custody["factory_initialized"]
        assert case.custody["originals"] == []
        assert not case.factory._registration_closed
        assert case.factory._commit_signals == {}
        assert case.clock.now() == _NOW
        case.scope_authority.require_uow_factory(case.factory)
        private_key = ec.generate_private_key(ec.SECP256R1())
        household_id, subject_id = _seed_owner_and_passkey(
            case.custody["engine"],
            private_key,
            custody=case.custody,
        )
        principal = _principal(household_id, subject_id)
        grant_id = _uuid(9691)
        binding = _credential_binding(
            principal,
            idempotency_key=_uuid(9692),
            action_name="credential.passkey.revoke",
            resource_id=_uuid(9403),
        )
        _seed_admin_session_and_grant(
            case.custody["engine"],
            principal,
            binding,
            grant_id=grant_id,
            custody=case.custody,
        )
        challenge_id = _uuid(9693)
        login_challenge_id = _uuid(9694)
        local_credential_id = _uuid(9695)
        open_challenge_id = _uuid(9696)
        session_id = _uuid(9697)
        device_id = _uuid(9698)
        token_sha256 = b"t" * 32
        with owner_sync_connection(case.custody, commit=True) as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (b"service-passkey-owner".ljust(28, b"."), str(subject_id)),
            )
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(household_id),
                    "reachy-mini",
                    "passkey-revocation-device",
                    b"p" * 32,
                    "passkey-revocation-signing-v1",
                    utc_storage(_NOW),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    str(session_id),
                    str(household_id),
                    str(device_id),
                    "active",
                    str(subject_id),
                    utc_storage(_NOW),
                    utc_storage(_NOW),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,1,1,1,?,NULL,0,NULL,NULL)",
                (
                    str(local_credential_id),
                    str(household_id),
                    str(subject_id),
                    "passkey",
                    "owner_admin",
                    "passkey-revocation-auth-v1",
                    "hmac-sha256",
                    b"",
                    b"a" * 32,
                    utc_storage(_NOW),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO authentication_challenges "
                "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
                "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,'open',?,?,NULL)",
                (
                    str(open_challenge_id),
                    str(household_id),
                    str(subject_id),
                    str(local_credential_id),
                    canonical_bytes(binding),
                    _BINDING_KEY_ID,
                    _binding_hmac(binding),
                    "passkey_verified",
                    "passkey",
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_challenges "
                "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,"
                "binding_json,binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,"
                "household_id,subject_id,"
                "credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
                "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,"
                "profile_version,session_version,issued_at,expires_at,consumed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(challenge_id),
                    "registration",
                    b"h" * 32,
                    hashlib.sha256(b"h" * 32).digest(),
                    b"{}",
                    canonical_bytes(binding),
                    _BINDING_KEY_ID,
                    _binding_hmac(binding),
                    _BINDING_KEY_ID,
                    b"s" * 32,
                    str(household_id),
                    str(subject_id),
                    str(_uuid(9403)),
                    str(grant_id),
                    str(principal.admin_session_id),
                    str(binding.idempotency_key),
                    "loopback",
                    _RP_ID,
                    _ORIGIN,
                    "owner_admin",
                    1,
                    1,
                    1,
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_session_authorities "
                "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,?,?)",
                (str(principal.admin_session_id), str(_uuid(9403)), 1, utc_storage(_NOW)),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_challenges "
                "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,"
                "binding_json,binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,"
                "household_id,subject_id,"
                "credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
                "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,"
                "profile_version,session_version,issued_at,expires_at,consumed_at) "
                "VALUES (?,?,?,?,?,NULL,NULL,NULL,?,?,?,NULL,NULL,NULL,NULL,NULL,NULL,"
                "?,?,?,?,?,?,NULL,?,?,NULL)",
                (
                    str(login_challenge_id),
                    "login",
                    b"l" * 32,
                    hashlib.sha256(b"l" * 32).digest(),
                    b"{}",
                    _BINDING_KEY_ID,
                    b"s" * 32,
                    str(household_id),
                    "loopback",
                    _RP_ID,
                    _ORIGIN,
                    "owner_admin",
                    1,
                    1,
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO loopback_session_proofs "
                "(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,"
                "current_nonce_sha256,issued_at,nonce_issued_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,NULL)",
                (
                    token_sha256,
                    str(principal.admin_session_id),
                    b'{"crv":"P-256","kty":"EC","x":"x","y":"y"}',
                    b"n" * 32,
                    utc_storage(_NOW),
                    utc_storage(_NOW),
                ),
            )

        assert case.custody["originals"] == []
        assert not case.factory._registration_closed
        guard = build_test_budget_guard(case.factory, case.clock, case.keys)
        assert guard._uow_factory is case.factory
        case.factory.register_repository_facades(
            task1_revocation_accounting_repository_facades(case.clock.now, guard)
        )
        identity = build_task1_identity_container(
            case.factory,
            case.clock,
            case.keys,
            owner_lockout_authority=case.scope_authority,
            budget_guard=guard,
            action_authorities_installed=True,
        )
        assert identity.uow_factory is case.factory
        assert identity.budget_guard is guard
        case.scope_authority.require_uow_factory(case.factory)
        identity.identity_services.authentication.require_uow_factory(case.factory)
        identity.identity_services.enrollment_mutations.mutation_scope.require_uow_factory(
            case.factory
        )
        runtime = build_sqlcipher_action_memory_runtime(
            case.factory,
            case.clock,
            case.keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)), "budget-evidence-v1", case.clock
            ),
        )
        assert runtime.action_proposals._uow_factory is case.factory
        assert runtime.memory_proposals._authentication is identity.identity_services.authentication
        harness = SimpleNamespace(
            factory=case.factory,
            runtime=runtime,
            clock=case.clock,
            household=household_id,
            actor=subject_id,
            session=session_id,
        )
        draft = approval_support._action(harness, "budget")
        context = approval_support._context_for(harness)
        await approval_support._accepted_action_attach(harness, draft, context)
        staged = await runtime.action_proposals.stage(draft, context)
        request_data = await approval_support._accepted_action_sealed(
            harness, "action", staged.proposal_id
        )
        request = approval_support._open(request_data)
        assert request.actor_authority_generation == 1
        handler = ActionAuthoritySubjectRevocationHandler(closures=_action_closure_writer())
        baseline = await _accepted_revocation_state(case.factory)

        async with owner_original(case.factory) as uow:
            try:

                def remove_selected_request(tx: Any) -> None:
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(staged.proposal_id),),
                    )

                await uow.run_sync(remove_selected_request)
                damaged = await uow.run_sync(_revocation_state)
                with pytest.raises(ValueError, match="invalid approval request storage"):
                    await handler.revoke_in_uow(
                        cast(Any, uow),
                        household_id=household_id,
                        subject_id=subject_id,
                        through_generation=1,
                        reason="owner_replaced",
                        now=_NOW,
                    )
                revoked_before_rollback = await uow.run_sync(_revocation_state)
                for table in (
                    "webauthn_credentials",
                    "webauthn_challenges",
                    "loopback_session_proofs",
                    "auth_credentials",
                    "authentication_challenges",
                    "authentication_grants",
                    "admin_sessions",
                ):
                    assert revoked_before_rollback[table] != damaged[table]
                assert (
                    revoked_before_rollback["webauthn_session_authorities"]
                    == damaged["webauthn_session_authorities"]
                )
                assert revoked_before_rollback["action_proposals"] == damaged["action_proposals"]
                assert (
                    revoked_before_rollback["action_approval_request_evidence"]
                    == damaged["action_approval_request_evidence"]
                )
                assert (
                    revoked_before_rollback["action_approval_event_evidence"]
                    == damaged["action_approval_event_evidence"]
                )
            finally:
                await uow.rollback()

        assert await _accepted_revocation_state(case.factory) == baseline

        async with owner_original(case.factory) as uow:
            await handler.revoke_in_uow(
                cast(Any, uow),
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="owner_replaced",
                now=_NOW,
            )
            await uow.commit()

        def final_rows(tx):
            credential = tuple(
                tx.exec_driver_sql(
                    "SELECT credential_version,revoked_at FROM webauthn_credentials WHERE id=?",
                    (str(_uuid(9403)),),
                ).one()
            )
            challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
                    (str(challenge_id),),
                ).one()
            )
            login_challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
                    (str(login_challenge_id),),
                ).one()
            )
            session = tuple(
                tx.exec_driver_sql(
                    "SELECT session_version,revoked_at FROM admin_sessions WHERE id=?",
                    (str(principal.admin_session_id),),
                ).one()
            )
            proof = tuple(
                tx.exec_driver_sql(
                    "SELECT revoked_at FROM loopback_session_proofs WHERE token_sha256=?",
                    (token_sha256,),
                ).one()
            )
            local_credential = tuple(
                tx.exec_driver_sql(
                    "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                    (str(local_credential_id),),
                ).one()
            )
            open_challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                    (str(open_challenge_id),),
                ).one()
            )
            grant = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).one()
            )
            action = tuple(
                tx.exec_driver_sql(
                    "SELECT status FROM action_proposals WHERE id=?",
                    (str(staged.proposal_id),),
                ).one()
            )
            closure_count = tx.exec_driver_sql(
                "SELECT count(*) FROM action_approval_event_evidence "
                "WHERE request_id=? AND record_kind='closure'",
                (str(staged.proposal_id),),
            ).scalar_one()
            return (
                credential,
                challenge,
                login_challenge,
                session,
                proof,
                local_credential,
                open_challenge,
                grant,
                action,
                closure_count,
            )

        async with owner_original(case.factory) as uow:
            try:
                (
                    credential,
                    challenge,
                    login_challenge,
                    session,
                    proof,
                    local_credential,
                    open_challenge,
                    grant,
                    action,
                    closure_count,
                ) = await uow.run_sync(final_rows)
            finally:
                await uow.rollback()

        assert tuple(credential) == (2, utc_storage(_NOW))
        assert challenge[0] == utc_storage(_NOW)
        assert login_challenge[0] == utc_storage(_NOW)
        assert tuple(session) == (2, utc_storage(_NOW))
        assert proof[0] == utc_storage(_NOW)
        assert tuple(local_credential) == (0, utc_storage(_NOW))
        assert tuple(open_challenge) == ("expired", utc_storage(_NOW))
        assert grant[0] == utc_storage(_NOW)
        assert action[0] == "pending"
        assert closure_count == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


def _insert_extra_passkeys(
    engine: sa.Engine,
    private_key: ec.EllipticCurvePrivateKey,
    *,
    household_id: UUID,
    subject_id: UUID,
    count: int,
    start: int,
) -> None:
    public_key_cose = _cose_p256_public_key(private_key)
    now_text = utc_storage(_NOW)
    with engine.begin() as connection:
        for index in range(count):
            credential_id = f"extra-passkey-{start + index:04d}".encode("ascii")
            connection.exec_driver_sql(
                "INSERT INTO webauthn_credentials "
                "(id,household_id,subject_id,capability,credential_id_bytes,"
                "credential_id_sha256,public_key_cose,user_handle,sign_count,"
                "transports_json,rp_id,origin,owner_generation,profile_version,"
                "credential_version,aaguid,attestation_format,device_type,backed_up,"
                "created_at,last_used_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                (
                    str(_uuid(start + index)),
                    str(household_id),
                    str(subject_id),
                    "owner_admin",
                    credential_id,
                    hashlib.sha256(credential_id).digest(),
                    public_key_cose,
                    _user_handle(household_id, subject_id),
                    0,
                    '["internal"]',
                    _RP_ID,
                    _ORIGIN,
                    1,
                    1,
                    1,
                    "00000000-0000-0000-0000-000000000000",
                    "none",
                    "single_device",
                    0,
                    now_text,
                ),
            )


class _RegistrationOptionsRace:
    def __init__(
        self,
        delegate: Any,
        engine: sa.Engine,
        private_key: ec.EllipticCurvePrivateKey,
        *,
        household_id: UUID,
        subject_id: UUID,
    ) -> None:
        self._delegate = delegate
        self._engine = engine
        self._private_key = private_key
        self._household_id = household_id
        self._subject_id = subject_id
        self._raced = False

    def registration_options(self, *args: Any, **kwargs: Any) -> Any:
        if not self._raced:
            self._raced = True
            _insert_extra_passkeys(
                self._engine,
                self._private_key,
                household_id=self._household_id,
                subject_id=self._subject_id,
                count=31,
                start=9500,
            )
        return self._delegate.registration_options(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._delegate, name)


class _RegistrationVerificationClockAdvance:
    def __init__(self, delegate: Any, clock: _MutableClock) -> None:
        self._delegate = delegate
        self._clock = clock

    def verify_registration(self, *args: Any, **kwargs: Any) -> Any:
        verified = self._delegate.verify_registration(*args, **kwargs)
        self._clock.advance(timedelta(seconds=121))
        return verified

    def __getattr__(self, name: str) -> Any:
        return getattr(self._delegate, name)


def _seed_prepared_action(
    engine: sa.Engine,
    principal: AdminSessionPrincipal,
    binding: ActionBinding,
    *,
    prepared_mutation_id: UUID,
    admin_session_proposal: bool = False,
    required_assurance: AssuranceLevel = AssuranceLevel.PASSKEY_VERIFIED,
) -> None:
    now_text = utc_storage(_NOW)
    expires_text = utc_storage(_NOW + timedelta(seconds=120))
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(_uuid(9464)),
                str(principal.household_id),
                "reachy-mini",
                "production-passkey-step-up-device",
                b"p" * 32,
                "production-passkey-step-up-signing",
                now_text,
            ),
        )
        if not admin_session_proposal:
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    str(binding.session_id),
                    str(principal.household_id),
                    str(_uuid(9464)),
                    "active",
                    str(principal.subject_id),
                    now_text,
                    now_text,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(principal.admin_session_id),
                str(principal.household_id),
                str(principal.subject_id),
                None,
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
                principal.access_mode,
                now_text,
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO action_proposals "
            "(id,household_id,subject_id,subject_authority_generation,session_id,"
            "turn_id,origin,schema_version,action_name,resource_type,resource_id,"
            "resource_scope,draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
            "parameter_commitment_key_id,parameter_commitment_hmac,draft_commitment_key_id,"
            "draft_commitment_hmac,provenance_receipt_id,provenance_commitment_key_id,"
            "provenance_commitment_hmac,uncertainty_micros,idempotency_key,policy_version,"
            "required_assurance,status,execution_receipt_id,created_at,expires_at,"
            "admin_session_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,?,?,?)",
            (
                str(binding.proposal_id),
                str(principal.household_id),
                str(principal.subject_id),
                1,
                str(binding.session_id),
                str(binding.turn_id),
                "admin",
                "1.0",
                binding.action_name,
                binding.resource_type,
                str(binding.resource_id),
                f"{binding.resource_type}:{binding.resource_id}",
                b"draft",
                b"n" * 24,
                b"w" * 48,
                "test-action-root",
                binding.parameter_commitment.key_id,
                base64.b64decode(binding.parameter_commitment.value_b64),
                "test-draft-commitment",
                b"d" * 32,
                str(_uuid(9465)),
                "test-provenance-commitment",
                b"v" * 32,
                0,
                str(binding.idempotency_key),
                binding.policy_version,
                required_assurance.value,
                "pending",
                now_text,
                expires_text,
                str(principal.admin_session_id) if admin_session_proposal else None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO prepared_mutations "
            "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
            "profile_version,session_version,access_mode,lan_origin_generation,"
            "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
            "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,provider_name,"
            "receipt_id,created_at,expires_at,executed_at) "
            "VALUES (?,?,?,?,?,?,?,?,NULL,?,?,?,?,?,?,'open',NULL,NULL,NULL,NULL,?,?,NULL)",
            (
                str(prepared_mutation_id),
                str(principal.admin_session_id),
                str(binding.proposal_id),
                str(binding.idempotency_key),
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
                principal.access_mode,
                "test-intent-commitment",
                b"i" * 32,
                b"display",
                b"m" * 24,
                b"e" * 48,
                "test-display-root",
                now_text,
                expires_text,
            ),
        )


def _assertion(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    challenge: bytes,
    user_handle: bytes,
    sign_count: int = 2,
    origin: str = _ORIGIN,
    rp_id: str = _RP_ID,
) -> PasskeyAssertionApi:
    client_data_json = _json_bytes(
        {
            "type": "webauthn.get",
            "challenge": _b64url(challenge),
            "origin": origin,
            "crossOrigin": False,
        }
    )
    authenticator_data = (
        hashlib.sha256(rp_id.encode("ascii")).digest()
        + bytes([0x05])
        + sign_count.to_bytes(4, "big")
    )
    signature = private_key.sign(
        authenticator_data + hashlib.sha256(client_data_json).digest(),
        ec.ECDSA(hashes.SHA256()),
    )
    return PasskeyAssertionApi(
        credential_id_b64=_b64(_CREDENTIAL_ID),
        client_data_json_b64=_b64(client_data_json),
        authenticator_data_b64=_b64(authenticator_data),
        signature_b64=_b64(signature),
        user_handle_b64=_b64(user_handle),
    )


def _registration_attestation(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    challenge: bytes,
    credential_id: bytes,
) -> PasskeyRegistrationApi:
    client_data_json = _json_bytes(
        {
            "type": "webauthn.create",
            "challenge": _b64url(challenge),
            "origin": _ORIGIN,
            "crossOrigin": False,
        }
    )
    authenticator_data = (
        hashlib.sha256(_RP_ID.encode("ascii")).digest()
        + bytes([0x45])
        + (0).to_bytes(4, "big")
        + bytes(16)
        + len(credential_id).to_bytes(2, "big")
        + credential_id
        + _cose_p256_public_key(private_key)
    )
    attestation_object = cbor2.dumps(
        {
            "fmt": "none",
            "attStmt": {},
            "authData": authenticator_data,
        }
    )
    return PasskeyRegistrationApi(
        credential_id_b64=_b64(credential_id),
        client_data_json_b64=_b64(client_data_json),
        attestation_object_b64=_b64(attestation_object),
        transports=("internal",),
    )


async def test_production_passkey_login_issues_dpop_bound_session_and_rejects_replay(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    proof_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        options = await service.create_passkey_options(PasskeyOptionsRequest())
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))

        request = PasskeyAssertionRequest(
            assertion=_assertion(
                private_key=passkey_private_key,
                challenge=challenge,
                user_handle=_user_handle(household_id, subject_id),
            ),
            proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private_key),
        )
        session_result = await service.verify_passkey_assertion(request)

        assert type(session_result) is LoopbackOrLanSessionView
        session = session_result
        assert session.access_mode == "loopback"
        assert session.loopback_token is not None
        assert session.proof_nonce is not None
        assert session.csrf_token is None
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges WHERE consumed_at IS NOT NULL"
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM admin_sessions").scalar_one() == 1
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM loopback_session_proofs"
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_session_authorities "
                    "WHERE credential_id=? AND credential_version=1",
                    (str(_uuid(9403)),),
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT sign_count FROM webauthn_credentials WHERE id=?",
                    (str(_uuid(9403)),),
                ).scalar_one()
                == 2
            )

        with pytest.raises(PermissionError, match="webauthn_challenge_not_open"):
            await service.verify_passkey_assertion(request)
    finally:
        await factory.aclose()


async def test_passkey_session_is_rejected_immediately_when_source_credential_is_revoked(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    proof_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        options = await service.create_passkey_options(PasskeyOptionsRequest())
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        await service.verify_passkey_assertion(
            PasskeyAssertionRequest(
                assertion=_assertion(
                    private_key=passkey_private_key,
                    challenge=challenge,
                    user_handle=_user_handle(household_id, subject_id),
                ),
                proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private_key),
            )
        )
        with migrated_database.engine.begin() as connection:
            row = (
                connection.exec_driver_sql(
                    "SELECT id,authenticated_at,idle_expires_at,absolute_expires_at "
                    "FROM admin_sessions"
                )
                .mappings()
                .one()
            )
            principal = AdminSessionPrincipal(
                admin_session_id=UUID(str(row["id"])),
                household_id=household_id,
                subject_id=subject_id,
                owner_generation=1,
                profile_version=1,
                session_version=1,
                access_mode="loopback",
                authenticated_at=datetime.fromisoformat(
                    str(row["authenticated_at"]).replace("Z", "+00:00")
                ),
                idle_expires_at=datetime.fromisoformat(
                    str(row["idle_expires_at"]).replace("Z", "+00:00")
                ),
                absolute_expires_at=datetime.fromisoformat(
                    str(row["absolute_expires_at"]).replace("Z", "+00:00")
                ),
            )
            connection.exec_driver_sql(
                "UPDATE webauthn_credentials "
                "SET revoked_at=?,credential_version=credential_version+1 WHERE id=?",
                (utc_storage(_NOW), str(_uuid(9403))),
            )

        with pytest.raises(PermissionError, match="webauthn_session_credential_not_current"):
            await service.require_current_loopback_principal(principal)
    finally:
        await factory.aclose()


async def test_passkey_login_rejects_credential_from_previous_exact_origin(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    proof_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_CHANGED_RP_ID,
            origin=_CHANGED_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        options = await service.create_passkey_options(PasskeyOptionsRequest())
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        request = PasskeyAssertionRequest(
            assertion=_assertion(
                private_key=passkey_private_key,
                challenge=challenge,
                user_handle=_user_handle(household_id, subject_id),
                origin=_CHANGED_ORIGIN,
                rp_id=_CHANGED_RP_ID,
            ),
            proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private_key),
        )

        with pytest.raises(PermissionError, match="webauthn_login_binding_mismatch"):
            await service.verify_passkey_assertion(request)

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM admin_sessions").scalar_one() == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges WHERE consumed_at IS NULL"
                ).scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


async def test_webauthn_auth_rate_limit_persists_and_counts_failed_assertions(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    wrong_private_key = ec.generate_private_key(ec.SECP256R1())
    proof_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    clock = _MutableClock()

    def service_for(factory: AsyncUnitOfWorkFactory) -> ProductionOwnerPasskeyAuthService:
        return ProductionOwnerPasskeyAuthService(
            uow_factory=factory,
            clock=clock,
            relying_party=WebAuthnRelyingParty(
                rp_id=_RP_ID,
                origin=_ORIGIN,
                rp_name="Tuntun Owner Console",
            ),
            local_authentication=None,
            binding_root=_BINDING_ROOT,
            binding_key_id=_BINDING_KEY_ID,
        )

    first_factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        first_service = service_for(first_factory)
        options = await first_service.create_passkey_options(PasskeyOptionsRequest())
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        invalid_assertion = PasskeyAssertionRequest(
            assertion=_assertion(
                private_key=wrong_private_key,
                challenge=challenge,
                user_handle=_user_handle(household_id, subject_id),
            ),
            proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private_key),
        )
        for _ in range(9):
            with pytest.raises(PermissionError, match="webauthn_assertion_rejected"):
                await first_service.verify_passkey_assertion(invalid_assertion)
    finally:
        await first_factory.aclose()

    restarted_factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        restarted_service = service_for(restarted_factory)
        with pytest.raises(PermissionError, match="webauthn_rate_limited"):
            await restarted_service.verify_passkey_assertion(invalid_assertion)
        with migrated_database.engine.connect() as connection:
            row = connection.exec_driver_sql("SELECT request_count FROM webauthn_rate_limits").one()
            assert tuple(row) == (10,)

        clock.advance(timedelta(seconds=60))
        with pytest.raises(PermissionError, match="webauthn_assertion_rejected"):
            await restarted_service.verify_passkey_assertion(invalid_assertion)
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT request_count FROM webauthn_rate_limits"
                ).scalar_one()
                == 1
            )
    finally:
        await restarted_factory.aclose()


async def test_webauthn_auth_rate_limit_is_atomic_under_parallel_options(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    _seed_owner_and_passkey(migrated_database.engine, passkey_private_key)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        results = await asyncio.gather(
            *(service.create_passkey_options(PasskeyOptionsRequest()) for _ in range(12)),
            return_exceptions=True,
        )
        assert sum(type(result) is PasskeyOptionsView for result in results) == 10
        denied = [result for result in results if isinstance(result, PermissionError)]
        assert len(denied) == 2
        assert all(str(error) == "webauthn_rate_limited" for error in denied)
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT request_count FROM webauthn_rate_limits"
                ).scalar_one()
                == 10
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
                == 10
            )
    finally:
        await factory.aclose()


async def test_webauthn_auth_rate_limit_fails_closed_on_clock_rollback(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    _seed_owner_and_passkey(migrated_database.engine, passkey_private_key)
    clock = _MutableClock()
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=clock,
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        await service.create_passkey_options(PasskeyOptionsRequest())
        clock.current -= timedelta(microseconds=1)
        with pytest.raises(PermissionError, match="webauthn_rate_limit_clock_rollback"):
            await service.create_passkey_options(PasskeyOptionsRequest())
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT request_count FROM webauthn_rate_limits"
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


async def test_webauthn_open_challenge_quota_cleans_expired_rows(tmp_path: Path) -> None:
    async with _retention_database_at(tmp_path) as database:
        _seed_owner_and_passkey(
            database.engine,
            ec.generate_private_key(ec.SECP256R1()),
            custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        for _ in range(10):
            await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=60))
        for _ in range(6):
            await service.create_passkey_options(PasskeyOptionsRequest())
        with pytest.raises(PermissionError, match="webauthn_challenge_quota_exceeded"):
            await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=60))
        await service.create_passkey_options(PasskeyOptionsRequest())
        with database.connection() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges "
                    "WHERE consumed_at IS NULL AND expires_at>?",
                    (utc_storage(clock.now()),),
                ).scalar_one()
                == 7
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
                == 7
            )


async def test_passkey_step_up_assertion_creates_locally_consumable_action_grant(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    prepared_mutation_id = _uuid(9466)
    binding = _prepared_action_binding(
        principal,
        session_id=_uuid(9467),
        idempotency_key=_uuid(9468),
    )
    _seed_prepared_action(
        migrated_database.engine,
        principal,
        binding,
        prepared_mutation_id=prepared_mutation_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    local_auth = LocalAuthenticationService(
        cast(Any, factory),
        _Clock(),
        ActionBindingVerifier(),
        ActionParameterBindingVerifier(b"a" * 32, key_id="test-action-commitment"),
        secret_root=b"s" * 32,
        secret_key_id="test-local-auth-secret",
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_options(
            BoundActionRequest(
                prepared_mutation_id=prepared_mutation_id,
                idempotency_key=binding.idempotency_key,
            ),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        with migrated_database.engine.connect() as connection:
            snapshot = (
                connection.exec_driver_sql(
                    "SELECT challenge_bytes,binding_json,binding_hmac_key_id,binding_hmac,"
                    "snapshot_hmac_key_id,snapshot_hmac FROM webauthn_challenges "
                    "WHERE purpose='step_up' AND challenge_sha256=?",
                    (hashlib.sha256(challenge).digest(),),
                )
                .mappings()
                .one()
            )
        assert snapshot["challenge_bytes"] == challenge
        assert snapshot["binding_json"] == canonical_bytes(binding)
        assert snapshot["binding_hmac_key_id"] == _BINDING_KEY_ID
        assert snapshot["binding_hmac"] == _binding_hmac(binding)
        assert snapshot["snapshot_hmac_key_id"] == _BINDING_KEY_ID
        assert len(snapshot["snapshot_hmac"]) == 32
        step_up = await service.verify_passkey_assertion(
            BoundPasskeyAssertionRequest(
                prepared_mutation_id=prepared_mutation_id,
                idempotency_key=binding.idempotency_key,
                assertion=_assertion(
                    private_key=passkey_private_key,
                    challenge=challenge,
                    user_handle=_user_handle(household_id, subject_id),
                ),
            ),
            context,
        )

        async with factory() as uow:
            auth = await local_auth.consume_in_uow(
                cast(Any, uow),
                step_up.step_up_grant_id,
                binding,
            )
            await uow.commit()

        assert auth.grant_id == step_up.step_up_grant_id
        assert auth.binding == binding
        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert auth.assurance_source == "passkey"
    finally:
        await factory.aclose()


async def test_passkey_step_up_rejects_tampered_start_snapshot_without_consuming(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    prepared_mutation_id = _uuid(9466)
    binding = _prepared_action_binding(
        principal,
        session_id=_uuid(9467),
        idempotency_key=_uuid(9468),
    )
    _seed_prepared_action(
        migrated_database.engine,
        principal,
        binding,
        prepared_mutation_id=prepared_mutation_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_options(
            BoundActionRequest(
                prepared_mutation_id=prepared_mutation_id,
                idempotency_key=binding.idempotency_key,
            ),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        tampered = binding.model_copy(update={"policy_version": "tampered-policy"})
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE webauthn_challenges SET binding_json=? "
                "WHERE purpose='step_up' AND challenge_sha256=?",
                (canonical_bytes(tampered), hashlib.sha256(challenge).digest()),
            )

        with pytest.raises(PermissionError, match="webauthn_challenge_snapshot_invalid"):
            await service.verify_passkey_assertion(
                BoundPasskeyAssertionRequest(
                    prepared_mutation_id=prepared_mutation_id,
                    idempotency_key=binding.idempotency_key,
                    assertion=_assertion(
                        private_key=passkey_private_key,
                        challenge=challenge,
                        user_handle=_user_handle(household_id, subject_id),
                    ),
                ),
                context,
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges "
                    "WHERE purpose='step_up' AND challenge_sha256=?",
                    (hashlib.sha256(challenge).digest(),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_grants WHERE assurance_source='passkey'"
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


async def test_passkey_step_up_assertion_rejects_other_admin_session(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    other_principal = cast(
        AdminSessionPrincipal,
        principal.model_copy(update={"admin_session_id": _uuid(9481)}),
    )
    prepared_mutation_id = _uuid(9466)
    binding = _prepared_action_binding(
        principal,
        session_id=_uuid(9467),
        idempotency_key=_uuid(9468),
    )
    _seed_prepared_action(
        migrated_database.engine,
        principal,
        binding,
        prepared_mutation_id=prepared_mutation_id,
    )
    _seed_admin_session(migrated_database.engine, other_principal)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        options = await service.create_passkey_options(
            BoundActionRequest(
                prepared_mutation_id=prepared_mutation_id,
                idempotency_key=binding.idempotency_key,
            ),
            OwnerRequestContext(principal=principal),
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))

        with pytest.raises(PermissionError):
            await service.verify_passkey_assertion(
                BoundPasskeyAssertionRequest(
                    prepared_mutation_id=prepared_mutation_id,
                    idempotency_key=binding.idempotency_key,
                    assertion=_assertion(
                        private_key=passkey_private_key,
                        challenge=challenge,
                        user_handle=_user_handle(household_id, subject_id),
                    ),
                ),
                OwnerRequestContext(principal=other_principal),
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_options_consume_action_bound_step_up_grant_once(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9420)
    grant_id = _uuid(9421)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            session_id=_uuid(9422),
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    request = PasskeyRegistrationOptionsRequest(
        idempotency_key=idempotency_key,
        step_up_grant_id=grant_id,
        capability="owner_admin",
        ceremony_id=_REGISTRATION_CEREMONY_ID,
    )
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_registration_options(request, context)
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = str(payload["challenge"])

        assert options.public_key_options_json_b64
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges "
                    "WHERE purpose='registration' AND consumed_at IS NULL"
                ).scalar_one()
                == 1
            )
            assert connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            ).scalar_one() == utc_storage(_NOW)

        with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
            await service.create_passkey_registration_options(request, context)
        with pytest.raises(PermissionError, match="webauthn_registration_binding_mismatch"):
            await service.verify_passkey_registration(
                PasskeyRegistrationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=_uuid(9422),
                    attestation=PasskeyRegistrationApi(
                        credential_id_b64=_b64(b"registration-credential"),
                        client_data_json_b64=_b64(
                            _json_bytes(
                                {
                                    "type": "webauthn.create",
                                    "challenge": challenge,
                                    "origin": _ORIGIN,
                                    "crossOrigin": False,
                                }
                            )
                        ),
                        attestation_object_b64=_b64(b"not-cbor"),
                        transports=("internal",),
                    ),
                ),
                context,
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids(
    migrated_database: Any,
) -> None:
    current_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        current_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9483)
    grant_id = _uuid(9484)
    binding = _credential_binding(
        principal,
        idempotency_key=idempotency_key,
        resource_id=_REGISTRATION_CREDENTIAL_ID,
        ceremony_id=_REGISTRATION_CEREMONY_ID,
    )
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        binding,
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_registration_options(
            PasskeyRegistrationOptionsRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                capability="owner_admin",
                ceremony_id=_REGISTRATION_CEREMONY_ID,
            ),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        new_private_key = ec.generate_private_key(ec.SECP256R1())
        view = await service.verify_passkey_registration(
            PasskeyRegistrationRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                attestation=_registration_attestation(
                    private_key=new_private_key,
                    challenge=challenge,
                    credential_id=b"contract-reserved-registration",
                ),
            ),
            context,
        )

        assert view.credential_id == _REGISTRATION_CREDENTIAL_ID
        with migrated_database.engine.connect() as connection:
            challenge_row = connection.exec_driver_sql(
                "SELECT id,credential_id,binding_json FROM webauthn_challenges "
                "WHERE purpose='registration'",
            ).one()
            credential_row = connection.exec_driver_sql(
                "SELECT id,capability FROM webauthn_credentials WHERE id=?",
                (str(_REGISTRATION_CREDENTIAL_ID),),
            ).one()
            ownership_row = connection.exec_driver_sql(
                "SELECT state,closure_id,household_id,subject_id "
                "FROM installation_ownership WHERE singleton=1"
            ).one()
        assert challenge_row[0] == str(_REGISTRATION_CEREMONY_ID)
        assert challenge_row[1] == str(_REGISTRATION_CREDENTIAL_ID)
        assert challenge_row[2] == canonical_bytes(binding)
        assert tuple(credential_row) == (str(_REGISTRATION_CREDENTIAL_ID), "owner_admin")
        assert tuple(ownership_row) == (
            "closed_enrolled",
            str(_REGISTRATION_CREDENTIAL_ID),
            str(household_id),
            str(subject_id),
        )
    finally:
        await factory.aclose()


def _ownership_test_credential(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    household_id: UUID,
    subject_id: UUID,
    capability: OwnerCredentialCapability,
    credential_id: UUID,
    raw: bytes,
) -> WebAuthnCredentialRecord:
    return WebAuthnCredentialRecord(
        id=credential_id,
        household_id=household_id,
        subject_id=subject_id,
        capability=capability,
        credential_id_bytes=raw,
        credential_id_sha256=hashlib.sha256(raw).digest(),
        public_key_cose=_cose_p256_public_key(private_key),
        user_handle=_user_handle(household_id, subject_id),
        sign_count=0,
        transports=("internal",),
        rp_id=_RP_ID,
        origin=_ORIGIN,
        owner_generation=1,
        profile_version=1,
        credential_version=1,
        aaguid="00000000-0000-0000-0000-000000000000",
        attestation_format="none",
        device_type="single_device",
        backed_up=False,
        created_at=_NOW,
        last_used_at=None,
        revoked_at=None,
    )


@pytest.mark.parametrize("initial_state", ["unavailable", "eligible"])
async def test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity(
    migrated_database: Any,
    initial_state: str,
) -> None:
    engine = migrated_database.engine
    if initial_state == "eligible":
        with UnitOfWork(engine) as tx:
            seed_genesis_in_tx(tx, fixture_intent())
            tx.commit()
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(engine, private_key)
    record = _ownership_test_credential(
        private_key=private_key,
        household_id=household_id,
        subject_id=subject_id,
        capability="owner_admin",
        credential_id=_uuid(9980),
        raw=b"synthetic-atomic-new-owner-key",
    )
    with UnitOfWork(engine) as tx:
        before = ownership_row_in_tx(tx)
        assert before["state"] == initial_state
        credentials_before = tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT * FROM webauthn_credentials ORDER BY id"
            ).fetchall()
        )
        assert _insert_webauthn_credential(tx, record) is record
        changed = ownership_row_in_tx(tx)
        assert changed["state"] == "closed_enrolled"
        assert changed["revision"] == before["revision"] + 1
        assert changed["closure_id"] == str(record.id)
        assert changed["household_id"] == str(household_id)
        assert changed["subject_id"] == str(subject_id)
        assert changed["scope_json"] == before["scope_json"]
        assert changed["scope_sha256"] == before["scope_sha256"]
        tx.rollback()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert (
            tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT * FROM webauthn_credentials ORDER BY id"
                ).fetchall()
            )
            == credentials_before
        )
        assert (
            tx.exec_driver_sql(
                "SELECT 1 FROM webauthn_credentials WHERE id=?", (str(record.id),)
            ).first()
            is None
        )
        assert _insert_webauthn_credential(tx, record) is record
        first_terminal = ownership_row_in_tx(tx)
        assert first_terminal == changed
        tx.commit()

    raw_second = b"synthetic-atomic-second-owner-key"
    second = replace(
        record,
        id=_uuid(9981),
        credential_id_bytes=raw_second,
        credential_id_sha256=hashlib.sha256(raw_second).digest(),
    )
    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == first_terminal
        assert (
            tx.exec_driver_sql(
                "SELECT credential_id_bytes FROM webauthn_credentials WHERE id=?",
                (str(record.id),),
            ).scalar_one()
            == record.credential_id_bytes
        )
        assert _insert_webauthn_credential(tx, second) is second
        assert ownership_row_in_tx(tx) == first_terminal
        tx.commit()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == first_terminal
        assert first_terminal["closure_id"] == str(record.id)
        assert tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT id,capability,credential_id_bytes FROM webauthn_credentials "
                "WHERE id IN (?,?) ORDER BY id",
                (str(record.id), str(second.id)),
            ).fetchall()
        ) == (
            (str(record.id), "owner_admin", record.credential_id_bytes),
            (str(second.id), "owner_admin", second.credential_id_bytes),
        )


@pytest.mark.parametrize("capability", ["adult_self_consent", "profile_persona"])
async def test_canonical_nonowner_credential_preserves_eligible_ownership(
    migrated_database: Any,
    capability: OwnerCredentialCapability,
) -> None:
    engine = migrated_database.engine
    intent = fixture_intent()
    with UnitOfWork(engine) as tx:
        seed_genesis_in_tx(tx, intent)
        before = ownership_row_in_tx(tx)
        assert before["state"] == "eligible"
        assert before["revision"] == 1
        assert before["scope_json"] == intent.canonical().decode("utf-8")
        assert before["scope_sha256"] == intent.digest()
        tx.commit()

    # Fixture owner history is added only after the synthetic eligible scope.
    # This direct writer test makes no authentication-admission claim.
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(engine, private_key)
    record = _ownership_test_credential(
        private_key=private_key,
        household_id=household_id,
        subject_id=subject_id,
        capability=capability,
        credential_id=_uuid(9982),
        raw=f"synthetic-{capability}-key".encode("ascii"),
    )
    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert _insert_webauthn_credential(tx, record) is record
        assert ownership_row_in_tx(tx) == before
        tx.commit()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert tuple(
            tx.exec_driver_sql(
                "SELECT capability,credential_id_bytes,household_id,subject_id "
                "FROM webauthn_credentials WHERE id=?",
                (str(record.id),),
            ).one()
        ) == (
            capability,
            record.credential_id_bytes,
            str(household_id),
            str(subject_id),
        )


async def test_passkey_registration_rechecks_deadline_after_external_verification(
    migrated_database: Any,
) -> None:
    current_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        current_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9490)
    grant_id = _uuid(9491)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            resource_id=_REGISTRATION_CREDENTIAL_ID,
            ceremony_id=_REGISTRATION_CEREMONY_ID,
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    clock = _MutableClock()
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=clock,
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_registration_options(
            PasskeyRegistrationOptionsRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                capability="owner_admin",
                ceremony_id=_REGISTRATION_CEREMONY_ID,
            ),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        service._verifier = _RegistrationVerificationClockAdvance(  # noqa: SLF001
            service._verifier,  # noqa: SLF001
            clock,
        )

        with pytest.raises(PermissionError, match="webauthn_challenge_expired"):
            await service.verify_passkey_registration(
                PasskeyRegistrationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    attestation=_registration_attestation(
                        private_key=ec.generate_private_key(ec.SECP256R1()),
                        challenge=challenge,
                        credential_id=b"expired-registration-credential",
                    ),
                ),
                context,
            )

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE id=?",
                    (str(_REGISTRATION_CREDENTIAL_ID),),
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
                    (str(_REGISTRATION_CEREMONY_ID),),
                ).scalar_one()
                is None
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    (
        "binding_capability",
        "binding_ceremony_id",
        "committed_credential_id",
        "request_capability",
        "request_ceremony_id",
    ),
    (
        (
            "owner_admin",
            _REGISTRATION_CEREMONY_ID,
            _REGISTRATION_CREDENTIAL_ID,
            "profile_persona",
            _REGISTRATION_CEREMONY_ID,
        ),
        (
            "owner_admin",
            _REGISTRATION_CEREMONY_ID,
            _uuid(9485),
            "owner_admin",
            _REGISTRATION_CEREMONY_ID,
        ),
        (
            "owner_admin",
            _REGISTRATION_CEREMONY_ID,
            _REGISTRATION_CREDENTIAL_ID,
            "owner_admin",
            _uuid(9486),
        ),
    ),
    ids=("capability-swap", "credential-id-swap", "ceremony-id-swap"),
)
async def test_passkey_registration_rejects_contract_parameter_swaps_without_consuming_grant(
    migrated_database: Any,
    binding_capability: str,
    binding_ceremony_id: UUID,
    committed_credential_id: UUID,
    request_capability: str,
    request_ceremony_id: UUID,
) -> None:
    current_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        current_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9487)
    grant_id = _uuid(9488)
    binding = _credential_binding(
        principal,
        idempotency_key=idempotency_key,
        resource_id=_REGISTRATION_CREDENTIAL_ID,
        capability=binding_capability,
        ceremony_id=binding_ceremony_id,
        committed_credential_id=committed_credential_id,
    )
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        binding,
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    try:
        with pytest.raises(
            PermissionError,
            match="passkey_registration_action_binding_mismatch",
        ):
            await service.create_passkey_registration_options(
                PasskeyRegistrationOptionsRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    capability=cast(Any, request_capability),
                    ceremony_id=request_ceremony_id,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges WHERE purpose='registration'",
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    ("second_ceremony_id", "reason"),
    (
        (_REGISTRATION_CEREMONY_ID, "webauthn_registration_ceremony_replayed"),
        (_uuid(9495), "webauthn_registration_credential_reserved"),
    ),
    ids=("ceremony-replay", "credential-reservation-swap"),
)
async def test_passkey_registration_rejects_reserved_ids_before_grant_consumption(
    migrated_database: Any,
    second_ceremony_id: UUID,
    reason: str,
) -> None:
    current_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        current_private_key,
    )
    principal = _principal(household_id, subject_id)
    first_idempotency_key = _uuid(9489)
    second_idempotency_key = _uuid(9490)
    first_grant_id = _uuid(9491)
    second_grant_id = _uuid(9492)
    for idempotency_key, grant_id, challenge_id, ceremony_id in (
        (
            first_idempotency_key,
            first_grant_id,
            _uuid(9493),
            _REGISTRATION_CEREMONY_ID,
        ),
        (second_idempotency_key, second_grant_id, _uuid(9494), second_ceremony_id),
    ):
        _seed_admin_session_and_grant(
            migrated_database.engine,
            principal,
            _credential_binding(
                principal,
                idempotency_key=idempotency_key,
                resource_id=_REGISTRATION_CREDENTIAL_ID,
                ceremony_id=ceremony_id,
            ),
            grant_id=grant_id,
            challenge_id=challenge_id,
        )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, None)
    context = OwnerRequestContext(principal=principal)
    try:
        await service.create_passkey_registration_options(
            PasskeyRegistrationOptionsRequest(
                idempotency_key=first_idempotency_key,
                step_up_grant_id=first_grant_id,
                capability="owner_admin",
                ceremony_id=_REGISTRATION_CEREMONY_ID,
            ),
            context,
        )
        with pytest.raises(
            PermissionError,
            match=reason,
        ):
            await service.create_passkey_registration_options(
                PasskeyRegistrationOptionsRequest(
                    idempotency_key=second_idempotency_key,
                    step_up_grant_id=second_grant_id,
                    capability="owner_admin",
                    ceremony_id=second_ceremony_id,
                ),
                context,
            )

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(second_grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges "
                    "WHERE id=? AND purpose='registration'",
                    (str(_REGISTRATION_CEREMONY_ID),),
                ).scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_verify_rejects_other_admin_session(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    other_principal = cast(
        AdminSessionPrincipal,
        principal.model_copy(update={"admin_session_id": _uuid(9482)}),
    )
    idempotency_key = _uuid(9420)
    grant_id = _uuid(9421)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            session_id=_uuid(9422),
        ),
        grant_id=grant_id,
    )
    _seed_admin_session(migrated_database.engine, other_principal)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        options = await service.create_passkey_registration_options(
            PasskeyRegistrationOptionsRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                capability="owner_admin",
                ceremony_id=_REGISTRATION_CEREMONY_ID,
            ),
            OwnerRequestContext(principal=principal),
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))

        with pytest.raises(PermissionError, match="webauthn_registration_binding_mismatch"):
            await service.verify_passkey_registration(
                PasskeyRegistrationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    attestation=_registration_attestation(
                        private_key=ec.generate_private_key(ec.SECP256R1()),
                        challenge=challenge,
                        credential_id=b"registration-other-session",
                    ),
                ),
                OwnerRequestContext(principal=other_principal),
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_options_reject_mismatched_step_up_grant_binding(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9430)
    grant_id = _uuid(9431)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            action_name="credential.passkey.revoke",
            resource_id=_uuid(9403),
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
            await service.create_passkey_registration_options(
                PasskeyRegistrationOptionsRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    capability="owner_admin",
                    ceremony_id=_REGISTRATION_CEREMONY_ID,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges WHERE purpose='registration'"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_options_rechecks_limit_before_consuming_grant(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9470)
    grant_id = _uuid(9471)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            session_id=_uuid(9472),
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    service._verifier = _RegistrationOptionsRace(  # noqa: SLF001
        service._verifier,  # noqa: SLF001
        migrated_database.engine,
        passkey_private_key,
        household_id=household_id,
        subject_id=subject_id,
    )
    try:
        with pytest.raises(PermissionError, match="passkey_limit_reached"):
            await service.create_passkey_registration_options(
                PasskeyRegistrationOptionsRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    capability="owner_admin",
                    ceremony_id=_REGISTRATION_CEREMONY_ID,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges WHERE purpose='registration'"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE household_id=? "
                    "AND subject_id=? AND revoked_at IS NULL",
                    (str(household_id), str(subject_id)),
                ).scalar_one()
                == 32
            )
    finally:
        await factory.aclose()


async def test_passkey_registration_verify_rechecks_limit_before_final_insert(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9520)
    grant_id = _uuid(9521)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            session_id=_uuid(9522),
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    context = OwnerRequestContext(principal=principal)
    try:
        options = await service.create_passkey_registration_options(
            PasskeyRegistrationOptionsRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                capability="owner_admin",
                ceremony_id=_REGISTRATION_CEREMONY_ID,
            ),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        challenge = _unb64url(str(payload["challenge"]))
        _insert_extra_passkeys(
            migrated_database.engine,
            passkey_private_key,
            household_id=household_id,
            subject_id=subject_id,
            count=31,
            start=9530,
        )

        with pytest.raises(PermissionError, match="passkey_limit_reached"):
            await service.verify_passkey_registration(
                PasskeyRegistrationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    attestation=_registration_attestation(
                        private_key=ec.generate_private_key(ec.SECP256R1()),
                        challenge=challenge,
                        credential_id=b"registration-after-limit-race",
                    ),
                ),
                context,
            )

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE household_id=? "
                    "AND subject_id=? AND revoked_at IS NULL",
                    (str(household_id), str(subject_id)),
                ).scalar_one()
                == 32
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_challenges "
                    "WHERE purpose='registration' AND consumed_at IS NULL"
                ).scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


async def test_passkey_revoke_consumes_action_bound_step_up_grant_once(
    migrated_database: Any,
) -> None:
    fence = fence_installation(migrated_database.path, "restore", uuid4())
    marker_path = OwnershipStore(migrated_database.path).root / "closed.json"
    marker_before = marker_path.read_bytes()
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    _insert_extra_passkeys(
        migrated_database.engine,
        passkey_private_key,
        household_id=household_id,
        subject_id=subject_id,
        count=1,
        start=9550,
    )
    principal = _principal(household_id, subject_id)
    credential_id = _uuid(9403)
    idempotency_key = _uuid(9440)
    grant_id = _uuid(9441)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            action_name="credential.passkey.revoke",
            resource_id=credential_id,
            session_id=_uuid(9442),
        ),
        grant_id=grant_id,
    )
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO webauthn_session_authorities "
            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
            (str(principal.admin_session_id), str(credential_id), utc_storage(_NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO loopback_session_proofs "
            "(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,"
            "current_nonce_sha256,issued_at,nonce_issued_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,NULL)",
            (
                hashlib.sha256(b"derived-session-token").digest(),
                str(principal.admin_session_id),
                b'{"crv":"P-256","kty":"EC","x":"test","y":"test"}',
                hashlib.sha256(b"derived-session-nonce").digest(),
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    request = BoundMutationRequest(
        idempotency_key=idempotency_key,
        step_up_grant_id=grant_id,
    )
    try:
        await service.revoke_passkey(
            credential_id,
            request,
            OwnerRequestContext(principal=principal),
        )

        with migrated_database.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            ).scalar_one() == utc_storage(_NOW)
            assert connection.exec_driver_sql(
                "SELECT revoked_at FROM webauthn_credentials WHERE id=?",
                (str(credential_id),),
            ).scalar_one() == utc_storage(_NOW)
            assert (
                connection.exec_driver_sql(
                    "SELECT credential_version FROM webauthn_credentials WHERE id=?",
                    (str(credential_id),),
                ).scalar_one()
                == 2
            )
            assert connection.exec_driver_sql(
                "SELECT revoked_at FROM admin_sessions WHERE id=?",
                (str(principal.admin_session_id),),
            ).scalar_one() == utc_storage(_NOW)
            assert connection.exec_driver_sql(
                "SELECT revoked_at FROM loopback_session_proofs WHERE admin_session_id=?",
                (str(principal.admin_session_id),),
            ).scalar_one() == utc_storage(_NOW)
        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await service.revoke_passkey(
                credential_id,
                request,
                OwnerRequestContext(principal=principal),
            )
    finally:
        await factory.aclose()
    assert marker_path.read_bytes() == marker_before
    with OwnershipStore(migrated_database.path).locked() as store:
        assert store.require_fenced() == fence


async def test_passkey_revoke_rejects_last_current_owner_passkey_without_consuming_grant(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    credential_id = _uuid(9403)
    idempotency_key = _uuid(9560)
    grant_id = _uuid(9561)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            action_name="credential.passkey.revoke",
            resource_id=credential_id,
            session_id=_uuid(9562),
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        with pytest.raises(PermissionError, match="last_owner_passkey_required"):
            await service.revoke_passkey(
                credential_id,
                BoundMutationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT revoked_at FROM webauthn_credentials WHERE id=?",
                    (str(credential_id),),
                ).scalar_one()
                is None
            )
    finally:
        await factory.aclose()


async def test_passkey_revoke_rejects_mismatched_step_up_grant_binding(
    migrated_database: Any,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = _principal(household_id, subject_id)
    credential_id = _uuid(9403)
    idempotency_key = _uuid(9450)
    grant_id = _uuid(9451)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(principal, idempotency_key=idempotency_key),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=_Clock(),
        relying_party=WebAuthnRelyingParty(
            rp_id=_RP_ID,
            origin=_ORIGIN,
            rp_name="Tuntun Owner Console",
        ),
        local_authentication=None,
        binding_root=_BINDING_ROOT,
        binding_key_id=_BINDING_KEY_ID,
    )
    try:
        with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
            await service.revoke_passkey(
                credential_id,
                BoundMutationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT revoked_at FROM webauthn_credentials WHERE id=?",
                    (str(credential_id),),
                ).scalar_one()
                is None
            )
    finally:
        await factory.aclose()


async def test_owner_pin_step_up_uses_current_action_binding_and_memory_hard_pin(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = _principal(household_id, subject_id)
    prepared_mutation_id = _uuid(9601)
    binding = _prepared_action_binding(
        principal,
        session_id=_uuid(9602),
        idempotency_key=_uuid(9603),
    )
    _seed_prepared_action(
        migrated_database.engine,
        principal,
        binding,
        prepared_mutation_id=prepared_mutation_id,
        required_assurance=AssuranceLevel.PIN_VERIFIED,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    local_auth = _local_auth(factory)
    await LocalCredentialBootstrapService(local_auth).provision_credential(
        household_id=household_id,
        subject_id=subject_id,
        factor="pin",
        capability="owner_admin",
        secret="correct horse 9417",
    )
    service = _owner_service(factory, local_auth)
    try:
        result = await service.verify_pin(
            PinChallengeRequest(
                prepared_mutation_id=prepared_mutation_id,
                idempotency_key=binding.idempotency_key,
                pin="correct horse 9417",
            ),
            OwnerRequestContext(principal=principal),
        )

        with migrated_database.engine.connect() as connection:
            row = (
                connection.exec_driver_sql(
                    "SELECT assurance,assurance_source,binding_json,consumed_at "
                    "FROM authentication_grants WHERE id=?",
                    (str(result.step_up_grant_id),),
                )
                .mappings()
                .one()
            )
        assert row["assurance"] == "pin_verified"
        assert row["assurance_source"] == "pin"
        assert row["binding_json"] == canonical_bytes(binding)
        assert row["consumed_at"] is None
        assert result.expires_at == _NOW + timedelta(seconds=120)
    finally:
        await factory.aclose()


@pytest_asyncio.fixture
async def owner_prepared_issuance(
    migrated_database: Any,
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[Any, ...]]:
    household_id, subject_id = _seed_owner_and_passkey(
        migrated_database.engine, ec.generate_private_key(ec.SECP256R1())
    )
    principal = _principal(household_id, subject_id)
    prepared_id = _uuid(9691)
    admin_session_proposal = getattr(request, "param", "conversation") == "admin"
    binding = _prepared_action_binding(
        principal,
        session_id=principal.admin_session_id if admin_session_proposal else _uuid(9692),
        idempotency_key=_uuid(9693),
    )
    _seed_prepared_action(
        migrated_database.engine,
        principal,
        binding,
        prepared_mutation_id=prepared_id,
        admin_session_proposal=admin_session_proposal,
        required_assurance=AssuranceLevel.CONFIRMED,
    )
    factory = AsyncUnitOfWorkFactory(migrated_database.engine, owner_auth_repository_facades())
    clock = _MutableClock()
    local_auth = _local_auth(factory, clock)
    try:
        await LocalCredentialBootstrapService(local_auth).provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="pin",
            capability="owner_admin",
            secret="synthetic prepared action PIN",
        )
        yield factory, clock, local_auth, principal, prepared_id, binding
    finally:
        await factory.aclose()


async def _issue_owner_prepared_step_up(
    service: ProductionOwnerPasskeyAuthService,
    factor: str,
    principal: AdminSessionPrincipal,
    prepared_id: UUID,
    binding: ActionBinding,
) -> StepUpGrantView:
    if factor == "confirmation":
        return await service.confirm(
            PreparedMutationConfirmationRequest(
                prepared_mutation_id=prepared_id,
                idempotency_key=binding.idempotency_key,
                response="confirm",
            ),
            OwnerRequestContext(principal=principal),
        )
    return await service.verify_pin(
        PinChallengeRequest(
            prepared_mutation_id=prepared_id,
            idempotency_key=binding.idempotency_key,
            pin="synthetic prepared action PIN",
        ),
        OwnerRequestContext(principal=principal),
    )


def _owner_local_auth_counts(engine: sa.Engine) -> tuple[int, int]:
    with engine.connect() as connection:
        return (
            connection.exec_driver_sql("SELECT COUNT(*) FROM authentication_grants").scalar_one(),
            connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_challenges"
            ).scalar_one(),
        )


@pytest.mark.parametrize(
    ("factor", "required"),
    [
        ("confirmation", AssuranceLevel.PASSKEY_VERIFIED),
        ("pin", AssuranceLevel.PASSKEY_VERIFIED),
        ("confirmation", AssuranceLevel.PIN_VERIFIED),
        ("passkey", AssuranceLevel.RECOVERY_VERIFIED),
    ],
)
async def test_owner_prepared_issuance_rejects_factor_below_stored_floor(
    migrated_database: Any,
    owner_prepared_issuance: tuple[Any, ...],
    factor: str,
    required: AssuranceLevel,
) -> None:
    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE action_proposals SET required_assurance=? WHERE id=?",
            (required.value, str(binding.proposal_id)),
        )
    before = _owner_local_auth_counts(migrated_database.engine)
    with migrated_database.engine.connect() as connection:
        webauthn_before = connection.exec_driver_sql(
            "SELECT COUNT(*) FROM webauthn_challenges"
        ).scalar_one()
    service = _owner_service(factory, auth, clock)
    with pytest.raises(PermissionError, match=f"^{required.value}_assurance_required$"):
        if factor == "passkey":
            await service.create_passkey_options(
                BoundActionRequest(
                    prepared_mutation_id=prepared_id,
                    idempotency_key=binding.idempotency_key,
                ),
                OwnerRequestContext(principal=principal),
            )
        else:
            await _issue_owner_prepared_step_up(service, factor, principal, prepared_id, binding)
    assert _owner_local_auth_counts(migrated_database.engine) == before
    with migrated_database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql("SELECT COUNT(*) FROM webauthn_challenges").scalar_one()
            == webauthn_before
        )


@pytest.mark.parametrize("factor", ["confirmation", "pin"])
@pytest.mark.parametrize(
    ("created_offset", "expires_offset", "expected_error"),
    [
        (1, 120, "prepared_mutation_not_yet_active"),
        (-120, -1, "prepared_mutation_expired"),
        (-120, 0, "prepared_mutation_expired"),
    ],
    ids=["future", "expired-open", "exact-expiry"],
)
async def test_owner_prepared_issuance_rejects_inactive_preparation_at_entry(
    migrated_database: Any,
    owner_prepared_issuance: tuple[Any, ...],
    factor: str,
    created_offset: int,
    expires_offset: int,
    expected_error: str,
) -> None:
    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE prepared_mutations SET created_at=?,expires_at=? WHERE id=?",
            (
                utc_storage(_NOW + timedelta(seconds=created_offset)),
                utc_storage(_NOW + timedelta(seconds=expires_offset)),
                str(prepared_id),
            ),
        )
    before = _owner_local_auth_counts(migrated_database.engine)
    with pytest.raises(PermissionError, match=expected_error):
        await _issue_owner_prepared_step_up(
            _owner_service(factory, auth, clock), factor, principal, prepared_id, binding
        )
    assert _owner_local_auth_counts(migrated_database.engine) == before


@pytest.mark.parametrize("factor", ["confirmation", "pin"])
@pytest.mark.parametrize("owner_prepared_issuance", ["conversation", "admin"], indirect=True)
async def test_owner_prepared_issuance_accepts_current_exact_preparation(
    migrated_database: Any,
    owner_prepared_issuance: tuple[Any, ...],
    factor: str,
) -> None:
    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
    result = await _issue_owner_prepared_step_up(
        _owner_service(factory, auth, clock), factor, principal, prepared_id, binding
    )
    with migrated_database.engine.connect() as connection:
        row = (
            connection.exec_driver_sql(
                "SELECT assurance,assurance_source,binding_json,consumed_at "
                "FROM authentication_grants WHERE id=?",
                (str(result.step_up_grant_id),),
            )
            .mappings()
            .one()
        )
    assert row["assurance"] == ("confirmed" if factor == "confirmation" else "pin_verified")
    assert row["assurance_source"] == (
        "explicit_confirmation" if factor == "confirmation" else "pin"
    )
    assert row["binding_json"] == canonical_bytes(binding)
    assert row["consumed_at"] is None
    assert _owner_local_auth_counts(migrated_database.engine) == (1, 1)


@pytest.mark.parametrize("factor", ["confirmation", "pin"])
@pytest.mark.parametrize(
    ("change", "expected_error"),
    [
        ("expiry", "prepared_mutation_expired"),
        ("state", "prepared_mutation_required"),
        ("proposal", "prepared_mutation_scope_conflict"),
        ("authority", "prepared_mutation_scope_conflict"),
        ("binding", "prepared_mutation_scope_conflict"),
        ("session", "current_owner_authority_required"),
    ],
)
async def test_owner_prepared_issuance_revalidates_after_final_uow_lock(
    migrated_database: Any,
    owner_prepared_issuance: tuple[Any, ...],
    monkeypatch: pytest.MonkeyPatch,
    factor: str,
    change: str,
    expected_error: str,
) -> None:
    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
    # Keep the local challenge valid when only the shorter preparation expires.
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE prepared_mutations SET expires_at=? WHERE id=?",
            (utc_storage(_NOW + timedelta(seconds=30)), str(prepared_id)),
        )
    original_verification = auth._verification_outside_transaction
    final_lock_held = asyncio.Event()
    held = False

    async def verify_then_hold_lock(snapshot: Any, response: Any) -> Any:
        nonlocal held
        verification = await original_verification(snapshot, response)
        await factory._transaction_lock.acquire()
        held = True
        final_lock_held.set()
        return verification

    monkeypatch.setattr(auth, "_verification_outside_transaction", verify_then_hold_lock)
    task = asyncio.create_task(
        _issue_owner_prepared_step_up(
            _owner_service(factory, auth, clock), factor, principal, prepared_id, binding
        )
    )
    try:
        await asyncio.wait_for(final_lock_held.wait(), timeout=5)
        if change == "expiry":
            clock.advance(timedelta(seconds=30))
        else:
            with migrated_database.engine.begin() as connection:
                if change == "state":
                    connection.exec_driver_sql(
                        "UPDATE prepared_mutations SET state='expired' WHERE id=?",
                        (str(prepared_id),),
                    )
                elif change == "session":
                    connection.exec_driver_sql(
                        "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                        (utc_storage(_NOW), str(principal.admin_session_id)),
                    )
                elif change == "authority":
                    connection.exec_driver_sql(
                        "UPDATE prepared_mutations SET owner_generation=2 WHERE id=?",
                        (str(prepared_id),),
                    )
                elif change == "binding":
                    connection.exec_driver_sql(
                        "UPDATE action_proposals SET policy_version='changed' WHERE id=?",
                        (str(binding.proposal_id),),
                    )
                else:
                    columns = [
                        row[1]
                        for row in connection.exec_driver_sql("PRAGMA table_info(action_proposals)")
                    ]
                    selected = [
                        "?" if name in {"id", "idempotency_key"} else name for name in columns
                    ]
                    connection.exec_driver_sql(
                        f"INSERT INTO action_proposals ({','.join(columns)}) "
                        f"SELECT {','.join(selected)} FROM action_proposals WHERE id=?",
                        (str(_uuid(9694)), str(_uuid(9695)), str(binding.proposal_id)),
                    )
                    connection.exec_driver_sql(
                        "UPDATE prepared_mutations SET proposal_id=? WHERE id=?",
                        (str(_uuid(9694)), str(prepared_id)),
                    )
        factory._transaction_lock.release()
        held = False
        with pytest.raises(PermissionError, match=expected_error):
            await task
        assert _owner_local_auth_counts(migrated_database.engine) == (0, 1)
    finally:
        if held:
            factory._transaction_lock.release()
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def test_owner_prepared_issuance_revalidates_expiry_after_pin_kdf(
    migrated_database: Any,
    owner_prepared_issuance: tuple[Any, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE prepared_mutations SET expires_at=? WHERE id=?",
            (utc_storage(_NOW + timedelta(seconds=30)), str(prepared_id)),
        )
    original_verify = auth._verify_credential_response

    def verify_and_advance(credential: Any, response: str) -> Any:
        assert not factory._transaction_lock.locked()
        result = original_verify(credential, response)
        clock.advance(timedelta(seconds=30))
        return result

    monkeypatch.setattr(auth, "_verify_credential_response", verify_and_advance)
    with pytest.raises(PermissionError, match="prepared_mutation_expired"):
        await _issue_owner_prepared_step_up(
            _owner_service(factory, auth, clock), "pin", principal, prepared_id, binding
        )
    assert _owner_local_auth_counts(migrated_database.engine) == (0, 1)


async def test_owner_can_set_and_rotate_pin_only_with_exact_passkey_grant(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9610)
    grant_id = _uuid(9611)
    binding = _credential_binding(
        principal,
        idempotency_key=idempotency_key,
        action_name="credential.pin.change",
    )
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        binding,
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    local_auth = _local_auth(factory)
    service = _owner_service(factory, local_auth)
    try:
        status = await service.set_pin(
            PinSetRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
                pin="family pin 8642",
            ),
            OwnerRequestContext(principal=principal),
        )

        assert type(status) is CredentialStatusView
        assert status == CredentialStatusView(
            pin_configured=True,
            passkey_count=1,
            recovery_codes_remaining=0,
        )
        with migrated_database.engine.connect() as connection:
            row = (
                connection.exec_driver_sql(
                    "SELECT verifier_scheme,verifier_salt,verifier_hmac,version,active "
                    "FROM auth_credentials WHERE household_id=? AND subject_id=? "
                    "AND factor='pin'",
                    (str(household_id), str(subject_id)),
                )
                .mappings()
                .one()
            )
            consumed_at = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            ).scalar_one()
        assert row["verifier_scheme"] == "argon2id-v1$m=65536,t=3,p=1"
        assert len(row["verifier_salt"]) == 16
        assert len(row["verifier_hmac"]) == 32
        assert row["verifier_hmac"] != b"family pin 8642"
        assert (row["version"], row["active"]) == (1, 1)
        assert consumed_at == utc_storage(_NOW)

        with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
            await service.set_pin(
                PinSetRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    pin="replacement pin 1357",
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM auth_credentials WHERE factor='pin' AND active=1"
                ).scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


async def test_owner_pin_rotation_rechecks_authority_after_memory_hard_preparation(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9615)
    grant_id = _uuid(9616)
    binding = _credential_binding(
        principal,
        idempotency_key=idempotency_key,
        action_name="credential.pin.change",
    )
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        binding,
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    local_auth = _local_auth(factory)
    prepare = local_auth._prepare_local_credentials  # noqa: SLF001

    def prepare_after_profile_change(*args: Any) -> Any:
        prepared = prepare(*args)
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET version=version+1,updated_at=? WHERE id=?",
                (utc_storage(_NOW), str(subject_id)),
            )
        return prepared

    monkeypatch.setattr(local_auth, "_prepare_local_credentials", prepare_after_profile_change)
    service = _owner_service(factory, local_auth)
    try:
        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await service.set_pin(
                PinSetRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    pin="never installed 2468",
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM auth_credentials WHERE factor='pin'"
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


async def test_owner_pin_rotation_rejects_other_credential_action_without_side_effects(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9617)
    grant_id = _uuid(9618)
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        _credential_binding(
            principal,
            idempotency_key=idempotency_key,
            action_name="credential.passkey.add",
        ),
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, _local_auth(factory))
    try:
        with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
            await service.set_pin(
                PinSetRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                    pin="never installed 9753",
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).scalar_one()
                is None
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM auth_credentials WHERE factor='pin'"
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


async def test_owner_recovery_rotation_returns_once_and_persists_only_argon2id_verifiers(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = _principal(household_id, subject_id)
    idempotency_key = _uuid(9620)
    grant_id = _uuid(9621)
    binding = _credential_binding(
        principal,
        idempotency_key=idempotency_key,
        action_name="credential.recovery.rotate",
    )
    _seed_admin_session_and_grant(
        migrated_database.engine,
        principal,
        binding,
        grant_id=grant_id,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    service = _owner_service(factory, _local_auth(factory))
    try:
        result = await service.rotate_recovery_codes(
            BoundMutationRequest(
                idempotency_key=idempotency_key,
                step_up_grant_id=grant_id,
            ),
            OwnerRequestContext(principal=principal),
        )

        assert type(result) is OneTimeRecoveryCodesView
        assert len(result.recovery_codes) == 10
        assert len(set(result.recovery_codes)) == 10
        assert all(len(code.encode("ascii")) >= 24 for code in result.recovery_codes)
        with migrated_database.engine.connect() as connection:
            rows = (
                connection.exec_driver_sql(
                    "SELECT verifier_scheme,verifier_salt,verifier_hmac,active,version "
                    "FROM auth_credentials WHERE household_id=? AND subject_id=? "
                    "AND factor='recovery' ORDER BY version",
                    (str(household_id), str(subject_id)),
                )
                .mappings()
                .all()
            )
            consumed_at = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            ).scalar_one()
        assert len(rows) == 10
        assert all(row["verifier_scheme"] == "argon2id-v1$m=65536,t=3,p=1" for row in rows)
        assert all(len(row["verifier_salt"]) == 16 for row in rows)
        assert all(len(row["verifier_hmac"]) == 32 for row in rows)
        assert all(
            (row["active"], row["version"]) == (1, index) for index, row in enumerate(rows, 1)
        )
        assert all(
            row["verifier_hmac"] != code.encode("ascii")
            for row, code in zip(rows, result.recovery_codes, strict=True)
        )
        assert consumed_at == utc_storage(_NOW)

        with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
            await service.rotate_recovery_codes(
                BoundMutationRequest(
                    idempotency_key=idempotency_key,
                    step_up_grant_id=grant_id,
                ),
                OwnerRequestContext(principal=principal),
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM auth_credentials WHERE factor='recovery' AND active=1"
                ).scalar_one()
                == 10
            )
    finally:
        await factory.aclose()


class _RetentionDatabase:
    def __init__(self, custody):
        self.custody = custody
        self.factory = custody["factory"]

    @property
    def engine(self):
        require_owner_observation(self.custody)
        return self.custody["engine"]

    def connection(self, *, commit=False):
        return owner_sync_connection(self.custody, commit=commit)


@asynccontextmanager
async def _retention_database_at(tmp_path):
    private = Path(os.path.realpath(tmp_path)) / "owner-challenge-retention"
    private.mkdir(mode=0o700)
    path = private / "retention.db"
    custody = new_owner_custody(path)
    primary = None
    try:
        engine = create_sqlcipher_engine(path, bytes(range(32)))
        observe_owner_engine(custody, engine)
        config = Config("apps/core/alembic.ini")
        config.attributes["sqlcipher_path"] = path
        config.attributes["sqlcipher_key"] = bytes(range(32))
        # The supported supplied-connection path creates no hidden Alembic engine.
        # Shared capture already roots this native before initialization starts.
        with owner_sync_connection(custody) as connection:
            config.attributes["sqlalchemy_connection"] = connection
            try:
                command.upgrade(config, "0026_owner_lockout_transaction")
            finally:
                config.attributes.pop("sqlalchemy_connection", None)
        factory = AsyncUnitOfWorkFactory(engine, owner_auth_repository_facades())
        assert custody["factory"] is factory and custody["factory_initialized"]
        yield _RetentionDatabase(custody)
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_owner_custody(custody, primary)


_LOCKOUT_RETENTION_TABLES = (
    "owner_lockout_runs",
    "owner_lockout_login_evidence",
    "owner_lockout_qualifications",
)


def _retention_insert(connection: Any, table: str, row: dict[str, Any]) -> None:
    # All identifiers come from authored test constants, not application input.
    assert table.replace("_", "").isalnum()
    assert all(name.replace("_", "").isalnum() for name in row)
    connection.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})",
        tuple(row.values()),
    )


def _retention_rows(connection: Any) -> dict[str, tuple[tuple[Any, ...], ...]]:
    return {
        table: tuple(
            sorted(
                (tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}")),
                key=repr,
            )
        )
        for table in _LOCKOUT_RETENTION_TABLES
    }


def _seed_retained_challenges(
    database: _RetentionDatabase, household_id: UUID, subject_id: UUID, family: str
) -> tuple[set[str], set[str], dict[str, tuple[tuple[Any, ...], ...]]]:
    principal = _principal(household_id, subject_id)
    _seed_admin_session(database.engine, principal, custody=database.custody)
    with database.connection(commit=True) as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert (
            connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
            == "0026_owner_lockout_transaction"
        )
        original = dict(
            connection.exec_driver_sql("SELECT * FROM webauthn_challenges").mappings().one()
        )
        run_id = str(_uuid(97000))
        recovery_id = str(_uuid(97001))
        candidate_id = str(_uuid(97002))
        recovery = dict(original)
        recovery.update(
            id=recovery_id,
            purpose="owner_recovery",
            challenge_bytes=b"r" * 32,
            challenge_sha256=hashlib.sha256(b"r" * 32).digest(),
            subject_id=str(subject_id),
            credential_id=candidate_id,
            idempotency_key=str(_uuid(97003)),
            binding_json=b"{}",
            binding_hmac_key_id="schema-retention",
            binding_hmac=b"h" * 32,
            expires_at=utc_storage(_NOW + timedelta(seconds=119)),
        )
        _retention_insert(connection, "webauthn_challenges", recovery)
        _retention_insert(
            connection,
            "owner_lockout_runs",
            dict(
                id=run_id,
                idempotency_key=str(_uuid(97004)),
                installation_epoch_id=str(_uuid(97005)),
                household_id=str(household_id),
                owner_subject_id=str(subject_id),
                owner_generation=1,
                profile_version=1,
                subject_authority_generation=1,
                recovery_generation_before=1,
                recovery_generation_after=2,
                browser_proof_key_sha256=b"p" * 32,
                reserved_credential_id=candidate_id,
                registration_challenge_id=recovery_id,
                reservation_json=b"{}",
                candidate_json=None,
                binding_json=None,
                recovery_grant_id=None,
                factor_evidence_json=None,
                replacement_evidence_json=None,
                state="reserved",
                revision=1,
                created_at=utc_storage(_NOW),
                expires_at=utc_storage(_NOW + timedelta(seconds=119)),
                updated_at=utc_storage(_NOW),
                closed_at=None,
                close_reason=None,
                integrity_key_id="schema-retention",
                integrity_hmac=b"h" * 32,
            ),
        )
        retained = {recovery_id}
        unreferenced: set[str] = set()
        if family == "run":
            unreferenced.add(str(original["id"]))
        elif family == "login":
            retained.add(str(original["id"]))
            _retention_insert(
                connection,
                "owner_lockout_login_evidence",
                dict(
                    admin_session_id=str(principal.admin_session_id),
                    run_id=run_id,
                    login_challenge_id=original["id"],
                    session_proof_key_sha256=b"s" * 32,
                    authenticated_at=utc_storage(_NOW),
                    evidence_json=b"{}",
                    integrity_key_id="schema-retention",
                    integrity_hmac=b"h" * 32,
                ),
            )
        else:
            assert family == "qualification"
            retained.add(str(original["id"]))
            _retention_insert(
                connection,
                "owner_lockout_qualifications",
                dict(
                    id=str(_uuid(97006)),
                    run_id=run_id,
                    installation_epoch_id=str(_uuid(97005)),
                    household_id=str(household_id),
                    owner_subject_id=str(subject_id),
                    recovery_generation=2,
                    replacement_credential_id=str(_uuid(9403)),
                    login_challenge_id=original["id"],
                    login_admin_session_id=str(principal.admin_session_id),
                    qualified_at=utc_storage(_NOW),
                    receipt_json=b"{}",
                    integrity_key_id="schema-retention",
                    integrity_hmac=b"h" * 32,
                ),
            )
        # 65 removable rows: the unchanged production bound is 64. Retained
        # rows expire first, so selecting before exclusion loses batch capacity.
        for number in range(65 - len(unreferenced)):
            row = dict(original)
            identifier = str(_uuid(98000 + number))
            payload = number.to_bytes(32, "big")
            row.update(
                id=identifier,
                challenge_bytes=payload,
                challenge_sha256=hashlib.sha256(payload).digest(),
                expires_at=utc_storage(_NOW + timedelta(seconds=121)),
            )
            _retention_insert(connection, "webauthn_challenges", row)
            unreferenced.add(identifier)
        assert len(unreferenced) == 65
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        return retained, unreferenced, _retention_rows(connection)


@pytest.mark.parametrize("family", ("run", "login", "qualification"))
async def test_normal_options_preserve_expired_lockout_challenges_and_bound_pruning(
    tmp_path: Path, family: str
) -> None:
    async with _retention_database_at(tmp_path) as database:
        household_id, subject_id = _seed_owner_and_passkey(
            database.engine,
            ec.generate_private_key(ec.SECP256R1()),
            custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        await service.create_passkey_options(PasskeyOptionsRequest())
        retained, removable, evidence_before = _seed_retained_challenges(
            database, household_id, subject_id, family
        )
        with database.connection() as connection:
            challenge_before = {
                str(row["id"]): dict(row)
                for row in connection.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges"
                ).mappings()
            }
        clock.advance(timedelta(seconds=122))
        for remaining_count in (1, 0):
            result = await service.create_passkey_options(PasskeyOptionsRequest())
            assert type(result) is PasskeyOptionsView
            assert result.expires_at == clock.now() + timedelta(seconds=120)
            payload = json.loads(base64.b64decode(result.public_key_options_json_b64))
            digest = hashlib.sha256(_unb64url(str(payload["challenge"]))).digest()
            with database.connection() as connection:
                after = {
                    str(row["id"]): dict(row)
                    for row in connection.exec_driver_sql(
                        "SELECT * FROM webauthn_challenges"
                    ).mappings()
                }
                assert {key: after[key] for key in retained} == {
                    key: challenge_before[key] for key in retained
                }
                assert len(removable & after.keys()) == remaining_count
                assert _retention_rows(connection) == evidence_before
                fresh = [row for row in after.values() if row["challenge_sha256"] == digest]
                assert len(fresh) == 1
                assert fresh[0]["purpose"] == "login"
                assert fresh[0]["consumed_at"] is None
                assert fresh[0]["issued_at"] == utc_storage(clock.now())
                assert fresh[0]["expires_at"] == utc_storage(result.expires_at)
                assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        with database.connection() as connection:
            assert (
                connection.exec_driver_sql("SELECT COUNT(*) FROM webauthn_challenges").scalar_one()
                == len(retained) + 2
            )


@pytest.mark.parametrize("missing", _LOCKOUT_RETENTION_TABLES)
async def test_current_head_options_do_not_bypass_missing_retention_schema(
    tmp_path: Path, missing: str
) -> None:
    async with _retention_database_at(tmp_path) as database:
        _seed_owner_and_passkey(
            database.engine,
            ec.generate_private_key(ec.SECP256R1()),
            custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=122))
        with database.connection(commit=True) as connection:
            assert missing in _LOCKOUT_RETENTION_TABLES
            connection.exec_driver_sql(f"DROP TABLE {missing}")
            before = connection.exec_driver_sql(
                "SELECT * FROM webauthn_challenges ORDER BY id"
            ).fetchall()
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0026_owner_lockout_transaction"
            )
        with pytest.raises(sa.exc.OperationalError, match="no such table"):
            await service.create_passkey_options(PasskeyOptionsRequest())
        with database.connection() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges ORDER BY id"
                ).fetchall()
                == before
            )
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0026_owner_lockout_transaction"
            )
        # Rate admission is a separate transaction; no assertion falsely claims
        # all application tables were unchanged by the failed options request.
