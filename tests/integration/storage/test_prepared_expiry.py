from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import event
from tuntun_contracts.base import Commitment
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import action_repository_facades
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import (
    PreparedMutationDisplayCipher,
)
from tuntun_core.services.auth.persistence import PreparedMutationRecord
from tuntun_core.services.auth.prepared_expiry import ExpiredPreparedMutationReconciler
from tuntun_core.services.storage_time import utc_storage

from tests.integration.actions.test_action_repository import _persisted
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_migrations import (
    _owner_auth_uuid,
    _seed_0008_action_receipt,
    _seed_0008_prepared_mutation,
)
from tests.integration.storage.test_owner_action_sessions import _replace_candidate, _seed

NOW = datetime(2026, 9, 4, 12, 5, tzinfo=UTC)
CREATED_AT = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
HOUSEHOLD_ID = UUID(_owner_auth_uuid(9101))
SUBJECT_ID = UUID(_owner_auth_uuid(9102))
ADMIN_SESSION_ID = UUID(_owner_auth_uuid(9103))
CONVERSATION_SESSION_ID = UUID(_owner_auth_uuid(9105))
DISPLAY_ROOT = bytes(reversed(range(32)))
DISPLAY_KEY_ID = "prepared-expiry-display-test-v1"


class Clock:
    def now(self) -> datetime:
        return NOW


def _factory(database: MigratedDatabase) -> AsyncUnitOfWorkFactory:
    facades = dict(action_repository_facades())
    facades.update(owner_auth_repository_facades())
    return AsyncUnitOfWorkFactory(database.engine, facades)


def _display_cipher() -> PreparedMutationDisplayCipher:
    return PreparedMutationDisplayCipher(
        DISPLAY_ROOT,
        source_key_id=DISPLAY_KEY_ID,
        household_id=HOUSEHOLD_ID,
    )


async def _insert_pair(
    factory: AsyncUnitOfWorkFactory,
    *,
    sequence: int,
    expires_at: datetime,
    state: str = "open",
    origin: str = "admin",
) -> tuple[Any, PreparedMutationRecord]:
    proposal_session_id = ADMIN_SESSION_ID if origin == "admin" else CONVERSATION_SESSION_ID
    idempotency_key = UUID(_owner_auth_uuid(20000 + sequence))
    proposal = _persisted(
        HOUSEHOLD_ID,
        SUBJECT_ID,
        proposal_session_id,
        idempotency_key=idempotency_key,
        timer_id=UUID(_owner_auth_uuid(30000 + sequence)),
        created_at=CREATED_AT,
        expires_at=expires_at,
    )
    proposal = _replace_candidate(proposal, origin=origin, subject_authority_generation=1)
    prepared_id = UUID(_owner_auth_uuid(40000 + sequence))
    display = _display_cipher().seal(
        f"private display {sequence}",
        prepared_mutation_id=prepared_id,
        proposal_id=proposal.proposal_id,
        admin_session_id=ADMIN_SESSION_ID,
    )
    prepared = PreparedMutationRecord(
        id=prepared_id,
        admin_session_id=ADMIN_SESSION_ID,
        proposal_id=proposal.proposal_id,
        idempotency_key=idempotency_key,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="prepared-expiry-intent-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        encrypted_display=display,
        state=state,  # type: ignore[arg-type]
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=CREATED_AT,
        expires_at=expires_at,
        executed_at=None,
    )
    async with factory() as uow:
        await uow.action_proposals.insert(proposal, now=proposal.created_at)
        if origin == "admin":
            await uow.prepared_mutations.insert_once_in_uow(prepared, now=CREATED_AT)
        else:
            assert origin == "local" and prepared.state == "open"
            # Historical local-origin rows are reader fixtures, not valid new
            # admin preparations. Keep this legacy shape out of the live writer.
            await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "INSERT INTO prepared_mutations "
                        "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
                        "profile_version,session_version,access_mode,lan_origin_generation,"
                        "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
                        "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,"
                        "provider_name,receipt_id,created_at,expires_at,executed_at) "
                        "VALUES (?,?,?,?,1,1,1,'loopback',NULL,?,?,?,?,?,?,?,"
                        "NULL,NULL,NULL,NULL,?,?,NULL)",
                        (
                            str(prepared.id),
                            str(prepared.admin_session_id),
                            str(prepared.proposal_id),
                            str(prepared.idempotency_key),
                            prepared.intent_commitment.key_id,
                            bytes(32),
                            display.ciphertext,
                            display.nonce,
                            display.wrapped_dek,
                            display.root_key_id,
                            state,
                            utc_storage(CREATED_AT),
                            utc_storage(expires_at),
                        ),
                    ).rowcount
                )
            )
        await uow.commit()
    return proposal, prepared


def _rows(database: MigratedDatabase, prepared_id: UUID) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    with database.engine.connect() as connection:
        prepared = tuple(
            connection.exec_driver_sql(
                "SELECT state,wrapped_dek,display_ciphertext,display_nonce,root_key_id "
                "FROM prepared_mutations WHERE id=?",
                (str(prepared_id),),
            ).one()
        )
        proposal = tuple(
            connection.exec_driver_sql(
                "SELECT status,wrapped_dek,draft_ciphertext,draft_nonce,root_key_id "
                "FROM action_proposals WHERE id=(SELECT proposal_id FROM prepared_mutations "
                "WHERE id=?)",
                (str(prepared_id),),
            ).one()
        )
    return prepared, proposal


def _seed_terminal_preparations(database: MigratedDatabase) -> tuple[str, str]:
    db = open_sqlcipher(database.path, database.key)
    try:
        external_id = _seed_0008_prepared_mutation(db, state="external_pending", sequence=80)
        executed_id = _seed_0008_prepared_mutation(db, state="external_pending", sequence=81)
        proposal_id = _owner_auth_uuid(9281)
        idempotency_key = _owner_auth_uuid(9381)
        receipt_id = _seed_0008_action_receipt(
            db,
            sequence=81,
            proposal_id=proposal_id,
            idempotency_key=idempotency_key,
        )
        db.execute(
            "UPDATE action_proposals SET status='executed',execution_receipt_id=? WHERE id=?",
            (receipt_id, proposal_id),
        )
        db.execute(
            "UPDATE prepared_mutations SET state='executed',receipt_id=?,executed_at=? WHERE id=?",
            (receipt_id, "2026-09-04T12:04:00.000000Z", executed_id),
        )
        db.commit()
        return external_id, executed_id
    finally:
        db.close()


def _insert_unconsumed_grant(
    database: MigratedDatabase,
    *,
    sequence: int,
    prepared: PreparedMutationRecord,
) -> str:
    challenge_id = _owner_auth_uuid(50000 + sequence)
    grant_id = _owner_auth_uuid(51000 + sequence)
    binding_json = (
        '{"prepared_mutation_id":"'
        + str(prepared.id)
        + '","proposal_id":"'
        + str(prepared.proposal_id)
        + '"}'
    ).encode()
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
            (
                challenge_id,
                str(HOUSEHOLD_ID),
                str(SUBJECT_ID),
                binding_json,
                "prepared-expiry-binding-test-v1",
                b"b" * 32,
                "passkey_verified",
                "passkey",
                "verified",
                "2026-09-04T12:01:00.000000Z",
                "2026-09-04T12:10:00.000000Z",
                "2026-09-04T12:01:00.000000Z",
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?, ?,NULL)",
            (
                grant_id,
                challenge_id,
                str(HOUSEHOLD_ID),
                str(SUBJECT_ID),
                binding_json,
                "prepared-expiry-binding-test-v1",
                b"b" * 32,
                "passkey_verified",
                "passkey",
                1,
                "2026-09-04T12:01:00.000000Z",
                "2026-09-04T12:10:00.000000Z",
            ),
        )
    return grant_id


def _insert_linked_claim(
    database: MigratedDatabase,
    *,
    sequence: int,
    prepared: PreparedMutationRecord,
) -> None:
    grant_id = _insert_unconsumed_grant(
        database,
        sequence=sequence,
        prepared=prepared,
    )
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO action_execution_claims "
            "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
            "claim_hmac,created_at,sent_at,finished_at) "
            "VALUES (?,?,?,'prepared-expiry-provider','pending',NULL,?,?,?,NULL,NULL)",
            (
                _owner_auth_uuid(52000 + sequence),
                str(prepared.proposal_id),
                grant_id,
                "prepared-expiry-claim-test-v1",
                b"c" * 32,
                "2026-09-04T12:01:00.000000Z",
            ),
        )


def _insert_linked_receipt(database: MigratedDatabase, *, proposal: Any) -> None:
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO action_receipts "
            "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
            "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,"
            "occurred_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                _owner_auth_uuid(53000 + proposal.proposal_id.int % 1000),
                str(proposal.proposal_id),
                str(proposal.household_id),
                proposal.action_name,
                proposal.resource_scope,
                None if proposal.resource_id is None else str(proposal.resource_id),
                str(proposal.idempotency_key),
                "denied",
                "prepared_expiry_test_receipt",
                "prepared-expiry-receipt-test-v1",
                b"r" * 32,
                "2026-09-04T12:01:00.000000Z",
            ),
        )


@pytest.mark.asyncio
async def test_expiry_tombstones_exact_boundary_and_retains_terminal_evidence(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        proposal, prepared = await _insert_pair(factory, sequence=1, expires_at=NOW)
        retained_grant_id = _insert_unconsumed_grant(
            migrated_database,
            sequence=1,
            prepared=prepared,
        )
        _later_proposal, later = await _insert_pair(
            factory, sequence=2, expires_at=NOW + timedelta(microseconds=1)
        )
        _local_proposal, local = await _insert_pair(
            factory, sequence=3, expires_at=NOW, origin="local"
        )
        external_id, executed_id = _seed_terminal_preparations(migrated_database)
        before_prepared, before_proposal = _rows(migrated_database, prepared.id)
        before_later = _rows(migrated_database, later.id)
        before_local = _rows(migrated_database, local.id)
        with migrated_database.engine.connect() as connection:
            terminal_before = {
                row[0]: tuple(row)
                for row in connection.exec_driver_sql(
                    "SELECT id,state,wrapped_dek,grant_id,claim_id,provider_name,receipt_id "
                    "FROM prepared_mutations WHERE id IN (?,?) ORDER BY id",
                    (external_id, executed_id),
                )
            }
            evidence_before = tuple(
                connection.exec_driver_sql(
                    "SELECT (SELECT count(*) FROM authentication_grants),"
                    "(SELECT count(*) FROM action_execution_claims),"
                    "(SELECT count(*) FROM action_receipts)"
                ).one()
            )

        async with factory() as uow:
            loaded_proposal = await uow.action_proposals.lock(proposal.proposal_id)
            loaded_prepared = await uow.prepared_mutations._lock(prepared.id)
            assert (
                ActionProposalCrypto(
                    bytes(range(32)), source_key_id="action-parameters-root-test-v1"
                ).open(
                    loaded_proposal.encrypted_draft,
                    household_id=HOUSEHOLD_ID,
                    proposal_id=proposal.proposal_id,
                )
                is not None
            )
            assert (
                _display_cipher().open(
                    loaded_prepared.encrypted_display,
                    prepared_mutation_id=prepared.id,
                    proposal_id=proposal.proposal_id,
                    admin_session_id=ADMIN_SESSION_ID,
                )
                == "private display 1"
            )
            await uow.rollback()

        service = ExpiredPreparedMutationReconciler(factory, Clock(), batch_size=100)
        assert await service.reconcile_batch() == 1
        assert await service.reconcile_batch() == 0

        after_prepared, after_proposal = _rows(migrated_database, prepared.id)
        assert after_prepared[:2] == ("expired", bytes(48))
        assert after_proposal[:2] == ("expired", bytes(48))
        assert after_prepared[2:] == before_prepared[2:]
        assert after_proposal[2:] == before_proposal[2:]
        assert before_later == _rows(migrated_database, later.id)
        assert before_local == _rows(migrated_database, local.id)

        async with factory() as uow:
            parsed_proposal = await uow.action_proposals.lock(proposal.proposal_id)
            parsed_prepared = await uow.prepared_mutations._lock(prepared.id)
            await uow.rollback()
        assert parsed_proposal.status == "expired"
        assert parsed_prepared.state == "expired"
        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_open"):
                await uow.prepared_mutations.lock_for_execution_by_scope(
                    prepared.admin_session_id,
                    prepared.idempotency_key,
                    now=NOW,
                )
            await uow.rollback()
        with pytest.raises(PermissionError, match="action_proposal_envelope_invalid"):
            ActionProposalCrypto(
                bytes(range(32)), source_key_id="action-parameters-root-test-v1"
            ).open(
                parsed_proposal.encrypted_draft,
                household_id=HOUSEHOLD_ID,
                proposal_id=proposal.proposal_id,
            )
        with pytest.raises(PermissionError, match="prepared_mutation_display_invalid"):
            _display_cipher().open(
                parsed_prepared.encrypted_display,
                prepared_mutation_id=prepared.id,
                proposal_id=proposal.proposal_id,
                admin_session_id=ADMIN_SESSION_ID,
            )

        with migrated_database.engine.connect() as connection:
            terminal_after = {
                row[0]: tuple(row)
                for row in connection.exec_driver_sql(
                    "SELECT id,state,wrapped_dek,grant_id,claim_id,provider_name,receipt_id "
                    "FROM prepared_mutations WHERE id IN (?,?) ORDER BY id",
                    (external_id, executed_id),
                )
            }
            evidence_after = tuple(
                connection.exec_driver_sql(
                    "SELECT (SELECT count(*) FROM authentication_grants),"
                    "(SELECT count(*) FROM action_execution_claims),"
                    "(SELECT count(*) FROM action_receipts)"
                ).one()
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (retained_grant_id,),
                ).scalar_one()
                is None
            )
        assert terminal_after == terminal_before
        assert evidence_after == evidence_before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_expiry_batches_are_deterministic_and_skip_fully_tombstoned_rows(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        _proposal_three, third = await _insert_pair(factory, sequence=13, expires_at=NOW)
        _proposal_two, second = await _insert_pair(
            factory, sequence=12, expires_at=NOW - timedelta(seconds=1)
        )
        _proposal_one, first = await _insert_pair(
            factory, sequence=11, expires_at=NOW - timedelta(seconds=1)
        )
        service = ExpiredPreparedMutationReconciler(factory, Clock(), batch_size=2)

        assert await service.reconcile_batch() == 2
        with migrated_database.engine.connect() as connection:
            expired = {
                UUID(row[0])
                for row in connection.exec_driver_sql(
                    "SELECT id FROM prepared_mutations WHERE state='expired'"
                )
            }
        assert expired == {first.id, second.id}

        assert await service.reconcile_batch() == 1
        assert _rows(migrated_database, third.id)[0][:2] == ("expired", bytes(48))
        assert await service.reconcile_batch() == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_invariant_conflict_fails_closed_before_any_batch_destruction(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        _valid_proposal, valid = await _insert_pair(
            factory, sequence=21, expires_at=NOW - timedelta(seconds=1)
        )
        db = open_sqlcipher(migrated_database.path, migrated_database.key)
        try:
            invalid_id = _seed_0008_prepared_mutation(db, state="open", sequence=22)
        finally:
            db.close()
        valid_before = _rows(migrated_database, valid.id)
        invalid_before = _rows(migrated_database, UUID(invalid_id))

        with pytest.raises(RuntimeError) as caught:
            await ExpiredPreparedMutationReconciler(factory, Clock()).reconcile_batch()
        assert caught.value.args == ("prepared_expiry_reconciliation_failed",)
        assert _rows(migrated_database, valid.id) == valid_before
        assert _rows(migrated_database, UUID(invalid_id)) == invalid_before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("evidence", ("claim", "receipt"))
async def test_linked_claim_or_receipt_conflict_rolls_back_valid_admin_batch(
    migrated_database: MigratedDatabase,
    evidence: str,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        _first_proposal, first = await _insert_pair(
            factory,
            sequence=41,
            expires_at=NOW - timedelta(seconds=2),
        )
        conflicting_proposal, conflicting = await _insert_pair(
            factory,
            sequence=42,
            expires_at=NOW - timedelta(seconds=1),
        )
        if evidence == "claim":
            _insert_linked_claim(
                migrated_database,
                sequence=42,
                prepared=conflicting,
            )
        else:
            _insert_linked_receipt(migrated_database, proposal=conflicting_proposal)
        first_before = _rows(migrated_database, first.id)
        conflicting_before = _rows(migrated_database, conflicting.id)

        with pytest.raises(RuntimeError) as caught:
            await ExpiredPreparedMutationReconciler(factory, Clock()).reconcile_batch()
        assert caught.value.args == ("prepared_expiry_reconciliation_failed",)
        assert _rows(migrated_database, first.id) == first_before
        assert _rows(migrated_database, conflicting.id) == conflicting_before
        with migrated_database.engine.connect() as connection:
            table = "action_execution_claims" if evidence == "claim" else "action_receipts"
            assert connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 1
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_partial_expiry_states_are_repaired_without_reprocessing_tombstones(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        open_prepared_proposal, open_prepared = await _insert_pair(
            factory,
            sequence=51,
            expires_at=NOW,
        )
        expired_prepared_proposal, expired_prepared = await _insert_pair(
            factory,
            sequence=52,
            expires_at=NOW,
            state="expired",
        )
        nonzero_proposal, nonzero = await _insert_pair(
            factory,
            sequence=53,
            expires_at=NOW,
            state="expired",
        )
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired',wrapped_dek=? WHERE id=?",
                (bytes(48), str(open_prepared_proposal.proposal_id)),
            )
            connection.exec_driver_sql(
                "UPDATE prepared_mutations SET wrapped_dek=? WHERE id=?",
                (bytes(48), str(expired_prepared.id)),
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?",
                (str(nonzero_proposal.proposal_id),),
            )

        service = ExpiredPreparedMutationReconciler(factory, Clock(), batch_size=3)
        assert await service.reconcile_batch() == 3
        for record in (open_prepared, expired_prepared, nonzero):
            prepared_row, proposal_row = _rows(migrated_database, record.id)
            assert prepared_row[:2] == ("expired", bytes(48))
            assert proposal_row[:2] == ("expired", bytes(48))
        assert await service.reconcile_batch() == 0
        assert expired_prepared_proposal.status == "pending"
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_failure_between_paired_updates_rolls_back_both_records(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        _proposal, prepared = await _insert_pair(factory, sequence=31, expires_at=NOW)
        before = _rows(migrated_database, prepared.id)

        def fail_second_update(
            _connection: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _executemany: bool,
        ) -> None:
            if statement.startswith("UPDATE action_proposals SET wrapped_dek"):
                raise RuntimeError("synthetic_mid_pair_failure")

        event.listen(migrated_database.engine, "before_cursor_execute", fail_second_update)
        try:
            with pytest.raises(RuntimeError, match="synthetic_mid_pair_failure"):
                await ExpiredPreparedMutationReconciler(factory, Clock()).reconcile_batch()
        finally:
            event.remove(migrated_database.engine, "before_cursor_execute", fail_second_update)

        assert _rows(migrated_database, prepared.id) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_repository_rejects_non_utc_time_and_non_exact_batch_bounds(
    migrated_database: MigratedDatabase,
) -> None:
    _seed(migrated_database)
    factory = _factory(migrated_database)
    try:
        async with factory() as uow:
            with pytest.raises(TypeError, match="prepared expiry time"):
                await uow.prepared_mutations.expire_stale_in_uow(
                    now=datetime(2026, 9, 4, 12, 5), limit=1
                )
            for limit in (True, 0, 1001, 1.0):
                with pytest.raises(ValueError, match="prepared expiry limit"):
                    await uow.prepared_mutations.expire_stale_in_uow(  # type: ignore[arg-type]
                        now=NOW, limit=limit
                    )
            await uow.rollback()
    finally:
        await factory.aclose()
