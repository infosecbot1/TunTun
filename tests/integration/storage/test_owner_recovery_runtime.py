from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.services.actions.parameter_binding import access_change_parameters
from tuntun_core.services.auth.local import (
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
)
from tuntun_core.services.auth.local_presence import (
    LocalConsoleObservation,
    LocalPresenceKeychainAuthority,
    LocalPresenceReceipt,
    MacOSLocalConsoleInspector,
    MacOSLocalUserPresenceVerifier,
)
from tuntun_core.services.identity.runtime import (
    Task1IdentityKeyBundle,
    Task1IdentityMutationServices,
)
from tuntun_core.services.policy.assurance import assurance_satisfies
from tuntun_core.services.storage_time import utc_storage
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.storage.conftest import MigratedDatabase

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 9, 20, tzinfo=UTC)
HOUSEHOLD_ID = UUID("00000000-0000-4000-8000-000000009201")
OWNER_ID = UUID("00000000-0000-4000-8000-000000009202")
PIN = "runtime owner pin 753951"
RECOVERY_CODE = "runtime recovery code 246810"


@dataclass(frozen=True, slots=True)
class RecoveryRuntime:
    engine: sa.Engine
    clock: FakeClock
    keys: Task1IdentityKeyBundle
    factory: AsyncUnitOfWorkFactory
    services: Task1IdentityMutationServices


def seed_owner(engine: sa.Engine, now: datetime) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(HOUSEHOLD_ID),
                b"recovery-runtime-household",
                "Asia/Singapore",
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(OWNER_ID),
                str(HOUSEHOLD_ID),
                b"recovery-runtime-owner",
                b"[]",
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(HOUSEHOLD_ID), str(OWNER_ID), utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO owner_admin_recovery_epochs "
            "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1)",
            (str(HOUSEHOLD_ID), str(OWNER_ID)),
        )


def binding(keys: Task1IdentityKeyBundle) -> ActionBinding:
    return ActionBinding(
        household_id=HOUSEHOLD_ID,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="access.change",
        resource_type="access",
        resource_id=None,
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes(access_change_parameters("loopback", 1)),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=OWNER_ID,
    )


async def prepare_factors(
    runtime: RecoveryRuntime,
    action_binding: ActionBinding,
) -> tuple[AuthGrant, LocalPresenceReceipt]:
    authentication = cast(LocalAuthenticationService, runtime.services.authentication)
    bootstrap = LocalCredentialBootstrapService(authentication)
    for factor, secret in (("pin", PIN), ("recovery", RECOVERY_CODE)):
        await bootstrap.provision_credential(
            household_id=HOUSEHOLD_ID,
            subject_id=OWNER_ID,
            factor=factor,
            capability="owner_admin",
            secret=secret,
        )
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=action_binding,
            requested_assurance=AssuranceLevel.PIN_VERIFIED,
        )
    )
    pin_grant = await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=PIN,
            occurred_at=runtime.clock.now(),
        )
    )
    receipt = await runtime.services.local_presence.issue(
        LocalConsoleObservation(
            interactive=True,
            remote=False,
            ssh_connection=False,
            os_user_confirmed=True,
            login_session_id="recovery-runtime-console",
        ),
        action_binding,
    )
    return pin_grant, receipt


def factor_state_from_connection(
    connection: sa.Connection,
    pin_grant_id: UUID,
    presence_receipt_id: UUID,
) -> tuple[object, object, int]:
    pin_consumed = connection.exec_driver_sql(
        "SELECT consumed_at FROM authentication_grants WHERE id=?",
        (str(pin_grant_id),),
    ).scalar_one()
    presence_consumed = connection.exec_driver_sql(
        "SELECT consumed_at FROM local_presence_receipts WHERE id=?",
        (str(presence_receipt_id),),
    ).scalar_one()
    active_recovery_count = connection.exec_driver_sql(
        "SELECT count(*) FROM auth_credentials WHERE factor='recovery' AND active=1"
    ).scalar_one()
    return pin_consumed, presence_consumed, active_recovery_count


def factor_state(
    engine: sa.Engine,
    pin_grant_id: UUID,
    presence_receipt_id: UUID,
) -> tuple[object, object, int]:
    with engine.connect() as connection:
        return factor_state_from_connection(connection, pin_grant_id, presence_receipt_id)


@pytest_asyncio.fixture
async def recovery_runtime(
    migrated_database: MigratedDatabase,
) -> AsyncIterator[RecoveryRuntime]:
    clock = FakeClock(NOW)
    keys = task1_test_identity_keys()
    seed_owner(migrated_database.engine, clock.now())
    factory, budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
    try:
        services = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
        ).identity_services
        yield RecoveryRuntime(migrated_database.engine, clock, keys, factory, services)
    finally:
        await factory.aclose()


async def test_production_container_composes_recovery_without_native_side_effects(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def reject_native_side_effect(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("container construction invoked a native presence side effect")

    monkeypatch.setattr(MacOSLocalConsoleInspector, "observe", reject_native_side_effect)
    monkeypatch.setattr(MacOSLocalUserPresenceVerifier, "verify", reject_native_side_effect)
    monkeypatch.setattr(
        LocalPresenceKeychainAuthority,
        "from_secret_provider",
        reject_native_side_effect,
    )
    clock = FakeClock(NOW)
    keys = task1_test_identity_keys()
    factory, budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
    try:
        services = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
        ).identity_services
        assert services.recovery._authentication is services.authentication
        assert services.recovery._presence is services.local_presence
        assert services.recovery._uow_factory is factory
        assert services.local_presence._uow_factory is factory
        assert services.recovery._clock is services.local_presence._clock
        assert services.recovery._clock is services.authentication._clock
        assert services.recovery._audit is services.local_presence._audit
        assert services.recovery._audit is services.audit_ledger._ledger
        assert services.recovery._audit_root == keys.audit_payload.root_key
        assert services.recovery._audit_key_id == keys.audit_payload.key_id
        assert services.local_presence._audit_root == keys.audit_payload.root_key
        assert services.local_presence._audit_key_id == keys.audit_payload.key_id
        assert services.local_presence._authority._root_key == keys.receipt.root_key
        assert services.local_presence._authority.key_id == keys.receipt.key_id
    finally:
        await factory.aclose()


async def test_composed_recovery_is_atomic_single_use_and_not_passkey_authority(
    recovery_runtime: RecoveryRuntime,
) -> None:
    services = recovery_runtime.services
    action_binding = binding(recovery_runtime.keys)
    pin_grant, receipt = await prepare_factors(recovery_runtime, action_binding)

    grant = await services.recovery.consume(
        pin_grant.grant_id,
        RECOVERY_CODE,
        receipt,
        action_binding,
    )

    assert grant.binding == action_binding
    assert grant.subject_id == OWNER_ID
    assert grant.assurance is AssuranceLevel.RECOVERY_VERIFIED
    assert grant.assurance_source == "recovery"
    assert recovery_runtime.clock.now() < grant.expires_at
    assert grant.expires_at <= recovery_runtime.clock.now() + timedelta(seconds=120)
    assert not assurance_satisfies(
        AssuranceLevel.RECOVERY_VERIFIED,
        AssuranceLevel.PASSKEY_VERIFIED,
    )
    authentication = cast(LocalAuthenticationService, services.authentication)
    with pytest.raises(PermissionError, match="local_admin_passkey_required"):
        await authentication.open_local_admin_session(
            grant.grant_id,
            action_binding,
            access_mode="loopback",
        )
    with pytest.raises(PermissionError):
        await services.recovery.consume(
            pin_grant.grant_id,
            RECOVERY_CODE,
            receipt,
            action_binding,
        )

    with recovery_runtime.engine.connect() as connection:
        persisted_factor_state = factor_state_from_connection(
            connection,
            pin_grant.grant_id,
            receipt.receipt_id,
        )
        recovery_credential = (
            connection.exec_driver_sql(
                "SELECT active,revoked_at FROM auth_credentials WHERE factor='recovery'"
            )
            .mappings()
            .one()
        )
        recovery_grant = (
            connection.exec_driver_sql(
                "SELECT c.factor,c.requested_assurance,g.assurance,g.assurance_source,"
                "g.consumed_at "
                "FROM authentication_grants g "
                "JOIN authentication_challenges c ON c.id=g.challenge_id "
                "WHERE c.factor='recovery'"
            )
            .mappings()
            .one()
        )
        recovery_pair_count = connection.exec_driver_sql(
            "SELECT count(*) FROM authentication_grants g "
            "JOIN authentication_challenges c ON c.id=g.challenge_id "
            "WHERE c.factor='recovery'"
        ).scalar_one()
        admin_session_count = connection.exec_driver_sql(
            "SELECT count(*) FROM admin_sessions"
        ).scalar_one()
        audit_bodies = [
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
            )
        ]
    assert persisted_factor_state == (
        utc_storage(recovery_runtime.clock.now()),
        utc_storage(recovery_runtime.clock.now()),
        0,
    )
    assert recovery_credential["active"] == 0
    assert recovery_credential["revoked_at"] == utc_storage(recovery_runtime.clock.now())
    assert recovery_grant["factor"] == "recovery"
    assert recovery_grant["requested_assurance"] == "recovery_verified"
    assert recovery_grant["assurance"] == "recovery_verified"
    assert recovery_grant["assurance_source"] == "recovery"
    assert recovery_grant["consumed_at"] is None
    assert recovery_pair_count == 1
    assert admin_session_count == 0
    assert any("auth.recovery.code_consumed" in body for body in audit_bodies)
    assert any("auth.recovery.grant_issued" in body for body in audit_bodies)
    assert all(PIN not in body for body in audit_bodies)
    assert all(RECOVERY_CODE not in body for body in audit_bodies)


async def test_composed_recovery_preserves_exact_binding_until_auth_consumption(
    recovery_runtime: RecoveryRuntime,
) -> None:
    services = recovery_runtime.services
    action_binding = binding(recovery_runtime.keys)
    pin_grant, receipt = await prepare_factors(recovery_runtime, action_binding)
    other = action_binding.model_copy(update={"idempotency_key": uuid4()})

    with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
        await services.recovery.consume(
            pin_grant.grant_id,
            RECOVERY_CODE,
            receipt,
            other,
        )
    assert factor_state(
        recovery_runtime.engine,
        pin_grant.grant_id,
        receipt.receipt_id,
    ) == (None, None, 1)

    grant = await services.recovery.consume(
        pin_grant.grant_id,
        RECOVERY_CODE,
        receipt,
        action_binding,
    )
    authentication = cast(LocalAuthenticationService, services.authentication)
    with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
        await authentication.consume(grant.grant_id, other)
    context = await authentication.consume(grant.grant_id, action_binding)
    assert context.assurance is AssuranceLevel.RECOVERY_VERIFIED
    assert context.assurance_source == "recovery"
    with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
        await authentication.consume(grant.grant_id, action_binding)
