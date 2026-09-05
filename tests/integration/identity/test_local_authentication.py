from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.services.auth.local import (
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
)
from tuntun_core.services.data_lifecycle.export import profile_delete_parameters
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys

_OWNER_PASSKEY_SECRET = "owner-passkey-fixture-0123456789abcdef0123456789abcdef"
_GUARDIAN_PASSKEY_SECRET = "guardian-passkey-fixture-0123456789abcdef0123456789ab"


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
    assert "verifier_scheme IN ('hmac-sha256','scrypt-sha256-v1')" in credential_checks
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication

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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
            assert row["verifier_scheme"] == "scrypt-sha256-v1"
            assert isinstance(salt, bytes)
            assert len(salt) == 16
            assert isinstance(digest, bytes)
            assert len(digest) == 32
        passkey = by_factor["passkey"]
        assert passkey["verifier_scheme"] == "hmac-sha256"
        assert passkey["verifier_salt"] == b""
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        ).identity_services.authentication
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
async def test_subject_revocation_closes_local_auth_authorities(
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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    try:
        container = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
        )
        auth = container.identity_services.authentication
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

        async with uow_factory() as uow:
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

        with migrated_sqlcipher_engine.engine.connect() as connection:
            credential = connection.exec_driver_sql(
                "SELECT active,revoked_at FROM auth_credentials WHERE subject_id=?",
                (str(owner_id),),
            ).one()
            challenge = connection.exec_driver_sql(
                "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                (str(open_challenge.challenge_id),),
            ).one()
            grant = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(unconsumed_grant.grant_id),),
            ).one()
            session = connection.exec_driver_sql(
                "SELECT revoked_at FROM admin_sessions WHERE id=?",
                (str(principal.admin_session_id),),
            ).one()

        assert tuple(credential) == (0, utc_storage(now))
        assert tuple(challenge) == ("expired", utc_storage(now))
        assert grant[0] == utc_storage(now)
        assert session[0] == utc_storage(now)
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
                await auth.consume_in_uow(uow, unconsumed_grant.grant_id, grant_binding)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


def _bootstrap(auth: object) -> LocalCredentialBootstrapService:
    if not isinstance(auth, LocalAuthenticationService):
        raise TypeError("local authentication service required for bootstrap")
    return LocalCredentialBootstrapService(auth)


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
    uow_factory = build_task1_sqlcipher_uow_factory(
        migrated_sqlcipher_engine.engine,
        clock,
        keys,
    )
    auth = build_task1_identity_container(
        uow_factory,
        clock,
        keys,
    ).identity_services.authentication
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
