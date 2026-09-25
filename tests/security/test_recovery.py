from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.bootstrap.container import (
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.auth import local as local_auth_module
from tuntun_core.services.auth import owner_passkeys as owner_passkeys_module
from tuntun_core.services.auth.local import (
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
    _CredentialState,
)
from tuntun_core.services.auth.local_presence import (
    LocalConsoleObservation,
    LocalPresenceKeychainAuthority,
    LocalPresenceReceipt,
    LocalPresenceService,
)
from tuntun_core.services.auth.recovery import RecoveryService, _RecoveryCandidate, _RecoveryMatch
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.identity_support import (
    build_test_local_authentication,
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.unit.privacy.sqlcipher_support import SqlcipherDatabase, migrated_sqlcipher_database

pytestmark = pytest.mark.asyncio

_NOW = datetime(2026, 9, 7, 10, 15, tzinfo=UTC)
_HOUSEHOLD_ID = UUID("00000000-0000-4000-8000-000000007701")
_OWNER_ID = UUID("00000000-0000-4000-8000-000000007702")
_PIN = "owner pin 753951"
_FIRST_RECOVERY_CODE = "first recovery code 246810"
_LATEST_RECOVERY_CODE = "latest recovery code 135790"
_FAST_RECOVERY_CODE = "fast recovery code 112233"
_ARGON2ID_TEST_SCHEME = "argon2id-v1$m=32768,t=2,p=1"


@pytest_asyncio.fixture
async def auth_database(tmp_path) -> AsyncIterator[SqlcipherDatabase]:
    async with migrated_sqlcipher_database(tmp_path, "recovery.db") as database:
        yield database


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(_NOW)


def _seed_owner(engine: sa.Engine, now: datetime = _NOW) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(_HOUSEHOLD_ID), b"recovery-household", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(_OWNER_ID),
                str(_HOUSEHOLD_ID),
                b"recovery-owner",
                b"[]",
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(_HOUSEHOLD_ID), str(_OWNER_ID), utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO owner_admin_recovery_epochs "
            "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1)",
            (str(_HOUSEHOLD_ID), str(_OWNER_ID)),
        )


def _binding(*, idempotency_key: UUID | None = None) -> ActionBinding:
    keys = task1_test_identity_keys()
    return ActionBinding(
        household_id=_HOUSEHOLD_ID,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=idempotency_key or uuid4(),
        action_name="backup.restore",
        resource_type="backup",
        resource_id=uuid4(),
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes({"manifest_sha256": "b" * 64}),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=_OWNER_ID,
    )


def _self_delete_binding() -> ActionBinding:
    return _binding().model_copy(
        update={
            "action_name": "profile.delete",
            "resource_id": _OWNER_ID,
            "resource_type": "profile",
        }
    )


def _local_console() -> LocalConsoleObservation:
    return LocalConsoleObservation(
        interactive=True,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=True,
        login_session_id="recovery-console",
    )


def _presence_service(database: SqlcipherDatabase, clock: FakeClock) -> LocalPresenceService:
    keys = task1_test_identity_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(database.engine, clock, keys)
    audit = AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock))
    return LocalPresenceService(
        uow_factory,
        clock,
        LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
        audit,
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )


def _recovery_service(
    database: SqlcipherDatabase,
    clock: FakeClock,
    authentication: LocalAuthenticationService,
    presence: LocalPresenceService,
    audit: object | None = None,
) -> RecoveryService:
    keys = task1_test_identity_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(database.engine, clock, keys)
    recovery_audit = (
        audit
        if audit is not None
        else AsyncAuditLedger(
            AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
        )
    )
    return RecoveryService(
        uow_factory,
        clock,
        authentication,
        presence,
        recovery_audit,
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )


async def _services(
    database: SqlcipherDatabase,
    clock: FakeClock,
) -> tuple[LocalAuthenticationService, RecoveryService, LocalPresenceService]:
    keys = task1_test_identity_keys()
    uow_factory, _budget_guard = build_test_task1_accounting_factory(
        database.engine,
        clock,
        keys,
    )
    authentication = build_test_local_authentication(uow_factory, clock, keys)
    assert isinstance(authentication, LocalAuthenticationService)
    presence = _presence_service(database, clock)
    return authentication, _recovery_service(database, clock, authentication, presence), presence


async def _provision_owner_secrets(authentication: LocalAuthenticationService) -> None:
    bootstrap = LocalCredentialBootstrapService(authentication)
    await bootstrap.provision_credential(
        household_id=_HOUSEHOLD_ID,
        subject_id=_OWNER_ID,
        factor="pin",
        capability="owner_admin",
        secret=_PIN,
    )
    await bootstrap.provision_credential(
        household_id=_HOUSEHOLD_ID,
        subject_id=_OWNER_ID,
        factor="recovery",
        capability="owner_admin",
        secret=_FIRST_RECOVERY_CODE,
    )
    await bootstrap.provision_credential(
        household_id=_HOUSEHOLD_ID,
        subject_id=_OWNER_ID,
        factor="recovery",
        capability="owner_admin",
        secret=_LATEST_RECOVERY_CODE,
    )


async def _pin_grant(
    authentication: LocalAuthenticationService,
    binding: ActionBinding,
    clock: FakeClock,
) -> AuthGrant:
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=_OWNER_ID,
            binding=binding,
            requested_assurance=AssuranceLevel.PIN_VERIFIED,
        )
    )
    return await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=_PIN,
            occurred_at=clock.now(),
        )
    )


async def _presence_receipt(
    presence: LocalPresenceService,
    binding: ActionBinding,
) -> LocalPresenceReceipt:
    return await presence.issue(_local_console(), binding)


def _insert_pin_verified_grant(
    engine: sa.Engine,
    authentication: LocalAuthenticationService,
    binding: ActionBinding,
    now: datetime,
) -> UUID:
    challenge_id = uuid4()
    grant_id = uuid4()
    expires_at = now + timedelta(seconds=120)
    binding_json = canonical_bytes(binding)
    binding_hmac_key_id, binding_hmac = authentication.binding_hmac_material(binding)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,?,?,'verified',?,?,?)",
            (
                str(challenge_id),
                str(binding.household_id),
                str(_OWNER_ID),
                binding_json,
                binding_hmac_key_id,
                binding_hmac,
                AssuranceLevel.PIN_VERIFIED.value,
                "pin",
                utc_storage(now),
                utc_storage(expires_at),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(grant_id),
                str(challenge_id),
                str(binding.household_id),
                str(_OWNER_ID),
                binding_json,
                binding_hmac_key_id,
                binding_hmac,
                AssuranceLevel.PIN_VERIFIED.value,
                "pin",
                1,
                utc_storage(now),
                utc_storage(expires_at),
            ),
        )
    return grant_id


def _insert_recovery_credentials(
    engine: sa.Engine,
    authentication: LocalAuthenticationService,
    *,
    count: int,
    version_start: int = 1,
) -> tuple[UUID, ...]:
    credential_ids = tuple(uuid4() for _ in range(count))
    with engine.begin() as connection:
        for offset, credential_id in enumerate(credential_ids):
            version = version_start + offset
            connection.exec_driver_sql(
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,0,NULL,NULL)",
                (
                    str(credential_id),
                    str(_HOUSEHOLD_ID),
                    str(_OWNER_ID),
                    "recovery",
                    "owner_admin",
                    authentication._secret_key_id,
                    _ARGON2ID_TEST_SCHEME,
                    bytes([version % 256]) * 16,
                    bytes([(version + 17) % 256]) * 32,
                    1,
                    1,
                    version,
                    utc_storage(_NOW),
                ),
            )
    return credential_ids


def _unconsumed_factor_state(
    engine: sa.Engine,
    *,
    pin_grant_id: UUID,
    presence_receipt_id: UUID,
) -> tuple[object, object, int]:
    with engine.connect() as connection:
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


def _patch_matching_recovery_code(
    monkeypatch: pytest.MonkeyPatch,
    recovery: RecoveryService,
    *,
    candidate_index: int = 0,
) -> None:
    async def verify_without_kdf(
        candidates: tuple[_RecoveryCandidate, ...],
        recovery_code: str,
    ) -> _RecoveryMatch:
        del recovery_code
        candidate = candidates[candidate_index]
        return _RecoveryMatch(candidate)

    monkeypatch.setattr(recovery, "_verify_recovery_code", verify_without_kdf)


class _FailingRecoveryAudit:
    def __init__(self) -> None:
        self.action_codes: list[str] = []

    async def append(self, uow: object, draft: AuditDraft) -> object:
        del uow
        self.action_codes.append(draft.action_code)
        raise RuntimeError("recovery audit failed")


async def test_recovery_consumes_nonlatest_code_and_issues_distinct_bound_recovery_grant(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    await _provision_owner_secrets(authentication)
    binding = _binding()
    pin_grant = await _pin_grant(authentication, binding, clock)
    receipt = await _presence_receipt(presence, binding)

    grant = await recovery.consume(pin_grant.grant_id, _FIRST_RECOVERY_CODE, receipt, binding)

    assert grant.binding == binding
    assert grant.subject_id == _OWNER_ID
    assert grant.assurance is AssuranceLevel.RECOVERY_VERIFIED
    assert grant.assurance_source == "recovery"
    assert grant.expires_at <= clock.now() + timedelta(seconds=120)
    binding_hmac_key_id, binding_hmac = authentication.binding_hmac_material(binding)
    grant_binding_hmac_key_id, grant_binding_json, grant_binding_hmac = (
        authentication.recovery_grant_binding_material(
            binding,
            owner_generation=1,
            profile_version=1,
            subject_authority_generation=1,
        )
    )
    with auth_database.engine.connect() as connection:
        recovery_challenge = (
            connection.exec_driver_sql(
                "SELECT c.id,c.factor,c.requested_assurance,c.state,c.verified_at,"
                "c.binding_json,c.binding_hmac_key_id,c.binding_hmac,c.credential_id,"
                "g.challenge_id,g.subject_authority_generation,"
                "g.binding_json AS grant_binding_json,"
                "g.binding_hmac_key_id AS grant_binding_hmac_key_id,"
                "g.binding_hmac AS grant_binding_hmac "
                "FROM authentication_grants g "
                "JOIN authentication_challenges c ON c.id=g.challenge_id "
                "WHERE g.id=?",
                (str(grant.grant_id),),
            )
            .mappings()
            .one()
        )
        active_recovery_count = connection.exec_driver_sql(
            "SELECT count(*) FROM auth_credentials WHERE factor='recovery' AND active=1"
        ).scalar_one()
        pin_consumed = connection.exec_driver_sql(
            "SELECT consumed_at FROM authentication_grants WHERE id=?",
            (str(pin_grant.grant_id),),
        ).scalar_one()
        presence_consumed = connection.exec_driver_sql(
            "SELECT consumed_at FROM local_presence_receipts WHERE id=?",
            (str(receipt.receipt_id),),
        ).scalar_one()
        audit_bodies = [
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
            )
        ]
    assert recovery_challenge["id"] == recovery_challenge["challenge_id"]
    assert recovery_challenge["factor"] == "recovery"
    assert recovery_challenge["requested_assurance"] == "recovery_verified"
    assert recovery_challenge["state"] == "verified"
    assert recovery_challenge["verified_at"] == utc_storage(clock.now())
    assert recovery_challenge["binding_json"] == canonical_bytes(binding)
    assert recovery_challenge["binding_hmac_key_id"] == binding_hmac_key_id
    assert recovery_challenge["binding_hmac"] == binding_hmac
    assert recovery_challenge["subject_authority_generation"] == 1
    assert recovery_challenge["grant_binding_json"] == grant_binding_json
    assert recovery_challenge["grant_binding_hmac_key_id"] == grant_binding_hmac_key_id
    assert recovery_challenge["grant_binding_hmac"] == grant_binding_hmac
    assert recovery_challenge["credential_id"] is not None
    assert active_recovery_count == 1
    assert pin_consumed == utc_storage(clock.now())
    assert presence_consumed == utc_storage(clock.now())
    assert any("auth.recovery.code_consumed" in body for body in audit_bodies)
    assert any("auth.recovery.grant_issued" in body for body in audit_bodies)
    assert all(_FIRST_RECOVERY_CODE not in body for body in audit_bodies)
    assert all(_LATEST_RECOVERY_CODE not in body for body in audit_bodies)

    with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
        await authentication.consume(grant.grant_id, _binding())
    context = await authentication.consume(grant.grant_id, binding)
    assert context.assurance is AssuranceLevel.RECOVERY_VERIFIED
    assert context.assurance_source == "recovery"
    with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
        await authentication.consume(grant.grant_id, binding)


async def test_recovery_issuance_time_is_sampled_after_presence_consumption(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    original_consume_presence = presence.consume_verified_in_uow

    async def consume_presence_then_advance_clock(
        uow: object,
        verified_receipt: LocalPresenceReceipt,
    ) -> None:
        await original_consume_presence(uow, verified_receipt)  # type: ignore[arg-type]
        clock.advance(timedelta(seconds=9))

    monkeypatch.setattr(presence, "consume_verified_in_uow", consume_presence_then_advance_clock)

    grant = await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    final_now = _NOW + timedelta(seconds=9)
    assert grant.issued_at == final_now
    assert grant.expires_at == final_now + timedelta(seconds=120)
    with auth_database.engine.connect() as connection:
        row = (
            connection.exec_driver_sql(
                "SELECT c.issued_at AS challenge_issued_at,c.expires_at AS challenge_expires_at,"
                "g.issued_at AS grant_issued_at,g.expires_at AS grant_expires_at "
                "FROM authentication_grants g "
                "JOIN authentication_challenges c ON c.id=g.challenge_id WHERE g.id=?",
                (str(grant.grant_id),),
            )
            .mappings()
            .one()
        )
        audit_rows = [
            (str(item["canonical_body_json"]), parse_utc_storage(str(item["occurred_at"])))
            for item in connection.exec_driver_sql(
                "SELECT canonical_body_json,occurred_at FROM audit_receipts ORDER BY ordinal"
            )
            .mappings()
            .all()
        ]
    assert row["challenge_issued_at"] == utc_storage(final_now)
    assert row["challenge_expires_at"] == utc_storage(final_now + timedelta(seconds=120))
    assert row["grant_issued_at"] == utc_storage(final_now)
    assert row["grant_expires_at"] == utc_storage(final_now + timedelta(seconds=120))
    presence_audit_at = next(
        occurred_at for body, occurred_at in audit_rows if "auth.local_presence.consumed" in body
    )
    recovery_audit_times = [
        occurred_at for body, occurred_at in audit_rows if "auth.recovery." in body
    ]
    assert recovery_audit_times == [final_now, final_now]
    assert all(occurred_at >= presence_audit_at for occurred_at in recovery_audit_times)


async def test_invalid_recovery_code_leaves_pin_presence_and_codes_unconsumed(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=2)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)

    def reject_all_recovery_codes(credential: _CredentialState, secret: str) -> bool:
        del credential, secret
        return False

    monkeypatch.setattr(authentication, "one_time_recovery_code_matches", reject_all_recovery_codes)
    with pytest.raises(PermissionError, match="recovery_code_consumed_or_invalid"):
        await recovery.consume(pin_grant_id, "wrong recovery code", receipt, binding)

    with auth_database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(pin_grant_id),),
            ).scalar_one()
            is None
        )
        assert (
            connection.exec_driver_sql(
                "SELECT consumed_at FROM local_presence_receipts WHERE id=?",
                (str(receipt.receipt_id),),
            ).scalar_one()
            is None
        )
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM auth_credentials WHERE factor='recovery' AND active=1"
            ).scalar_one()
            == 2
        )


async def test_concurrent_recovery_attempts_allow_one_winner(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)

    results = await asyncio.gather(
        recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding),
        recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding),
        return_exceptions=True,
    )

    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert sum(isinstance(item, PermissionError) for item in results) == 1


async def test_presence_binding_mismatch_does_not_consume_pin_presence_or_recovery(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    wrong_binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, wrong_binding)
    _patch_matching_recovery_code(monkeypatch, recovery)

    with pytest.raises(PermissionError, match="local_presence_binding_mismatch"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_expired_presence_does_not_consume_pin_presence_or_recovery(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    clock.advance(timedelta(seconds=61))

    with pytest.raises(PermissionError, match="local_presence_receipt_expired"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_already_consumed_presence_does_not_consume_pin_or_recovery_code(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    verified = await presence.verify(receipt, binding)
    async with presence.uow_factory() as uow:
        await presence.consume_verified_in_uow(uow, verified)
        await uow.commit()
    _patch_matching_recovery_code(monkeypatch, recovery)

    with pytest.raises(PermissionError, match="local_presence_receipt_consumed"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    pin_consumed, presence_consumed, active_recovery_count = _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    )
    assert pin_consumed is None
    assert presence_consumed == utc_storage(clock.now())
    assert active_recovery_count == 1


async def test_presence_expiry_race_after_precheck_rolls_back_final_uow(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    original_verify = presence.verify

    async def verify_then_expire(
        receipt_arg: LocalPresenceReceipt,
        binding_arg: ActionBinding,
    ) -> LocalPresenceReceipt:
        verified = await original_verify(receipt_arg, binding_arg)
        clock.advance(timedelta(seconds=61))
        return verified

    monkeypatch.setattr(presence, "verify", verify_then_expire)

    with pytest.raises(PermissionError, match="local_presence_receipt_expired"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_current_owner_generation_race_rolls_back_final_uow(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)

    async def match_then_advance_owner_generation(
        candidates: tuple[_RecoveryCandidate, ...],
        recovery_code: str,
    ) -> _RecoveryMatch:
        del recovery_code
        with auth_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(_HOUSEHOLD_ID),),
            )
        return _RecoveryMatch(candidates[0])

    monkeypatch.setattr(recovery, "_verify_recovery_code", match_then_advance_owner_generation)

    with pytest.raises(PermissionError, match="recovery_code_consumed_or_invalid"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_profile_version_race_rolls_back_final_uow(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)

    async def match_then_advance_profile_version(
        candidates: tuple[_RecoveryCandidate, ...],
        recovery_code: str,
    ) -> _RecoveryMatch:
        del recovery_code
        with auth_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET version=2,updated_at=? WHERE household_id=? AND id=?",
                (utc_storage(clock.now()), str(_HOUSEHOLD_ID), str(_OWNER_ID)),
            )
        return _RecoveryMatch(candidates[0])

    monkeypatch.setattr(recovery, "_verify_recovery_code", match_then_advance_profile_version)

    with pytest.raises(PermissionError, match="recovery_code_consumed_or_invalid"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_recovery_grant_consume_revalidates_owner_profile_and_signed_envelope(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    grant = await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(_HOUSEHOLD_ID),),
        )
    with pytest.raises(PermissionError, match="current_owner_authority_required"):
        await authentication.consume(grant.grant_id, binding)

    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=1 WHERE household_id=?",
            (str(_HOUSEHOLD_ID),),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET version=2,updated_at=? WHERE household_id=? AND id=?",
            (utc_storage(clock.now()), str(_HOUSEHOLD_ID), str(_OWNER_ID)),
        )
    with pytest.raises(PermissionError, match="current_owner_authority_required"):
        await authentication.consume(grant.grant_id, binding)

    _key_id, tampered_payload, _tampered_hmac = authentication.recovery_grant_binding_material(
        binding,
        owner_generation=1,
        profile_version=2,
        subject_authority_generation=1,
    )
    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE authentication_grants SET binding_json=? WHERE id=?",
            (tampered_payload, str(grant.grant_id)),
        )
    with pytest.raises(PermissionError, match="auth_binding_hmac_invalid"):
        await authentication.consume(grant.grant_id, binding)

    with auth_database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
            is None
        )


async def test_consumed_recovery_grant_context_revalidates_owner_and_profile(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    grant = await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)
    await authentication.consume(grant.grant_id, binding)
    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(_HOUSEHOLD_ID),),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET version=2,updated_at=? WHERE household_id=? AND id=?",
            (utc_storage(clock.now()), str(_HOUSEHOLD_ID), str(_OWNER_ID)),
        )

    keys = task1_test_identity_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(auth_database.engine, clock, keys)
    async with uow_factory() as uow:
        with pytest.raises(PermissionError, match="current_owner_authority_required"):
            await authentication.require_consumed_context_in_uow(uow, grant.grant_id, binding)
        await uow.rollback()


async def test_post_revocation_self_delete_context_rejects_recovery_grant(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _self_delete_binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)
    grant = await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)
    await authentication.consume(grant.grant_id, binding)
    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0,authority_generation=2,revoked_at=?,updated_at=? "
            "WHERE household_id=? AND id=?",
            (
                utc_storage(clock.now()),
                utc_storage(clock.now()),
                str(_HOUSEHOLD_ID),
                str(_OWNER_ID),
            ),
        )

    keys = task1_test_identity_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(auth_database.engine, clock, keys)
    async with uow_factory() as uow:
        with pytest.raises(PermissionError, match="current_subject_authority_required"):
            await authentication.require_consumed_self_delete_context_after_revocation_in_uow(
                uow,
                grant.grant_id,
                binding,
            )
        await uow.rollback()


async def test_owner_passkey_step_up_reader_rejects_recovery_grant_before_binding_parse(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    keys = task1_test_identity_keys()
    uow_factory, _budget_guard = build_test_task1_accounting_factory(
        auth_database.engine,
        clock,
        keys,
    )
    authentication = build_test_local_authentication(uow_factory, clock, keys)
    assert isinstance(authentication, LocalAuthenticationService)
    binding = _binding()
    grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE authentication_grants "
            "SET assurance='recovery_verified',assurance_source='recovery',binding_json=? "
            "WHERE id=?",
            (b"not-a-plain-action-binding", str(grant_id)),
        )
        with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
            owner_passkeys_module._require_credential_step_up_grant(
                connection,
                grant_id=grant_id,
                context=object(),  # type: ignore[arg-type]
                idempotency_key=binding.idempotency_key,
                action_name="credential.register",
                resource_id=None,
                binding_root=b"x" * 32,
                binding_key_id="test-binding",
                now=clock.now(),
            )


async def test_recovery_audit_failure_rolls_back_code_pin_and_presence_consumption(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, _recovery, presence = await _services(auth_database, clock)
    failing_audit = _FailingRecoveryAudit()
    recovery = _recovery_service(
        auth_database,
        clock,
        authentication,
        presence,
        audit=failing_audit,
    )
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    _patch_matching_recovery_code(monkeypatch, recovery)

    with pytest.raises(RuntimeError, match="recovery audit failed"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert failing_audit.action_codes == ["auth.recovery.code_consumed"]
    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)
    with auth_database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM authentication_grants WHERE assurance='recovery_verified'"
            ).scalar_one()
            == 0
        )


async def test_recovery_scans_all_ten_active_codes_without_latest_shortcut(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    credential_ids = _insert_recovery_credentials(auth_database.engine, authentication, count=10)
    target_credential_id = credential_ids[3]
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    scanned: list[UUID] = []

    def verify_candidate(credential: _CredentialState, secret: str) -> bool:
        assert secret == _FAST_RECOVERY_CODE
        credential_id = credential.credential_id
        scanned.append(credential_id)
        return credential_id == target_credential_id

    async def run_kdf_inline(operation: Callable[[], object]) -> object:
        return operation()

    def reject_rehash_path(credential: _CredentialState, secret: str) -> object:
        del credential, secret
        raise AssertionError("recovery must use one-time no-rehash verification")

    monkeypatch.setattr(authentication, "_verify_credential_response", reject_rehash_path)
    monkeypatch.setattr(authentication, "one_time_recovery_code_matches", verify_candidate)
    monkeypatch.setattr(authentication, "run_bounded_human_kdf", run_kdf_inline)

    grant = await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert grant.assurance is AssuranceLevel.RECOVERY_VERIFIED
    assert tuple(scanned) == credential_ids
    with auth_database.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT active FROM auth_credentials WHERE id=?",
                (str(target_credential_id),),
            ).scalar_one()
            == 0
        )
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM auth_credentials WHERE factor='recovery' AND active=1"
            ).scalar_one()
            == 9
        )


async def test_recovery_rejects_more_than_bounded_active_credentials_without_consumption(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=33)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)

    with pytest.raises(PermissionError, match="recovery_credential_state_invalid"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 33)


async def test_malformed_and_subclass_inputs_fail_closed_without_consumption(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    class ActionBindingSubclass(ActionBinding):
        pass

    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    subclass_binding = ActionBindingSubclass(**binding.model_dump())
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)

    with pytest.raises(TypeError, match="PIN grant id must be an exact UUID"):
        await recovery.consume(str(pin_grant_id), _FAST_RECOVERY_CODE, receipt, binding)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="recovery code must be text"):
        await recovery.consume(pin_grant_id, b"not text", receipt, binding)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="action binding required"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, subclass_binding)

    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_failed_kdf_releases_admission_and_leaves_factors_unconsumed(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    active_jobs_before = local_auth_module._ARGON2ID_ACTIVE_JOBS

    def fail_kdf(credential: _CredentialState, secret: str) -> bool:
        del credential, secret
        raise RuntimeError("kdf failed")

    monkeypatch.setattr(authentication, "one_time_recovery_code_matches", fail_kdf)

    with pytest.raises(RuntimeError, match="kdf failed"):
        await recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)

    assert active_jobs_before == local_auth_module._ARGON2ID_ACTIVE_JOBS
    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)


async def test_cancelled_kdf_releases_admission_and_never_consumes_factors(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, recovery, presence = await _services(auth_database, clock)
    binding = _binding()
    _insert_recovery_credentials(auth_database.engine, authentication, count=1)
    pin_grant_id = _insert_pin_verified_grant(
        auth_database.engine,
        authentication,
        binding,
        clock.now(),
    )
    receipt = await _presence_receipt(presence, binding)
    entered = threading.Event()
    unblock = threading.Event()
    active_jobs_before = local_auth_module._ARGON2ID_ACTIVE_JOBS

    def block_kdf(credential: _CredentialState, secret: str) -> bool:
        del credential, secret
        entered.set()
        unblock.wait(timeout=5)
        return False

    monkeypatch.setattr(authentication, "one_time_recovery_code_matches", block_kdf)
    task = asyncio.create_task(
        recovery.consume(pin_grant_id, _FAST_RECOVERY_CODE, receipt, binding)
    )
    for _ in range(100):
        if entered.is_set():
            break
        await asyncio.sleep(0.01)
    assert entered.is_set()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _unconsumed_factor_state(
        auth_database.engine,
        pin_grant_id=pin_grant_id,
        presence_receipt_id=receipt.receipt_id,
    ) == (None, None, 1)

    unblock.set()
    for _ in range(100):
        if active_jobs_before == local_auth_module._ARGON2ID_ACTIVE_JOBS:
            break
        await asyncio.sleep(0.01)
    assert active_jobs_before == local_auth_module._ARGON2ID_ACTIVE_JOBS


async def test_generic_authentication_start_still_rejects_recovery_assurance(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    authentication, _recovery, _presence = await _services(auth_database, clock)
    binding = _binding()

    with pytest.raises(PermissionError, match="recovery_separate_ceremony_required"):
        await authentication.start(
            AuthenticationRequest(
                subject_id=_OWNER_ID,
                binding=binding,
                requested_assurance=AssuranceLevel.RECOVERY_VERIFIED,
            )
        )
