from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import pytest
import rfc8785
from alembic import command
from rfc8785._impl import _Value as Rfc8785Value
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.identity_repositories import _receipt_ids_blob
from tuntun_core.bootstrap.container import (
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.domain.profile import (
    ConsentPurpose,
    ConsentReceipt,
    GrantConsent,
    Profile,
    ProfileClass,
    RevokeConsent,
)
from tuntun_core.services.actions.parameter_binding import consent_parameters
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.identity_support import (
    task1_test_identity_keys,
)
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_migrations import KEY, _config, _private_path
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)

_OLD_PURPOSE_CHECK = (
    "CHECK (purpose IN "
    "('face','voice','personalization','cloud_stt','cloud_reasoning','cloud_tts',"
    "'web_search','child_durable_memory_v1'))"
)
_NEW_PURPOSE_CHECK = (
    "CHECK (purpose IN "
    "('face','voice','personalization','cloud_stt','cloud_reasoning','cloud_tts',"
    "'web_search','child_durable_memory_v1','private_beta_child_trial'))"
)
_CHILD_TRIAL_CHECK = (
    "CHECK (purpose!='private_beta_child_trial' OR "
    "(guardian_id IS NOT NULL AND guardian_generation IS NOT NULL "
    "AND guardian_generation >= 1 AND actor_id=guardian_id))"
)
_NEW_COMBINED_FRAGMENT = _NEW_PURPOSE_CHECK + ", \n\t" + _CHILD_TRIAL_CHECK


def _seed_identity(db, *, timestamp: str) -> tuple[str, str, str, str]:
    household_id, guardian_id, child_id, other_actor_id = (str(uuid4()) for _ in range(4))
    db.execute(
        "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
        (household_id, b"household-label", "Asia/Singapore", timestamp),
    )
    for subject_id, profile_class, guardian, generation in (
        (guardian_id, "owner", None, 0),
        (other_actor_id, "adult", None, 0),
        (child_id, "k2", guardian_id, 1),
    ):
        db.execute(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                subject_id,
                household_id,
                guardian,
                generation,
                profile_class,
                f"{profile_class}-label".encode().ljust(28, b"."),
                _receipt_ids_blob(()),
                timestamp,
                timestamp,
            ),
        )
    db.commit()
    return household_id, guardian_id, child_id, other_actor_id


def _insert_trial_receipt(
    db,
    *,
    household_id: str,
    guardian_id: str | None,
    child_id: str,
    actor_id: str,
    guardian_generation: int | None,
    timestamp: str,
    granted: bool = True,
    expires_at: str | None = None,
) -> str:
    receipt_id = str(uuid4())
    db.execute(
        "INSERT INTO consent_receipts "
        "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
        "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
        "receipt_hmac,created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            receipt_id,
            household_id,
            child_id,
            actor_id,
            guardian_id,
            guardian_generation,
            "private_beta_child_trial",
            int(granted),
            "phase1-v1",
            "phase1-disclosure-v1",
            "receipt-test-v1",
            b"r" * 32,
            timestamp,
            expires_at,
        ),
    )
    db.commit()
    return receipt_id


def _table_snapshot(db, table: str, *, include_sql: bool) -> dict[str, object]:
    table_row = db.execute(
        "SELECT rootpage,sql FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone()
    assert table_row is not None
    indexes: list[tuple[tuple[object, ...], object, tuple[tuple[object, ...], ...]]] = []
    for index_row in db.execute(f"PRAGMA index_list('{table}')").fetchall():
        index_name = str(index_row[1])
        master_row = db.execute(
            "SELECT rootpage,sql FROM sqlite_master WHERE type='index' AND name=?",
            (index_name,),
        ).fetchone()
        assert master_row is not None
        indexes.append(
            (
                tuple(index_row),
                tuple(master_row),
                tuple(
                    tuple(row)
                    for row in db.execute(f"PRAGMA index_xinfo('{index_name}')").fetchall()
                ),
            )
        )
    snapshot: dict[str, object] = {
        "rootpage": int(table_row[0]),
        "columns": tuple(tuple(row) for row in db.execute(f"PRAGMA table_xinfo('{table}')")),
        "foreign_keys": tuple(
            tuple(row) for row in db.execute(f"PRAGMA foreign_key_list('{table}')")
        ),
        "indexes": tuple(indexes),
        "rows": tuple(tuple(row) for row in db.execute(f"SELECT * FROM '{table}' ORDER BY rowid")),
    }
    if include_sql:
        snapshot["sql"] = str(table_row[1])
    return snapshot


def _consent_schema(db) -> str:
    row = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='consent_receipts'"
    ).fetchone()
    assert row is not None and isinstance(row[0], str)
    return row[0]


def _schema_version(db) -> int:
    return int(db.execute("PRAGMA schema_version").fetchone()[0])


def _runtime_binding(
    keys: Task1IdentityKeyBundle,
    *,
    household_id,
    actor_id,
    action_name: str,
    child_id,
    parameters: Mapping[str, object],
) -> ActionBinding:
    commitment = commit_private(
        keys.action_parameters.root_key,
        keys.action_parameters.key_id,
        "action.parameters",
        rfc8785.dumps(cast(Rfc8785Value, dict(parameters))),
    )
    return ActionBinding(
        household_id=household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type="consent",
        resource_id=child_id,
        parameter_commitment=commitment,
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _runtime_grant_command(
    keys: Task1IdentityKeyBundle,
    *,
    household_id,
    guardian_id,
    child_id,
    purpose: ConsentPurpose,
    expected_latest_receipt_id=None,
    guardian_generation: int = 1,
) -> GrantConsent:
    command = GrantConsent(
        subject_id=child_id,
        actor_id=guardian_id,
        purpose=purpose,
        expected_latest_receipt_id=expected_latest_receipt_id,
        guardian_generation=guardian_generation,
        action_binding=_runtime_binding(
            keys,
            household_id=household_id,
            actor_id=guardian_id,
            action_name="consent.grant",
            child_id=child_id,
            parameters={},
        ),
    )
    return command.model_copy(
        update={
            "action_binding": _runtime_binding(
                keys,
                household_id=household_id,
                actor_id=guardian_id,
                action_name="consent.grant",
                child_id=child_id,
                parameters=consent_parameters(command),
            )
        }
    )


def _runtime_revoke_command(
    keys: Task1IdentityKeyBundle,
    *,
    household_id,
    guardian_id,
    child_id,
    current: ConsentReceipt,
    guardian_generation: int = 1,
) -> RevokeConsent:
    command = RevokeConsent(
        subject_id=child_id,
        actor_id=guardian_id,
        purpose=current.purpose,
        expected_latest_receipt_id=current.id,
        guardian_generation=guardian_generation,
        policy_version=current.policy_version,
        disclosure_version=current.disclosure_version,
        action_binding=_runtime_binding(
            keys,
            household_id=household_id,
            actor_id=guardian_id,
            action_name="consent.revoke",
            child_id=child_id,
            parameters={},
        ),
    )
    return command.model_copy(
        update={
            "action_binding": _runtime_binding(
                keys,
                household_id=household_id,
                actor_id=guardian_id,
                action_name="consent.revoke",
                child_id=child_id,
                parameters=consent_parameters(command),
            )
        }
    )


def _runtime_auth(command: GrantConsent | RevokeConsent, now) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=command.actor_id,
        binding=command.action_binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=now,
    )


def _seed_runtime_identity(
    database: MigratedDatabase,
    now,
) -> tuple[UUID, UUID, UUID, UUID]:
    db = open_sqlcipher(database.path, database.key)
    try:
        values = _seed_identity(db, timestamp=utc_storage(now))
    finally:
        db.close()
    return tuple(UUID(value) for value in values)  # type: ignore[return-value]


async def _seed_base_trial_identity(base):
    """Seed existing subjects, not family creation or passkey authorization."""
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    household_id, guardian_id = base.household_id, base.owner_subject_id
    child_id, other_actor_id = uuid4(), uuid4()
    now = base.clock.now()

    async def seed():
        async with owner_original(base.factory) as original:
            generation = await original.profiles.require_current_owner_guardian_generation(
                household_id, guardian_id, now
            )
            assert generation == 1
            for subject_id, profile_class, guardian, guardian_generation in (
                (child_id, ProfileClass.K2, guardian_id, generation),
                (other_actor_id, ProfileClass.ADULT, None, 0),
            ):
                await original.profiles.insert(
                    Profile(
                        id=subject_id,
                        household_id=household_id,
                        guardian_id=guardian,
                        guardian_generation=guardian_generation,
                        profile_class=profile_class,
                        encrypted_display_label=(
                            base.services.profiles._profile_crypto.seal_display_label(
                                household_id, subject_id, 1, "Existing trial-consent subject"
                            )
                        ),
                        encrypted_persona_traits=None,
                        current_consent_receipt_ids=(),
                        active=True,
                        authority_generation=1,
                        version=1,
                        next_reenrollment_reminder_at=None,
                        created_at=now,
                        updated_at=now,
                    )
                )
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(base.factory, seed())
    require_owner_observation(base.custody)
    return household_id, guardian_id, child_id, other_actor_id


def test_head_schema_accepts_well_formed_private_beta_child_trial_receipt(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    now = clock.now()
    household_id, guardian_id, child_id, receipt_id = (uuid4() for _ in range(4))
    with migrated_database.engine.begin() as connection:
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
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(guardian_id),
                str(household_id),
                None,
                0,
                "owner",
                b"guardian-label".ljust(28, b"."),
                None,
                _receipt_ids_blob(()),
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(child_id),
                str(household_id),
                str(guardian_id),
                1,
                "k2",
                b"child-label".ljust(28, b"."),
                None,
                _receipt_ids_blob(()),
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
            "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(receipt_id),
                str(household_id),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                1,
                "private_beta_child_trial",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "receipt-test-v1",
                b"r" * 32,
                utc_storage(now),
            ),
        )

        assert (
            connection.exec_driver_sql(
                "SELECT purpose FROM consent_receipts WHERE id=?",
                (str(receipt_id),),
            ).scalar_one()
            == "private_beta_child_trial"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_real_consent_service_persists_replaces_and_revokes_trial_receipt(
    lockout_case,
) -> None:
    base = lockout_case
    household_id, guardian_id, child_id, _other_actor_id = await _seed_base_trial_identity(base)
    keys, clock, service = base.keys, base.clock, base.services.consents
    first_command = _runtime_grant_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    first = await _canonical_await(
        base.factory, service.grant(first_command, _runtime_auth(first_command, clock.now()))
    )
    reloaded = await _canonical_await(
        base.factory,
        service.require_current(child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, clock.now()),
    )
    assert reloaded == first
    assert first.expires_at is None

    replacement_command = _runtime_grant_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        expected_latest_receipt_id=first.id,
    )
    replacement = await _canonical_await(
        base.factory,
        service.grant(replacement_command, _runtime_auth(replacement_command, clock.now())),
    )
    assert replacement.id != first.id
    assert (
        await _canonical_await(
            base.factory,
            service.require_current(
                child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, replacement.created_at
            ),
        )
        == replacement
    )

    def current_pointers(tx):
        return tx.exec_driver_sql(
            "SELECT current_consent_receipt_ids FROM subjects WHERE id=?", (str(child_id),)
        ).scalar_one()

    current_blob = await _canonical_await(
        base.factory, _canonical_sql(base.factory, current_pointers)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == [str(replacement.id)]

    revoke_command = _runtime_revoke_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        current=replacement,
    )
    revoked = await _canonical_await(
        base.factory, service.revoke(revoke_command, _runtime_auth(revoke_command, clock.now()))
    )
    assert revoked.granted is False
    assert revoked.expires_at == revoked.created_at
    with pytest.raises(ConsentDenied, match="current_consent_required"):
        await _canonical_await(
            base.factory,
            service.require_current(
                child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, revoked.created_at
            ),
        )

    def read_final(tx):
        count = tx.exec_driver_sql(
            "SELECT count(*) FROM consent_receipts "
            "WHERE subject_id=? AND purpose='private_beta_child_trial'",
            (str(child_id),),
        ).scalar_one()
        return current_pointers(tx), count

    current_blob, receipt_count = await _canonical_await(
        base.factory, _canonical_sql(base.factory, read_final)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == []
    assert receipt_count == 3
    require_owner_observation(base.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        ("expired", "current_consent_required"),
        ("corrupt_hmac", "consent_receipt_hmac_invalid"),
        ("stale_generation", "current_primary_guardian_consent_required"),
        ("reassigned_guardian", "current_primary_guardian_consent_required"),
    ],
)
async def test_real_consent_service_rejects_noncurrent_trial_authority(
    lockout_case,
    mutation: str,
    error: str,
) -> None:
    base = lockout_case
    household_id, guardian_id, child_id, other_actor_id = await _seed_base_trial_identity(base)
    keys, clock, service = base.keys, base.clock, base.services.consents
    command = _runtime_grant_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    receipt = await _canonical_await(
        base.factory, service.grant(command, _runtime_auth(command, clock.now()))
    )

    def invalidate(tx):
        if mutation == "expired":
            changed = tx.exec_driver_sql(
                "UPDATE consent_receipts SET expires_at=? WHERE id=?",
                (utc_storage(clock.now() - timedelta(microseconds=1)), str(receipt.id)),
            ).rowcount
        elif mutation == "corrupt_hmac":
            changed = tx.exec_driver_sql(
                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                (b"x" * 32, str(receipt.id)),
            ).rowcount
        elif mutation == "stale_generation":
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=2 WHERE id=?", (str(child_id),)
            ).rowcount
        else:
            assert mutation == "reassigned_guardian"
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_id=? WHERE id=?",
                (str(other_actor_id), str(child_id)),
            ).rowcount
        assert changed == 1

    await _canonical_await(base.factory, _canonical_sql(base.factory, invalidate, commit=True))
    before = await _canonical_await(base.factory, base.snapshot())
    with pytest.raises(ConsentDenied, match=error):
        await _canonical_await(
            base.factory,
            service.require_current(child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, clock.now()),
        )
    assert await _canonical_await(base.factory, base.snapshot()) == before
    require_owner_observation(base.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_real_child_can_hold_all_eight_eligible_current_consent_purposes(
    lockout_case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = lockout_case
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.issued_install.layout is base.layout
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    service = base.services.consents
    household_id, guardian_id, child_id = (
        base.household_id,
        base.owner_subject_id,
        uuid4(),
    )
    now = base.clock.now()
    child = Profile(
        id=child_id,
        household_id=household_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        profile_class=ProfileClass.K2,
        encrypted_display_label=base.services.profiles._profile_crypto.seal_display_label(
            household_id, child_id, 1, "Existing consent-test child"
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
    )

    async def seed_existing_child():
        async with owner_original(base.factory) as original:
            generation = await original.profiles.require_current_owner_guardian_generation(
                household_id, guardian_id, base.clock.now()
            )
            assert generation == child.guardian_generation
            await original.profiles.insert(child)
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(base.factory, seed_existing_child())
    guard_calls = []

    async def forbidden_family_guard(service, original, **kwargs):
        guard_calls.append((service, original, kwargs))
        raise AssertionError("non-family consent invoked recovery qualification")

    purposes = (
        ConsentPurpose.FACE,
        ConsentPurpose.VOICE,
        ConsentPurpose.PERSONALIZATION,
        ConsentPurpose.CLOUD_STT,
        ConsentPurpose.CLOUD_REASONING,
        ConsentPurpose.CLOUD_TTS,
        ConsentPurpose.CHILD_DURABLE_MEMORY,
        ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    receipt_ids = []
    with monkeypatch.context() as patch:
        patch.setattr(
            OwnerLockoutFamilyQualificationGuard,
            "require_lockout_recovery_qualified_in_uow",
            forbidden_family_guard,
        )
        for purpose in purposes:
            command = _runtime_grant_command(
                base.keys,
                household_id=household_id,
                guardian_id=guardian_id,
                child_id=child_id,
                purpose=purpose,
            )
            receipt = await _canonical_await(
                base.factory,
                service.grant(command, _runtime_auth(command, base.clock.now())),
            )
            receipt_ids.append(receipt.id)
    assert guard_calls == []

    def read_preserved_predicate(tx):
        current_blob = tx.exec_driver_sql(
            "SELECT current_consent_receipt_ids FROM subjects WHERE id=?",
            (str(child_id),),
        ).scalar_one()
        purposes_count = tx.exec_driver_sql(
            "SELECT count(DISTINCT purpose) FROM consent_receipts WHERE subject_id=?",
            (str(child_id),),
        ).scalar_one()
        recovery_counts = tuple(
            tx.exec_driver_sql(
                "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                "(SELECT count(*) FROM owner_lockout_qualifications)"
            ).one()
        )
        owner = tuple(
            tx.exec_driver_sql(
                "SELECT subject_id,owner_generation FROM current_owner_authority "
                "WHERE household_id=?",
                (str(household_id),),
            ).one()
        )
        return current_blob, purposes_count, recovery_counts, owner

    current_blob, purposes_count, recovery_counts, owner = await _canonical_await(
        base.factory, _canonical_sql(base.factory, read_preserved_predicate)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == [
        str(receipt_id) for receipt_id in receipt_ids
    ]
    assert purposes_count == 8
    assert recovery_counts == (0, 0)
    assert owner == (str(guardian_id), 1)
    require_owner_observation(base.custody)


@pytest.mark.asyncio
async def test_ninth_current_pointer_is_rejected_before_receipt_insertion(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id, guardian_id, child_id, _other_actor_id = _seed_runtime_identity(
        migrated_database,
        clock.now(),
    )
    existing_ids = tuple(uuid4() for _ in range(8))
    with migrated_database.engine.begin() as connection:
        for index, receipt_id in enumerate(existing_ids):
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
                "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
                "receipt_hmac,created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(receipt_id),
                    str(household_id),
                    str(child_id),
                    str(guardian_id),
                    str(guardian_id),
                    1,
                    "face",
                    1,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    "receipt-test-v1",
                    b"f" * 32,
                    utc_storage(clock.now() + timedelta(microseconds=index)),
                ),
            )
        connection.exec_driver_sql(
            "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
            (_receipt_ids_blob(existing_ids), str(child_id)),
        )

    trial = ConsentReceipt(
        id=uuid4(),
        household_id=household_id,
        subject_id=child_id,
        actor_id=guardian_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="receipt-test-v1",
        receipt_hmac=b"t" * 32,
        created_at=clock.now() + timedelta(microseconds=20),
        expires_at=None,
    )
    factory = build_task1_sqlcipher_uow_factory(migrated_database.engine, clock, keys)
    try:
        async with factory() as uow:
            with pytest.raises(RuntimeError, match="current_consent_pointer_full"):
                await uow.consent_receipts.append_replacing_current(
                    trial,
                    expected_latest_receipt_id=None,
                    auth=object(),
                )
            trial_count, subject_count = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM consent_receipts "
                        "WHERE purpose='private_beta_child_trial'"
                    ).scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM consent_receipts WHERE subject_id=?",
                        (str(child_id),),
                    ).scalar_one(),
                )
            )
            assert trial_count == 0
            assert subject_count == 8
            await uow.rollback()

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM consent_receipts WHERE purpose='private_beta_child_trial'"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM consent_receipts WHERE subject_id=?",
                    (str(child_id),),
                ).scalar_one()
                == 8
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    ("granted", "expires_at"),
    [
        (True, None),
        (True, "2027-08-27T08:00:00.000000Z"),
        (False, None),
        (False, "2026-08-27T08:00:01.000000Z"),
    ],
)
def test_head_schema_accepts_granted_and_revoked_trial_history_with_optional_expiry(
    tmp_path: Path,
    granted: bool,
    expires_at: str | None,
) -> None:
    path = _private_path(tmp_path, f"trial-valid-{granted}-{expires_at is not None}.db")
    command.upgrade(_config(path), "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        timestamp = "2026-08-27T08:00:00.000000Z"
        household_id, guardian_id, child_id, _other_actor_id = _seed_identity(
            db,
            timestamp=timestamp,
        )
        receipt_id = _insert_trial_receipt(
            db,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            actor_id=guardian_id,
            guardian_generation=1,
            timestamp=timestamp,
            granted=granted,
            expires_at=expires_at,
        )
        assert db.execute(
            "SELECT granted,expires_at FROM consent_receipts WHERE id=?",
            (receipt_id,),
        ).fetchone() == (int(granted), expires_at)
    finally:
        db.close()


@pytest.mark.parametrize(
    "invalid_shape",
    [
        "guardian_null",
        "generation_null",
        "generation_zero",
        "generation_negative",
        "actor_mismatch",
    ],
)
def test_head_schema_rejects_malformed_trial_guardian_shape(
    tmp_path: Path,
    invalid_shape: str,
) -> None:
    path = _private_path(tmp_path, f"trial-invalid-{invalid_shape}.db")
    command.upgrade(_config(path), "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        timestamp = "2026-08-27T08:00:00.000000Z"
        household_id, guardian_id, child_id, other_actor_id = _seed_identity(
            db,
            timestamp=timestamp,
        )
        attempted_guardian: str | None = guardian_id
        attempted_generation: int | None = 1
        attempted_actor = guardian_id
        if invalid_shape == "guardian_null":
            attempted_guardian = None
        elif invalid_shape == "generation_null":
            attempted_generation = None
        elif invalid_shape == "generation_zero":
            attempted_generation = 0
        elif invalid_shape == "generation_negative":
            attempted_generation = -1
        else:
            attempted_actor = other_actor_id

        with pytest.raises((IntegrityError, sqlcipher3.IntegrityError)):
            _insert_trial_receipt(
                db,
                household_id=household_id,
                guardian_id=attempted_guardian,
                child_id=child_id,
                actor_id=attempted_actor,
                guardian_generation=attempted_generation,
                timestamp=timestamp,
            )
        db.rollback()
        assert db.execute(
            "SELECT count(*) FROM consent_receipts WHERE purpose='private_beta_child_trial'"
        ).fetchone() == (0,)
    finally:
        db.close()


def test_migration_rewrites_only_target_check_and_preserves_referenced_storage(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "trial-preservation.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    try:
        timestamp = "2026-08-27T08:00:00.000000Z"
        household_id, guardian_id, child_id, _other_actor_id = _seed_identity(
            db,
            timestamp=timestamp,
        )
        receipt_id = str(uuid4())
        enrollment_id = str(uuid4())
        template_id = str(uuid4())
        db.execute(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
            "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                receipt_id,
                household_id,
                child_id,
                guardian_id,
                guardian_id,
                1,
                "face",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "receipt-test-v1",
                b"f" * 32,
                timestamp,
                "2027-08-27T08:00:00.000000Z",
            ),
        )
        db.execute(
            "INSERT INTO enrollment_sessions "
            "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
            "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                enrollment_id,
                child_id,
                "face",
                "completed",
                str(uuid4()),
                receipt_id,
                180,
                timestamp,
                "2026-08-27T08:10:00.000000Z",
                timestamp,
                template_id,
            ),
        )
        db.execute(
            "INSERT INTO biometric_templates "
            "(id,subject_id,modality,model_version,ciphertext,nonce,wrapped_dek,root_key_id,"
            "consent_receipt_id,created_at,expires_at,revoked_at,enrollment_session_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                template_id,
                child_id,
                "face",
                "synthetic-v1",
                b"ciphertext",
                b"nonce",
                b"wrapped-dek",
                "root-test-v1",
                receipt_id,
                timestamp,
                None,
                None,
                enrollment_id,
            ),
        )
        db.commit()
        old_sql = _consent_schema(db)
        assert old_sql.count(_OLD_PURPOSE_CHECK) == 1
        before_consent = _table_snapshot(db, "consent_receipts", include_sql=False)
        before_children = {
            table: _table_snapshot(db, table, include_sql=True)
            for table in ("enrollment_sessions", "biometric_templates")
        }
        initial_schema_version = _schema_version(db)
    finally:
        db.close()

    command.upgrade(config, "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        new_sql = _consent_schema(db)
        assert new_sql == old_sql.replace(_OLD_PURPOSE_CHECK, _NEW_COMBINED_FRAGMENT, 1)
        assert _table_snapshot(db, "consent_receipts", include_sql=False) == before_consent
        assert {
            table: _table_snapshot(db, table, include_sql=True)
            for table in ("enrollment_sessions", "biometric_templates")
        } == before_children
        assert _schema_version(db) == initial_schema_version + 1
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        db.close()

    command.downgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == old_sql
        assert _table_snapshot(db, "consent_receipts", include_sql=False) == before_consent
        assert {
            table: _table_snapshot(db, table, include_sql=True)
            for table in ("enrollment_sessions", "biometric_templates")
        } == before_children
        assert _schema_version(db) == initial_schema_version + 2
    finally:
        db.close()

    command.upgrade(config, "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == new_sql
        assert _table_snapshot(db, "consent_receipts", include_sql=False) == before_consent
        assert _schema_version(db) == initial_schema_version + 3
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0016_private_beta_child_trial_consent",)
        ]
    finally:
        db.close()


@pytest.mark.parametrize("granted", [True, False])
def test_downgrade_refuses_any_trial_history_without_mutation(
    tmp_path: Path,
    granted: bool,
) -> None:
    path = _private_path(tmp_path, f"trial-downgrade-refusal-{granted}.db")
    config = _config(path)
    command.upgrade(config, "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        timestamp = "2026-08-27T08:00:00.000000Z"
        household_id, guardian_id, child_id, _other_actor_id = _seed_identity(
            db,
            timestamp=timestamp,
        )
        receipt_id = _insert_trial_receipt(
            db,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            actor_id=guardian_id,
            guardian_generation=1,
            timestamp=timestamp,
            granted=granted,
        )
        schema_before = _consent_schema(db)
        schema_version_before = _schema_version(db)
    finally:
        db.close()

    with pytest.raises(
        RuntimeError,
        match="private beta child trial consent downgrade refused",
    ):
        command.downgrade(config, "0015_owner_action_sessions")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0016_private_beta_child_trial_consent",)
        ]
        assert db.execute(
            "SELECT granted FROM consent_receipts WHERE id=?",
            (receipt_id,),
        ).fetchone() == (int(granted),)
    finally:
        db.close()


@pytest.mark.parametrize("drift", ["altered", "duplicate"])
def test_upgrade_rejects_unexpected_targeted_schema_shape_before_mutation(
    tmp_path: Path,
    drift: str,
) -> None:
    path = _private_path(tmp_path, f"trial-shape-{drift}.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    try:
        original = _consent_schema(db)
        replacement = (
            _OLD_PURPOSE_CHECK.replace("purpose IN", "purpose  IN")
            if drift == "altered"
            else _OLD_PURPOSE_CHECK + ", \n\t" + _OLD_PURPOSE_CHECK
        )
        drifted = original.replace(_OLD_PURPOSE_CHECK, replacement, 1)
        current_version = _schema_version(db)
        db.execute("PRAGMA writable_schema=ON")
        try:
            db.execute(
                "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='consent_receipts'",
                (drifted,),
            )
            db.execute(f"PRAGMA schema_version={current_version + 1}")
        finally:
            db.execute("PRAGMA writable_schema=OFF")
        db.commit()
        drifted_version = _schema_version(db)
    finally:
        db.close()

    with pytest.raises(
        RuntimeError,
        match="consent_receipts purpose schema shape unexpected",
    ):
        command.upgrade(config, "0016_private_beta_child_trial_consent")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == drifted
        assert _schema_version(db) == drifted_version
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0015_owner_action_sessions",)
        ]
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    finally:
        db.close()


@pytest.mark.parametrize("drift", ["altered", "duplicate"])
def test_downgrade_rejects_unexpected_targeted_schema_shape_before_mutation(
    tmp_path: Path,
    drift: str,
) -> None:
    path = _private_path(tmp_path, f"trial-downgrade-shape-{drift}.db")
    config = _config(path)
    command.upgrade(config, "0016_private_beta_child_trial_consent")
    db = open_sqlcipher(path, KEY)
    try:
        original = _consent_schema(db)
        replacement = (
            _NEW_COMBINED_FRAGMENT.replace("guardian_generation IS NOT NULL", "1=1")
            if drift == "altered"
            else _NEW_COMBINED_FRAGMENT + ", \n\t" + _NEW_COMBINED_FRAGMENT
        )
        drifted = original.replace(_NEW_COMBINED_FRAGMENT, replacement, 1)
        current_version = _schema_version(db)
        db.execute("PRAGMA writable_schema=ON")
        try:
            db.execute(
                "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='consent_receipts'",
                (drifted,),
            )
            db.execute(f"PRAGMA schema_version={current_version + 1}")
        finally:
            db.execute("PRAGMA writable_schema=OFF")
        db.commit()
        drifted_version = _schema_version(db)
    finally:
        db.close()

    with pytest.raises(
        RuntimeError,
        match="consent_receipts purpose schema shape unexpected",
    ):
        command.downgrade(config, "0015_owner_action_sessions")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == drifted
        assert _schema_version(db) == drifted_version
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0016_private_beta_child_trial_consent",)
        ]
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    finally:
        db.close()


def test_upgrade_foreign_key_failure_rolls_back_schema_revision_and_version(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "trial-fk-rollback.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    try:
        db.execute("PRAGMA foreign_keys=OFF")
        missing = str(uuid4())
        db.execute(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
            "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) VALUES(?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,NULL)",
            (
                str(uuid4()),
                missing,
                missing,
                missing,
                "face",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "receipt-test-v1",
                b"r" * 32,
                "2026-08-27T08:00:00.000000Z",
            ),
        )
        db.commit()
        schema_before = _consent_schema(db)
        schema_version_before = _schema_version(db)
    finally:
        db.close()

    with pytest.raises(
        RuntimeError,
        match="sqlite foreign key check failed after child trial consent schema change",
    ):
        command.upgrade(config, "0016_private_beta_child_trial_consent")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0015_owner_action_sessions",)
        ]
    finally:
        db.close()


def test_upgrade_integrity_failure_rolls_back_schema_revision_and_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _private_path(tmp_path, "trial-integrity-rollback.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    schema_before = _consent_schema(db)
    schema_version_before = _schema_version(db)
    db.close()
    original = Connection.exec_driver_sql

    class _SyntheticRows:
        def all(self) -> list[tuple[str]]:
            return [("synthetic-integrity-failure",)]

    def injected(self, statement, parameters=None, execution_options=None):
        if statement == "PRAGMA integrity_check":
            return _SyntheticRows()
        return original(self, statement, parameters, execution_options)

    monkeypatch.setattr(Connection, "exec_driver_sql", injected)
    with pytest.raises(
        RuntimeError,
        match="sqlite integrity check failed after child trial consent schema change",
    ):
        command.upgrade(config, "0016_private_beta_child_trial_consent")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0015_owner_action_sessions",)
        ]
    finally:
        db.close()


@pytest.mark.parametrize(
    ("fault", "error"),
    [
        ("row_count", "consent_receipts schema rewrite row count unexpected"),
        ("readback", "consent_receipts schema rewrite readback mismatch"),
    ],
)
def test_rewrite_result_failures_have_stable_errors_and_roll_back(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    error: str,
) -> None:
    path = _private_path(tmp_path, f"trial-rewrite-result-{fault}.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    schema_before = _consent_schema(db)
    schema_version_before = _schema_version(db)
    db.close()
    original = Connection.exec_driver_sql
    schema_reads = 0

    class _ChangedZero:
        rowcount = 0

    class _WrongReadback:
        @staticmethod
        def scalar_one_or_none() -> str:
            return "unexpected schema readback"

    def injected(self, statement, parameters=None, execution_options=None):
        nonlocal schema_reads
        if statement.startswith("UPDATE sqlite_master SET sql=?"):
            result = original(self, statement, parameters, execution_options)
            return _ChangedZero() if fault == "row_count" else result
        if statement.startswith("SELECT sql FROM sqlite_master"):
            schema_reads += 1
            if fault == "readback" and schema_reads == 2:
                return _WrongReadback()
        return original(self, statement, parameters, execution_options)

    monkeypatch.setattr(Connection, "exec_driver_sql", injected)
    with pytest.raises(RuntimeError, match=error):
        command.upgrade(config, "0016_private_beta_child_trial_consent")

    db = open_sqlcipher(path, KEY)
    try:
        assert _consent_schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0015_owner_action_sessions",)
        ]
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    finally:
        db.close()


@pytest.mark.parametrize("fault", ["update", "schema_version"])
def test_rewrite_fault_always_attempts_to_disable_writable_schema(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    path = _private_path(tmp_path, f"trial-writable-finally-{fault}.db")
    config = _config(path)
    command.upgrade(config, "0015_owner_action_sessions")
    db = open_sqlcipher(path, KEY)
    schema_before = _consent_schema(db)
    schema_version_before = _schema_version(db)
    db.close()
    original = Connection.exec_driver_sql
    statements: list[str] = []

    def injected(self, statement, parameters=None, execution_options=None):
        statements.append(statement)
        if fault == "update" and statement.startswith("UPDATE sqlite_master SET sql=?"):
            raise RuntimeError("injected schema update failure")
        if fault == "schema_version" and statement.startswith("PRAGMA schema_version="):
            raise RuntimeError("injected schema version failure")
        return original(self, statement, parameters, execution_options)

    monkeypatch.setattr(Connection, "exec_driver_sql", injected)
    expected = (
        "injected schema update failure" if fault == "update" else "injected schema version failure"
    )
    with pytest.raises(RuntimeError, match=expected):
        command.upgrade(config, "0016_private_beta_child_trial_consent")

    assert "PRAGMA writable_schema=OFF" in statements
    db = open_sqlcipher(path, KEY)
    try:
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
        assert _consent_schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0015_owner_action_sessions",)
        ]
    finally:
        db.close()
