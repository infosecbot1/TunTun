from __future__ import annotations

import asyncio
import importlib
import os
import threading
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.foundation_0001 import FOUNDATION_0001_METADATA
from tuntun_core.services.auth import local as local_auth_module
from tuntun_core.services.auth.local import (
    _ARGON2ID_CAPACITY_REASON,
    _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS,
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
    _CredentialState,
    _CredentialVerification,
    _parse_argon2id_scheme,
    _VerificationSnapshot,
)
from tuntun_core.services.data_lifecycle.export import profile_delete_parameters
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
    build_test_local_authentication,
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)

_OWNER_PASSKEY_SECRET = "owner-passkey-fixture-0123456789abcdef0123456789abcdef"
_GUARDIAN_PASSKEY_SECRET = "guardian-passkey-fixture-0123456789abcdef0123456789ab"
_CURRENT_ARGON2ID_SCHEME = "argon2id-v1$m=65536,t=3,p=1"
_WEAK_ARGON2ID_SCHEME = "argon2id-v1$m=32768,t=2,p=1"
_LEGACY_SCRYPT_SCHEME = "scrypt-sha256-v1"


def test_authentication_migration_installs_local_auth_tables(
    migrated_sqlcipher_engine,
) -> None:
    with migrated_sqlcipher_engine.engine.connect() as connection:
        tables = set(sa.inspect(connection).get_table_names())
        assert {
            "auth_credentials",
            "authentication_challenges",
            "authentication_grants",
            "admin_sessions",
        } <= tables
        credential_checks = {
            item["sqltext"]
            for item in sa.inspect(connection).get_check_constraints("auth_credentials")
        }
        credential_columns = {
            column["name"] for column in sa.inspect(connection).get_columns("auth_credentials")
        }
        grant_columns = {
            column["name"]: column
            for column in sa.inspect(connection).get_columns("authentication_grants")
        }
        grant_checks = {
            item["sqltext"]
            for item in sa.inspect(connection).get_check_constraints("authentication_grants")
        }
        session_checks = {
            item["sqltext"]
            for item in sa.inspect(connection).get_check_constraints("admin_sessions")
        }

    assert "factor IN ('pin','passkey','recovery')" in credential_checks
    assert {
        "verifier_scheme",
        "verifier_salt",
        "failed_attempts",
        "throttle_until",
        "last_failed_at",
    } <= credential_columns
    assert grant_columns["subject_authority_generation"]["nullable"] is False
    assert any(
        "hmac-sha256" in check and "scrypt-sha256-v1" in check and "argon2id-v1" in check
        for check in credential_checks
    )
    assert "failed_attempts >= 0 AND failed_attempts <= 20" in credential_checks
    assert (
        "typeof(subject_authority_generation)='integer' AND subject_authority_generation >= 1"
    ) in grant_checks
    assert "access_mode IN ('loopback')" in session_checks


@pytest.mark.asyncio
async def test_local_passkey_grant_is_exact_expiring_and_single_use(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        assert auth.__class__.__name__ == "LocalAuthenticationService"
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )

        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )

        async with uow_factory() as uow:
            context = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()

        assert context.subject_id == owner_id
        assert context.binding == binding
        assert context.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert context.assurance_source == "passkey"
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_grant_persists_current_subject_generation_at_issuance(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    (
        uow_factory,
        auth,
        owner_id,
        now,
        _binding_value,
        challenge,
    ) = await _start_confirmed_timer_challenge(migrated_sqlcipher_engine, clock)
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET authority_generation=2,version=2,updated_at=? WHERE id=?",
                (utc_storage(now), str(owner_id)),
            )

        grant = await _verify_confirmed_grant(auth, challenge, now)

        with migrated_sqlcipher_engine.engine.connect() as connection:
            stored_generation = connection.exec_driver_sql(
                "SELECT subject_authority_generation FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
        assert stored_generation == 2
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_grant_issuance_rejects_inactive_subject_without_verifying_challenge(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    (
        uow_factory,
        auth,
        owner_id,
        now,
        _binding_value,
        challenge,
    ) = await _start_confirmed_timer_challenge(migrated_sqlcipher_engine, clock)
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=?,updated_at=? WHERE id=?",
                (utc_storage(now), utc_storage(now), str(owner_id)),
            )

        with pytest.raises(PermissionError, match="current_subject_authority_required"):
            await _verify_confirmed_grant(auth, challenge, now)

        with migrated_sqlcipher_engine.engine.connect() as connection:
            challenge_state = connection.exec_driver_sql(
                "SELECT state FROM authentication_challenges WHERE id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
            grant_count = connection.exec_driver_sql(
                "SELECT count(*) FROM authentication_grants WHERE challenge_id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
        assert challenge_state == "open"
        assert grant_count == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_consumed_grant_context_can_be_recovered_after_grant_expiry(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="timer.create",
            resource_type="timer",
            resource_id=uuid4(),
            parameters={"duration_seconds": 60, "label": "tea"},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="CONFIRM",
                occurred_at=now,
            )
        )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_not_consumed"):
                await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            context = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()

        clock.advance(seconds=121)
        async with uow_factory() as uow:
            recovered = await auth.require_consumed_context_in_uow(
                uow,
                grant.grant_id,
                binding,
            )
            await uow.rollback()

        assert recovered == context
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "consumed_at_from_window",
    (
        lambda issued_at, _expires_at: issued_at - timedelta(microseconds=1),
        lambda _issued_at, expires_at: expires_at,
        lambda _issued_at, expires_at: expires_at + timedelta(microseconds=1),
    ),
    ids=("before-issued-at", "at-expires-at", "after-expires-at"),
)
async def test_consumed_grant_context_rejects_consumption_outside_issuance_window(
    migrated_sqlcipher_engine,
    clock,
    consumed_at_from_window: Callable[[datetime, datetime], datetime],
) -> None:
    uow_factory, auth, _owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        with migrated_sqlcipher_engine.engine.begin() as connection:
            issued_at, expires_at = connection.exec_driver_sql(
                "SELECT issued_at,expires_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).one()
            invalid_consumed_at = consumed_at_from_window(
                datetime.fromisoformat(str(issued_at).replace("Z", "+00:00")),
                datetime.fromisoformat(str(expires_at).replace("Z", "+00:00")),
            )
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET consumed_at=? WHERE id=?",
                (utc_storage(invalid_consumed_at), str(grant.grant_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_time_bounds_invalid"):
                await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_consume_rejects_grant_before_issuance(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    uow_factory, auth, _owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET issued_at=? WHERE id=?",
                (utc_storage(now + timedelta(seconds=1)), str(grant.grant_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_not_yet_valid"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()

        with migrated_sqlcipher_engine.engine.connect() as connection:
            consumed_at = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
        assert consumed_at is None
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_rejects_invalid_persisted_grant_issuance_window(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    uow_factory, auth, _owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET issued_at=expires_at WHERE id=?",
                (str(grant.grant_id),),
            )
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_time_bounds_invalid"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_consume_rejects_stale_subject_generation(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    uow_factory, auth, owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET authority_generation=authority_generation+1,"
                "version=version+1,updated_at=? WHERE id=?",
                (utc_storage(now), str(owner_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()

        with migrated_sqlcipher_engine.engine.connect() as connection:
            consumed_at = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
        assert consumed_at is None
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_consumed_context_rejects_stale_subject_generation(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    uow_factory, auth, owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)

        async with uow_factory() as uow:
            await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET authority_generation=authority_generation+1,"
                "version=version+1,updated_at=? WHERE id=?",
                (utc_storage(now), str(owner_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("consume", "recover"))
async def test_local_auth_grants_reject_inactive_subject_generation(
    migrated_sqlcipher_engine,
    clock,
    mode: str,
) -> None:
    uow_factory, auth, owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        if mode == "recover":
            async with uow_factory() as uow:
                await auth.consume_in_uow(uow, grant.grant_id, binding)
                await uow.commit()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=?,updated_at=? WHERE id=?",
                (utc_storage(now), utc_storage(now), str(owner_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                if mode == "consume":
                    await auth.consume_in_uow(uow, grant.grant_id, binding)
                else:
                    await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("consume", "recover"))
@pytest.mark.parametrize("stored_generation", (0, "generation-two"))
async def test_local_auth_grants_reject_invalid_persisted_generation(
    migrated_sqlcipher_engine,
    clock,
    mode: str,
    stored_generation: object,
) -> None:
    uow_factory, auth, _owner_id, now, binding, challenge = await _start_confirmed_timer_challenge(
        migrated_sqlcipher_engine, clock
    )
    try:
        grant = await _verify_confirmed_grant(auth, challenge, now)
        if mode == "recover":
            async with uow_factory() as uow:
                await auth.consume_in_uow(uow, grant.grant_id, binding)
                await uow.commit()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET subject_authority_generation=? WHERE id=?",
                (stored_generation, str(grant.grant_id)),
            )
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                if mode == "consume":
                    await auth.consume_in_uow(uow, grant.grant_id, binding)
                else:
                    await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_recovers_consumed_self_delete_context_after_exact_revocation(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="profile.delete",
            resource_type="profile",
            resource_id=owner_id,
            parameters=profile_delete_parameters(profile_id=owner_id, expected_version=1),
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        async with uow_factory() as uow:
            consumed = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,authority_generation=2,version=2,"
                "revoked_at=?,updated_at=? WHERE id=?",
                (utc_storage(now), utc_storage(now), str(owner_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            recovered = await auth.require_consumed_self_delete_context_after_revocation_in_uow(
                uow,
                grant.grant_id,
                binding,
            )
            await uow.rollback()
    finally:
        await uow_factory.aclose()

    assert recovered == consumed


@pytest.mark.asyncio
async def test_local_auth_self_delete_recovery_rejects_different_profile_delete(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    target_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="profile.delete",
            resource_type="profile",
            resource_id=target_id,
            parameters=profile_delete_parameters(profile_id=target_id, expected_version=1),
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        async with uow_factory() as uow:
            await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,authority_generation=2,version=2,"
                "revoked_at=?,updated_at=? WHERE id=?",
                (utc_storage(now), utc_storage(now), str(owner_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                await auth.require_consumed_self_delete_context_after_revocation_in_uow(
                    uow,
                    grant.grant_id,
                    binding,
                )
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_owner_admin_session_consumes_passkey_grant_on_loopback_only(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback", "expected_access_version": 1},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )

        with pytest.raises(PermissionError, match="local_admin_access_mode_required"):
            await auth.open_local_admin_session(
                grant.grant_id,
                binding,
                access_mode="lan_https",
            )

        principal = await auth.open_local_admin_session(
            grant.grant_id,
            binding,
            access_mode="loopback",
        )

        assert principal.household_id == household_id
        assert principal.subject_id == owner_id
        assert principal.owner_generation == 1
        assert principal.profile_version == 1
        assert principal.access_mode == "loopback"
        with migrated_sqlcipher_engine.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT access_mode,revoked_at FROM admin_sessions WHERE id=?",
                (str(principal.admin_session_id),),
            ).one()
        assert tuple(row) == ("loopback", None)
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_admin_session_rejects_non_access_change_grant_without_consuming(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )

        with pytest.raises(PermissionError, match="local_admin_binding_required"):
            await auth.open_local_admin_session(
                grant.grant_id,
                binding,
                access_mode="loopback",
            )

        async with uow_factory() as uow:
            context = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()
        assert context.binding == binding
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_admin_session_rejects_access_binding_without_version_commitment(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback"},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )

        with pytest.raises(PermissionError, match="local_admin_parameter_mismatch"):
            await auth.open_local_admin_session(
                grant.grant_id,
                binding,
                access_mode="loopback",
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_current_owner_guardian_can_authenticate_child_prepared_action_locally(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    _seed_child_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        child_id=child_id,
        guardian_id=owner_id,
        guardian_generation=1,
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_GUARDIAN_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="profile.edit",
            resource_type="profile",
            resource_id=child_id,
            parameters={
                "guardian_generation": 1,
                "target_profile_id": str(child_id),
                "traits": {"nickname": "kiddo"},
            },
        )

        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_GUARDIAN_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        async with uow_factory() as uow:
            context = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()

        assert context.subject_id == owner_id
        assert context.binding.resource_id == child_id
        assert context.assurance_source == "passkey"
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_explicit_confirmation_grant_is_bound_to_the_prepared_action(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    adult_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=adult_id,
        profile_class="adult",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=adult_id,
            action_name="timer.create",
            resource_type="timer",
            resource_id=uuid4(),
            parameters={"duration_seconds": 300, "label": "tea"},
        )

        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=adult_id,
                binding=binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="CONFIRM",
                occurred_at=now,
            )
        )

        assert challenge.factor == "confirmation"
        async with uow_factory() as uow:
            context = await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.commit()
        assert context.assurance is AssuranceLevel.CONFIRMED
        assert context.assurance_source == "explicit_confirmation"
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_grant_rejects_wrong_binding_and_expiry(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        wrong_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "b" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
                await auth.consume_in_uow(uow, grant.grant_id, wrong_binding)
            await uow.rollback()
        clock.advance(seconds=121)
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_expired"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_challenge_rejects_binding_hmac_tampering(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        tampered_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "b" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE authentication_challenges SET binding_json=? WHERE id=?",
                (canonical_bytes(tampered_binding), str(challenge.challenge_id)),
            )

        with pytest.raises(PermissionError, match="auth_binding_hmac_invalid"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response=_OWNER_PASSKEY_SECRET,
                    occurred_at=now,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_challenge_rejects_binding_key_id_tampering(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE authentication_challenges SET binding_hmac_key_id=? WHERE id=?",
                ("wrong-action-parameter-key", str(challenge.challenge_id)),
            )

        with pytest.raises(PermissionError, match="auth_binding_key_mismatch"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response=_OWNER_PASSKEY_SECRET,
                    occurred_at=now,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_grant_rejects_binding_hmac_tampering(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        tampered_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "b" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET binding_json=? WHERE id=?",
                (canonical_bytes(tampered_binding), str(grant.grant_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_binding_hmac_invalid"):
                await auth.consume_in_uow(uow, grant.grant_id, tampered_binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_grant_rejects_binding_key_id_tampering(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE authentication_grants SET binding_hmac_key_id=? WHERE id=?",
                ("wrong-action-parameter-key", str(grant.grant_id)),
            )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_binding_key_mismatch"):
                await auth.consume_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_passkey_requires_high_entropy_secret(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)

        with pytest.raises(ValueError, match="passkey secret must be high entropy material"):
            await _bootstrap(auth).provision_credential(
                household_id=household_id,
                subject_id=owner_id,
                factor="passkey",
                capability="owner_admin",
                secret="short-passkey",
            )
        with pytest.raises(ValueError, match="passkey secret must be high entropy material"):
            await _bootstrap(auth).provision_credential(
                household_id=household_id,
                subject_id=owner_id,
                factor="passkey",
                capability="owner_admin",
                secret="a" * 64,
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_human_credentials_use_memory_hard_verifiers(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="recovery",
            capability="owner_admin",
            secret="recovery-code-with-more-than-eight-bytes",
        )
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )

        columns = {
            column["name"]
            for column in sa.inspect(migrated_sqlcipher_engine.engine).get_columns(
                "auth_credentials"
            )
        }
        assert {"verifier_scheme", "verifier_salt"} <= columns
        with migrated_sqlcipher_engine.engine.connect() as connection:
            rows = (
                connection.exec_driver_sql(
                    "SELECT factor,verifier_scheme,verifier_salt,verifier_hmac "
                    "FROM auth_credentials WHERE subject_id=? ORDER BY factor",
                    (str(owner_id),),
                )
                .mappings()
                .all()
            )

        by_factor = {str(row["factor"]): row for row in rows}
        for factor in ("pin", "recovery"):
            row = by_factor[factor]
            salt = row["verifier_salt"]
            digest = row["verifier_hmac"]
            assert row["verifier_scheme"] == _CURRENT_ARGON2ID_SCHEME
            assert isinstance(salt, bytes)
            assert len(salt) == 16
            assert isinstance(digest, bytes)
            assert len(digest) == 32
        assert by_factor["pin"]["verifier_salt"] != by_factor["recovery"]["verifier_salt"]
        passkey = by_factor["passkey"]
        assert passkey["verifier_scheme"] == "hmac-sha256"
        assert passkey["verifier_salt"] == b""
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_legacy_scrypt_pin_success_rehashes_to_current_argon2id(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        pin = "75395142"
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
        )
        legacy_salt = b"\x19" * 16
        _rewrite_credential_as_legacy_scrypt(
            auth,
            migrated_sqlcipher_engine.engine,
            credential_id=credential_id,
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
            salt=legacy_salt,
        )
        before = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )

        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=pin,
                occurred_at=now,
            )
        )
        after = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)

        assert grant.assurance is AssuranceLevel.PIN_VERIFIED
        assert before["verifier_scheme"] == _LEGACY_SCRYPT_SCHEME
        assert after["verifier_scheme"] == _CURRENT_ARGON2ID_SCHEME
        assert after["verifier_salt"] != before["verifier_salt"]
        assert after["verifier_hmac"] != before["verifier_hmac"]
        assert after["failed_attempts"] == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_legacy_scrypt_upgrade_rolls_back_with_grant_failure(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        pin = "75395142"
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
        )
        _rewrite_credential_as_legacy_scrypt(
            auth,
            migrated_sqlcipher_engine.engine,
            credential_id=credential_id,
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
            salt=b"\x23" * 16,
        )
        before = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)

        def fail_insert_grant(*args: object, **kwargs: object) -> None:
            raise RuntimeError("injected grant insert failure")

        monkeypatch.setattr(auth, "_insert_grant", fail_insert_grant)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )

        with pytest.raises(RuntimeError, match="injected grant insert failure"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response=pin,
                    occurred_at=now,
                )
            )

        assert _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id) == before
        with migrated_sqlcipher_engine.engine.connect() as connection:
            grants = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_grants WHERE challenge_id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
        assert grants == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_legacy_scrypt_wrong_secret_does_not_rehash(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        _rewrite_credential_as_legacy_scrypt(
            auth,
            migrated_sqlcipher_engine.engine,
            credential_id=credential_id,
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
            salt=b"\x31" * 16,
        )
        before = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )

        with pytest.raises(PermissionError, match="authentication_response_invalid"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="00000000",
                    occurred_at=now,
                )
            )
        after = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)

        assert {
            "verifier_scheme": after["verifier_scheme"],
            "verifier_salt": after["verifier_salt"],
            "verifier_hmac": after["verifier_hmac"],
        } == {
            "verifier_scheme": before["verifier_scheme"],
            "verifier_salt": before["verifier_salt"],
            "verifier_hmac": before["verifier_hmac"],
        }
        assert after["failed_attempts"] == before["failed_attempts"] + 1
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_weak_argon2id_success_rehashes_to_current_parameters(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        pin = "75395142"
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
        )
        weak_salt = b"\x44" * 16
        weak_digest = auth._credential_argon2id(
            credential_id=credential_id,
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret=pin,
            salt=weak_salt,
            parameters=_parse_argon2id_scheme(_WEAK_ARGON2ID_SCHEME),
        )
        _force_credential_verifier(
            migrated_sqlcipher_engine.engine,
            credential_id,
            scheme=_WEAK_ARGON2ID_SCHEME,
            salt=weak_salt,
            digest=weak_digest,
        )
        before = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )

        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=pin,
                occurred_at=now,
            )
        )
        after = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)

        assert grant.assurance is AssuranceLevel.PIN_VERIFIED
        assert before["verifier_scheme"] == _WEAK_ARGON2ID_SCHEME
        assert after["verifier_scheme"] == _CURRENT_ARGON2ID_SCHEME
        assert after["verifier_salt"] != before["verifier_salt"]
        assert after["verifier_hmac"] != before["verifier_hmac"]
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_current_argon2id_success_does_not_rewrite_verifier(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        before = _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )

        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="75395142",
                occurred_at=now,
            )
        )

        assert before["verifier_scheme"] == _CURRENT_ARGON2ID_SCHEME
        assert _credential_verifier_row(migrated_sqlcipher_engine.engine, credential_id) == before
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_pin_rejects_credential_change_after_kdf_snapshot(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        original_verify = auth._verify_credential_response

        def verify_then_change_credential(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            result = original_verify(credential, secret)
            with migrated_sqlcipher_engine.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE auth_credentials SET verifier_hmac=? WHERE id=?",
                    (b"\x99" * 32, str(credential.credential_id)),
                )
            return result

        monkeypatch.setattr(auth, "_verify_credential_response", verify_then_change_credential)

        with pytest.raises(PermissionError, match="local_credential_changed"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_pin_rejects_challenge_change_after_kdf_snapshot(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        original_verify = auth._verify_credential_response

        def verify_then_change_challenge(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            result = original_verify(credential, secret)
            with migrated_sqlcipher_engine.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE authentication_challenges SET issued_at=? WHERE id=?",
                    (
                        utc_storage(now - timedelta(seconds=1)),
                        str(challenge.challenge_id),
                    ),
                )
            return result

        monkeypatch.setattr(auth, "_verify_credential_response", verify_then_change_challenge)

        with pytest.raises(PermissionError, match="authentication_challenge_changed"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_pin_revalidates_challenge_expiry_after_kdf(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )

        def verify_then_expire_challenge(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            del credential, secret
            clock.advance(seconds=121)
            return _CredentialVerification(True, None)

        monkeypatch.setattr(auth, "_verify_credential_response", verify_then_expire_challenge)

        with pytest.raises(PermissionError, match="authentication_challenge_expired"):
            await auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                )
            )

        with migrated_sqlcipher_engine.engine.connect() as connection:
            challenge_state = connection.exec_driver_sql(
                "SELECT state FROM authentication_challenges WHERE id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
            grants = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_grants WHERE challenge_id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
        assert challenge_state == "expired"
        assert grants == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_owner_pin_revalidates_admin_session_after_kdf(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        session_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback", "expected_access_version": 1},
        )
        session_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=session_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        session_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=session_challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        principal = await auth.open_local_admin_session(
            session_grant.grant_id,
            session_binding,
            access_mode="loopback",
        )
        pin_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="credential.pin.change",
            resource_type="credential",
            resource_id=None,
            parameters={"reason": "test"},
        )
        pin_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=pin_binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )

        def verify_then_expire_admin_session(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            del credential, secret
            clock.advance(seconds=901)
            return _CredentialVerification(True, None)

        monkeypatch.setattr(
            auth,
            "_verify_credential_response",
            verify_then_expire_admin_session,
        )

        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await auth.verify_owner_pin(
                AuthenticationResponse(
                    challenge_id=pin_challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                ),
                principal,
            )

        with migrated_sqlcipher_engine.engine.connect() as connection:
            grants = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_grants WHERE challenge_id=?",
                (str(pin_challenge.challenge_id),),
            ).scalar_one()
        assert grants == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_pin_revalidates_challenge_expiry_after_final_uow_lock(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    held_final_lock = False
    task: asyncio.Task[AuthGrant] | None = None
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        monkeypatch.setattr(
            auth,
            "_verify_credential_response",
            lambda _credential, _secret: _CredentialVerification(True, None),
        )
        original_outside_transaction = auth._verification_outside_transaction
        final_lock_held = asyncio.Event()

        async def verify_then_hold_final_lock(
            snapshot: _VerificationSnapshot,
            response: AuthenticationResponse,
        ) -> _CredentialVerification | None:
            nonlocal held_final_lock
            verification = await original_outside_transaction(snapshot, response)
            await uow_factory._transaction_lock.acquire()
            held_final_lock = True
            final_lock_held.set()
            return verification

        monkeypatch.setattr(
            auth,
            "_verification_outside_transaction",
            verify_then_hold_final_lock,
        )

        task = asyncio.create_task(
            auth.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                )
            )
        )
        await asyncio.wait_for(final_lock_held.wait(), timeout=2)
        clock.advance(seconds=121)
        uow_factory._transaction_lock.release()
        held_final_lock = False

        with pytest.raises(PermissionError, match="authentication_challenge_expired"):
            await task

        with migrated_sqlcipher_engine.engine.connect() as connection:
            challenge_state = connection.exec_driver_sql(
                "SELECT state FROM authentication_challenges WHERE id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
            grants = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_grants WHERE challenge_id=?",
                (str(challenge.challenge_id),),
            ).scalar_one()
        assert challenge_state == "expired"
        assert grants == 0
    finally:
        if held_final_lock:
            uow_factory._transaction_lock.release()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_owner_pin_revalidates_admin_session_after_final_uow_lock(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    held_final_lock = False
    task: asyncio.Task[AuthGrant] | None = None
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        session_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback", "expected_access_version": 1},
        )
        session_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=session_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        session_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=session_challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        principal = await auth.open_local_admin_session(
            session_grant.grant_id,
            session_binding,
            access_mode="loopback",
        )
        pin_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="credential.pin.change",
            resource_type="credential",
            resource_id=None,
            parameters={"reason": "test"},
        )
        pin_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=pin_binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        monkeypatch.setattr(
            auth,
            "_verify_credential_response",
            lambda _credential, _secret: _CredentialVerification(True, None),
        )
        original_outside_transaction = auth._verification_outside_transaction
        final_lock_held = asyncio.Event()

        async def verify_then_hold_final_lock(
            snapshot: _VerificationSnapshot,
            response: AuthenticationResponse,
        ) -> _CredentialVerification | None:
            nonlocal held_final_lock
            verification = await original_outside_transaction(snapshot, response)
            await uow_factory._transaction_lock.acquire()
            held_final_lock = True
            final_lock_held.set()
            return verification

        monkeypatch.setattr(
            auth,
            "_verification_outside_transaction",
            verify_then_hold_final_lock,
        )

        task = asyncio.create_task(
            auth.verify_owner_pin(
                AuthenticationResponse(
                    challenge_id=pin_challenge.challenge_id,
                    response="75395142",
                    occurred_at=now,
                ),
                principal,
            )
        )
        await asyncio.wait_for(final_lock_held.wait(), timeout=2)
        clock.advance(seconds=901)
        uow_factory._transaction_lock.release()
        held_final_lock = False

        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await task

        with migrated_sqlcipher_engine.engine.connect() as connection:
            grants = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM authentication_grants WHERE challenge_id=?",
                (str(pin_challenge.challenge_id),),
            ).scalar_one()
        assert grants == 0
    finally:
        if held_final_lock:
            uow_factory._transaction_lock.release()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_replace_owner_credentials_revalidates_admin_session_after_final_uow_lock(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    held_final_lock = False
    task: asyncio.Task[None] | None = None
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        session_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback", "expected_access_version": 1},
        )
        session_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=session_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        session_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=session_challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        principal = await auth.open_local_admin_session(
            session_grant.grant_id,
            session_binding,
            access_mode="loopback",
        )
        shortened_expires_at = now + timedelta(seconds=5)
        principal = AdminSessionPrincipal.model_validate(
            principal.model_dump()
            | {
                "idle_expires_at": shortened_expires_at,
                "absolute_expires_at": shortened_expires_at,
            }
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE admin_sessions SET idle_expires_at=?,absolute_expires_at=? WHERE id=?",
                (
                    utc_storage(shortened_expires_at),
                    utc_storage(shortened_expires_at),
                    str(principal.admin_session_id),
                ),
            )
        rotation_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="credential.pin.change",
            resource_type="credential",
            resource_id=None,
            parameters={"reason": "test"},
        )
        rotation_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=rotation_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        rotation_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=rotation_challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        original_bounded_kdf = auth._run_bounded_human_kdf
        final_lock_held = asyncio.Event()

        async def prepare_then_hold_final_lock(
            operation: Callable[[], object],
        ) -> object:
            nonlocal held_final_lock
            prepared = await original_bounded_kdf(operation)
            await uow_factory._transaction_lock.acquire()
            held_final_lock = True
            final_lock_held.set()
            return prepared

        monkeypatch.setattr(auth, "_run_bounded_human_kdf", prepare_then_hold_final_lock)

        task = asyncio.create_task(
            auth.replace_owner_credentials(
                principal,
                rotation_grant.grant_id,
                rotation_binding,
                factor="pin",
                secrets_=("86427531",),
            )
        )
        await asyncio.wait_for(final_lock_held.wait(), timeout=2)
        clock.advance(seconds=10)
        uow_factory._transaction_lock.release()
        held_final_lock = False

        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await task

        with migrated_sqlcipher_engine.engine.connect() as connection:
            active_pins = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM auth_credentials WHERE subject_id=? "
                "AND factor='pin' AND active=1",
                (str(owner_id),),
            ).scalar_one()
            consumed_at = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(rotation_grant.grant_id),),
            ).scalar_one()
        assert active_pins == 0
        assert consumed_at is None
    finally:
        if held_final_lock:
            uow_factory._transaction_lock.release()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_human_kdf_admission_releases_slot_when_submit_fails(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        active_before = local_auth_module._ARGON2ID_ACTIVE_JOBS

        def fail_submit(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("injected executor submit failure")

        monkeypatch.setattr(local_auth_module._ARGON2ID_EXECUTOR, "submit", fail_submit)

        with pytest.raises(RuntimeError, match="injected executor submit failure"):
            await auth._run_bounded_human_kdf(lambda: b"never")

        assert active_before == local_auth_module._ARGON2ID_ACTIVE_JOBS
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_human_kdf_admission_limits_concurrent_verifiers_across_instances(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    uow_factory_peer, _uow_factory_peer_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        auth_peer = build_test_local_authentication(uow_factory_peer, clock, keys)
        if not isinstance(auth_peer, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        auth_services = (auth, auth_peer)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        challenges = []
        for sequence in range(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS + 1):
            service = auth_services[sequence % len(auth_services)]
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="budget.change",
                resource_type="budget",
                resource_id=None,
                parameters={"sequence": sequence},
            )
            challenges.append(
                await service.start(
                    AuthenticationRequest(
                        subject_id=owner_id,
                        binding=binding,
                        requested_assurance=AssuranceLevel.PIN_VERIFIED,
                    )
                )
            )

        lock = threading.Lock()
        release = threading.Event()
        active = 0
        max_active = 0

        def blocked_verifier(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            del credential, secret
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            release.wait(timeout=5)
            with lock:
                active -= 1
            return _CredentialVerification(True, None)

        async def wait_for_active(target: int) -> None:
            for _ in range(200):
                with lock:
                    observed = active
                if observed >= target:
                    return
                await asyncio.sleep(0.01)
            pytest.fail(f"expected {target} active verifier workers")

        for service in auth_services:
            monkeypatch.setattr(service, "_verify_credential_response", blocked_verifier)
        running_challenges = challenges[:_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS]
        overflow_challenge = challenges[-1]
        tasks = [
            asyncio.create_task(
                auth_services[index % len(auth_services)].verify(
                    AuthenticationResponse(
                        challenge_id=challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            )
            for index, challenge in enumerate(running_challenges)
        ]
        try:
            await wait_for_active(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS)
            with pytest.raises(PermissionError, match=_ARGON2ID_CAPACITY_REASON):
                await auth_services[-1].verify(
                    AuthenticationResponse(
                        challenge_id=overflow_challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            with lock:
                observed_active = active
                observed_max = max_active
            assert observed_active == _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS
            assert observed_max <= _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS
        finally:
            for task in tasks:
                task.cancel()
            release.set()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        await uow_factory.aclose()
        await uow_factory_peer.aclose()


@pytest.mark.asyncio
async def test_local_auth_passkey_verify_bypasses_saturated_human_kdf_admission(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )

        pin_challenges = []
        for sequence in range(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS):
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="budget.change",
                resource_type="budget",
                resource_id=None,
                parameters={"sequence": sequence},
            )
            pin_challenges.append(
                await auth.start(
                    AuthenticationRequest(
                        subject_id=owner_id,
                        binding=binding,
                        requested_assurance=AssuranceLevel.PIN_VERIFIED,
                    )
                )
            )
        passkey_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="session.open",
            resource_type="session",
            resource_id=None,
            parameters={"mode": "loopback"},
        )
        passkey_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=passkey_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )

        lock = threading.Lock()
        release = threading.Event()
        active = 0
        original_verifier = auth._verify_credential_response

        def blocked_human_verifier(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            nonlocal active
            if credential.factor not in {"pin", "recovery"}:
                return original_verifier(credential, secret)
            with lock:
                active += 1
            release.wait(timeout=5)
            with lock:
                active -= 1
            return _CredentialVerification(True, None)

        async def wait_for_active(target: int) -> None:
            for _ in range(200):
                with lock:
                    observed = active
                if observed >= target:
                    return
                await asyncio.sleep(0.01)
            pytest.fail(f"expected {target} active human verifier workers")

        monkeypatch.setattr(auth, "_verify_credential_response", blocked_human_verifier)
        running_tasks = [
            asyncio.create_task(
                auth.verify(
                    AuthenticationResponse(
                        challenge_id=challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            )
            for challenge in pin_challenges
        ]
        try:
            await wait_for_active(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS)

            grant = await auth.verify(
                AuthenticationResponse(
                    challenge_id=passkey_challenge.challenge_id,
                    response=_OWNER_PASSKEY_SECRET,
                    occurred_at=now,
                )
            )

            assert grant.assurance is AssuranceLevel.PASSKEY_VERIFIED
            assert grant.assurance_source == "passkey"
        finally:
            release.set()
            for task in running_tasks:
                task.cancel()
            await asyncio.gather(*running_tasks, return_exceptions=True)
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_human_kdf_capacity_recovers_after_cancelled_workers_complete(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        challenges = []
        for sequence in range(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS + 1):
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="budget.change",
                resource_type="budget",
                resource_id=None,
                parameters={"sequence": sequence},
            )
            challenges.append(
                await auth.start(
                    AuthenticationRequest(
                        subject_id=owner_id,
                        binding=binding,
                        requested_assurance=AssuranceLevel.PIN_VERIFIED,
                    )
                )
            )

        lock = threading.Lock()
        release = threading.Event()
        active = 0
        max_active = 0

        def blocked_verifier(
            credential: _CredentialState,
            secret: str,
        ) -> _CredentialVerification:
            del credential, secret
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            release.wait(timeout=5)
            with lock:
                active -= 1
            return _CredentialVerification(True, None)

        async def wait_for_active(target: int) -> None:
            for _ in range(200):
                with lock:
                    observed = active
                if observed >= target:
                    return
                await asyncio.sleep(0.01)
            pytest.fail(f"expected {target} active verifier workers")

        async def wait_for_active_to_drain() -> None:
            for _ in range(200):
                with lock:
                    observed = active
                if observed == 0 and local_auth_module._ARGON2ID_ACTIVE_JOBS == 0:
                    return
                await asyncio.sleep(0.01)
            pytest.fail("expected active verifier workers to drain")

        monkeypatch.setattr(auth, "_verify_credential_response", blocked_verifier)
        running_tasks = [
            asyncio.create_task(
                auth.verify(
                    AuthenticationResponse(
                        challenge_id=challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            )
            for challenge in challenges[:_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS]
        ]
        late_task: asyncio.Task[AuthGrant] | None = None
        try:
            await wait_for_active(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS)
            for task in running_tasks:
                task.cancel()
            await asyncio.gather(*running_tasks, return_exceptions=True)

            late_challenge = challenges[-1]
            with pytest.raises(PermissionError, match=_ARGON2ID_CAPACITY_REASON):
                await auth.verify(
                    AuthenticationResponse(
                        challenge_id=late_challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            with lock:
                observed_active = active
                observed_max = max_active
            assert observed_active == _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS
            assert observed_max == _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS

            release.set()
            await wait_for_active_to_drain()
            late_task = asyncio.create_task(
                auth.verify(
                    AuthenticationResponse(
                        challenge_id=late_challenge.challenge_id,
                        response="75395142",
                        occurred_at=now,
                    )
                )
            )
            await late_task
        finally:
            release.set()
            for task in running_tasks:
                task.cancel()
            if late_task is not None:
                late_task.cancel()
                await asyncio.gather(late_task, return_exceptions=True)
            await asyncio.gather(*running_tasks, return_exceptions=True)
    finally:
        await uow_factory.aclose()


def test_local_auth_human_kdf_capacity_recovers_after_cancelled_loop_closes(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    release = threading.Event()
    all_started = threading.Event()
    all_completed = threading.Event()
    lock = threading.Lock()
    started = 0
    completed = 0

    def blocking_operation() -> bytes:
        nonlocal started, completed
        with lock:
            started += 1
            if started == _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS:
                all_started.set()
        release.wait(timeout=5)
        with lock:
            completed += 1
            if completed == _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS:
                all_completed.set()
        return b"cancelled-loop-worker"

    async def start_and_cancel_workers(auth: LocalAuthenticationService) -> None:
        tasks = [
            asyncio.create_task(auth._run_bounded_human_kdf(blocking_operation))
            for _ in range(_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS)
        ]
        for _ in range(200):
            if all_started.is_set():
                break
            await asyncio.sleep(0.01)
        assert all_started.is_set()
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert all(isinstance(result, asyncio.CancelledError) for result in results)

    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")

        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(start_and_cancel_workers(auth))
        finally:
            loop.close()

        release.set()
        assert all_completed.wait(timeout=5)
        assert asyncio.run(auth._run_bounded_human_kdf(lambda: b"new-loop-worker")) == (
            b"new-loop-worker"
        )
    finally:
        release.set()
        asyncio.run(uow_factory.aclose())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("factor", "capability", "secret", "assurance", "scheme", "salt"),
    [
        (
            "passkey",
            "owner_admin",
            _OWNER_PASSKEY_SECRET,
            AssuranceLevel.PASSKEY_VERIFIED,
            _CURRENT_ARGON2ID_SCHEME,
            b"\x51" * 16,
        ),
        (
            "pin",
            "owner_admin",
            "75395142",
            AssuranceLevel.PIN_VERIFIED,
            "hmac-sha256",
            b"",
        ),
    ],
)
async def test_local_auth_rejects_factor_verifier_scheme_mismatch_rows(
    migrated_sqlcipher_engine,
    clock,
    factor: str,
    capability: str,
    secret: str,
    assurance: AssuranceLevel,
    scheme: str,
    salt: bytes,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )
        _force_credential_verifier(
            migrated_sqlcipher_engine.engine,
            credential_id,
            scheme=scheme,
            salt=salt,
            digest=b"\x52" * 32,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )

        with pytest.raises(ValueError, match="auth credential verifier corrupt"):
            await auth.start(
                AuthenticationRequest(
                    subject_id=owner_id,
                    binding=binding,
                    requested_assurance=assurance,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scheme",
    [
        "argon2id-v1$m=99999,t=3,p=1",
        "argon2id-v1$m=65536,t=3",
        "argon2id-v1$m=65536,t=3,p=1junk",
        "argon2id-v1$m=65536000000000000000000000,t=3,p=1",
    ],
)
async def test_local_auth_malformed_argon2id_parameters_fail_before_kdf(
    migrated_sqlcipher_engine,
    clock,
    monkeypatch: pytest.MonkeyPatch,
    scheme: str,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        if not isinstance(auth, LocalAuthenticationService):
            raise TypeError("local authentication service required")
        credential_id = await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="pin",
            capability="owner_admin",
            secret="75395142",
        )
        _force_credential_verifier(
            migrated_sqlcipher_engine.engine,
            credential_id,
            scheme=scheme,
            salt=b"\x41" * 16,
            digest=b"\x42" * 32,
        )

        def fail_kdf(*args: object, **kwargs: object) -> bytes:
            raise AssertionError("Argon2id KDF should not run for invalid parameters")

        monkeypatch.setattr(auth, "_credential_argon2id", fail_kdf, raising=False)
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            parameters={"hard_limit_micro_sgd": 150_000_000},
        )

        with pytest.raises(ValueError, match="auth credential verifier corrupt"):
            await auth.start(
                AuthenticationRequest(
                    subject_id=owner_id,
                    binding=binding,
                    requested_assurance=AssuranceLevel.PIN_VERIFIED,
                )
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_passkey_failures_apply_bounded_backoff_without_sleep(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        wrong_response = f"{_OWNER_PASSKEY_SECRET[:-1]}0"
        for _ in range(3):
            challenge = await auth.start(
                AuthenticationRequest(
                    subject_id=owner_id,
                    binding=binding,
                    requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
                )
            )
            with pytest.raises(PermissionError, match="authentication_response_invalid"):
                await auth.verify(
                    AuthenticationResponse(
                        challenge_id=challenge.challenge_id,
                        response=wrong_response,
                        occurred_at=clock.now(),
                    )
                )

        with pytest.raises(PermissionError, match="local_credential_throttled"):
            await auth.start(
                AuthenticationRequest(
                    subject_id=owner_id,
                    binding=binding,
                    requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
                )
            )

        clock.advance(seconds=61)
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=clock.now(),
            )
        )
        with migrated_sqlcipher_engine.engine.connect() as connection:
            attempts, throttle_until = connection.exec_driver_sql(
                "SELECT failed_attempts,throttle_until FROM auth_credentials WHERE subject_id=?",
                (str(owner_id),),
            ).one()
        assert attempts == 0
        assert throttle_until is None
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_local_auth_tables_do_not_store_plaintext_secret_responses(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    secret = _OWNER_PASSKEY_SECRET
    confirmation = "CONFIRM"
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_test_local_authentication(uow_factory, clock, keys)
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=secret,
        )
        passkey_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=uuid4(),
            parameters={"manifest_sha256": "a" * 64},
        )
        passkey_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=passkey_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        await auth.verify(
            AuthenticationResponse(
                challenge_id=passkey_challenge.challenge_id,
                response=secret,
                occurred_at=now,
            )
        )
        confirmation_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="timer.create",
            resource_type="timer",
            resource_id=uuid4(),
            parameters={"duration_seconds": 300, "label": "tea"},
        )
        confirmation_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=confirmation_binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        await auth.verify(
            AuthenticationResponse(
                challenge_id=confirmation_challenge.challenge_id,
                response=confirmation,
                occurred_at=now,
            )
        )

        stored_text, stored_binary = _stored_auth_table_values(migrated_sqlcipher_engine.engine)

        assert secret not in stored_text
        assert confirmation not in stored_text
        assert secret.encode("utf-8") not in stored_binary
        assert confirmation.encode("utf-8") not in stored_binary
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_subject_revocation_closes_local_auth_authorities(
    lockout_case,
) -> None:
    case = lockout_case
    assert case.phase == "identity_base"
    container = case.identity
    assert container.identity_services is case.services
    auth = case.services.authentication
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    auth.require_uow_factory(uow_factory)
    keys = case.keys
    household_id = case.household_id
    owner_id = case.owner_subject_id
    now = case.clock.now()

    async def exercise() -> None:
        # Existing offline local-secret flow, not WebAuthn/recovery qualification.
        await _bootstrap(auth).provision_credential(
            household_id=household_id,
            subject_id=owner_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        open_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="timer.cancel",
            resource_type="timer",
            resource_id=uuid4(),
            parameters={"reason": "subject revoked"},
        )
        open_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=open_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="timer.create",
            resource_type="timer",
            resource_id=uuid4(),
            parameters={"duration_seconds": 300, "label": "tea"},
        )
        grant_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=grant_binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        unconsumed_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=grant_challenge.challenge_id,
                response="CONFIRM",
                occurred_at=now,
            )
        )
        session_binding = _binding(
            keys,
            household_id=household_id,
            actor_id=owner_id,
            action_name="access.change",
            resource_type="access",
            resource_id=None,
            parameters={"access_mode": "loopback", "expected_access_version": 1},
        )
        session_challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=session_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        session_grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=session_challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=now,
            )
        )
        principal = await auth.open_local_admin_session(
            session_grant.grant_id,
            session_binding,
            access_mode="loopback",
        )

        async with owner_original(uow_factory) as uow:
            await container.transactional_subject_revocation_handlers[
                "action_authorities"
            ].revoke_in_uow(
                uow,
                household_id=household_id,
                subject_id=owner_id,
                through_generation=2,
                reason="profile_revoked",
                now=now,
            )
            await uow.commit()

        def read_closed_authorities(tx):
            credential = tx.exec_driver_sql(
                "SELECT active,revoked_at FROM auth_credentials WHERE subject_id=?",
                (str(owner_id),),
            ).one()
            challenge = tx.exec_driver_sql(
                "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                (str(open_challenge.challenge_id),),
            ).one()
            grant = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(unconsumed_grant.grant_id),),
            ).one()
            session = tx.exec_driver_sql(
                "SELECT revoked_at FROM admin_sessions WHERE id=?",
                (str(principal.admin_session_id),),
            ).one()
            return tuple(credential), tuple(challenge), tuple(grant), tuple(session)

        credential, challenge, grant, session = await _canonical_sql(
            uow_factory, read_closed_authorities
        )

        assert tuple(credential) == (0, utc_storage(now))
        assert tuple(challenge) == ("expired", utc_storage(now))
        assert grant[0] == utc_storage(now)
        assert session[0] == utc_storage(now)
        async with owner_original(uow_factory) as uow:
            with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
                await auth.consume_in_uow(uow, unconsumed_grant.grant_id, grant_binding)
            await uow.rollback()

    await _canonical_await(uow_factory, exercise())


def _bootstrap(auth: object) -> LocalCredentialBootstrapService:
    if not isinstance(auth, LocalAuthenticationService):
        raise TypeError("local authentication service required for bootstrap")
    return LocalCredentialBootstrapService(auth)


def _credential_verifier_row(engine: sa.Engine, credential_id: UUID) -> dict[str, object]:
    with engine.connect() as connection:
        row = (
            connection.exec_driver_sql(
                "SELECT verifier_scheme,verifier_salt,verifier_hmac,failed_attempts "
                "FROM auth_credentials WHERE id=?",
                (str(credential_id),),
            )
            .mappings()
            .one()
        )
    return {
        "verifier_scheme": str(row["verifier_scheme"]),
        "verifier_salt": bytes(row["verifier_salt"]),
        "verifier_hmac": bytes(row["verifier_hmac"]),
        "failed_attempts": int(str(row["failed_attempts"])),
    }


def _rewrite_credential_as_legacy_scrypt(
    auth: LocalAuthenticationService,
    engine: sa.Engine,
    *,
    credential_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    factor: str,
    capability: str,
    secret: str,
    salt: bytes,
) -> None:
    digest = auth._credential_scrypt(
        credential_id=credential_id,
        household_id=household_id,
        subject_id=subject_id,
        factor=factor,
        capability=capability,
        secret=secret,
        salt=salt,
    )
    _force_credential_verifier(
        engine,
        credential_id,
        scheme=_LEGACY_SCRYPT_SCHEME,
        salt=salt,
        digest=digest,
    )


def _force_credential_verifier(
    engine: sa.Engine,
    credential_id: UUID,
    *,
    scheme: str,
    salt: bytes,
    digest: bytes,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        connection.exec_driver_sql(
            "UPDATE auth_credentials SET verifier_scheme=?,verifier_salt=?,verifier_hmac=? "
            "WHERE id=?",
            (scheme, salt, digest, str(credential_id)),
        )
        connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")


async def _start_confirmed_timer_challenge(
    migrated_sqlcipher_engine,
    clock,
) -> tuple[
    AsyncUnitOfWorkFactory,
    LocalAuthenticationService,
    UUID,
    datetime,
    ActionBinding,
    AuthenticationChallenge,
]:
    keys = task1_test_identity_keys()
    household_id = uuid4()
    owner_id = uuid4()
    now = clock.now()
    _seed_subject(
        migrated_sqlcipher_engine.engine,
        household_id=household_id,
        subject_id=owner_id,
        profile_class="owner",
        now=now,
    )
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    auth = build_test_local_authentication(uow_factory, clock, keys)
    if not isinstance(auth, LocalAuthenticationService):
        raise TypeError("local authentication service required")
    binding = _binding(
        keys,
        household_id=household_id,
        actor_id=owner_id,
        action_name="timer.create",
        resource_type="timer",
        resource_id=uuid4(),
        parameters={"duration_seconds": 60, "label": "tea"},
    )
    challenge = await auth.start(
        AuthenticationRequest(
            subject_id=owner_id,
            binding=binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    return uow_factory, auth, owner_id, now, binding, challenge


async def _verify_confirmed_grant(
    auth: LocalAuthenticationService,
    challenge: AuthenticationChallenge,
    now: datetime,
) -> AuthGrant:
    return await auth.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=now,
        )
    )


def _seed_subject(
    engine: sa.Engine,
    *,
    household_id: UUID,
    subject_id: UUID,
    profile_class: str,
    now: datetime,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(subject_id),
                str(household_id),
                None,
                0,
                profile_class,
                b"profile-label-ciphertext",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
                None,
            ),
        )
        if profile_class == "owner":
            connection.exec_driver_sql(
                "INSERT INTO current_owner_authority"
                "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
                (str(household_id), str(subject_id), 1, utc_storage(now)),
            )


def _seed_child_subject(
    engine: sa.Engine,
    *,
    household_id: UUID,
    child_id: UUID,
    guardian_id: UUID,
    guardian_generation: int,
    now: datetime,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(child_id),
                str(household_id),
                str(guardian_id),
                guardian_generation,
                "k2",
                b"child-profile-label-ciphertext",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
                None,
            ),
        )


def _stored_auth_table_values(engine: sa.Engine) -> tuple[str, bytes]:
    tables = (
        "auth_credentials",
        "authentication_challenges",
        "authentication_grants",
        "admin_sessions",
    )
    text_values: list[str] = []
    binary_values: list[bytes] = []
    with engine.connect() as connection:
        for table in tables:
            for row in connection.exec_driver_sql(f"SELECT * FROM {table}").all():
                for value in tuple(row):
                    if isinstance(value, str):
                        text_values.append(value)
                    elif isinstance(value, bytes):
                        binary_values.append(value)
                    elif isinstance(value, memoryview):
                        binary_values.append(value.tobytes())
    return "\n".join(text_values), b"\n".join(binary_values)


def _binding(
    keys,
    *,
    household_id: UUID,
    actor_id: UUID,
    action_name: str,
    resource_type: str,
    resource_id: UUID | None,
    parameters: dict[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type=resource_type,
        resource_id=resource_id,
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _lockout_local_identity_schema(custody):
    revisions = (
        "0002_profiles_consent_enrollment",
        "0003_biometric_template_enrollment_binding",
        "0004_authentication",
        "0014_argon2id_human_credentials",
        "0015_owner_action_sessions",
        "0016_private_beta_child_trial_consent",
    )
    with owner_sync_connection(custody, commit=True) as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        FOUNDATION_0001_METADATA.create_all(bind=connection)
        context = MigrationContext.configure(connection)
        with pytest.MonkeyPatch.context() as migration_scope:
            for revision in revisions:
                migration = importlib.import_module("apps.core.migrations.versions." + revision)
                migration_scope.setattr(migration, "op", Operations(context))
                migration.upgrade()
            lockout = importlib.import_module(
                "apps.core.migrations.versions.0026_owner_lockout_transaction"
            )
            migration_scope.setattr(lockout, "op", Operations(context))
            lockout.upgrade_identity_retirement_columns()
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        tables = set(sa.inspect(connection).get_table_names())
        assert "webauthn_challenges" not in tables
        assert "owner_lockout_runs" not in tables and "search_operations" not in tables
        assert "revoked_at" in {
            column["name"] for column in sa.inspect(connection).get_columns("authentication_grants")
        }
        assert "authority_retired_at" in {
            column["name"] for column in sa.inspect(connection).get_columns("action_proposals")
        }


def _lockout_local_seed_owner(custody, household_id, owner_id, now):
    # Exact owner branch of the module's _seed_subject, through the real
    # synchronous connection scope instead of a proxy or a second factory.
    with owner_sync_connection(custody, commit=True) as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(owner_id),
                str(household_id),
                None,
                0,
                "owner",
                b"profile-label-ciphertext",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (str(household_id), str(owner_id), 1, utc_storage(now)),
        )


@asynccontextmanager
async def _lockout_local_grant_runtime(tmp_path, clock):
    private = Path(os.path.realpath(tmp_path)) / "lockout-local-grant"
    private.mkdir(mode=0o700)
    path = private / "identity.db"
    custody = new_owner_custody(path)  # Capture hooks precede every native open.
    primary = None
    try:
        engine = create_sqlcipher_engine(path, bytes(range(32)))
        observe_owner_engine(custody, engine)
        _lockout_local_identity_schema(custody)
        keys = task1_test_identity_keys()
        household_id, owner_id = uuid4(), uuid4()
        now = clock.now()
        _lockout_local_seed_owner(custody, household_id, owner_id, now)
        factory, _budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
        assert custody["factory"] is factory and custody["factory_initialized"]
        auth = build_test_local_authentication(factory, clock, keys)
        assert isinstance(auth, LocalAuthenticationService)
        require_owner_observation(custody)
        yield factory, auth, keys, household_id, owner_id, now, custody
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_owner_custody(custody, primary)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "consumer",
    ("unused", "consumed", "consumed_expired", "self_delete", "self_delete_expired"),
)
async def test_lockout_retired_grant_denies_real_local_context_and_preserves_history(
    tmp_path: Path,
    clock,
    consumer: str,
) -> None:
    async with _lockout_local_grant_runtime(tmp_path, clock) as runtime:
        factory, auth, keys, household_id, owner_id, issued_at, custody = runtime
        self_delete = consumer.startswith("self_delete")
        if self_delete:
            await _bootstrap(auth).provision_credential(
                household_id=household_id,
                subject_id=owner_id,
                factor="passkey",
                capability="owner_admin",
                secret=_OWNER_PASSKEY_SECRET,
            )
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="profile.delete",
                resource_type="profile",
                resource_id=owner_id,
                parameters=profile_delete_parameters(profile_id=owner_id, expected_version=1),
            )
            assurance = AssuranceLevel.PASSKEY_VERIFIED
            response = _OWNER_PASSKEY_SECRET
        else:
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="timer.create",
                resource_type="timer",
                resource_id=uuid4(),
                parameters={"duration_seconds": 60, "label": "tea"},
            )
            assurance = AssuranceLevel.CONFIRMED
            response = "CONFIRM"
        challenge = await auth.start(
            AuthenticationRequest(
                subject_id=owner_id,
                binding=binding,
                requested_assurance=assurance,
            )
        )
        grant = await auth.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=response,
                occurred_at=issued_at,
            )
        )
        if consumer != "unused":
            async with owner_original(factory) as uow:
                context = await auth.consume_in_uow(uow, grant.grant_id, binding)
                assert context.subject_id == owner_id
                assert context.binding == binding
                await uow.commit()
        if consumer.endswith("_expired"):
            clock.advance(seconds=121)
            assert clock.now() >= grant.expires_at
        retired_at = utc_storage(clock.now())

        # Deliberately change only retirement state. These are consumer tests,
        # not evidence that the full replacement writer issued this marker.
        with owner_sync_connection(custody, commit=True) as connection:
            before = tuple(
                connection.exec_driver_sql(
                    "SELECT binding_json,binding_hmac_key_id,binding_hmac,consumed_at,"
                    "issued_at,expires_at,subject_authority_generation "
                    "FROM authentication_grants WHERE id=?",
                    (str(grant.grant_id),),
                ).one()
            )
            assert before[3] == (None if consumer == "unused" else utc_storage(issued_at))
            changed = connection.exec_driver_sql(
                "UPDATE authentication_grants SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
                (retired_at, str(grant.grant_id)),
            ).rowcount
            assert changed == 1
            if self_delete:
                changed = connection.exec_driver_sql(
                    "UPDATE subjects SET active=0,authority_generation=2,version=2,"
                    "revoked_at=?,updated_at=? WHERE id=? AND active=1 "
                    "AND authority_generation=1 AND version=1",
                    (retired_at, retired_at, str(owner_id)),
                ).rowcount
                assert changed == 1

        async with owner_original(factory) as uow:
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                if self_delete:
                    await auth.require_consumed_self_delete_context_after_revocation_in_uow(
                        uow,
                        grant.grant_id,
                        binding,
                    )
                elif consumer == "unused":
                    await auth.consume_in_uow(uow, grant.grant_id, binding)
                else:
                    await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
        assert uow.transaction_outcome.state == "rolled_back"
        assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete

        with owner_sync_connection(custody) as connection:
            after = tuple(
                connection.exec_driver_sql(
                    "SELECT binding_json,binding_hmac_key_id,binding_hmac,consumed_at,"
                    "issued_at,expires_at,subject_authority_generation "
                    "FROM authentication_grants WHERE id=?",
                    (str(grant.grant_id),),
                ).one()
            )
            marker = connection.exec_driver_sql(
                "SELECT revoked_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
        assert after == before
        assert marker == retired_at
        require_owner_observation(custody)
